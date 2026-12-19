"""Web push gönderimi (Web Push Protocol + VAPID, pywebpush).

Gönderici (`PushSender`) enjekte edilebilir: testler sahte gönderici kullanır, ağa çıkılmaz.
"""

import ipaddress
import json
import logging
import re
from collections.abc import Callable
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import PushSubscription

log = logging.getLogger(__name__)


class PushGone(Exception):
    """Abonelik artık geçerli değil (push servisi 404/410 döndü) → silinmeli."""


class PushFailed(Exception):
    """Geçici gönderim hatası; abonelik korunur."""


# (subscription_info, payload_json) -> None; hata durumunda PushGone / PushFailed fırlatır
PushSender = Callable[[dict, str], None]


# Ana makine adı yalnızca harf/rakam/tire/nokta. urlsplit "https://10.0.0.5\\.fcm.googleapis.com" adresinde tüm
# metni ana makine sayar, HTTP istemcisi ise "\\" karakterinde kesip 10.0.0.5'e bağlanır (SSRF atlatması).
_SAFE_URL = re.compile(r"[\x21-\x5b\x5d-\x7e]+")  # görünür ASCII, ters bölü hariç
_SAFE_HOST = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")


def is_allowed_endpoint(endpoint: str, allowed_hosts: list[str] | None = None) -> bool:
    """Endpoint bilinen bir push servisine mi işaret ediyor? Yalnızca https, varsayılan port, kullanıcı bilgisi
    yok, IP adresi değil; ana makine izin listesindeki bir ada eşit ya da onun alt alan adı (SSRF koruması)."""
    allowed = get_settings().push_allowed_hosts if allowed_hosts is None else allowed_hosts
    if not _SAFE_URL.fullmatch(endpoint):
        return False
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        return False
    host = (parts.hostname or "").rstrip(".").lower()
    if parts.scheme != "https" or not host or parts.username or parts.password or port not in (None, 443):
        return False
    if not _SAFE_HOST.fullmatch(host):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return any(host == h.lower() or host.endswith("." + h.lower()) for h in allowed)


def subscription_info(sub: PushSubscription) -> dict:
    return {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}


def webpush_sender(info: dict, payload: str) -> None:
    """Varsayılan gönderici: pywebpush ile VAPID imzalı bildirim yollar."""
    from pywebpush import WebPushException, webpush

    s = get_settings()
    try:
        webpush(
            subscription_info=info,
            data=payload,
            vapid_private_key=s.vapid_private_key,
            vapid_claims={"sub": s.vapid_subject},  # pywebpush sözlüğü değiştirir; her çağrıda yenisi
            ttl=60 * 60,
            timeout=10,
        )
    except WebPushException as e:
        status = getattr(e.response, "status_code", None)
        if status in (404, 410):
            raise PushGone(str(e)) from e
        raise PushFailed(str(e)) from e
    except Exception as e:  # ağ hataları vb.
        raise PushFailed(str(e)) from e


def send_to_user(db: Session, user_id: int, payload: dict, sender: PushSender) -> int:
    """Kullanıcının tüm aboneliklerine bildirim yollar; geçersiz abonelikleri siler.
    Başarılı gönderim sayısını döner. Silme işlemleri için commit çağıranın sorumluluğundadır."""
    data = json.dumps(payload, ensure_ascii=False)
    sent = 0
    for sub in db.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id)).all():
        if not is_allowed_endpoint(sub.endpoint):
            # Kayıt doğrulamasından önce eklenmiş ya da izin listesi daralmış: istek atılmaz, abonelik silinir
            log.warning("İzin verilmeyen push endpoint'i silindi (id=%s)", sub.id)
            db.delete(sub)
            continue
        try:
            sender(subscription_info(sub), data)
            sent += 1
        except PushGone:
            log.info("Geçersiz push aboneliği silindi (id=%s)", sub.id)
            db.delete(sub)
        except PushFailed as e:
            # Hata metni push servisi yanıtını/endpoint URL'sini içerebilir: yalnızca kimlik ve tür loglanır
            log.warning("Push gönderilemedi (id=%s, %s)", sub.id, type(e.__cause__ or e).__name__)
    return sent
