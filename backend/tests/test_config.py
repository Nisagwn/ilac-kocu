"""Ayarlar ve veritabanı oturumu iskeleti."""

from sqlalchemy import text

from app.config import Settings, get_settings
from app.db import get_db


def test_defaults_are_safe_for_m2():
    s = Settings(_env_file=None)
    assert s.timezone == "Europe/Istanbul"
    assert s.jwt_expire_minutes == 15  # erişim token'ı kısa ömürlü
    assert s.rate_limit_read_per_minute > s.rate_limit_write_per_minute
    assert s.threadpool_tokens > 15  # DB havuzundan (5+10) büyük


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "5")
    monkeypatch.setenv("TRUSTED_PROXIES", '["10.0.0.0/8"]')
    s = Settings(_env_file=None)
    assert s.jwt_expire_minutes == 5
    assert s.trusted_proxies == ["10.0.0.0/8"]


def test_tests_use_sqlite_and_no_redis():
    s = get_settings()
    assert s.database_url == "sqlite://"
    assert not s.redis_url


def test_get_db_yields_and_closes_session():
    gen = get_db()
    db = next(gen)
    assert db.execute(text("SELECT 1")).scalar() == 1
    gen.close()
