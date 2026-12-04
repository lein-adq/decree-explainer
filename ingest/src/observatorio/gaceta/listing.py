"""Parse the Gaceta's decree listing (/normas/listadonor/11)."""

import re
from dataclasses import dataclass
from datetime import date

from bs4 import BeautifulSoup

from observatorio.models import ListingEntry

MONTHS = {
    "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6, "JULIO": 7,
    "AGOSTO": 8, "SEPTIEMBRE": 9, "SETIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12,
}
KINDS = {"supremo": "DS", "presidencial": "DP"}

META_RE = re.compile(r"P[áa]gina\s+(\d+)\s+de\s+(\d+).*?(\d+)\s+en total", re.S)
PUBLISHED_RE = re.compile(r"edici[oó]n:\s*(\S+)\s*\|\s*Fecha de Publicaci[oó]n:\s*(\d{4})-(\d{2})-(\d{2})")
HEADING_RE = re.compile(r"Decreto\s+(Supremo|Presidencial)\s+N[°º]\s*(\d+)", re.I)
DECREE_DATE_RE = re.compile(r"(\d{1,2})\s+DE\s+([A-ZÁÉÍÓÚ]+)\s+DE\s+(\d{4})\s*\.-\s*(.*)", re.S)
ID_RE = re.compile(r"/normas/verGratis_gob/(\d+)$")


class ListingFormatError(Exception):
    """The listing page does not look like a list of decrees."""


@dataclass(frozen=True)
class ListingPage:
    entries: list[ListingEntry]
    page: int
    total_pages: int
    total_items: int


def _text(node) -> str:
    return " ".join(node.get_text(" ").split())


def _entry(card) -> ListingEntry:
    body = card.select_one(".card-body")
    link = card.find("a", href=ID_RE)
    heading = body.find("h6") if body else None
    summary_p = body.select_one(".contentpaneopen p") if body else None
    if not (body and link and heading and summary_p):
        raise ListingFormatError("Decree card is missing heading, summary or link")

    published = PUBLISHED_RE.search(_text(body))
    kind = HEADING_RE.search(_text(heading))
    decree = DECREE_DATE_RE.match(_text(summary_p))
    if not (published and kind and decree):
        raise ListingFormatError(f"Unrecognised decree card: {_text(heading)!r}")

    day, month_name, year, summary = decree.groups()
    if month_name not in MONTHS:
        raise ListingFormatError(f"Unknown month {month_name!r}")
    edition, py, pm, pd = published.groups()
    return ListingEntry(
        gaceta_id=int(ID_RE.search(link["href"]).group(1)),
        kind=KINDS[kind.group(1).lower()],
        number=int(kind.group(2)),
        decree_date=date(int(year), MONTHS[month_name], int(day)),
        published_date=date(int(py), int(pm), int(pd)),
        edition=edition,
        summary=summary.strip(),
    )


def parse_listing(html: str) -> ListingPage:
    soup = BeautifulSoup(html, "lxml")
    cards = [c for c in soup.select("div.card") if c.find("a", href=ID_RE)]
    if not cards:
        raise ListingFormatError("No decrees found in listing page")
    meta = META_RE.search(soup.get_text(" "))
    if not meta:
        raise ListingFormatError("Pagination summary not found")
    page, total_pages, total_items = (int(g) for g in meta.groups())
    return ListingPage(
        entries=[_entry(c) for c in cards],
        page=page,
        total_pages=total_pages,
        total_items=total_items,
    )
