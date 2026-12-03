"""Shared value types. Every other module imports these exact names."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

NormKind = Literal["DS", "DP"]


@dataclass(frozen=True)
class ListingEntry:
    gaceta_id: int
    kind: NormKind
    number: int
    decree_date: date
    published_date: date
    edition: str
    summary: str


@dataclass(frozen=True)
class ExtractedText:
    text: str
    method: Literal["pdf", "ocr"]
    page_count: int


@dataclass(frozen=True)
class Article:
    key: str
    kind: Literal["considerando", "articulo", "disposicion"]
    number: str
    heading: str | None
    chapter: str | None
    text: str
    ordinal: int


@dataclass(frozen=True)
class Reference:
    origin_article_key: str | None
    target_kind: Literal["DS", "DP", "LEY", "DL", "CPE", "OTRA"]
    target_number: str
    target_date: date | None
    target_article: str | None
    target_paragraph: str | None
    target_inciso: str | None
    relation: Literal["modifica", "deroga", "reglamenta", "fundamenta", "cita"]
    raw: str


@dataclass(frozen=True)
class Resolution:
    status: Literal["resuelta", "sin_resolver"]
    gaceta_id: int | None
    cited_norm_id: int | None
    article_found: bool | None
