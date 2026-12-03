from pathlib import Path

from observatorio.parse.structure import parse_structure

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def by_key(text: str) -> dict:
    return {a.key: a for a in parse_structure(text)}


def test_keys_for_numbered_articles():
    arts = by_key(load("text_simple.txt"))  # DS 5773
    assert [k for k in arts if k.startswith("art-")] == ["art-1", "art-2", "art-3", "art-4", "art-5"]
    assert arts["art-1"].heading == "OBJETO"
    assert arts["art-1"].number == "1"
    assert arts["art-1"].text.startswith("Con la finalidad de estabilizar el precio del pan")
    assert arts["art-3"].heading == "ADMINISTRACIÓN Y CONTROL DE LOS RECURSOS"


def test_articulo_unico_key_is_art_unico():
    arts = by_key(load("text_unico.txt"))  # DS 5780
    assert "art-unico" in arts
    assert "art-18" not in arts  # quoted replacement text is not a new article
    assert "ARTÍCULO 18.- (CAPACITACIÓN)." in arts["art-unico"].text


def test_disposiciones_get_typed_keys():
    simple = by_key(load("text_simple.txt"))
    assert {"disp-adicional-unica", "disp-transitoria-unica", "disp-final-unica"} <= simple.keys()
    assert simple["disp-adicional-unica"].kind == "disposicion"
    assert by_key(load("text_titulos.txt"))["disp-transitoria-septima"].text.startswith(
        "El Ministerio de Educación aprobará"
    )
    # Synthetic snippet (no fixture decree has these dispositions).
    synthetic = by_key(
        "DECRETA:\nARTÍCULO 1.- (OBJETO). Texto.\n"
        "DISPOSICIONES ADICIONALES\nDISPOSICIÓN ADICIONAL PRIMERA.- Uno.\nDISPOSICIÓN ADICIONAL SEGUNDA.- Dos.\n"
        "DISPOSICIONES ABROGATORIAS Y DEROGATORIAS\nDISPOSICIÓN ABROGATORIA ÚNICA.- Se abroga el Decreto Supremo N° 1.\n"
        "DISPOSICIÓN DEROGATORIA ÚNICA.- Se deroga el Artículo 2 del Decreto Supremo N° 3.\n"
    )
    assert list(synthetic) == [
        "art-1", "disp-adicional-primera", "disp-adicional-segunda",
        "disp-abrogatoria-unica", "disp-derogatoria-unica",
    ]


def test_chapter_is_carried_to_following_articles():
    arts = by_key(load("text_titulos.txt"))  # DS 5503
    assert arts["art-1"].chapter == "CAPÍTULO ÚNICO: ASPECTOS GENERALES"
    assert arts["art-6"].chapter == "CAPÍTULO II: RÉGIMEN EXTRAORDINARIO DE PROMOCIÓN Y PROTECCIÓN DE INVERSIONES"
    assert arts["art-7"].chapter == arts["art-6"].chapter
    assert arts["art-106"].chapter.startswith("CAPITULO III: DE LA POLÍTICA SALARIAL")
    assert arts["art-116"].chapter is None  # TÍTULO IX has no chapters


def test_considerando_is_first_and_signature_block_is_dropped():
    parsed = parse_structure(load("text_unico.txt"))
    first = parsed[0]
    assert (first.key, first.kind, first.ordinal) == ("considerando", "considerando", 0)
    assert first.text.startswith("Que el Artículo 229 de la Constitución Política del Estado")
    assert "DECRETA" not in first.text and "EN CONSEJO DE MINISTROS" not in first.text
    assert parsed[-1].key == "disp-final-segunda"
    assert all("Es dado en el Palacio" not in a.text and "FDO." not in a.text for a in parsed)
    assert [a.ordinal for a in parsed] == list(range(len(parsed)))


def test_decree_without_considerando_still_parses():
    text = load("text_simple.txt")
    arts = parse_structure(text[text.index("DECRETA:"):])
    assert arts[0].key == "art-1"
    assert arts[0].ordinal == 0


def test_paragraphs_stay_inside_article_text():
    art = by_key(load("text_titulos.txt"))["art-104"]
    assert art.text.startswith("I. El PEPE será financiado")
    assert "\nII. Se autoriza al Ministerio de Economía" in art.text
    assert "\nIII. La APS deberá emitir" in art.text


def test_full_decree_with_titles_keeps_every_article():
    arts = by_key(load("text_titulos.txt"))
    assert [k for k in arts if k.startswith("art-")] == [f"art-{n}" for n in range(1, 122)]
    assert "TÍTULO II" not in arts["art-4"].text
    assert "DISPOSICIONES COMPLEMENTARIAS" not in arts["art-86"].text
    assert "DECRETO SUPREMO Nº 690" not in arts["disp-transitoria-octava"].text


def test_several_considerando_sections_become_one_block():
    # Seen in the live backfill: DS 5503 and DS 5538 repeat "CONSIDERANDO:" before each group of reasons.
    text = "\n".join([
        "CONSIDERANDO:", "Que el primer motivo.",
        "CONSIDERANDO:", "Que el segundo motivo.",
        "EN CONSEJO DE MINISTROS,", "DECRETA:",
        "ARTÍCULO ÚNICO.- Se aprueba.",
    ])
    arts = parse_structure(text)
    assert [a.key for a in arts] == ["considerando", "art-unico"]
    assert "Que el primer motivo." in arts[0].text and "Que el segundo motivo." in arts[0].text


def test_repeated_article_number_gets_a_unique_key():
    # An annex can restart its numbering; the article keys must stay unique per decree.
    text = "\n".join([
        "DECRETA:",
        "ARTÍCULO 1.- (OBJETO). Se aprueba el reglamento anexo.",
        "ANEXO", "REGLAMENTO",
        "ARTÍCULO 1.- (OBJETO). El presente reglamento regula.",
    ])
    keys = [a.key for a in parse_structure(text)]
    assert len(keys) == len(set(keys)) == 2
    assert keys[0] == "art-1"
