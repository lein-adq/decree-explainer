from datetime import date
from pathlib import Path

import pytest

from observatorio.gaceta.listing import ListingFormatError, parse_listing

FIXTURES = Path(__file__).parent / "fixtures"


def page(n: int) -> str:
    return (FIXTURES / f"listing_page{n}.html").read_text(encoding="utf-8")


def test_parse_listing_first_entry():
    first = parse_listing(page(1)).entries[0]
    assert first.gaceta_id == 405061
    assert first.kind == "DP"
    assert first.number == 5787
    assert first.published_date == date(2026, 12, 2)
    assert first.edition == "2136NEC"
    assert first.decree_date == date(2026, 12, 1)
    assert first.summary.startswith("Designa MINISTRO INTERINO DE HIDROCARBUROS")


def test_parse_listing_counts_50_entries_and_meta():
    result = parse_listing(page(1))
    assert len(result.entries) == 50
    assert (result.page, result.total_pages, result.total_items) == (1, 566, 28270)
    assert parse_listing(page(2)).page == 2


def test_parse_listing_distinguishes_ds_and_dp():
    entries = {e.gaceta_id: e for e in parse_listing(page(1)).entries}
    ds = entries[405054]
    assert (ds.kind, ds.number) == ("DS", 5780)
    assert ds.summary.startswith("Modifica el Artículo 18 del Decreto Supremo N° 0789")
    assert {e.kind for e in entries.values()} == {"DS", "DP"}


def test_parse_listing_without_entries_raises_format_error():
    html = "<html><body><p>P&aacute;gina 1 de 1</p><p>No hay normas.</p></body></html>"
    with pytest.raises(ListingFormatError):
        parse_listing(html)
