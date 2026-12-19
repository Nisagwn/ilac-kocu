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
