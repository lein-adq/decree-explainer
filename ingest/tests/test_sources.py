from datetime import date
from pathlib import Path

import httpx

from observatorio.gaceta.client import GacetaClient
from observatorio.resolve.sources import GacetaSearchSource, LexivoxSource, AmbiguousNorm, parse_search_hits

import pytest

from observatorio.parse.structure import parse_structure

FIXTURES = Path(__file__).parent / "fixtures"
SEARCH_789 = (FIXTURES / "gaceta_search_789.html").read_text(encoding="utf-8")
PDF = (FIXTURES / "ds_sample.pdf").read_bytes()


def gaceta(routes: dict[str, httpx.Response]) -> tuple[GacetaClient, list[str]]:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return routes.get(request.url.path, httpx.Response(404))

    http = httpx.Client(transport=httpx.MockTransport(handler))
    return GacetaClient(min_interval_s=0, http=http, sleep=lambda s: None), seen


def test_search_hits_cover_laws_and_decrees():
    hits = parse_search_hits(SEARCH_789)
    assert [(h.gaceta_id, h.kind, h.number, h.decree_date) for h in hits] == [
        (153604, "LEY", "789", date(2016, 3, 28)),
        (138993, "DS", "789", date(2011, 2, 5)),
        (21451, "LEY", "789", date(1986, 2, 7)),
    ]


def test_gaceta_source_fetches_unique_match_pdf():
    client, seen = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789),
                           "/normas/descargarNrms/138993": httpx.Response(200, content=PDF)})
    found = GacetaSearchSource(client).fetch("DS", "789", None)
    assert found.source == "gaceta"
    assert found.title.startswith("Decreto Supremo N° 789")
    assert found.url.endswith("/normas/verGratis_gob/138993")
    assert "DECRETA" in found.text
    assert seen == ["/normas/buscar/789", "/normas/descargarNrms/138993"]


def test_gaceta_source_uses_date_to_pick_between_same_number_laws():
    client, seen = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789),
                           "/normas/descargarNrms/21451": httpx.Response(200, content=PDF)})
    found = GacetaSearchSource(client).fetch("LEY", "789", date(1986, 2, 7))
    assert found.url.endswith("/21451")


def test_gaceta_source_same_number_laws_without_date_is_ambiguous():
    client, seen = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789)})
    with pytest.raises(AmbiguousNorm):
        GacetaSearchSource(client).fetch("LEY", "789", None)
    assert seen == ["/normas/buscar/789"]


def test_gaceta_source_no_match_returns_none():
    client, _ = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789)})
    assert GacetaSearchSource(client).fetch("DL", "789", None) is None


def lexivox(path_to_file: dict[str, str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        name = path_to_file.get(request.url.path)
        return httpx.Response(200, text=(FIXTURES / (name or "lexivox_missing.html")).read_text(encoding="utf-8"))
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_lexivox_law_text_is_normalised_for_the_structure_parser():
    src = LexivoxSource(lexivox({"/norms/BO-L-789.html": "lexivox_l789.html"}))
    found = src.fetch("LEY", "789", None)
    assert found.source == "lexivox"
    assert found.url == "https://www.lexivox.org/norms/BO-L-789.html"
    assert found.title == "Bolivia: Ley Nº 789, 7 de febrero de 1986"
    assert "ARTÍCULO 3.- Autorízase al Poder Ejecutivo" in found.text
    assert [a.key for a in parse_structure(found.text)] == ["art-1", "art-2", "art-3"]


def test_lexivox_date_mismatch_returns_none():
    src = LexivoxSource(lexivox({"/norms/BO-L-789.html": "lexivox_l789.html"}))
    assert src.fetch("LEY", "789", date(2016, 3, 28)) is None


def test_lexivox_missing_norm_returns_none():
    assert LexivoxSource(lexivox({})).fetch("DS", "999999", None) is None


def test_lexivox_unsupported_kind_makes_no_request():
    def boom(request):
        raise AssertionError("no request expected")
    assert LexivoxSource(httpx.Client(transport=httpx.MockTransport(boom))).fetch("CPE", "", None) is None


def test_lexivox_requests_are_spaced_like_the_gaceta_client():
    now = [100.0]
    slept: list[float] = []

    def sleep(s):
        slept.append(s)
        now[0] += s

    src = LexivoxSource(lexivox({}), min_interval_s=2.0, clock=lambda: now[0], sleep=sleep)
    src.fetch("DS", "1", None)
    now[0] += 0.5
    src.fetch("DS", "2", None)
    assert slept == [1.5]


def test_gaceta_source_hit_whose_pdf_is_missing_returns_none():
    # Seen in the live backfill: DS 5503 cites a norm whose search hit has no PDF (404).
    client, seen = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789)})
    assert GacetaSearchSource(client).fetch("DS", "789", None) is None
    assert "/normas/descargarNrms/138993" in seen


def test_gaceta_source_server_error_on_pdf_still_raises():
    from observatorio.gaceta.client import SourceUnavailable

    client, _ = gaceta({"/normas/buscar/789": httpx.Response(200, text=SEARCH_789),
                        "/normas/descargarNrms/138993": httpx.Response(503)})
    with pytest.raises(SourceUnavailable):
        GacetaSearchSource(client).fetch("DS", "789", None)


def flaky_lexivox(failures: int) -> tuple[httpx.Client, list[str]]:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if len(seen) <= failures:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return httpx.Response(200, text=(FIXTURES / "lexivox_l789.html").read_text(encoding="utf-8"))
    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def test_lexivox_dropped_connection_is_retried_once():
    http, seen = flaky_lexivox(failures=1)
    found = LexivoxSource(http, sleep=lambda s: None).fetch("LEY", "789", None)
    assert found is not None and found.source == "lexivox"
    assert len(seen) == 2


def test_lexivox_unreachable_returns_none_instead_of_failing_the_decree():
    # Seen in the live backfill: Lexivox dropped the connection while DS 5548 was resolving a cited norm.
    http, seen = flaky_lexivox(failures=99)
    assert LexivoxSource(http, sleep=lambda s: None).fetch("LEY", "789", None) is None
    assert len(seen) == 2
