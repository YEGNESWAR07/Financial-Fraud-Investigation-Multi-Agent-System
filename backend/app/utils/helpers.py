"""
Utility helpers shared across the application.
"""

import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "[%(asctime)s] %(levelname)s %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def utc_now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


SAFE_ERROR_CODES = {
    "CASE_NOT_FOUND": "Case not found.",
    "WORKFLOW_CONFLICT": "The workflow cannot accept a decision right now.",
    "WORKFLOW_EXECUTION_FAILED": (
        "The investigation could not be completed. Please try again."
    ),
    "INTERNAL_ERROR": "The request could not be completed. Please try again.",
}

_TECHNICAL_ERROR = re.compile(
    r"("
    r"unterminated string|jsondecodeerror|failed validation|could not be validated|"
    r"could not parse json|expecting property|extra data|validationerror|"
    r"httpconnectionpool|max retries|winerror|errno\s+\d+|connectionerror|"
    r"timeouterror|traceback|sqlalchemy|chromadb|sqlite|pydantic|"
    r"valueerror|typeerror|runtimeerror|oserror|requests\.exceptions|urllib3|"
    r"file\s+\"|line\s+\d+|char\s+\d+|at\s+0x[0-9a-f]+|raise\s+\w+error"
    r")",
    re.IGNORECASE,
)


def safe_error_message(value: Any, code: str | None = None) -> str | None:
    """Return a UI-safe error line, hiding raw technical details.

    Structured error codes are preferred over inspecting free-form text.
    Exception objects and raw decoder/connection strings are intentionally
    discarded so callers can substitute their own actionable wording. Details
    remain available in server logs for diagnosis.
    """
    if code in SAFE_ERROR_CODES:
        return SAFE_ERROR_CODES[code]
    if isinstance(value, dict):
        nested_code = value.get("code")
        if nested_code in SAFE_ERROR_CODES:
            return SAFE_ERROR_CODES[nested_code]
        return safe_error_message(value.get("message"))
    if isinstance(value, BaseException):
        return None
    if not value:
        return None
    text = " ".join(str(value).split())
    if not text or _TECHNICAL_ERROR.search(text):
        return None
    return text[:240]
