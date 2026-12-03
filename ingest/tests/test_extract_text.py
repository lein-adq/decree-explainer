import io
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from observatorio.extract.text import UnreadablePdf, extract_text

FIXTURES = Path(__file__).parent / "fixtures"


def image_pdf(text: str | None) -> bytes:
    img = Image.new("RGB", (1700, 2200), "white")
    if text:
        ImageDraw.Draw(img).text((150, 300), text, fill="black", font=ImageFont.load_default(size=90))
    buf = io.BytesIO()
    img.save(buf, "PDF", resolution=200)
    return buf.getvalue()


def test_text_pdf_uses_pdf_method_and_contains_decreto_supremo():
    result = extract_text((FIXTURES / "ds_sample.pdf").read_bytes())
    assert result.method == "pdf"
    assert result.page_count == 3
    assert "DECRETO SUPREMO N° 5780" in result.text


def test_footer_lines_are_removed():
    text = extract_text((FIXTURES / "ds_sample.pdf").read_bytes()).text
    assert "TEXTO DE CONSULTA" not in text
    assert "Derechos Reservados" not in text
    assert "\nGaceta Oficial de Bolivia\n" not in text


def test_image_only_pdf_falls_back_to_ocr():
    result = extract_text(image_pdf("DECRETO SUPREMO"))
    assert result.method == "ocr"
    assert "DECRETO SUPREMO" in result.text


def test_corrupt_bytes_raise_unreadable_pdf():
    with pytest.raises(UnreadablePdf):
        extract_text(b"%PDF-1.4 this is not really a pdf")


def test_pdf_with_no_text_and_blank_ocr_raises_unreadable_pdf():
    with pytest.raises(UnreadablePdf):
        extract_text(image_pdf(None))


def test_missing_ocr_language_is_a_setup_error_not_unreadable(monkeypatch):
    import pytesseract

    from observatorio.extract import text as text_module

    monkeypatch.setattr(text_module, "OCR_LANG", "zzz")
    with pytest.raises(pytesseract.TesseractError):
        extract_text(image_pdf("DECRETO SUPREMO"))
