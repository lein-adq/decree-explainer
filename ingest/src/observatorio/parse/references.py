"""Find references to other norms in decree articles (regular expressions only)."""

import re
import unicodedata
from datetime import date

from observatorio.models import Article, Reference

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
DATE = r"\d{1,2}\s+de\s+[a-záéíóú]+\s+de\s+\d{4}"
DATE_RE = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", re.I)
NUMBER = r"N\s*[°º]\s*(\d+)"

MENTION_RE = re.compile(
    r"(?P<kind>Decreto\s+Ley|Decretos?\s+Supremos?|Decretos?\s+Presidencial(?:es)?|Ley(?:es)?)\s+"
    rf"{NUMBER}(?:\s*,\s*de\s+(?P<date>{DATE}))?"
    rf"(?P<more>(?:\s*(?:,|\by\b)\s*N\s*[°º]\s*\d+(?:\s*,\s*de\s+{DATE})?)*)"
    r"|(?P<cpe>Constituci[óo]n\s+Pol[íi]tica\s+del\s+Estado|Texto\s+Constitucional)",
    re.I,
)
MORE_RE = re.compile(rf"N\s*[°º]\s*(\d+)(?:\s*,\s*de\s+({DATE}))?", re.I)
LOCATOR_RE = re.compile(
    r"(?:inciso\s+(?P<inc1>[a-z])\)\s+del?\s+)?"
    r"(?:Par[áa]grafo\s+(?P<par>[IVXLC]+)\s+del?\s+)?"
    r"(?:inciso\s+(?P<inc2>[a-z])\)\s+del?\s+)?"
    r"(?:Art[íi]culo\s+(?P<art>\d+|[ÚU]nico)"
    r"|Disposici[óo]n\s+(?P<dtype>Adicional|Transitoria|Final|Abrogatoria|Derogatoria)\s+(?P<dord>[a-záéíóú]+))"
    r"\s+(?:del|de\s+la|de\s+los|de\s+las)\s+$",
    re.I,
)

RELATIVE_VERB_RE = re.compile(r"\bque\s+(modific|derog|abrog|reglament)", re.I)
VERBS = [
    ("modifica", re.compile(r"\bmodif[ií]ca(n|se)?\b", re.I)),
    ("deroga", re.compile(r"\b(der[oó]ga|abr[oó]ga)(n|se)?\b", re.I)),
    ("reglamenta", re.compile(r"\breglamenta(n|se)?\b", re.I)),
]


def _ascii_slug(word: str) -> str:
    return unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode().lower()


def _parse_date(text: str | None) -> date | None:
    if not text:
        return None
    m = DATE_RE.search(text)
    month = MONTHS.get(m.group(2).lower()) if m else None
    return date(int(m.group(3)), month, int(m.group(1))) if month else None


def _kind(word: str) -> str:
    w = " ".join(word.lower().split())
    if w.startswith("decreto ley"):
        return "DL"
    if w.startswith("decreto"):
        return "DP" if "presidencial" in w else "DS"
    return "LEY"


def _relation(segment: str, article: Article) -> str:
    if article.kind == "considerando":
        return "fundamenta"
    if RELATIVE_VERB_RE.search(segment):
        return "cita"
    for relation, pattern in VERBS:
        if pattern.search(segment):
            return relation
    return "cita"


def _references_in(article: Article) -> list[Reference]:
    text = article.text
    found: list[Reference] = []
    previous_end = 0
    for m in MENTION_RE.finditer(text):
        prefix = text[previous_end:m.start()]
        loc = LOCATOR_RE.search(prefix)
        segment = prefix[: loc.start()] if loc else prefix
        relation = _relation(segment, article)
        target_article = paragraph = inciso = None
        if loc:
            if loc.group("art"):
                art = _ascii_slug(loc.group("art"))
                target_article = f"art-{art}"
            else:
                target_article = f"disp-{_ascii_slug(loc.group('dtype'))}-{_ascii_slug(loc.group('dord'))}"
            paragraph = loc.group("par").upper() if loc.group("par") else None
            inciso = (loc.group("inc1") or loc.group("inc2") or "").lower() or None
        raw_start = previous_end + loc.start() if loc else m.start()
        raw = " ".join(text[raw_start:m.end()].split())

        if m.group("cpe"):
            targets = [("CPE", "", None)]
        else:
            kind = _kind(m.group("kind"))
            targets = [(kind, str(int(m.group(2))), _parse_date(m.group("date")))]
            targets += [(kind, str(int(n)), _parse_date(d)) for n, d in MORE_RE.findall(m.group("more") or "")]

        for kind, number, when in targets:
            found.append(Reference(
                origin_article_key=article.key, target_kind=kind, target_number=number, target_date=when,
                target_article=target_article, target_paragraph=paragraph, target_inciso=inciso,
                relation=relation, raw=raw,
            ))
        previous_end = m.end()
    return found


def extract_references(articles: list[Article]) -> list[Reference]:
    seen: set[tuple] = set()
    result: list[Reference] = []
    for article in articles:
        for ref in _references_in(article):
            identity = (ref.origin_article_key, ref.target_kind, ref.target_number, ref.target_article,
                        ref.target_paragraph, ref.target_inciso, ref.relation)
            if identity not in seen:
                seen.add(identity)
                result.append(ref)
    return result
