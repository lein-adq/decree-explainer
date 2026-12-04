"""AI pass over rule-extracted references: it may drop or relabel, never add."""

from __future__ import annotations

import dataclasses
import json
from collections import defaultdict

from observatorio.llm import LLM
from observatorio.models import Article, Reference

RELATIONS = ["modifica", "deroga", "reglamenta", "fundamenta", "cita"]

SYSTEM = (
    "Revisas referencias normativas extraídas por reglas de un decreto boliviano. "
    "Para cada referencia candidata decide si es una referencia real a otra norma (keep) y qué hace "
    "este decreto con ella (relation): modifica, deroga (deroga o abroga), reglamenta, fundamenta "
    "(solo en considerandos) o cita (mención sin efecto). Si la referencia aparece dentro de una "
    "subordinada ('la Ley X que modifica la Ley Y'), este decreto solo la cita. "
    "Devuelve un veredicto por índice; no inventes referencias nuevas."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "keep": {"type": "boolean"},
                    "relation": {"type": "string", "enum": RELATIONS},
                },
                "required": ["index", "keep", "relation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["verdicts"],
    "additionalProperties": False,
}


def _describe(ref: Reference) -> dict:
    return {
        "norma": f"{ref.target_kind} {ref.target_number}".strip(),
        "articulo": ref.target_article,
        "paragrafo": ref.target_paragraph,
        "inciso": ref.target_inciso,
        "relacion_propuesta": ref.relation,
        "texto": ref.raw,
    }


def verify_references(refs: list[Reference], articles: list[Article], llm: LLM) -> list[Reference]:
    by_origin: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(refs):
        by_origin[r.origin_article_key].append(i)
    texts = {a.key: a.text for a in articles}

    verdicts: dict[int, dict] = {}
    for origin, indexes in by_origin.items():
        candidates = [{"index": n, **_describe(refs[i])} for n, i in enumerate(indexes)]
        user = (
            f"Texto del artículo ({origin}):\n{texts.get(origin, '')}\n\n"
            f"Referencias candidatas:\n{json.dumps(candidates, ensure_ascii=False, indent=1)}"
        )
        answer = llm.complete_json(system=SYSTEM, user=user, schema=SCHEMA, max_tokens=2048)
        for v in answer.get("verdicts", []):
            n = v.get("index")
            if isinstance(n, int) and 0 <= n < len(indexes) and v.get("relation") in RELATIONS:
                verdicts[indexes[n]] = v

    out: list[Reference] = []
    for i, r in enumerate(refs):
        v = verdicts.get(i)
        if v is None:
            out.append(r)
        elif v["keep"]:
            out.append(r if v["relation"] == r.relation else dataclasses.replace(r, relation=v["relation"]))
    return out
