"""Best-effort removal of common identifiers before sending chat text to an LLM provider.

This is pseudonymization, not anonymization: arbitrary names, addresses, and other identifiers may remain.
"""
import re

from app.models import Patient

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
# 11 hane; araya boşluk/nokta/tire girmiş yazımlar da ("123 456 789 01")
_TCKN = re.compile(r"(?<!\d)\d(?:[\s.-]?\d){10}(?!\d)")
# Gizlenmiş e-posta: "ayse [at] demo.local", "ayse (at) demo (dot) com"
_EMAIL_OBFUSCATED = re.compile(
    r"(?<![\w.+-])[\w.+-]{1,64}\s{0,3}(?:\[at\]|\(at\)|\s(?:at|et)\s)\s{0,3}[\w-]{1,63}"
    r"(?:\s{0,3}(?:\.|\[dot\]|\(dot\)|\snokta\s|\sdot\s)\s{0,3}[\w-]{1,63}){1,4}",
    re.IGNORECASE,
)
# Türkçe harf ↔ ASCII karşılığı: "Ayşe Yılmaz" kaydı, "Ayse Yilmaz" yazımını da maskelesin
_TR_EQUIV = {"i": "iıİI", "ı": "iıİI", "s": "sşŞS", "ş": "sşŞS", "c": "cçÇC", "ç": "cçÇC", "g": "gğĞG", "ğ": "gğĞG",
             "o": "oöÖO", "ö": "oöÖO", "u": "uüÜU", "ü": "uüÜU"}


def _name_part_pattern(part: str) -> str:
    chars = []
    for ch in part:
        low = ch.lower() if ch not in "Iİ" else ("ı" if ch == "I" else "i")
        eq = _TR_EQUIV.get(low)
        chars.append(f"[{re.escape(eq + low + low.upper())}]" if eq else re.escape(ch))
    return r"(?<!\w)" + "".join(chars) + r"(?!\w)"
_TR_MOBILE = re.compile(
    r"(?<!\d)(?:\+?90[\s().-]*)?(?:0[\s().-]*)?5\d{2}"
    r"(?:[\s().-]*\d{3})(?:[\s().-]*\d{2})(?:[\s().-]*\d{2})(?!\d)"
)
_REDACTED = "[kişisel bilgi]"


def redact_for_llm(text: str, patient: Patient | None = None) -> str:
    """Mask known patient identity and common Turkish email, TCKN, and mobile formats."""
    text = _EMAIL_OBFUSCATED.sub(_REDACTED, _EMAIL.sub(_REDACTED, text))
    if patient is not None and patient.user is not None:
        email = (patient.user.email or "").strip()
        if len(email) >= 3:
            text = re.sub(re.escape(email), _REDACTED, text, flags=re.IGNORECASE)
        # Ad soyad parça parça (≥3 harf) ve Türkçe/ASCII yazım farkından bağımsız: yalnız ilk ad ya da
        # çift boşluklu yazım da maskelenir
        for part in sorted(set((patient.user.full_name or "").split()), key=len, reverse=True):
            if len(part) >= 3:
                text = re.sub(_name_part_pattern(part), _REDACTED, text, flags=re.IGNORECASE)
    text = _TCKN.sub(_REDACTED, text)
    return _TR_MOBILE.sub(_REDACTED, text)
