"""Structured JSON-lines logger for inspection events."""

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings

# ---------------------------------------------------------------------------
# Console logger (standard Python logging)
# ---------------------------------------------------------------------------
logger = logging.getLogger("pdf_secrets")
logger.setLevel(logging.INFO)

_console = logging.StreamHandler(sys.stdout)
_console.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s  %(message)s"))
logger.addHandler(_console)

# ---------------------------------------------------------------------------
# JSONL structured log
# ---------------------------------------------------------------------------
_log_path = Path(settings.log_file)


def log_inspection(record: dict[str, Any]) -> None:
    """Append a structured inspection record to the JSONL log file and console."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **record,
    }
    # Console (human readable)
    logger.info("Inspection result: %s", json.dumps(entry, default=str))
    # Append to file
    with _log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\n")
