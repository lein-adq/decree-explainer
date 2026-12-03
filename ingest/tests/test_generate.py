from datetime import date

import pytest

from fake_llm import FakeLLM
from observatorio.analysis.generate import PROMPT_VERSION, generate_ficha
from observatorio.llm import LLMError
from observatorio.models import Article, ListingEntry

ENTRY = ListingEntry(gaceta_id=1, kind="DS", number=5773, decree_date=date(2026, 11, 1),
                     published_date=date(2026, 11, 2), edition="1", summary="Estabiliza el precio del pan.")
ARTS = [
    Article(key="considerando", kind="considerando", number=None, heading=None, chapter=None, ordinal=0,
            text="Que es necesario estabilizar precios."),
    Article(key="art-1", kind="articulo", number="1", heading="OBJETO", chapter=None, ordinal=1,
            text="El presente Decreto Supremo tiene por objeto estabilizar el precio del pan."),
]


def ficha_json(fragment="tiene por objeto estabilizar") -> dict:
    claim = {"text": "Fija el objeto.", "citations": [{"article_key": "art-1", "fragment": fragment}]}
    return {
        "what_it_says": [claim],
        "purpose_and_mechanisms": {"purpose": claim, "character": None, "scope": None, "executor": None,
                                   "term": None, "legal_framework": []},
        "affected": [], "in_force": None, "needs_regulation": [], "scenarios": [],
        "limits": ["El texto no indica montos."],
    }


def test_valid_first_attempt_is_verificada():
    llm = FakeLLM([ficha_json()])
    r = generate_ficha(ENTRY, ARTS, llm)
    assert (r.status, r.errors, r.attempts, r.prompt_version) == ("verificada", [], 1, PROMPT_VERSION)
    assert r.ficha.what_it_says[0].text == "Fija el objeto."
    assert r.ficha.changes == []


def test_invalid_then_valid_is_verificada_and_second_prompt_contains_first_errors():
    llm = FakeLLM([ficha_json("subsidio inventado"), ficha_json()])
    r = generate_ficha(ENTRY, ARTS, llm)
    assert (r.status, r.attempts) == ("verificada", 2)
    assert "subsidio inventado" in llm.calls[1]["user"]
    assert "subsidio inventado" not in llm.calls[0]["user"]


def test_two_invalid_attempts_are_pendiente_with_errors():
    llm = FakeLLM([ficha_json("uno inventado"), ficha_json("dos inventado")])
    r = generate_ficha(ENTRY, ARTS, llm)
    assert (r.status, r.attempts) == ("pendiente", 2)
    assert r.ficha is not None and len(r.errors) == 2 and "dos inventado" in r.errors[0]


def test_schema_violation_counts_as_failed_attempt():
    llm = FakeLLM([{"what_it_says": "no es lista"}, ficha_json()])
    assert generate_ficha(ENTRY, ARTS, llm).status == "verificada"


def test_prompt_includes_all_article_keys_and_texts():
    llm = FakeLLM([ficha_json()])
    generate_ficha(ENTRY, ARTS, llm)
    (call,) = llm.calls
    for a in ARTS:
        assert f"[{a.key}]" in call["user"] and a.text in call["user"]
    assert "Decreto Supremo N° 5773" in call["user"]
    assert "Si" in call["system"] and "limits" in call["system"]
    assert "changes" not in call["schema"]["properties"]


def test_llm_error_propagates_without_result():
    with pytest.raises(LLMError):
        generate_ficha(ENTRY, ARTS, FakeLLM([LLMError("boom")]))


def test_ai_schema_closes_every_object_for_structured_outputs():
    from observatorio.analysis.generate import ai_schema

    def objects(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                yield node
            for v in node.values():
                yield from objects(v)
        elif isinstance(node, list):
            for v in node:
                yield from objects(v)

    found = list(objects(ai_schema()))
    assert found and all(o.get("additionalProperties") is False for o in found)


def test_schema_limits_article_key_to_this_decrees_keys():
    # Seen in the backfill: most pendiente fichas cited keys like 'ARTÍCULO ÚNICO' or articles that do not exist.
    llm = FakeLLM([ficha_json()])
    generate_ficha(ENTRY, ARTS, llm)
    (call,) = llm.calls
    keys = [node["properties"]["article_key"] for node in call["schema"]["$defs"].values()
            if "article_key" in node.get("properties", {})]
    assert keys and all(k.get("enum") == ["considerando", "art-1"] for k in keys)
