import json

import httpx
import pytest

from observatorio.llm import DEFAULT_MODEL, LLMError, QuotaExhausted, WorkersAILLM

SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}


def completion(content: str | None, finish_reason: str = "stop", refusal: str | None = None) -> dict:
    return {
        "success": True, "errors": [], "messages": [],
        "result": {
            "id": "chatcmpl-1", "object": "chat.completion", "model": "@cf/google/gemma-4-26b-a4b-it",
            "choices": [{
                "index": 0, "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": content, "refusal": refusal},
            }],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "neurons": 0.5},
        },
    }


def cf_error(status: int, code: int, message: str) -> httpx.Response:
    return httpx.Response(status, json={"success": False, "errors": [{"code": code, "message": message}],
                                        "messages": [], "result": None})


def make_llm(handler, **kw) -> tuple[WorkersAILLM, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request, len(seen))

    http = httpx.Client(transport=httpx.MockTransport(record))
    llm = WorkersAILLM(model="@cf/google/gemma-4-26b-a4b-it", account_id="acc123", api_token="tok",
                       http=http, sleep=lambda s: None, **kw)
    return llm, seen


def test_sends_schema_as_json_mode_to_the_account_model_endpoint():
    llm, seen = make_llm(lambda req, n: httpx.Response(200, json=completion('{"ok": true}')))
    assert llm.complete_json(system="sys", user="hola", schema=SCHEMA, max_tokens=512) == {"ok": True}
    req = seen[0]
    assert str(req.url) == "https://api.cloudflare.com/client/v4/accounts/acc123/ai/run/@cf/google/gemma-4-26b-a4b-it"
    assert req.headers["Authorization"] == "Bearer tok"
    body = json.loads(req.content)
    assert body["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "hola"}]
    assert body["max_tokens"] == 512
    assert body["response_format"] == {
        "type": "json_schema", "json_schema": {"name": "respuesta", "schema": SCHEMA, "strict": True},
    }
    assert body["chat_template_kwargs"] == {"enable_thinking": False}


def test_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("ANALYSIS_MODEL", "@cf/zai-org/glm-4.7-flash")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc-env")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok-env")
    llm = WorkersAILLM(http=httpx.Client())
    assert (llm.model, llm.account_id, llm.api_token) == ("@cf/zai-org/glm-4.7-flash", "acc-env", "tok-env")


def test_default_model_is_a_free_plan_model(monkeypatch):
    monkeypatch.delenv("ANALYSIS_MODEL", raising=False)
    assert WorkersAILLM(account_id="a", api_token="t", http=httpx.Client()).model == DEFAULT_MODEL
    assert DEFAULT_MODEL == "@cf/google/gemma-4-26b-a4b-it"


def test_missing_credentials_fail_at_construction(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    with pytest.raises(ValueError, match="CLOUDFLARE_ACCOUNT_ID"):
        WorkersAILLM(http=httpx.Client())


def test_transient_error_is_retried_once_then_succeeds():
    def handler(req, n):
        return cf_error(503, 3040, "Out of capacity") if n == 1 else httpx.Response(200, json=completion('{"ok": false}'))

    llm, seen = make_llm(handler)
    assert llm.complete_json(system="s", user="u", schema=SCHEMA) == {"ok": False}
    assert len(seen) == 2


def test_persistent_transient_error_raises_llm_error_after_one_retry():
    llm, seen = make_llm(lambda req, n: cf_error(500, 3043, "Internal server error"))
    with pytest.raises(LLMError, match="3043"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)
    assert len(seen) == 2


def test_daily_free_allocation_used_up_raises_quota_exhausted_without_retry():
    llm, seen = make_llm(
        lambda req, n: cf_error(429, 4006, "you have used up your daily free allocation of 10,000 neurons")
    )
    with pytest.raises(QuotaExhausted):
        llm.complete_json(system="s", user="u", schema=SCHEMA)
    assert len(seen) == 1


def test_client_error_is_not_retried():
    llm, seen = make_llm(lambda req, n: cf_error(403, 5035, "This model requires the Workers Paid plan"))
    with pytest.raises(LLMError, match="5035"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)
    assert len(seen) == 1


def test_truncated_output_raises_llm_error():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=completion('{"ok": tr', finish_reason="length")))
    with pytest.raises(LLMError, match="max_tokens"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)


def test_refusal_raises_llm_error():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=completion(None, refusal="no")))
    with pytest.raises(LLMError, match="refusal"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)


def test_invalid_json_raises_llm_error():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=completion("Claro, aquí está: {")))
    with pytest.raises(LLMError, match="JSON"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)


def test_json_wrapped_in_a_code_fence_is_accepted():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=completion('```json\n{"ok": true}\n```')))
    assert llm.complete_json(system="s", user="u", schema=SCHEMA) == {"ok": True}


def test_workers_ai_request_timeout_is_retried():
    # Seen in the backfill: HTTP 408 with code 3046 "Request timeout" on a ficha call.
    def handler(req, n):
        return cf_error(408, 3046, "AiError: Request timeout") if n == 1 else httpx.Response(200, json=completion('{"ok": true}'))

    llm, seen = make_llm(handler)
    assert llm.complete_json(system="s", user="u", schema=SCHEMA) == {"ok": True}
    assert len(seen) == 2
