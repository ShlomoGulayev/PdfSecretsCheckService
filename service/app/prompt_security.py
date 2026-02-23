"""Client for the Prompt Security text-inspection API."""

from __future__ import annotations

import httpx

from app.config import settings
from app.logger import logger


class PromptSecurityResult:
    """Thin wrapper around the API response."""

    def __init__(self, raw: dict, secret_detected: bool):
        self.raw = raw
        self.secret_detected = secret_detected


async def inspect_text(text: str) -> PromptSecurityResult:
    """Send *text* to Prompt Security and return the parsed result.

    Implements a simple retry policy (``settings.prompt_security_retries``
    additional attempts after the first failure) with the configured timeout.
    """
    headers = {
        "APP-ID": settings.prompt_security_app_id,
        "Content-Type": "application/json",
    }
    payload = {"prompt": text}

    last_exc: Exception | None = None
    attempts = 1 + settings.prompt_security_retries  # first try + retries

    for attempt in range(1, attempts + 1):
        try:
            async with httpx.AsyncClient(
                timeout=settings.prompt_security_timeout
            ) as client:
                resp = await client.post(
                    settings.prompt_security_url,
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
                logger.info(
                    "Prompt Security API response (attempt %d): %s",
                    attempt,
                    data,
                )
                # Detect whether a secret was flagged.  The exact shape of the
                # response may vary; we check several common indicators.
                secret_detected = _check_secret_detected(data)
                return PromptSecurityResult(raw=data, secret_detected=secret_detected)
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "Prompt Security API call failed (attempt %d/%d): %s",
                attempt,
                attempts,
                exc,
            )

    # All attempts exhausted – propagate the last exception.
    raise RuntimeError(
        f"Prompt Security API failed after {attempts} attempt(s)"
    ) from last_exc


def _check_secret_detected(data: dict) -> bool:
    """Heuristically determine if the API flagged a secret.

    The Prompt Security /protect response has this structure:
      { "result": { "prompt": { "passed": bool, "violations": [...], ... }, ... } }
    We check multiple levels to handle variations in the response format.
    """
    # --- Navigate into nested "result" wrapper if present ---
    result = data.get("result", data)
    prompt_data = result.get("prompt", result)

    # Case 1: "passed" field (Prompt Security standard) – false means violation
    if "passed" in prompt_data:
        return not prompt_data["passed"]

    # Case 2: top-level "is_safe" boolean flag
    if "is_safe" in data:
        return not data["is_safe"]

    # Case 3: violations / detections list at any level
    for obj in (prompt_data, result, data):
        for key in ("violations", "detections", "results"):
            val = obj.get(key) if isinstance(obj, dict) else None
            if isinstance(val, list) and len(val) > 0:
                return True

    # Case 4: "action" field indicates blocking / alerting / modifying
    for obj in (prompt_data, result, data):
        action = obj.get("action", "") if isinstance(obj, dict) else ""
        if isinstance(action, str) and action.lower() in ("block", "alert", "warn", "modify"):
            return True

    return False
