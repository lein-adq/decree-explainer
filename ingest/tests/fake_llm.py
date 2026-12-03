from observatorio.llm import LLMError


class FakeLLM:
    """Returns canned JSON responses in order and records every call."""

    def __init__(self, responses: list[dict | Exception]):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def complete_json(self, *, system: str, user: str, schema: dict, max_tokens: int = 4096) -> dict:
        self.calls.append({"system": system, "user": user, "schema": schema, "max_tokens": max_tokens})
        if not self.responses:
            raise LLMError("FakeLLM has no responses left")
        nxt = self.responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt
