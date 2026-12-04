"""Grounding and neutrality checks: a ficha passes only if every statement is backed by the text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib import resources

from observatorio.analysis.schema import Cita, Claim, Ficha
from observatorio.models import Article

QUOTES = str.maketrans({"«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "’": "'", "‘": "'"})


def normalize(s: str) -> str:
    return " ".join(s.translate(QUOTES).split())


def load_blocklist() -> set[str]:
    text = resources.files("observatorio.analysis").joinpath("neutrality_terms.txt").read_text(encoding="utf-8")
    return {line.strip().lower() for line in text.splitlines() if line.strip() and not line.startswith("#")}


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def _claims(f: Ficha) -> list[tuple[str, Claim]]:
    p = f.purpose_and_mechanisms
    out: list[tuple[str, Claim]] = [(f"what_it_says[{i}]", c) for i, c in enumerate(f.what_it_says)]
    for name in ("purpose", "character", "scope", "executor", "term"):
        if (c := getattr(p, name)) is not None:
            out.append((f"purpose_and_mechanisms.{name}", c))
    out += [(f"purpose_and_mechanisms.legal_framework[{i}]", c) for i, c in enumerate(p.legal_framework)]
    out += [(f"affected[{i}]", c) for i, c in enumerate(f.affected)]
    if f.in_force is not None:
        out.append(("in_force", f.in_force))
    out += [(f"needs_regulation[{i}]", c) for i, c in enumerate(f.needs_regulation)]
    return out


def _check_citations(where: str, citations: list[Cita], texts: dict[str, str], errors: list[str]) -> None:
    if not citations:
        errors.append(f"{where}: sin cita")
    for c in citations:
        if c.article_key not in texts:
            errors.append(f"{where}: artículo inexistente {c.article_key!r}")
        elif not normalize(c.fragment) or normalize(c.fragment) not in texts[c.article_key]:
            errors.append(f"{where}: el fragmento no está en {c.article_key}: {c.fragment!r}")


def _check_terms(where: str, text: str, patterns: list[tuple[str, re.Pattern]], errors: list[str]) -> None:
    for term, pattern in patterns:
        if pattern.search(text):
            errors.append(f"{where}: término no neutral {term!r}")


def validate_ficha(ficha: Ficha, articles: list[Article], *, blocklist: set[str] | None = None) -> ValidationResult:
    texts = {a.key: normalize(a.text) for a in articles}
    patterns = [(t, re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.I)) for t in sorted(blocklist or ())]
    errors: list[str] = []

    for where, c in _claims(ficha):
        _check_citations(where, c.citations, texts, errors)
        _check_terms(where, c.text, patterns, errors)
    for i, s in enumerate(ficha.scenarios):
        where = f"scenarios[{i}]"
        if not s.condition.startswith("Si "):
            errors.append(f"{where}: la condición debe empezar por 'Si '")
        if not s.consequence.strip():
            errors.append(f"{where}: consecuencia vacía")
        _check_citations(where, s.citations, texts, errors)
        _check_terms(where, f"{s.condition} {s.consequence}", patterns, errors)
    for i, limit in enumerate(ficha.limits):
        _check_terms(f"limits[{i}]", limit, patterns, errors)
    return ValidationResult(ok=not errors, errors=errors)
