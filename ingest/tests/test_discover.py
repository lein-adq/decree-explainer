from pathlib import Path

import pytest

from listing_builder import listing_html, make_entry
from observatorio.gaceta.client import SourceUnavailable
from observatorio.gaceta.discover import DiscoveryError, discover
from observatorio.gaceta.listing import parse_listing

FIXTURES = Path(__file__).parent / "fixtures"


class FakeClient:
    """Serves listing HTML per page number and records which pages were requested."""

    def __init__(self, pages: dict[int, str] | None = None, factory=None, fail_on: int | None = None):
        self.pages = pages or {}
        self.factory = factory
        self.fail_on = fail_on
        self.requested: list[int] = []

    def listing_page(self, page: int) -> str:
        self.requested.append(page)
        if page == self.fail_on:
            raise SourceUnavailable(f"https://gaceta/page:{page}", 403)
        if page in self.pages:
            return self.pages[page]
        return self.factory(page)


def fixture_pages() -> dict[int, str]:
    return {n: (FIXTURES / f"listing_page{n}.html").read_text(encoding="utf-8") for n in (1, 2)}


def test_daily_stops_at_first_known_id():
    page1 = parse_listing(fixture_pages()[1]).entries
    client = FakeClient(fixture_pages())
    found = discover(client, known_ids={page1[10].gaceta_id})
    assert found == page1[:10]
    assert client.requested == [1]


def test_backfill_stops_below_min_number_and_excludes_older():
    pages = {
        p: listing_html([make_entry(n) for n in range(start, start - 10, -1)], p, 50)
        for p, start in ((1, 110), (2, 100), (3, 90))
    }
    client = FakeClient(pages)
    found = discover(client, known_ids=set(), min_number=95)
    assert [e.number for e in found] == list(range(110, 94, -1))
    assert client.requested == [1, 2, 3]


def test_no_new_entries_returns_empty_list():
    first = parse_listing(fixture_pages()[1]).entries[0]
    client = FakeClient(fixture_pages())
    assert discover(client, known_ids={first.gaceta_id}) == []


def test_max_pages_guard_raises_discovery_error():
    def endless(page: int) -> str:
        return listing_html([make_entry(10_000 - page)], page, 9_999)

    client = FakeClient(factory=endless)
    with pytest.raises(DiscoveryError):
        discover(client, known_ids=set(), max_pages=3)
    assert client.requested == [1, 2, 3]


def test_fetch_failure_midway_raises_and_returns_nothing():
    client = FakeClient(fixture_pages(), fail_on=2)
    with pytest.raises(SourceUnavailable):
        discover(client, known_ids=set(), min_number=1)


def test_last_page_ends_walk_without_error():
    pages = {1: listing_html([make_entry(3), make_entry(2)], 1, 1)}
    assert [e.number for e in discover(FakeClient(pages), known_ids=set())] == [3, 2]
