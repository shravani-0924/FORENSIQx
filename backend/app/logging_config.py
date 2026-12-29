"""Structured logging with sensitive-field redaction and request correlation IDs."""

from __future__ import annotations

import logging
import re
from typing import Any

from flask import g, has_request_context

REDACTED_VALUE = "[REDACTED]"

SENSITIVE_KEY_PATTERN = re.compile(
    r"(?i)(authorization|password|passwd|secret|token|jwt|api[_-]?key|"
    r"totp|otp|recovery[_-]?code|handover[_-]?code|cookie|set-cookie)"
)
BEARER_PATTERN = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*")
KV_SECRET_PATTERN = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key|totp|otp|recovery[_-]?code|handover[_-]?code)"
    r"(\s*[:=]\s*)([\"']?)([^\s,;\"']+)(\3)"
)


def redact_sensitive_text(text: str) -> str:
    """Redact common credential and token patterns from log strings."""
    cleaned = BEARER_PATTERN.sub(rf"\1{REDACTED_VALUE}", text)
    cleaned = KV_SECRET_PATTERN.sub(rf"\1\2\3{REDACTED_VALUE}\5", cleaned)
    return cleaned


def redact_sensitive_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a mapping with sensitive keys redacted."""
    redacted: dict[str, Any] = {}
    for key, value in data.items():
        if SENSITIVE_KEY_PATTERN.search(str(key)):
            redacted[key] = REDACTED_VALUE
        elif isinstance(value, dict):
            redacted[key] = redact_sensitive_mapping(value)
        elif isinstance(value, str):
            redacted[key] = redact_sensitive_text(value)
        else:
            redacted[key] = value
    return redacted


class SensitiveDataFilter(logging.Filter):
    """Logging filter that strips secrets/tokens and attaches request_id."""

    def filter(self, record: logging.LogRecord) -> bool:
        if has_request_context():
            record.request_id = getattr(g, "request_id", "-")
        else:
            record.request_id = "-"

        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)

        sanitized = redact_sensitive_text(rendered)
        if sanitized != rendered:
            record.msg = sanitized
            record.args = ()
        return True


def configure_logging(app) -> None:
    """Configure application logging with redaction and correlation IDs."""
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s [%(name)s] [req=%(request_id)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    redaction_filter = SensitiveDataFilter()

    root_logger = logging.getLogger()
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(formatter)
        handler.addFilter(redaction_filter)
        root_logger.addHandler(handler)
    else:
        for handler in root_logger.handlers:
            handler.setFormatter(formatter)
            if not any(isinstance(f, SensitiveDataFilter) for f in handler.filters):
                handler.addFilter(redaction_filter)

    app.logger.setLevel(level)
    root_logger.setLevel(level)
