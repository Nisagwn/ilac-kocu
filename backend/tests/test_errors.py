"""Bozuk girdi 500 üretmemeli ve 422 yanıtı gönderilen değeri geri yansıtmamalı."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def raw_client(client):
    """Sunucu istisnasını fırlatmak yerine gerçek HTTP durumunu döndürür."""
    return TestClient(app, raise_server_exceptions=False)


def test_validation_error_does_not_echo_password(raw_client):
    r = raw_client.post("/auth/register", json={"email": "a@example.com", "password": "gizli12", "full_name": "Ad"})
    assert r.status_code == 422 and "gizli12" not in r.text
    assert all(set(e) == {"type", "loc", "msg"} for e in r.json()["detail"])


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_measurement_is_rejected(raw_client, patient, value):
    user, h = patient
    r = raw_client.post(f"/patients/{user['patient_id']}/measurements", headers={**h, "Content-Type": "application/json"},
                        content=f'{{"type":"glucose_fasting","value":{value}}}')
    assert r.status_code == 422


def test_lone_surrogate_is_rejected(raw_client, patient):
    _, h = patient
    r = raw_client.post("/coach/chat", headers={**h, "Content-Type": "application/json"},
                        content='{"message":"merhaba \\ud800"}')
    assert r.status_code == 422


def test_database_data_error_is_client_error(raw_client, patient, monkeypatch):
    """PostgreSQL NUL karakterini reddeder (SQLite etmez): sürücü hatası 500 yerine 422 olur."""
    from sqlalchemy.exc import DataError

    from app.routers import coach

    def fail(*_, **__):
        raise DataError("INSERT", {}, ValueError("NUL"))

    monkeypatch.setattr(coach, "handle_message", fail)
    r = raw_client.post("/coach/chat", headers=patient[1], json={"message": "merhaba\x00"})
    assert r.status_code == 422 and "INSERT" not in r.text
