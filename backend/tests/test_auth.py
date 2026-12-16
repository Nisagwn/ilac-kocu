"""Kayıt, giriş ve /auth/me uçları."""

from tests.conftest import register


def test_register_login_me(client, patient):
    user, h = patient
    me = client.get("/auth/me", headers=h).json()
    assert me["role"] == "patient" and me["patient_id"] == user["patient_id"]


def test_v1_prefix_and_openapi(client, patient):
    _, h = patient
    assert client.get("/v1/auth/me", headers=h).status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/v1/auth/login" in paths and "/auth/login" not in paths


def test_clinician_and_caregiver_registration(client):
    rejected = client.post("/auth/register", json={
        "email": "dr@example.com", "password": "sifre1234", "full_name": "Dr Test", "role": "clinician",
    })
    assert rejected.status_code == 422
    cg, _ = register(client, "yakin@example.com", role="caregiver")
    assert cg["clinician_id"] is None and cg["patient_id"] is None


def test_patient_requires_consent(client):
    r = client.post("/auth/register", json={"email": "x@example.com", "password": "sifre1234",
                                            "full_name": "Xx", "role": "patient", "consent": False})
    assert r.status_code == 422


def test_short_password_rejected(client):
    r = client.post("/auth/register", json={"email": "x@example.com", "password": "kisa",
                                            "full_name": "Xx", "role": "caregiver"})
    assert r.status_code == 422


def test_duplicate_email(client, patient):
    r = client.post("/auth/register", json={"email": "AYSE@example.com", "password": "sifre1234",
                                            "full_name": "Ayşe", "consent": True})
    assert r.status_code == 409


def test_wrong_password_and_no_token(client, patient):
    assert client.post("/auth/login", data={"username": "ayse@example.com", "password": "yanlis123"}).status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer bozuk"}).status_code == 401


def test_me_with_seed_style_local_email(client, db, monkeypatch):
    """Seed hesapları (@demo.local) EmailStr'ın reddettiği bir alan adı kullanır; /auth/me 500 vermemeli."""
    from app.config import get_settings
    from app.models import Role, User
    from app.security import create_access_token, hash_password

    monkeypatch.setattr(get_settings(), "demo_mode", True)
    u = User(email="hasta@demo.local", password_hash=hash_password("demo12345"), full_name="Demo", role=Role.caregiver)
    db.add(u)
    db.commit()
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {create_access_token(u.id, u.role.value)}"})
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "hasta@demo.local"
