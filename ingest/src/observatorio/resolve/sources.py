"""Where the text of a cited norm comes from when it is not in our archive."""

from __future__ import annotations

import re
import time
import warnings
from dataclasses import dataclass
from datetime import date
from typing import Callable, Literal, Protocol

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

from observatorio.extract.text import UnreadablePdf, extract_text
from observatorio.gaceta.client import GacetaClient, SourceUnavailable
from observatorio.gaceta.listing import MONTHS

KIND_NAMES = {"ley": "LEY", "decreto supremo": "DS", "decreto presidencial": "DP", "decreto ley": "DL"}
HIT_HEADING_RE = re.compile(r"(Ley|Decreto\s+Supremo|Decreto\s+Presidencial|Decreto\s+Ley)\s+N[°º]\s*(\d+)", re.I)
HIT_DATE_RE = re.compile(r"(\d{1,2})\s+DE\s+([A-ZÁÉÍÓÚ]+)\s+DE\s+(\d{4})")
ID_RE = re.compile(r"/normas/verGratis_gob/(\d+)$")
LEXIVOX_CODES = {"DS": "DS", "LEY": "L", "DL": "DL", "DP": "DP"}
LEXIVOX_DATE_RE = re.compile(r",\s*(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})\s*$", re.I)
LEXIVOX_ARTICLE_RE = re.compile(r"(?mi)^[ \t]*Art[ií]culo\s+(\d+|[úu]nico)\s*[°º]?\s*\.?\s*-\s*\n?[ \t]*")


class AmbiguousNorm(Exception):
    """A source found several norms that match the reference; none is chosen."""


@dataclass(frozen=True)
class FetchedNorm:
    title: str
    text: str
    source: Literal["gaceta", "lexivox"]
    url: str


class NormSource(Protocol):
    def fetch(self, kind: str, number: str, date: date | None) -> FetchedNorm | None: ...


@dataclass(frozen=True)
class SearchHit:
    gaceta_id: int
    kind: str
    number: str
    decree_date: date | None
    title: str


def _spanish_date(day: str, month: str, year: str) -> date | None:
    m = MONTHS.get(month.upper())
    return date(int(year), m, int(day)) if m else None


def parse_search_hits(html: str) -> list[SearchHit]:
    soup = BeautifulSoup(html, "lxml")
    hits = []
    for card in soup.select("div.card"):
        link = card.find("a", href=ID_RE)
        heading = card.find("h6")
        if not (link and heading):
            continue
        kind = HIT_HEADING_RE.search(" ".join(heading.get_text(" ").split()))
        if not kind:
            continue
        body = " ".join(card.get_text(" ").split())
        when = HIT_DATE_RE.search(body[body.find(kind.group(0)):])
        summary = body.split(".-", 1)[1].strip() if ".-" in body else ""
        summary = summary.split(" Ver Norma")[0]
        title = f"{kind.group(0)} — {summary}" if summary else kind.group(0)
        hits.append(SearchHit(
            gaceta_id=int(ID_RE.search(link["href"]).group(1)),
            kind=KIND_NAMES[" ".join(kind.group(1).lower().split())],
            number=str(int(kind.group(2))),
            decree_date=_spanish_date(*when.groups()) if when else None,
            title=title,
        ))
    return hits


class GacetaSearchSource:
    def __init__(self, client: GacetaClient):
        self.client = client

    def fetch(self, kind: str, number: str, date: date | None) -> FetchedNorm | None:
        if not number:
            return None
        hits = [h for h in parse_search_hits(self.client.search_number(number))
                if h.kind == kind and h.number == number]
        if date is not None:
            hits = [h for h in hits if h.decree_date == date]
        if not hits:
            return None
        if len(hits) > 1:
            raise AmbiguousNorm(f"{kind} {number}: {len(hits)} matches in the Gaceta")
        hit = hits[0]
        try:
            text = extract_text(self.client.pdf(hit.gaceta_id)).text
        except UnreadablePdf:
            return None
        except SourceUnavailable as exc:
            if exc.status == 404:  # listed in the search but without a PDF: try the next source
                return None
            raise
        return FetchedNorm(title=hit.title, text=text, source="gaceta",
                           url=f"{self.client.base_url}/normas/verGratis_gob/{hit.gaceta_id}")


class LexivoxSource:
    BASE = "https://www.lexivox.org/norms"

    def __init__(self, http: httpx.Client, *, min_interval_s: float = 2.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        self.http = http
        self.min_interval_s = min_interval_s
        self.clock, self.sleep = clock, sleep
        self._last: float | None = None

    def _wait_turn(self) -> None:
        if self._last is not None:
            wait = self.min_interval_s - (self.clock() - self._last)
            if wait > 0:
                self.sleep(wait)
        self._last = self.clock()

    def _get(self, url: str) -> httpx.Response | None:
        """One retry on a dropped connection; still unreachable means this source has nothing to offer now."""
        for attempt in (1, 2):
            self._wait_turn()
            try:
                return self.http.get(url)
            except httpx.TransportError:
                if attempt == 1:
                    self.sleep(5)
        return None

    def fetch(self, kind: str, number: str, date: date | None) -> FetchedNorm | None:
        code = LEXIVOX_CODES.get(kind)
        if not code or not number:
            return None
        url = f"{self.BASE}/BO-{code}-{number}.html"
        response = self._get(url)
        if response is None or response.status_code != 200:
            return None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)  # Lexivox serves XHTML
            soup = BeautifulSoup(response.text, "lxml")
        body = soup.find(id="normTxtId")
        if body is None or soup.title is None:
            return None  # Lexivox answers 200 "Norma inexistente" for unknown norms
        title = " ".join(soup.title.get_text().split())
        if date is not None:
            found = LEXIVOX_DATE_RE.search(title)
            if not found or _spanish_date(*found.groups()) != date:
                return None
        text = re.sub(r"\n\s*\n+", "\n", body.get_text("\n")).strip()
        text = LEXIVOX_ARTICLE_RE.sub(lambda m: f"ARTÍCULO {m.group(1).upper()}.- ", text)
        return FetchedNorm(title=title, text=text, source="lexivox", url=url)
