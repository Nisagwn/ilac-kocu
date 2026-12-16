"""Parola hash'i, erişim JWT'si, yenileme token'ı, jti iptal listesi ve rol bazlı okuma kuralı (birim testleri).

Uç nokta düzeyindeki oturum testleri: tests/test_security.py.
"""

from datetime import timedelta

import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.deps import can_read_patient, get_patient_for_read, get_patient_for_write
from app.models import Clinician, Patient, PatientCaregiver, Role, User
from app.redis_client import reset_redis
from app.security import (
    create_access_token,
    decode_token,
    deny_jti,
    hash_password,
    hash_refresh_token,
    is_jti_denied,
    new_refresh_token,
    reset_local_denylist,
    verify_password,
)


@pytest.fixture(autouse=True)
def _clean():
    reset_redis(None)
    reset_local_denylist()
    yield
    reset_redis(None)
    reset_local_denylist()


def test_password_hash_roundtrip():
    h = hash_password("sifre1234")
    assert h != "sifre1234" and h.startswith("$2")
    assert verify_password("sifre1234", h)
    assert not verify_password("yanlis", h)
    assert not verify_password("sifre1234", "bozuk-hash")


def test_access_token_claims():
    tok = create_access_token(7, "clinician")
    p = decode_token(tok)
    assert p["sub"] == "7" and p["role"] == "clinician" and p["typ"] == "access"
    assert len(p["jti"]) == 32
    assert p["exp"] - p["iat"] == 15 * 60


def test_expired_token_fails_to_decode():
    tok = create_access_token(1, "patient", expires_delta=timedelta(seconds=-1))
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(tok)


def test_refresh_token_is_random_and_hashed():
    a, b = new_refresh_token(), new_refresh_token()
    assert a != b and len(a) >= 60
    assert len(hash_refresh_token(a)) == 64 and hash_refresh_token(a) == hash_refresh_token(a)


def test_denylist_local_and_expiry():
    import time

    deny_jti("abc", time.time() + 60)
    assert is_jti_denied("abc")
    deny_jti("old", time.time() - 1)  # süresi dolmuş token listeye girmez
    assert not is_jti_denied("old")
    assert not is_jti_denied("baska")


def test_denylist_written_to_redis():
    import time

    from tests.fake_redis import FakeRedis

    fake = FakeRedis()
    reset_redis(fake)
    deny_jti("xyz", time.time() + 60)
    assert fake.get("jwt:deny:xyz") == "1"


# --- Rol bazlı okuma kuralı (docs/M1/03-veri-gizliligi.md) ---


@pytest.fixture()
def session():
    eng = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng, expire_on_commit=False)()
    yield db
    db.close()
    eng.dispose()


def _user(db, email, role):
    u = User(email=email, password_hash="x", full_name=email, role=role)
    db.add(u)
    db.flush()
    return u


def test_can_read_patient_matrix(session):
    db = session
    pu, other_pu = _user(db, "p@x.test", Role.patient), _user(db, "p2@x.test", Role.patient)
    doc_u, doc2_u = _user(db, "d@x.test", Role.clinician), _user(db, "d2@x.test", Role.clinician)
    cg_u, cg2_u = _user(db, "c@x.test", Role.caregiver), _user(db, "c2@x.test", Role.caregiver)
    doc = Clinician(user_id=doc_u.id, is_verified=True)
    db.add_all([doc, Clinician(user_id=doc2_u.id, is_verified=True)])
    db.flush()
    p = Patient(user_id=pu.id, clinician_id=doc.id)
    p2 = Patient(user_id=other_pu.id)
    db.add_all([p, p2])
    db.flush()
    db.add(PatientCaregiver(patient_id=p.id, caregiver_user_id=cg_u.id))
    db.commit()
    db.expire_all()

    assert can_read_patient(db, pu, p) and not can_read_patient(db, pu, p2)
    assert can_read_patient(db, doc_u, p) and not can_read_patient(db, doc2_u, p)
    assert can_read_patient(db, cg_u, p) and not can_read_patient(db, cg2_u, p)

    from fastapi import HTTPException

    # Yetkisiz okuma ve olmayan hasta aynı yanıtı verir: 404 (varlık sızdırılmaz)
    for user, pid in ((pu, p2.id), (doc2_u, p.id), (cg2_u, p.id), (pu, 9999)):
        with pytest.raises(HTTPException) as e:
            get_patient_for_read(db, user, pid)
        assert e.value.status_code == 404
    # Okuyabilen ama hasta olmayan rol yazamaz: 403
    for user in (doc_u, cg_u):
        with pytest.raises(HTTPException) as e:
            get_patient_for_write(db, user, p.id)
        assert e.value.status_code == 403
    assert get_patient_for_write(db, pu, p.id).id == p.id
