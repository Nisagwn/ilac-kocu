import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-32b")
os.environ.setdefault("REMINDERS_ENABLED", "false")
# Testlerdeki sahte push servisi (push.example.com) gerçek servislerin yanında izinli
os.environ.setdefault("PUSH_ALLOWED_HOSTS",
                      '["push.example.com","fcm.googleapis.com","push.services.mozilla.com",'
                      '"push.apple.com","notify.windows.com"]')  # arka plan zamanlayıcısı testlerde çalışmaz
# Testler asla gerçek LLM'e gitmez: .env'de anahtar olsa bile kural tabanlı koç kullanılır
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""
os.environ["COACH_PROVIDER"] = "rule"
os.environ["REDIS_URL"] = ""  # testler Redis olmadan (süreç içi yedeklerle) koşar
# Kullanıcı başına genel istek sınırı testlerde kapalı; tests/test_platform.py kendi içinde açar
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ.setdefault("COACH_JOB_BACKOFF_SECONDS", "0")  # yeniden denemeler testlerde beklemez

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Clinician, Role, User
from app.security import hash_password

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _isolate_shared_state():
    """İstek sınırı sayaçları ve Redis istemcisi testler arasında taşınmaz."""
    from app.redis_client import reset_redis
    from app.services.circuit_breaker import reset_breakers
    from app.services.ratelimit import reset_local_limits

    reset_local_limits()
    reset_redis(None)
    reset_breakers()
    yield
    reset_local_limits()
    reset_breakers()


@pytest.fixture()
def db():
    Base.metadata.create_all(engine)
    session = TestingSession()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client, email, role="patient", **extra):
    body = {"email": email, "password": "sifre1234", "full_name": email.split("@")[0].title(), "role": role}
    if role == "patient":
        body.update(consent=True, has_diabetes=True)
    body.update(extra)
    r = client.post("/auth/register", json=body)
    assert r.status_code == 201, r.text
    tok = client.post("/auth/login", data={"username": email, "password": "sifre1234"}).json()["access_token"]
    return r.json(), {"Authorization": f"Bearer {tok}"}


@pytest.fixture()
def patient(client):
    return register(client, "ayse@example.com")


def backdate_schedules(db, patient_id: int, days: int = 3) -> None:
    """İlaç planını birkaç gün öncesinden başlatır: uyum hesabı günün saatinden bağımsız olsun
    (aksi halde 00:00–08:00 arasında bugünün 08:00 dozu henüz planlanmış sayılmaz)."""
    from datetime import timedelta

    from app.models import Medication, MedicationSchedule
    from app.routers.doses import local_today

    for s in db.query(MedicationSchedule).join(Medication).filter(Medication.patient_id == patient_id):
        s.start_date = local_today() - timedelta(days=days)
    db.commit()


def make_clinician(client, db, email, full_name):
    """Doğrulanmış hekim hesabı açar ve giriş yapar. Hekimler herkese açık kayıtla değil, güvenilir yoldan
    (app/scripts/provision_clinician.py) oluşturulur; testler de aynı modeli kullanır."""
    user = User(email=email, password_hash=hash_password("sifre1234"), full_name=full_name, role=Role.clinician)
    db.add(user)
    db.flush()
    doctor = Clinician(user_id=user.id, title="Uzm. Dr.", is_verified=True)
    db.add(doctor)
    db.commit()
    response = client.post("/auth/login", data={"username": email, "password": "sifre1234"})
    assert response.status_code == 200, response.text
    user_out = {"id": user.id, "email": email, "full_name": user.full_name, "role": "clinician",
                "clinician_id": doctor.id, "patient_id": None}
    return user_out, {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def clinician(client, db):
    return make_clinician(client, db, "dr.mehmet@example.com", "Dr. Mehmet")


def pytest_collection_modifyitems(config, items):
    """Gerçek openFDA'ya istek atan testler yalnızca `-m openfda_live` ile seçildiğinde koşar.

    Normal CI (`pytest -q -m "not postgres"`) ve yerel koşular ağa çıkmaz; haftalık izleme:
    .github/workflows/openfda-smoke.yml."""
    if "openfda_live" in (config.getoption("markexpr") or ""):
        return
    skip = pytest.mark.skip(reason="canlı openFDA testi: `pytest -m openfda_live` ile çalıştırın")
    for item in items:
        if "openfda_live" in item.keywords:
            item.add_marker(skip)
