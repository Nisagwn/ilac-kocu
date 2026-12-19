"""Beşinci güvenlik taramasının regresyon testleri: loglara sızan veri, Redis yedeği, oturum ve onay yönetimi."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from app.models import RefreshToken, Role, User
from tests.conftest import register

PW = "sifre1234"


def _login(client, email):
    return client.post("/auth/login", data={"username": email, "password": PW})


# --- Loglar ---


def test_db_errors_do_not_contain_parameters():
    """SQLAlchemy hata metni varsayılan olarak parametreleri (koç mesajı, e-posta) içerir ve loga yazılır."""
    from app.db import engine

    with pytest.raises(SQLAlchemyError) as exc, engine.connect() as conn:
        conn.execute(text("INSERT INTO olmayan_tablo VALUES (:m)"), {"m": "göğsümde baskı var"})
    assert "göğsümde" not in str(exc.value)


def test_api_image_disables_uvicorn_access_log():
    """Uvicorn erişim logu sorgu dizesini (?q=... sağlık verisi) yazar; uygulamanın kendi logu yazmaz."""
    dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
    assert '"--no-access-log"' in dockerfile


def test_catalog_sync_does_not_log_api_key(monkeypatch, caplog):
    """httpx INFO düzeyinde tam URL'yi (api_key dahil) loglar."""
    from app.scripts import sync_drug_catalog
    from app.services.drug_catalog import SyncReport

    def fake_sync(_db, **_kw):
        transport = httpx.MockTransport(lambda _r: httpx.Response(200, json={}))
        with httpx.Client(transport=transport) as c:
            c.get("https://api.fda.gov/drug/label.json", params={"api_key": "GIZLI-ANAHTAR"})
        return SyncReport()

    class Session:
        def close(self):
            pass

    monkeypatch.setattr(sync_drug_catalog, "sync_from_openfda", fake_sync)
    previous = logging.getLogger("httpx").level
    caplog.set_level(logging.INFO)
    try:
        assert sync_drug_catalog.main([], session_factory=Session) == 0
    finally:
        logging.getLogger("httpx").setLevel(previous)
    assert "GIZLI-ANAHTAR" not in caplog.text


# --- Redis yeniden bağlanma ---


def test_redis_reconnects_after_failed_start(monkeypatch):
    """Açılışta ulaşılamayan Redis kalıcı olarak devre dışı kalırsa çıkış ve istek sınırı kopyalar arasında
    paylaşılmaz; bekleme süresi dolunca yeniden denenir."""
    import redis

    from app import redis_client
    from app.config import get_settings

    class Server:
        up = False
        attempts = 0

        def ping(self):
            Server.attempts += 1
            if not Server.up:
                raise ConnectionError
            return True

    now = [1000.0]
    monkeypatch.setattr(get_settings(), "redis_url", "redis://redis:6379/0")
    monkeypatch.setattr(redis.Redis, "from_url", lambda *_a, **_k: Server())
    monkeypatch.setattr(redis_client, "_now", lambda: now[0])
    redis_client.reset_redis(None)

    assert redis_client.get_redis() is None
    Server.up = True
    assert redis_client.get_redis() is None and Server.attempts == 1  # her istekte yeniden denenmez
    now[0] += redis_client.RETRY_SECONDS
    assert isinstance(redis_client.get_redis(), Server)
    redis_client.reset_redis(None)


# --- Oturum ---


def test_ip_limit_groups_ipv6_by_64_prefix(client, monkeypatch):
    """Tek abone /64 içinde 2^64 adres kullanabilir: adres değiştirmek giriş sınırını sıfırlamaz."""
    monkeypatch.setattr("app.routers.auth.client_ip", lambda _r: next(ips))
    ips = iter([f"2001:db8:1:2::{i}" for i in range(1, 7)] + ["2001:db8:1:3::1"])
    codes = [_login(client, f"x{i}@example.com").status_code for i in range(7)]
    assert codes == [401] * 5 + [429] + [401]


