import pytest

from fake_llm import FakeLLM
from observatorio.llm import LLMError
from observatorio.models import Article, Reference
from observatorio.parse.verify_references import verify_references

ART = Article(key="art-1", kind="articulo", number="1", heading=None, chapter=None,
              text="Se modifica el Artículo 18 del Decreto Supremo N° 789. Ley N° 768 que modifica la Ley N° 64.",
              ordinal=0)


def ref(number: str, relation: str = "cita", kind: str = "DS") -> Reference:
    return Reference(origin_article_key="art-1", target_kind=kind, target_number=number, target_date=None,
                     target_article=None, target_paragraph=None, target_inciso=None, relation=relation,
                     raw=f"{kind} {number}")


def test_drops_reference_marked_keep_false():
    refs = [ref("789", "modifica"), ref("768")]
    llm = FakeLLM([{"verdicts": [{"index": 0, "keep": True, "relation": "modifica"},
                                 {"index": 1, "keep": False, "relation": "cita"}]}])
    assert verify_references(refs, [ART], llm) == [refs[0]]


def test_relabels_relation():
    refs = [ref("64", "modifica", kind="LEY")]
    llm = FakeLLM([{"verdicts": [{"index": 0, "keep": True, "relation": "cita"}]}])
    (out,) = verify_references(refs, [ART], llm)
    assert out.relation == "cita"
    assert out.target_number == "64"


def test_never_adds_references_not_in_input():
    refs = [ref("789")]
    llm = FakeLLM([{"verdicts": [{"index": 0, "keep": True, "relation": "cita"},
                                 {"index": 7, "keep": True, "relation": "modifica"}]}])
    assert verify_references(refs, [ART], llm) == refs


def test_reference_without_verdict_is_kept_unchanged():
    refs = [ref("789", "modifica"), ref("768")]
    llm = FakeLLM([{"verdicts": [{"index": 1, "keep": True, "relation": "cita"}]}])
    assert verify_references(refs, [ART], llm) == refs


def test_one_call_per_article_with_text_and_candidates():
    refs = [ref("789", "modifica")]
    llm = FakeLLM([{"verdicts": [{"index": 0, "keep": True, "relation": "modifica"}]}])
    verify_references(refs, [ART], llm)
    (call,) = llm.calls
    assert ART.text in call["user"] and "DS 789" in call["user"]
    assert call["schema"]["properties"]["verdicts"]["items"]["properties"]["relation"]["enum"]


def test_llm_error_propagates():
    with pytest.raises(LLMError):
        verify_references([ref("789")], [ART], FakeLLM([LLMError("boom")]))


def test_no_references_means_no_call():
    llm = FakeLLM([])
    assert verify_references([], [ART], llm) == []
    assert llm.calls == []
