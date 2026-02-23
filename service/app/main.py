"""PDF Secrets Check Service – FastAPI application."""

from __future__ import annotations

import hashlib
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.logger import log_inspection, logger
from app.pdf_extractor import extract_text
from app.prompt_security import inspect_text

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="PDF Secrets Check Service",
    version="1.0.0",
    description="Accepts PDF files, extracts text, and checks for secrets via Prompt Security API.",
)

# CORS – allow extension origin (or all for dev)
_origins = (
    [o.strip() for o in settings.cors_allowed_origins.split(",") if o.strip()]
    if settings.cors_allowed_origins
    else ["*"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Inspect PDF endpoint
# ---------------------------------------------------------------------------
@app.post("/inspectPdf")
async def inspect_pdf(
    file: UploadFile = File(...),
    site_origin: str = Form(""),
) -> JSONResponse:
    """Accept a PDF upload, extract text, call Prompt Security, return result."""

    # --- Validate MIME / extension ---
    filename = file.filename or "unknown.pdf"
    content_type = file.content_type or ""
    if content_type != "application/pdf" and not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are accepted (application/pdf or .pdf extension).",
        )

    # --- Read & enforce size limit ---
    pdf_bytes = await file.read()
    if len(pdf_bytes) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size ({settings.max_file_size_bytes // (1024*1024)} MB).",
        )

    file_hash = hashlib.sha256(pdf_bytes).hexdigest()
    file_size = len(pdf_bytes)

    # --- Extract text ---
    extracted_text = extract_text(pdf_bytes)
    text_length = len(extracted_text)

    if text_length == 0:
        result: dict[str, Any] = {
            "secret_detected": False,
            "message": "no text extracted",
            "file_name": filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "text_length": 0,
            "site_origin": site_origin,
        }
        log_inspection({**result, "error": None})
        return JSONResponse(content=result)

    # --- Call Prompt Security ---
    try:
        ps_result = await inspect_text(extracted_text)
        result = {
            "secret_detected": ps_result.secret_detected,
            "message": "secret detected" if ps_result.secret_detected else "no secret detected",
            "file_name": filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "text_length": text_length,
            "site_origin": site_origin,
            "prompt_security_response": ps_result.raw,
        }
        log_inspection({
            "file_name": filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "text_length": text_length,
            "site_origin": site_origin,
            "secret_detected": ps_result.secret_detected,
            "error": None,
        })
        return JSONResponse(content=result)

    except Exception as exc:
        logger.exception("Inspection failed for %s", filename)
        error_msg = str(exc)
        log_inspection({
            "file_name": filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "text_length": text_length,
            "site_origin": site_origin,
            "secret_detected": None,
            "error": error_msg,
        })
        return JSONResponse(
            status_code=502,
            content={
                "secret_detected": None,
                "message": f"Inspection service error: {error_msg}",
                "file_name": filename,
                "file_size": file_size,
                "file_hash": file_hash,
                "text_length": text_length,
                "site_origin": site_origin,
            },
        )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
