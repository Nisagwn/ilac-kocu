"""Best-effort removal of common identifiers before sending chat text to an LLM provider.

This is pseudonymization, not anonymization: arbitrary names, addresses, and other identifiers may remain.
"""
import re

from app.models import Patient

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
_TCKN = re.compile(r"(?<!\d)\d{11}(?!\d)")
_TR_MOBILE = re.compile(
    r"(?<!\d)(?:\+?90[\s().-]*)?(?:0[\s().-]*)?5\d{2}"
    r"(?:[\s().-]*\d{3})(?:[\s().-]*\d{2})(?:[\s().-]*\d{2})(?!\d)"
)
_REDACTED = "[kişisel bilgi]"


def redact_for_llm(text: str, patient: Patient | None = None) -> str:
    """Mask known patient identity and common Turkish email, TCKN, and mobile formats."""
    if patient is not None and patient.user is not None:
        for value in (patient.user.email, patient.user.full_name):
            value = (value or "").strip()
            if len(value) >= 3:
                text = re.sub(re.escape(value), _REDACTED, text, flags=re.IGNORECASE)
    text = _EMAIL.sub(_REDACTED, text)
    text = _TCKN.sub(_REDACTED, text)
    return _TR_MOBILE.sub(_REDACTED, text)
