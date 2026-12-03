""""Qué cambia": old vs new text of each modified article, isolated by text rules only (never AI)."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

from observatorio.analysis.schema import Change
from observatorio.db.repo import Repo
from observatorio.models import Article, Reference, Resolution
from observatorio.parse.structure import parse_structure

KIND_LABELS = {"DS": "Decreto Supremo", "DP": "Decreto Presidencial", "LEY": "Ley", "DL": "Decreto Ley"}
QUOTED_RE = re.compile(r"«(.+?)»|“(.+?)”|\"(.+?)\"", re.S)
INTRO_RE = re.compile(
    r"(?:con el siguiente texto|(?:quedando|queda) redactad[oa] (?:de la siguiente manera|en los siguientes términos|"
    r"con el siguiente texto))\s*:\s*",
    re.I,
)
HEADER_RE = re.compile(r"^\s*ART[IÍ]CULO\s+(\d+(?:\s*BIS)?|[ÚU]NICO)\s*\.\s*[-–]\s*(?:\([^)]*\)\s*\.?)?\s*", re.I)
ROMAN_LINE_RE = re.compile(r"(?m)^([IVXL]+)\.\s+")


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _article_label(key: str) -> str:
    if key == "art-unico":
        return "Artículo Único"
    if key.startswith("art-"):
        return f"Artículo {key[4:].upper()}"
    if key.startswith("disp-"):
        return "Disposición " + " ".join(w.capitalize() for w in key[5:].split("-"))
    return key


def _target_label(ref: Reference) -> str:
    norm = f"{KIND_LABELS.get(ref.target_kind, ref.target_kind)} N° {ref.target_number}"
    article = _article_label(ref.target_article)
    if ref.target_paragraph:
        article = f"Parágrafo {ref.target_paragraph} del {article}"
    return f"{norm}, {article}"


def _key_number(key: str) -> str | None:
    return _ascii(key[4:]).replace(" ", "") if key.startswith("art-") else None


def _candidates(origin_text: str) -> list[str]:
    quoted = [next(g for g in m.groups() if g is not None) for m in QUOTED_RE.finditer(origin_text)]
    if quoted:
        return [q.strip() for q in quoted]
    intro = INTRO_RE.search(origin_text)
    return [origin_text[intro.end():].strip()] if intro else []


def _header_number(block: str) -> str | None:
    m = HEADER_RE.match(block)
    return _ascii(m.group(1)).replace(" ", "") if m else None


def _strip_header(block: str) -> str:
    return " ".join(HEADER_RE.sub("", block, count=1).split())


def _paragraph(text: str, roman: str) -> str | None:
    starts = list(ROMAN_LINE_RE.finditer(text))
    for i, m in enumerate(starts):
        if m.group(1) == roman:
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            return " ".join(text[m.end():end].split())
    return None


def _after(ref: Reference, origin: Article | None, modifies_in_origin: int) -> str | None:
    if origin is None:
        return None
    blocks = _candidates(origin.text)
    wanted = _key_number(ref.target_article)
    headed = [b for b in blocks if _header_number(b) is not None]
    if headed:
        matching = [b for b in headed if _header_number(b) == wanted]
        block = matching[0] if len(matching) == 1 else None
    else:
        block = blocks[0] if len(blocks) == 1 and modifies_in_origin == 1 else None
    if block is None:
        return None
    body = _strip_header(block)
    if ref.target_paragraph:
        body = re.sub(rf"^{ref.target_paragraph}\.\s+", "", body)
    return body or None


def _before(ref: Reference, res: Resolution, repo: Repo) -> str | None:
    if res.gaceta_id is not None:
        articles = repo.get_articles(res.gaceta_id)
    else:
        cited = repo.find_cited_norm(ref.target_kind, ref.target_number)
        if not cited or cited["id"] != res.cited_norm_id:
            return None
        articles = parse_structure(cited["text"])
    article = next((a for a in articles if a.key == ref.target_article), None)
    if article is None:
        return None
    if ref.target_paragraph:
        return _paragraph(article.text, ref.target_paragraph)
    return " ".join(article.text.split()) or None


def compute_changes(articles: list[Article], items: list[tuple[Reference, Resolution]], repo: Repo) -> list[Change]:
    by_key = {a.key: a for a in articles}
    relevant = [(r, s) for r, s in items
                if r.relation == "modifica" and s.status == "resuelta" and r.target_article]
    per_origin = Counter(r.origin_article_key for r, _ in relevant)
    changes = []
    for ref, res in relevant:
        before = _before(ref, res, repo)
        after = _after(ref, by_key.get(ref.origin_article_key), per_origin[ref.origin_article_key])
        target = _target_label(ref)
        if before is None or after is None:
            changes.append(Change(target=target, before=None, after=None, comparable=False))
        else:
            changes.append(Change(target=target, before=before, after=after, comparable=True))
    return changes
