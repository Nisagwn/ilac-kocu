"""Ortak Redis istemcisi.

SÖZLEŞME (kuyruk, istek sınırı, önbellek ve token iptali buna bağlıdır):
    get_redis() -> redis.Redis | None

REDIS_URL yoksa ya da Redis'e ulaşılamıyorsa None döner; çağıran taraf süreç içi bir yedeğe düşer
(testler ve Docker'sız geliştirme Redis olmadan çalışır). Kurulan bağlantı önbelleğe alınır; kurulamazsa
RETRY_SECONDS sonra yeniden denenir. Aksi halde Redis'ten önce açılan API kopyası kapanana kadar yerel yedekte
kalır, çıkışla iptal edilen token'ları ve istek sınırlarını diğer kopyalarla paylaşmazdı.
Testlerde `reset_redis()` ile sıfırlanır.
"""

import logging
import time
from threading import Lock
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)

RETRY_SECONDS = 30.0

_client: Any = None
_checked = False
_retry_at = 0.0  # başarısız bağlantıdan sonra bir sonraki deneme zamanı
_lock = Lock()
_now = time.monotonic  # testlerde değiştirilebilir saat


def get_redis():
    global _client, _checked, _retry_at
    if _client is not None or (_checked and _now() < _retry_at):
        return _client
    url = get_settings().redis_url
    if not url:
        return None
    # İlk bağlantıda herkes bekler; yeniden denemede tek iş parçacığı bağlanır, diğerleri yedekle devam eder
    if not _lock.acquire(blocking=not _checked):
        return _client
    try:
        if _client is not None or (_checked and _now() < _retry_at):
            return _client
        try:
            import redis

            client = redis.Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2, decode_responses=True)
            client.ping()
            _client = client
        except Exception as exc:  # Redis yoksa uygulama çalışmaya devam eder
            logger.warning("Redis'e bağlanılamadı (%s); süreç içi yedek kullanılacak", type(exc).__name__)
            _retry_at = _now() + RETRY_SECONDS
        _checked = True
        return _client
    finally:
        _lock.release()


def reset_redis(client: Any = None) -> None:
    """Testler için: istemciyi sıfırlar ya da sahte bir istemci enjekte eder."""
    global _client, _checked, _retry_at
    _client = client
    _checked = client is not None
    _retry_at = 0.0