def test_rate_limit_ip_keeps_ipv4_and_unwraps_mapped():
    from app.routers.auth import rate_limit_ip

    assert rate_limit_ip("203.0.113.7") == "203.0.113.7"
    assert rate_limit_ip("::ffff:203.0.113.7") == "203.0.113.7"
    assert rate_limit_ip("testclient") == "testclient"


def test_logout_with_already_rotated_token_revokes_the_chain(client, db, patient):
    """Çalınan yenileme token'ı saldırganca döndürülmüşse kurbanın çıkışı saldırganın zincirini de kapatır."""
    victim = _login(client, "ayse@example.com").json()
    thief = client.post("/auth/refresh", json={"refresh_token": victim["refresh_token"]}).json()
    r = client.post("/auth/logout", headers={"Authorization": f"Bearer {victim['access_token']}"},
                    json={"refresh_token": victim["refresh_token"]})
    assert r.status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": thief["refresh_token"]}).status_code == 401


def test_concurrent_registration_returns_409(client, db, monkeypatch):
    """Aynı e-postayla eşzamanlı iki kayıt: ikincisi 500 (ve loglarda e-posta) yerine 409 alır."""
    from app.routers import auth

    real = auth.hash_password

    def other_request_wins(password):
        db.add(User(email="yaris@example.com", password_hash="x", full_name="Önce Gelen", role=Role.caregiver))
        db.commit()
        return real(password)

    monkeypatch.setattr(auth, "hash_password", other_request_wins)
    r = client.post("/auth/register", json={
        "email": "yaris@example.com", "password": PW, "full_name": "Sonra Gelen", "role": "caregiver"})
    assert r.status_code == 409
    assert db.scalar(select(func.count()).select_from(User)) == 1


def test_expired_refresh_tokens_are_purged(client, db, patient):
    from app.security import purge_expired_refresh_tokens

    raw = _login(client, "ayse@example.com").json()["refresh_token"]
    expired = db.scalars(select(RefreshToken).order_by(RefreshToken.id)).first()
    expired.expires_at = datetime.now(UTC) - timedelta(days=1)
    db.commit()
    assert purge_expired_refresh_tokens(db) == 1
    # Süresi dolmamış token (tekrar kullanım tespiti için iptal edilmiş olanlar da) kalır
    assert client.post("/auth/refresh", json={"refresh_token": raw}).status_code == 200
    assert purge_expired_refresh_tokens(db) == 0


# --- Bakım veren onayı ---


def test_patient_lists_and_revokes_caregivers(client, patient):
    """Bağ kaldırma ucu kullanıcı kimliği ister; liste olmadan hasta erişimi geri alamıyordu."""
    cg, cg_h = register(client, "yakin@example.com", role="caregiver")
    _, h = patient
    pid = patient[0]["patient_id"]
    assert client.get("/patients/me/caregivers", headers=h).json() == []
    client.post("/patients/me/caregivers", headers=h, json={"caregiver_email": "yakin@example.com"})

    rows = client.get("/patients/me/caregivers", headers=h).json()
    assert rows == [{"user_id": cg["id"], "full_name": "Yakin", "email": "yakin@example.com"}]
    assert client.get(f"/patients/{pid}", headers=cg_h).status_code == 200
    assert client.delete(f"/patients/me/caregivers/{rows[0]['user_id']}", headers=h).status_code == 204
    assert client.get(f"/patients/{pid}", headers=cg_h).status_code == 404


def test_caregiver_list_is_private_to_the_patient(client, patient, clinician):
    _, other = register(client, "ali@example.com")
    register(client, "yakin@example.com", role="caregiver")
    client.post("/patients/me/caregivers", headers=patient[1], json={"caregiver_email": "yakin@example.com"})
    assert client.get("/patients/me/caregivers", headers=other).json() == []
    assert client.get("/patients/me/caregivers", headers=clinician[1]).status_code == 403
