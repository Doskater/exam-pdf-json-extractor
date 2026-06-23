"""Optional OCR support for scanned PDF pages."""

from __future__ import annotations

import io
import shutil

import fitz
from PIL import Image

from .text_utils import clean_text


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def ocr_page(page: fitz.Page, dpi: int = 200) -> str:
    """OCR a page rendered through PyMuPDF.

    OCR is intentionally page-level in this demo. Question-level bounding boxes
    from scanned pages should be promoted to a VLM/OCR layout stage in a client
    production pipeline.
    """
    if not tesseract_available():
        return ""

    import pytesseract

    matrix = fitz.Matrix(dpi / 72, dpi / 72)
    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    return clean_text(pytesseract.image_to_string(image))
