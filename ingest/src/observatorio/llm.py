"""Thin LLM interface: one call in, one JSON object out."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Callable, Protocol

import httpx

DEFAULT_MODEL = "@cf/google/gemma-4-26b-a4b-it"
API_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
QUOTA_CODE = 4006  # "you have used up your daily free allocation of 10,000 neurons"
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


class LLMError(Exception):
    """The model call failed or returned no usable JSON."""


class QuotaExhausted(LLMError):
    """The free daily allocation is used up; further calls fail until 00:00 UTC."""


class LLM(Protocol):
    def complete_json(self, *, system: str, user: str, schema: dict, max_tokens: int = 4096) -> dict: ...


class WorkersAILLM:
    """A Cloudflare Workers AI text model in JSON mode (response_format json_schema), over the REST API.

    Connection errors, 408, 429 and 5xx are retried once; the daily-allocation error (4006) is not.
    Truncated output, a refusal, or text that is not JSON becomes LLMError.
    """

    def __init__(
        self,
        model: str | None = None,
        *,
        account_id: str | None = None,
        api_token: str | None = None,
        http: httpx.Client | None = None,
        thinking: bool = False,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.model = model or os.environ.get("ANALYSIS_MODEL") or DEFAULT_MODEL
        self.account_id = account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        self.api_token = api_token or os.environ.get("CLOUDFLARE_API_TOKEN")
        missing = [n for n, v in (("CLOUDFLARE_ACCOUNT_ID", self.account_id),
                                  ("CLOUDFLARE_API_TOKEN", self.api_token)) if not v]
        if missing:
            raise ValueError(f"faltan variables para Workers AI: {', '.join(missing)}")
        self.http = http or httpx.Client(timeout=httpx.Timeout(300.0, connect=15.0))
        self.thinking = thinking
        self._sleep = sleep

    def complete_json(self, *, system: str, user: str, schema: dict, max_tokens: int = 4096) -> dict:
        body = {
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "respuesta", "schema": schema, "strict": True},
            },
            "chat_template_kwargs": {"enable_thinking": self.thinking},
        }
        data = self._post(body)
        result = data.get("result", data)
        try:
            choice = result["choices"][0]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"respuesta sin choices: {str(data)[:300]}") from exc
        message = choice.get("message") or {}
        if message.get("refusal"):
            raise LLMError(f"model refusal: {message['refusal']}")
        if choice.get("finish_reason") == "length":
            raise LLMError(f"output hit max_tokens={max_tokens}")
        text = (message.get("content") or "").strip()
        if not text:
            raise LLMError("response had no content")
        fenced = _FENCE.match(text)
        if fenced:
            text = fenced.group(1)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"invalid JSON from model: {exc}") from exc

    def _post(self, body: dict) -> dict:
        url = API_URL.format(account=self.account_id, model=self.model)
        headers = {"Authorization": f"Bearer {self.api_token}"}
        for attempt in (1, 2):
            try:
                response = self.http.post(url, json=body, headers=headers)
            except httpx.TransportError as exc:
                if attempt == 2:
                    raise LLMError(f"{type(exc).__name__}: {exc}") from exc
                self._sleep(5)
                continue
            if response.status_code == 200:
                return response.json()
            errors = _errors(response)
            if any(code == QUOTA_CODE for code, _ in errors):
                raise QuotaExhausted(_describe(response.status_code, errors))
            if attempt == 1 and (response.status_code in (408, 429) or response.status_code >= 500):
                self._sleep(5)
                continue
            raise LLMError(_describe(response.status_code, errors))
        raise AssertionError("unreachable")


def _errors(response: httpx.Response) -> list[tuple[int, str]]:
    try:
        return [(e.get("code"), e.get("message", "")) for e in response.json().get("errors") or []]
    except (ValueError, AttributeError):
        return [(None, response.text[:300])]


def _describe(status: int, errors: list[tuple[int, str]]) -> str:
    detail = "; ".join(f"{code}: {msg}" for code, msg in errors) or "sin detalle"
    return f"Workers AI HTTP {status} ({detail})"
