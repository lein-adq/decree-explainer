from datetime import date

from observatorio.models import Article
from observatorio.parse.references import extract_references


def article(text: str, key: str = "art-1", kind: str = "articulo") -> Article:
    return Article(key=key, kind=kind, number="1", heading=None, chapter=None, text=text, ordinal=1)


def refs(text: str, **kw):
    return extract_references([article(text, **kw)])


def test_modifies_article_of_ds_with_leading_zero():
    found = refs(
        "Modifica el Artículo 18 del Decreto Supremo N° 0789, de 5 de febrero de 2011, modificado por la "
        "Disposición Adicional Tercera del Decreto Supremo N° 2739, de 20 de abril de 2016."
    )
    assert [(r.target_kind, r.target_number, r.target_article, r.relation, r.target_date) for r in found] == [
        ("DS", "789", "art-18", "modifica", date(2011, 2, 5)),
        ("DS", "2739", "disp-adicional-tercera", "cita", date(2016, 4, 20)),
    ]
    assert found[0].origin_article_key == "art-1"


def test_plural_list_yields_one_reference_per_decree():
    found = refs(
        "… Disposición Adicional Quinta del Decreto Supremo N° 5652, de 9 de julio de 2026, modificado por el "
        "Artículo Único de los Decretos Supremos N° 5683, de 27 de agosto de 2026 y N° 5705, de 14 de septiembre de 2026"
    )
    assert [(r.target_number, r.target_article, r.target_date) for r in found] == [
        ("5652", "disp-adicional-quinta", date(2026, 7, 9)),
        ("5683", "art-unico", date(2026, 8, 27)),
        ("5705", "art-unico", date(2026, 9, 14)),
    ]


def test_ley_with_paragraph_and_article():
    (r,) = refs("En el marco del Parágrafo II del Artículo 5 de la Ley N° 2042, de 21 de diciembre de 1999, se dispone.")
    assert (r.target_kind, r.target_number, r.target_article, r.target_paragraph) == ("LEY", "2042", "art-5", "II")
    assert r.target_date == date(1999, 12, 21)
    assert r.relation == "cita"


def test_inciso_is_captured():
    (r,) = refs("conforme al inciso b) del Artículo 7 de la Ley N° 1178, de 20 de julio de 1990.")
    assert (r.target_article, r.target_inciso) == ("art-7", "b")


def test_constitution_reference():
    (r,) = refs("Que el Artículo 229 de la Constitución Política del Estado determina que")
    assert (r.target_kind, r.target_number, r.target_article) == ("CPE", "", "art-229")


def test_considerando_relation_is_fundamenta():
    found = refs(
        "Que el Decreto Supremo N° 5503, de 17 de diciembre de 2025, modifica el régimen.",
        key="considerando", kind="considerando",
    )
    assert [r.relation for r in found] == ["fundamenta"]


def test_deroga_verb():
    found = refs(
        "Se deroga el Artículo 3 del Decreto Supremo N° 1234, de 1 de enero de 2013. "
        "Se abroga el Decreto Supremo N° 100, de 2 de febrero de 1990."
    )
    assert [(r.target_number, r.relation) for r in found] == [("1234", "deroga"), ("100", "deroga")]


def test_reglamenta_verb():
    (r,) = refs("Reglamenta la Disposición Transitoria Tercera de la Ley N° 1771, de 30 de septiembre de 2026.")
    assert (r.relation, r.target_article) == ("reglamenta", "disp-transitoria-tercera")


def test_relative_clause_verb_does_not_make_this_decree_modify():
    found = refs("el Parágrafo III del Artículo 2 de la Ley N° 768 que modifica en parte la Ley N° 064, la Escuela")
    assert [(r.target_number, r.relation) for r in found] == [("768", "cita"), ("64", "cita")]


def test_decreto_ley_and_line_breaks():
    (r,) = refs("Se modifica el Artículo 4 del Decreto\nLey N° 14379, de 25 de febrero de 1977.")
    assert (r.target_kind, r.target_number, r.relation) == ("DL", "14379", "modifica")


def test_duplicates_removed():
    sentence = "Se modifica el Artículo 18 del Decreto Supremo N° 0789, de 5 de febrero de 2011. "
    assert len(refs(sentence + sentence)) == 1


def test_text_without_references_returns_empty_list():
    assert refs("La implementación no representará recursos adicionales del Tesoro General de la Nación.") == []
