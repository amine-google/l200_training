"""Active PII redaction pipeline for logs and persistent memory.

Supports two backends:
1. Google Cloud Sensitive Data Protection (Cloud DLP) when ``USE_CLOUD_DLP=TRUE``.
2. Deterministic local regex redaction for emails, phone numbers, credit cards,
   SSNs, passport numbers, and bearer/API tokens (always active as a fast layer
   or standalone fallback in local development and CI).
"""

from __future__ import annotations

import re
from typing import Any

# Ordered from most specific to most general to avoid partial overlaps.
_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "[REDACTED_CREDIT_CARD]",
        re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    ),
    (
        "[REDACTED_SSN]",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    ),
    (
        "[REDACTED_EMAIL]",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    ),
    (
        "[REDACTED_PHONE]",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]\d{3,4}[\s.-]\d{4}(?!\w)"
        ),
    ),
    (
        "[REDACTED_PASSPORT]",
        re.compile(r"\b(?:passport\s*(?:#|no\.?|number)?\s*[:=]?\s*)([A-Z]{1,2}\d{6,9})\b", re.I),
    ),
    (
        "[REDACTED_API_KEY]",
        re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z]{16,})\b"),
    ),
)

_SENSITIVE_FIELD_KEYS = frozenset(
    {
        "credit_card",
        "card_number",
        "cvv",
        "ssn",
        "passport_number",
        "password",
        "api_key",
        "secret",
        "token",
        "email",
        "phone",
        "phone_number",
    }
)


class PIIRedactor:
    """Scrubs PII from text and nested JSON-like structures before logging or storage."""

    def __init__(
        self,
        use_cloud_dlp: bool = False,
        project_id: str | None = None,
    ) -> None:
        self.use_cloud_dlp = use_cloud_dlp
        self.project_id = project_id
        self._dlp_client: Any = None

    def _deidentify_with_cloud_dlp(self, text: str) -> str:
        """Optionally invoke Google Cloud DLP deidentify_content API."""
        if not self.use_cloud_dlp or not self.project_id:
            return text
        try:
            if self._dlp_client is None:
                from google.cloud import dlp_v2  # type: ignore[import-untyped]

                self._dlp_client = dlp_v2.DlpServiceClient()
            parent = f"projects/{self.project_id}"
            inspect_config = {
                "info_types": [
                    {"name": "EMAIL_ADDRESS"},
                    {"name": "PHONE_NUMBER"},
                    {"name": "CREDIT_CARD_NUMBER"},
                    {"name": "US_SOCIAL_SECURITY_NUMBER"},
                    {"name": "PASSPORT"},
                ]
            }
            deidentify_config = {
                "info_type_transformations": {
                    "transformations": [
                        {"primitive_transformation": {"replace_with_info_type_config": {}}}
                    ]
                }
            }
            response = self._dlp_client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_config": deidentify_config,
                    "inspect_config": inspect_config,
                    "item": {"value": text},
                }
            )
            return str(response.item.value)
        except Exception:
            # Always fall back to deterministic local scrubbing so PII is never leaked.
            return text

    def redact_text(self, text: str) -> str:
        """Scrub PII patterns from a single string."""
        if not text:
            return text
        scrubbed = self._deidentify_with_cloud_dlp(text)
        for replacement, pattern in _PII_PATTERNS:
            if replacement == "[REDACTED_PASSPORT]":
                scrubbed = pattern.sub("passport [REDACTED_PASSPORT]", scrubbed)
            else:
                scrubbed = pattern.sub(replacement, scrubbed)
        return scrubbed

    def redact_value(self, value: Any) -> Any:
        """Recursively scrub PII from strings, dicts, lists, and tuples."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, dict):
            redacted: dict[Any, Any] = {}
            for key, item in value.items():
                if str(key).lower() in _SENSITIVE_FIELD_KEYS:
                    redacted[key] = "[REDACTED_FIELD]"
                else:
                    redacted[key] = self.redact_value(item)
            return redacted
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact_value(item) for item in value)
        return value


_DEFAULT_REDACTOR = PIIRedactor(use_cloud_dlp=False)


def redact_pii(value: Any, redactor: PIIRedactor | None = None) -> Any:
    """Convenience helper to redact PII from any string or nested payload."""
    active = redactor or _DEFAULT_REDACTOR
    return active.redact_value(value)
