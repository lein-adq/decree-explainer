"""Ask the model for a ficha, check it against the text, retry once with the errors."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import ConfigDict, ValidationError

from observatorio.analysis.schema import Cita, Claim, Ficha, Purpose, Scenario
from observatorio.analysis.validate import load_blocklist, validate_ficha
from observatorio.llm import LLM
from observatorio.models import Article, ListingEntry

PROMPT_VERSION = "1.0"
PROMPT_FILE = "ficha_v1.md"
KIND_NAMES = {"DS": "Decreto Supremo", "DP": "Decreto Presidencial"}


def _strict(model: type) -> type:
    """Same fields, but closed (additionalProperties: false) for structured outputs."""
    return type(model.__name__, (model,), {"model_config": ConfigDict(extra="forbid")})


StrictCita = _strict(Cita)


class _AIClaim(Claim):
    model_config = ConfigDict(extra="forbid")
    citations: list[StrictCita]


class _AIScenario(Scenario):
    model_config = ConfigDict(extra="forbid")
    citations: list[StrictCita]


class _AIPurpose(Purpose):
    model_config = ConfigDict(extra="forbid")
    purpose: _AIClaim | None
    character: _AIClaim | None
    scope: _AIClaim | None
    executor: _AIClaim | None
    term: _AIClaim | None
    legal_framework: list[_AIClaim]


class AIFicha(Ficha):
    """What the model fills: the ficha without `changes`, which the pipeline computes."""

    model_config = ConfigDict(extra="forbid")
    what_it_says: list[_AIClaim]
    purpose_and_mechanisms: _AIPurpose
    affected: list[_AIClaim]
    in_force: _AIClaim | None
    needs_regulation: list[_AIClaim]
    scenarios: list[_AIScenario]


def ai_schema(article_keys: list[str] | None = None) -> dict:
    """The ficha schema for the model. With article_keys, a citation can only name one of them."""
    schema = AIFicha.model_json_schema()
    schema["properties"].pop("changes", None)
    schema["required"] = [r for r in schema.get("required", []) if r != "changes"]
    schema.get("$defs", {}).pop("Change", None)
    if article_keys:
        for node in schema.get("$defs", {}).values():
            if "article_key" in node.get("properties", {}):
                node["properties"]["article_key"]["enum"] = list(article_keys)
    return schema


def load_prompt() -> str:
    here = Path(__file__).resolve()
    for candidate in (here.parent / "prompts" / PROMPT_FILE, here.parents[3] / "prompts" / PROMPT_FILE):
        if candidate.exists():
            return candidate.read_text(encoding="utf-8")
    raise FileNotFoundError(PROMPT_FILE)


@dataclass
class GenerationResult:
    ficha: Ficha | None
    status: Literal["verificada", "pendiente"]
    errors: list[str]
    prompt_version: str
    attempts: int


def _decree_message(entry: ListingEntry, articles: list[Article]) -> str:
    header = (
        f"{KIND_NAMES.get(entry.kind, entry.kind)} N° {entry.number}, de {entry.decree_date.isoformat()}.\n"
        f"Resumen de la Gaceta: {entry.summary}\n\nTexto, artículo por artículo:\n"
    )
    body = "\n\n".join(
        f"[{a.key}]" + (f" ({a.heading})" if a.heading else "") + f"\n{a.text}" for a in articles
    )
    return header + "\n" + body


def generate_ficha(entry: ListingEntry, articles: list[Article], llm: LLM, *, max_attempts: int = 2) -> GenerationResult:
    system, schema, blocklist = load_prompt(), ai_schema([a.key for a in articles]), load_blocklist()
    base = _decree_message(entry, articles)
    ficha: Ficha | None = None
    errors: list[str] = []
    for attempt in range(1, max_attempts + 1):
        user = base
        if errors:
            user += (
                "\n\nTu respuesta anterior no pasó la verificación. Corrige estos errores "
                "(copia los fragmentos literalmente del artículo citado):\n- " + "\n- ".join(errors)
            )
        raw = llm.complete_json(system=system, user=user, schema=schema, max_tokens=16000)
        try:
            ficha = Ficha.model_validate({**raw, "changes": []})
        except ValidationError as exc:
            errors = [f"la respuesta no cumple el esquema: {e['loc']}: {e['msg']}" for e in exc.errors()]
            continue
        result = validate_ficha(ficha, articles, blocklist=blocklist)
        if result.ok:
            return GenerationResult(ficha, "verificada", [], PROMPT_VERSION, attempt)
        errors = result.errors
    return GenerationResult(ficha, "pendiente", errors, PROMPT_VERSION, max_attempts)
