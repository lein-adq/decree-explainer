"""Extract decree text from a Gaceta PDF, with OCR only when the PDF has no text layer."""

import io
import os
import re

import pdfplumber
import pytesseract

from observatorio.models import ExtractedText

OCR_LANG = os.environ.get("OCR_LANG", "spa")
OCR_RESOLUTION = 300

FOOTER_LINES = re.compile(
    r"^\s*(TEXTO DE CONSULTA"
    r"|Gaceta Oficial de Bolivia(\s*[—–-]\s*Derechos Reservados\s*©\s*\d{4})?"
    r"|Derechos Reservados\s*©\s*\d{4})\s*$",
    re.M,
)


class UnreadablePdf(Exception):
    """Neither the text layer nor OCR produced usable text."""


def _clean(text: str) -> str:
    text = FOOTER_LINES.sub("", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _ocr_page(page) -> str:
    image = page.to_image(resolution=OCR_RESOLUTION).original
    return pytesseract.image_to_string(image, lang=OCR_LANG)


def extract_text(pdf: bytes, *, min_chars_per_page: int = 200) -> ExtractedText:
    try:
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            pages = list(doc.pages)
            if not pages:
                raise UnreadablePdf("PDF has no pages")
            texts = [p.extract_text() or "" for p in pages]
            if sum(len(t.strip()) for t in texts) / len(pages) >= min_chars_per_page:
                return ExtractedText(text=_clean("\n".join(texts)), method="pdf", page_count=len(pages))
            ocr = _clean("\n".join(_ocr_page(p) for p in pages))
    except (UnreadablePdf, pytesseract.TesseractError, pytesseract.TesseractNotFoundError):
        raise  # OCR setup problems must surface, not mark the decree unreadable
    except Exception as exc:  # pdfminer raises several unrelated types for broken files
        raise UnreadablePdf(f"Cannot read PDF: {type(exc).__name__}: {exc}") from exc
    if not ocr:
        raise UnreadablePdf("OCR produced no text")
    return ExtractedText(text=ocr, method="ocr", page_count=len(pages))
