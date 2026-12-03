"""Thin LLM interface: one call in, one JSON object out."""

from __future__ import annotations

import json
import os
from typing import Protocol

import anthropic

DEFAULT_MODEL = "claude-sonnet-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    """The model call failed or returned no usable JSON."""


class LLM(Protocol):
    def complete_json(self, *, system: str, user: str, schema: dict, max_tokens: int = 4096) -> dict: ...


class AnthropicLLM:
    """Claude via structured outputs (output_config json_schema).

    The SDK retries transient errors (connection, 408/409/429/5xx) once; anything left over,
    a refusal, or truncated output becomes LLMError.
    """

    def __init__(self, model: str | None = None, *, client: anthropic.Anthropic | None = None):
        self.model = model or os.environ.get("ANALYSIS_MODEL") or DEFAULT_MODEL
        self.client = client or anthropic.Anthropic(max_retries=1)

    def complete_json(self, *, system: str, user: str, schema: dict, max_tokens: int = 4096) -> dict:
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": schema}},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.APIError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc

        if response.stop_reason == "refusal":
            raise LLMError(f"model refusal: {getattr(response, 'stop_details', None)}")
        if response.stop_reason == "max_tokens":
            raise LLMError(f"output hit max_tokens={max_tokens}")
        text = next((b.text for b in response.content if b.type == "text"), None)
        if not text:
            raise LLMError("response had no text block")
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"invalid JSON from model: {exc}") from exc
