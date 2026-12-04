"""One-hop resolution: where does a reference point, and does the cited article exist there?"""

from __future__ import annotations

from observatorio.db.repo import Repo
from observatorio.models import Reference, Resolution
from observatorio.parse.structure import parse_structure
from observatorio.resolve.sources import AmbiguousNorm, NormSource

UNRESOLVED = Resolution(status="sin_resolver", gaceta_id=None, cited_norm_id=None, article_found=None)


def _article_found(ref: Reference, keys: set[str]) -> bool | None:
    return None if ref.target_article is None else ref.target_article in keys


def resolve(ref: Reference, repo: Repo, sources: list[NormSource]) -> Resolution:
    if ref.target_kind == "CPE" or not ref.target_number:
        return UNRESOLVED

    if ref.target_kind in ("DS", "DP") and ref.target_number.isdigit():
        norm = repo.get_norm(ref.target_kind, int(ref.target_number))
        if norm and (ref.target_date is None or norm["decree_date"] == ref.target_date):
            keys = {a.key for a in repo.get_articles(norm["gaceta_id"])}
            return Resolution("resuelta", norm["gaceta_id"], None, _article_found(ref, keys))

    cached = repo.find_cited_norm(ref.target_kind, ref.target_number)
    if cached:
        keys = {a.key for a in parse_structure(cached["text"])}
        return Resolution("resuelta", None, cached["id"], _article_found(ref, keys))

    for source in sources:
        try:
            found = source.fetch(ref.target_kind, ref.target_number, ref.target_date)
        except AmbiguousNorm:
            return UNRESOLVED
        if found is None:
            continue
        cited_id = repo.save_cited_norm(ref.target_kind, ref.target_number, found.title, found.text,
                                        found.source, found.url)
        keys = {a.key for a in parse_structure(found.text)}
        return Resolution("resuelta", None, cited_id, _article_found(ref, keys))
    return UNRESOLVED
