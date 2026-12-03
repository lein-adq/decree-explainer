"""Split decree text into considerandos, articles and dispositions (rules only, no AI)."""

import re
import unicodedata

from observatorio.models import Article

ARTICLE_RE = re.compile(r"^ART[IÍ]CULO\s+(\d+(?:\s*BIS)?|[ÚU]NICO)\s*\.\s*[-–]\s*(.*)$")
DISPOSITION_RE = re.compile(
    r"^DISPOSICI[OÓ]N\s+(ADICIONAL|TRANSITORIA|ABROGATORIA|DEROGATORIA|FINAL)\s+([A-ZÁÉÍÓÚ]+)\s*\.\s*[-–]\s*(.*)$"
)
TITLE_RE = re.compile(r"^T[IÍ]TULO\s+[IVXLC]+\b")
CHAPTER_RE = re.compile(r"^CAP[IÍ]TULO\s+([IVXLC]+|[ÚU]NICO|\d+)\s*$")
SECTION_RE = re.compile(r"^DISPOSICIONES\s+[A-ZÁÉÍÓÚ ]+$")
HEADING_RE = re.compile(r"^\((.+?)\)\s*\.?\s*", re.S)
CONSIDERANDO_RE = re.compile(r"^CONSIDERANDO\s*:?\s*$")
DECRETA_RE = re.compile(r"^(EN CONSEJO DE MINISTROS,?|DECRETA\s*:?)\s*$")
SIGNATURE_RE = re.compile(r"^Es dado en el Palacio de Gobierno")
UPPERCASE_LINE_RE = re.compile(r"^[^a-záéíóúñ]+$")

OPENING_QUOTES = "“«"
CLOSING_QUOTES = "”»"


def _slug(word: str) -> str:
    plain = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", "-", plain.strip().lower())


def _quote_delta(line: str) -> int:
    delta = sum(line.count(q) for q in OPENING_QUOTES) - sum(line.count(q) for q in CLOSING_QUOTES)
    if line.count('"') % 2:
        delta += 1  # straight quotes: an odd count toggles; treated as opening
    return delta


class _Block:
    def __init__(self, key: str, kind: str, number: str, chapter: str | None, first_line: str):
        self.key, self.kind, self.number, self.chapter = key, kind, number, chapter
        self.lines = [first_line] if first_line else []

    def to_article(self, ordinal: int) -> Article:
        body = "\n".join(line for line in self.lines if line).strip()
        heading = None
        if self.kind != "considerando":
            m = HEADING_RE.match(body)
            if m:
                heading = " ".join(m.group(1).split())
                body = body[m.end():].strip()
        return Article(
            key=self.key, kind=self.kind, number=self.number, heading=heading,
            chapter=self.chapter, text=body, ordinal=ordinal,
        )


def parse_structure(text: str) -> list[Article]:
    lines = [line.strip() for line in text.splitlines()]
    blocks: list[_Block] = []
    current: _Block | None = None
    chapter: str | None = None
    quote_depth = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if quote_depth > 0:
            if current:
                current.lines.append(line)
            quote_depth = max(0, quote_depth + _quote_delta(line))
            continue
        if SIGNATURE_RE.match(line):
            break
        if CONSIDERANDO_RE.match(line):
            # Some decrees repeat "CONSIDERANDO:" before each group of reasons: keep them as one block.
            current = next((b for b in blocks if b.kind == "considerando"), None)
            if current is None:
                current = _Block("considerando", "considerando", "", None, "")
                blocks.append(current)
            continue
        if DECRETA_RE.match(line):
            current = None
            continue
        if m := ARTICLE_RE.match(line):
            number = _slug(m.group(1))
            current = _Block(f"art-{number}", "articulo", number, chapter, m.group(2))
            blocks.append(current)
            quote_depth = max(0, _quote_delta(m.group(2)))
            continue
        if m := DISPOSITION_RE.match(line):
            kind_word, ordinal_word = _slug(m.group(1)), _slug(m.group(2))
            current = _Block(f"disp-{kind_word}-{ordinal_word}", "disposicion", ordinal_word, None, m.group(3))
            blocks.append(current)
            quote_depth = max(0, _quote_delta(m.group(3)))
            continue
        if TITLE_RE.match(line):
            chapter = None
            if i < len(lines) and UPPERCASE_LINE_RE.match(lines[i]) and not ARTICLE_RE.match(lines[i]):
                i += 1  # the title's name line
            continue
        if m := CHAPTER_RE.match(line):
            chapter = line
            if i < len(lines) and UPPERCASE_LINE_RE.match(lines[i]) and not ARTICLE_RE.match(lines[i]):
                chapter = f"{line}: {lines[i]}"
                i += 1
            continue
        if SECTION_RE.match(line):
            continue
        if current:
            current.lines.append(line)
            quote_depth = max(0, _quote_delta(line))
    _make_keys_unique(blocks)
    return [b.to_article(n) for n, b in enumerate(blocks)]


def _make_keys_unique(blocks: list[_Block]) -> None:
    """An annex can restart its numbering; later repeats get -2, -3... so keys stay unique per decree."""
    seen: dict[str, int] = {}
    for b in blocks:
        seen[b.key] = seen.get(b.key, 0) + 1
        if seen[b.key] > 1:
            b.key = f"{b.key}-{seen[b.key]}"
