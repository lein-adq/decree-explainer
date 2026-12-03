"""Polite HTTP client for the Gaceta: serialized, spaced requests with retries."""

import os
import time
from collections.abc import Callable

import httpx

USER_AGENT = "ObservatorioDecretosBot/1.0"
ATTEMPTS = 3


class SourceUnavailable(Exception):
    def __init__(self, url: str, status: int | None, detail: str = ""):
        super().__init__(f"{url} unavailable (status={status}) {detail}".strip())
        self.url = url
        self.status = status


class GacetaClient:
    def __init__(
        self,
        *,
        base_url: str = "https://gacetaoficialdebolivia.gob.bo",
        min_interval_s: float = 2.0,
        user_agent: str | None = None,
        http: httpx.Client | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.base_url = base_url.rstrip("/")
        self.min_interval_s = min_interval_s
        self.clock = clock
        self.sleep = sleep
        self._last: float | None = None
        if user_agent is None:
            contact = os.environ.get("CONTACT_URL")
            user_agent = f"{USER_AGENT} (+{contact})" if contact else USER_AGENT
        self.http = http or httpx.Client(timeout=60, follow_redirects=True)
        self.http.headers["User-Agent"] = user_agent

    def _wait_turn(self) -> None:
        if self._last is not None:
            remaining = self._last + self.min_interval_s - self.clock()
            if remaining > 0:
                self.sleep(remaining)
        self._last = self.clock()

    def _get(self, path: str) -> httpx.Response:
        url = self.base_url + path
        status: int | None = None
        detail = ""
        for attempt in range(ATTEMPTS):
            if attempt:
                self.sleep(self.min_interval_s * 2**attempt)
            self._wait_turn()
            try:
                response = self.http.get(url)
            except httpx.TransportError as exc:
                status, detail = None, type(exc).__name__
                continue
            if response.is_success:
                return response
            status, detail = response.status_code, ""
            if status == 404:  # permanent: retrying only adds backoff
                break
        raise SourceUnavailable(url, status, detail)

    def listing_page(self, page: int) -> str:
        path = "/normas/listadonor/11" if page == 1 else f"/normas/listadonor/11/page:{page}"
        return self._get(path).text

    def search_number(self, number: str) -> str:
        """Gaceta search by norm number (all kinds); /normas/busqueda?n=N redirects here."""
        return self._get(f"/normas/buscar/{number}").text

    def pdf(self, gaceta_id: int) -> bytes:
        return self._get(f"/normas/descargarNrms/{gaceta_id}").content

    def html_text(self, gaceta_id: int) -> str:
        return self._get(f"/normas/verGratis_gob/{gaceta_id}").text
