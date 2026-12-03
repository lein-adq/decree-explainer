import json

import anthropic
import httpx2 as httpx
import pytest

from observatorio.llm import AnthropicLLM, LLMError

SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}


def message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def make_llm(handler, **kw) -> tuple[AnthropicLLM, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request, len(seen))

    client = anthropic.Anthropic(
        api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(record)), max_retries=1,
    )
    return AnthropicLLM(model="claude-sonnet-5-5", client=client, **kw), seen


def test_anthropic_llm_sends_schema_as_structured_output():
    llm, seen = make_llm(lambda req, n: httpx.Response(200, json=message('{"ok": true}')))
    assert llm.complete_json(system="sys", user="hola", schema=SCHEMA, max_tokens=512) == {"ok": True}
    body = json.loads(seen[0].content)
    assert body["model"] == "claude-sonnet-5-5"
    assert body["system"] == "sys"
    assert body["max_tokens"] == 512
    assert body["messages"] == [{"role": "user", "content": "hola"}]
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert "tool_choice" not in body


def test_model_defaults_to_analysis_model_env(monkeypatch):
    monkeypatch.setenv("ANALYSIS_MODEL", "claude-haiku-5-5")
    assert AnthropicLLM(client=anthropic.Anthropic(api_key="test")).model == "claude-haiku-5-5"


def test_transient_error_is_retried_once_then_succeeds():
    def handler(req, n):
        return httpx.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "x"}}) \
            if n == 1 else httpx.Response(200, json=message('{"ok": false}'))

    llm, seen = make_llm(handler)
    assert llm.complete_json(system="s", user="u", schema=SCHEMA) == {"ok": False}
    assert len(seen) == 2


def test_persistent_transient_error_raises_llm_error_after_one_retry():
    llm, seen = make_llm(
        lambda req, n: httpx.Response(500, json={"type": "error", "error": {"type": "api_error", "message": "x"}})
    )
    with pytest.raises(LLMError):
        llm.complete_json(system="s", user="u", schema=SCHEMA)
    assert len(seen) == 2


def test_refusal_raises_llm_error():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=message("", stop_reason="refusal")))
    with pytest.raises(LLMError, match="refusal"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)


def test_truncated_output_raises_llm_error():
    llm, _ = make_llm(lambda req, n: httpx.Response(200, json=message('{"ok": tr', stop_reason="max_tokens")))
    with pytest.raises(LLMError, match="max_tokens"):
        llm.complete_json(system="s", user="u", schema=SCHEMA)
