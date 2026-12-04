import httpx
import pytest

from observatorio.gaceta.client import GacetaClient, SourceUnavailable


class FakeTime:
    def __init__(self):
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.now += s


def make_client(handler, monkeypatch=None, **kw):
    t = FakeTime()
    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = GacetaClient(http=http, clock=t.clock, sleep=t.sleep, **kw)
    return client, t


def ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text="<html>ok</html>")


def test_client_spaces_requests():
    client, t = make_client(ok)
    client.listing_page(1)
    client.listing_page(2)
    assert t.sleeps and t.sleeps[-1] >= 2.0


def test_client_sets_user_agent_with_contact(monkeypatch):
    monkeypatch.setenv("CONTACT_URL", "https://example.org/contacto")
    seen = []

    def handler(request):
        seen.append(request.headers["user-agent"])
        return ok(request)

    client, _ = make_client(handler)
    client.listing_page(1)
    assert seen == ["ObservatorioDecretosBot/1.0 (+https://example.org/contacto)"]


@pytest.mark.parametrize("failure", ["403", "timeout"])
def test_client_retries_3_times_then_raises_source_unavailable(failure):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if failure == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(403, text="Forbidden")

    client, t = make_client(handler)
    with pytest.raises(SourceUnavailable) as exc:
        client.pdf(405054)
    assert len(calls) == 3
    assert exc.value.status == (403 if failure == "403" else None)
    assert exc.value.url.endswith("/normas/descargarNrms/405054")
    backoffs = [s for s in t.sleeps if s > 0]
    assert backoffs == sorted(backoffs)


def test_listing_page_url_for_page_1_and_n():
    urls = []

    def handler(request):
        urls.append(str(request.url))
        return ok(request)

    client, _ = make_client(handler)
    client.listing_page(1)
    client.listing_page(3)
    assert urls == [
        "https://gacetaoficialdebolivia.gob.bo/normas/listadonor/11",
        "https://gacetaoficialdebolivia.gob.bo/normas/listadonor/11/page:3",
    ]


def test_client_does_not_retry_a_404():
    # Seen in the backfill: cited norms whose PDF is missing cost ~15 s each in retries and backoff.
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(404, text="Not Found")

    client, _ = make_client(handler)
    with pytest.raises(SourceUnavailable) as exc:
        client.pdf(138993)
    assert exc.value.status == 404
    assert len(calls) == 1
