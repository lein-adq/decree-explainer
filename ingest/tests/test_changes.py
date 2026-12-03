"""All decree texts here are synthetic, written for these tests."""

from datetime import date

from observatorio.analysis.changes import compute_changes
from observatorio.models import Article, ListingEntry, Reference, Resolution

TARGET_TEXT = (
    "DECRETA:\n"
    "ARTÍCULO 17.- (OBJETO). Texto diecisiete.\n"
    "ARTÍCULO 18.- (CAPACITACIÓN). La Escuela capacitará a los abogados del Estado una vez al año.\n"
)


def art(text: str, key: str = "art-unico") -> Article:
    return Article(key=key, kind="articulo", number="UNICO", heading="MODIFICACIÓN", chapter=None, text=text,
                   ordinal=0)


def ref(article="art-18", relation="modifica", number="789", paragraph=None, origin="art-unico") -> Reference:
    return Reference(origin_article_key=origin, target_kind="DS", target_number=number, target_date=None,
                     target_article=article, target_paragraph=paragraph, target_inciso=None,
                     relation=relation, raw="DS 789")


MODIFIES = art(
    "Se modifica el Artículo 18 del Decreto Supremo N° 789, de 5 de febrero de 2011, con el siguiente texto:\n"
    "«ARTÍCULO 18.- (CAPACITACIÓN). La Escuela capacitará a los abogados del Estado dos veces al año.»"
)


def cited(repo) -> Resolution:
    cid = repo.save_cited_norm("DS", "789", "DS 789", TARGET_TEXT, "gaceta", "u")
    return Resolution("resuelta", None, cid, True)


def test_modification_with_quoted_new_text_is_comparable(repo):
    (change,) = compute_changes([MODIFIES], [(ref(), cited(repo))], repo)
    assert change.comparable is True
    assert change.after == "La Escuela capacitará a los abogados del Estado dos veces al año."
    assert change.target == "Decreto Supremo N° 789, Artículo 18"


def test_before_comes_from_target_article(repo):
    (change,) = compute_changes([MODIFIES], [(ref(), cited(repo))], repo)
    assert change.before == "La Escuela capacitará a los abogados del Estado una vez al año."


def test_before_from_own_archive(repo):
    repo.upsert_norm(ListingEntry(gaceta_id=9, kind="DS", number=789, decree_date=date(2011, 2, 5),
                                  published_date=date(2011, 2, 5), edition="1", summary="s"))
    repo.replace_articles(9, [Article(key="art-18", kind="articulo", number="18", heading="CAPACITACIÓN",
                                      chapter=None, text="Una vez al año.", ordinal=0)])
    (change,) = compute_changes([MODIFIES], [(ref(), Resolution("resuelta", 9, None, True))], repo)
    assert (change.before, change.comparable) == ("Una vez al año.", True)


def test_new_text_after_con_el_siguiente_texto_without_quotes(repo):
    origin = art("Se modifica el Artículo 18 del Decreto Supremo N° 789, con el siguiente texto:\n"
                 "ARTÍCULO 18.- (CAPACITACIÓN). Dos veces al año.")
    (change,) = compute_changes([origin], [(ref(), cited(repo))], repo)
    assert (change.after, change.comparable) == ("Dos veces al año.", True)


def test_missing_target_article_is_not_comparable(repo):
    (change,) = compute_changes([MODIFIES], [(ref(article="art-40"), cited(repo))], repo)
    assert (change.comparable, change.before, change.after) == (False, None, None)


def test_modifica_without_new_text_is_not_comparable(repo):
    origin = art("Se modifica el Artículo 18 del Decreto Supremo N° 789 en lo que corresponda.")
    (change,) = compute_changes([origin], [(ref(), cited(repo))], repo)
    assert (change.comparable, change.before, change.after) == (False, None, None)


def test_two_modifications_with_one_quoted_block_pick_the_matching_heading(repo):
    origin = art(
        "Se modifican los Artículos 17 y 18 del Decreto Supremo N° 789:\n"
        "«ARTÍCULO 18.- (CAPACITACIÓN). Nuevo dieciocho.»"
    )
    res = cited(repo)
    changes = compute_changes([origin], [(ref("art-17"), res), (ref("art-18"), res)], repo)
    assert [(c.target, c.comparable, c.after) for c in changes] == [
        ("Decreto Supremo N° 789, Artículo 17", False, None),
        ("Decreto Supremo N° 789, Artículo 18", True, "Nuevo dieciocho."),
    ]


def test_non_modifica_relations_produce_no_change(repo):
    res = cited(repo)
    assert compute_changes([MODIFIES], [(ref(relation=r), res) for r in ("cita", "deroga", "reglamenta")], repo) == []


def test_unresolved_reference_produces_no_change(repo):
    unresolved = Resolution("sin_resolver", None, None, None)
    assert compute_changes([MODIFIES], [(ref(), unresolved)], repo) == []


def test_reference_without_target_article_produces_no_change(repo):
    assert compute_changes([MODIFIES], [(ref(article=None), cited(repo))], repo) == []


def test_paragraph_modification_compares_paragraph_only(repo):
    text = "DECRETA:\nARTÍCULO 5.- (PLAZOS).\nI. Primer plazo de diez días.\nII. Segundo plazo de veinte días.\n"
    cid = repo.save_cited_norm("DS", "789", "DS 789", text, "gaceta", "u")
    origin = art("Se modifica el Parágrafo II del Artículo 5 del Decreto Supremo N° 789, con el siguiente texto:\n"
                 "«II. Segundo plazo de treinta días.»")
    (change,) = compute_changes([origin], [(ref("art-5", paragraph="II"), Resolution("resuelta", None, cid, True))],
                                repo)
    assert (change.target, change.before, change.after) == (
        "Decreto Supremo N° 789, Parágrafo II del Artículo 5", "Segundo plazo de veinte días.",
        "Segundo plazo de treinta días.")
