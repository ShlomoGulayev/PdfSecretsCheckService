"""Tests for the PDF Secrets Check Service API."""

from __future__ import annotations

import io
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

# We only need reportlab for generating test PDFs – it's a test dependency.
# If reportlab is not installed, a plain-text fallback is used.

from app.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_pdf(text: str) -> bytes:
    """Create a minimal in-memory PDF containing *text*."""
    try:
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=letter)
        c.drawString(72, 720, text)
        c.showPage()
        c.save()
        return buf.getvalue()
    except Exception:
        # Fallback: raw minimal PDF (text won't be extractable but file is valid)
        return (
            b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj\n"
            b"xref\n0 4\ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n0\n%%EOF"
        )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_reject_non_pdf():
    resp = client.post(
        "/inspectPdf",
        files={"file": ("test.txt", b"hello", "text/plain")},
        data={"site_origin": "https://chatgpt.com"},
    )
    assert resp.status_code == 400


def test_file_too_large():
    # Temporarily lower limit for test
    from app.config import settings

    original = settings.max_file_size_bytes
    settings.max_file_size_bytes = 100  # 100 bytes
    try:
        pdf_bytes = _make_pdf("small text but PDF itself exceeds 100 bytes")
        resp = client.post(
            "/inspectPdf",
            files={"file": ("big.pdf", pdf_bytes, "application/pdf")},
            data={"site_origin": "https://chatgpt.com"},
        )
        assert resp.status_code == 413
    finally:
        settings.max_file_size_bytes = original


@patch("app.main.inspect_text", new_callable=AsyncMock)
def test_no_secret(mock_inspect):
    """PDF with benign text → no secret detected."""
    from app.prompt_security import PromptSecurityResult

    mock_inspect.return_value = PromptSecurityResult(
        raw={"is_safe": True}, secret_detected=False
    )
    pdf_bytes = _make_pdf("Hello, this is a normal document.")
    resp = client.post(
        "/inspectPdf",
        files={"file": ("clean.pdf", pdf_bytes, "application/pdf")},
        data={"site_origin": "https://chatgpt.com"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["secret_detected"] is False
    assert body["message"] == "no secret detected"


@patch("app.main.inspect_text", new_callable=AsyncMock)
def test_secret_detected(mock_inspect):
    """PDF with an AWS key → secret detected."""
    from app.prompt_security import PromptSecurityResult

    mock_inspect.return_value = PromptSecurityResult(
        raw={"is_safe": False}, secret_detected=True
    )
    pdf_bytes = _make_pdf("My AWS key is AKIAIOSFODNN7EXAMPLE")
    resp = client.post(
        "/inspectPdf",
        files={"file": ("secret.pdf", pdf_bytes, "application/pdf")},
        data={"site_origin": "https://chatgpt.com"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["secret_detected"] is True
    assert "secret detected" in body["message"]


@patch("app.main.inspect_text", new_callable=AsyncMock)
def test_api_failure(mock_inspect):
    """Prompt Security API failure → 502 with error info."""
    mock_inspect.side_effect = RuntimeError("API timeout")
    pdf_bytes = _make_pdf("Some text")
    resp = client.post(
        "/inspectPdf",
        files={"file": ("fail.pdf", pdf_bytes, "application/pdf")},
        data={"site_origin": "https://chatgpt.com"},
    )
    assert resp.status_code == 502
    body = resp.json()
    assert body["secret_detected"] is None
    assert "error" in body["message"].lower() or "API timeout" in body["message"]
