"""PDF text extraction using pdfplumber."""

import io

import pdfplumber

from app.logger import logger


def extract_text(pdf_bytes: bytes) -> str:
    """Extract text from a PDF byte buffer.

    Returns the concatenated text of all pages.  If the PDF is image-only or
    otherwise yields no text, an empty string is returned.
    """
    text_parts: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception:
        logger.exception("Failed to extract text from PDF")
        return ""
    return "\n".join(text_parts)
