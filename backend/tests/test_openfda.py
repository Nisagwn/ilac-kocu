"""openFDA etiket istemcisi: ayrıştırma, TR ad -> etken madde çözümü, önbellek (Redis/süreç içi), devre kesici
ve /drugs/label ucu (ağ yok; httpx.MockTransport). Gerçek yanıt biçimleri: tests/test_openfda_fixtures.py."""

import json

import httpx
import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.models import EducationContent, PatientCaregiver
from app.redis_client import reset_redis
from app.routers import drugs
from app.services import circuit_breaker as cb
from app.services import openfda
from tests.conftest import register
from tests.fake_redis import FakeRedis


@pytest.fixture(autouse=True)
def _clear_label_cache():
    openfda.label_cache.clear()
    yield
    openfda.label_cache.clear()


FAKE_LABEL = {"results": [{
    "set_id": "abc",
    "openfda": {"brand_name": ["GLUCOPHAGE"], "generic_name": ["METFORMIN HYDROCHLORIDE"],
                "substance_name": ["METFORMIN HYDROCHLORIDE"]},
    "indications_and_usage": ["Metformin is indicated as an adjunct to diet and exercise..."],
    "warnings_and_cautions": ["Lactic acidosis..."],
    "drug_interactions": ["Carbonic anhydrase inhibitors..."],
}]}


def test_openfda_parse_with_mock_transport():
    def handler(request: httpx.Request):
        assert 'openfda.generic_name:"metformin"' in request.url.params["search"]
        return httpx.Response(200, json=FAKE_LABEL)

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        data = openfda.fetch_label("Glifor", client=c)
    assert data["resolved_generic"] == "metformin"
    assert data["active_ingredients"] == ["METFORMIN HYDROCHLORIDE"]
    assert data["drug_interactions"].startswith("Carbonic")


def test_openfda_not_found():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404, json={}))) as c:
        with pytest.raises(openfda.DrugLabelNotFound):
            openfda.fetch_label("bilinmeyenilac", client=c)


def test_drug_label_endpoint(client, patient, monkeypatch):
    _, h = patient
    drugs._cache.clear()
    monkeypatch.setattr(openfda, "fetch_label", lambda name: {"resolved_generic": "metformin", "query": name})
    r = client.get("/drugs/label?name=Glifor", headers=h)
    assert r.status_code == 200 and r.json()["resolved_generic"] == "metformin"
    assert client.get("/drugs/label?name=Glifor").status_code == 401


def test_combination_label_query_uses_and():
    seen = {}

    def handler(request: httpx.Request):
        seen["search"] = request.url.params["search"]
        return httpx.Response(200, json={"results": [{"openfda": {"generic_name": ["SITAGLIPTIN AND METFORMIN"]},
                                                      "indications_and_usage": ["x"]}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        data = openfda.fetch_label("Janumet", client=c)
    assert seen["search"] == 'openfda.generic_name:"metformin" AND openfda.generic_name:"sitagliptin"'
    assert data["resolved_generic"] == "metformin + sitagliptin"


LABEL = openfda.parse_label("Glifor", "metformin", {
    "set_id": "abc",
    "openfda": {"generic_name": ["METFORMIN HYDROCHLORIDE"], "substance_name": ["METFORMIN HYDROCHLORIDE"]},
    "indications_and_usage": ["Metformin is indicated as an adjunct to diet and exercise..."],
    "warnings": ["Lactic acidosis..."],
})


def test_label_available_to_all_roles(client, patient, db, monkeypatch):
    """Etiket hasta ve bakım verene açıktır; M4'ten itibaren eğitim içeriğine (RAG) tek kayıt olarak eklenir."""
    user, h = patient
    cg, hg = register(client, "yakin@example.com", role="caregiver")
    db.add(PatientCaregiver(patient_id=user["patient_id"], caregiver_user_id=cg["id"]))
    db.commit()
    monkeypatch.setattr(openfda, "fetch_label", lambda name: LABEL)
    for headers in (h, hg):
        r = client.get("/v1/drugs/label?name=Glifor", headers=headers)
        assert r.status_code == 200 and r.json()["resolved_generic"] == "metformin"
        assert r.json()["source_name"].startswith("openFDA")
    assert db.scalar(select(func.count()).select_from(EducationContent)) == 1  # iki istek, tek kayıt


def test_label_endpoint_maps_errors(client, patient, monkeypatch):
    _, h = patient

    def not_found(name):
        raise openfda.DrugLabelNotFound(name)

    monkeypatch.setattr(openfda, "fetch_label", not_found)
    assert client.get("/v1/drugs/label?name=bilinmeyen", headers=h).status_code == 404

    def down(name):
        raise openfda.OpenFDAUnavailable("HTTP 503")

    monkeypatch.setattr(openfda, "fetch_label", down)
    assert client.get("/v1/drugs/label?name=Glifor", headers=h).status_code == 503
    assert client.get("/v1/drugs/label?name=x", headers=h).status_code == 422  # en az 2 karakter


# ---------------- önbellek ----------------
def test_openfda_label_cache_uses_shared_redis(monkeypatch):
    fake_redis = FakeRedis()
    reset_redis(fake_redis)
    openfda.label_cache.clear()
    calls = []
    monkeypatch.setattr(openfda, "fetch_label", lambda name: calls.append(name) or {"resolved_generic": "metformin",
                                                                                    "indications": "ş"})
    try:
        assert openfda.get_label_cached("Glifor")["resolved_generic"] == "metformin"
        assert openfda.get_label_cached("glucophage")["indications"] == "ş"
        assert calls == ["Glifor"]
        assert json.loads(fake_redis.strings["openfda:label:metformin"])["indications"] == "ş"
        assert openfda.label_cache._memory == {}
    finally:
        openfda.label_cache.clear()
        reset_redis(None)


# ---------------- openFDA devre kesici ----------------
def test_openfda_circuit_returns_stale_label_then_unavailable(monkeypatch):
    openfda.label_cache.clear()
    calls = []

    def flaky(name):
        calls.append(name)
        if len(calls) == 1:
            return {"resolved_generic": "metformin", "indications": "ilk"}
        raise openfda.OpenFDAUnavailable("HTTP 503")

    monkeypatch.setattr(openfda, "fetch_label", flaky)
    try:
        assert openfda.get_label_cached("Glifor")["indications"] == "ilk"
        # taze önbellek boşaltılsa da son etiket korunur (Redis'te ayrı, daha uzun TTL'li anahtar)
        fake = FakeRedis()
        reset_redis(fake)
        openfda.label_cache._memory.clear()  # yalnız Redis'teki son etiket kalsın
        fake.setex("openfda:label:last:metformin", 1, json.dumps({"indications": "son"}))
        n = get_settings().circuit_breaker_failure_threshold
        for _ in range(n):
            assert openfda.get_label_cached("Glifor")["indications"] == "son"
        assert cb.get_breaker(openfda.OPENFDA_BREAKER).state == cb.OPEN
        before = len(calls)
        assert openfda.get_label_cached("Glifor")["indications"] == "son"
        assert len(calls) == before  # devre açık: istek atılmadı
        fake.delete("openfda:label:last:metformin")
        with pytest.raises(openfda.OpenFDAUnavailable):
            openfda.get_label_cached("Glifor")
    finally:
        reset_redis(None)
        openfda.label_cache.clear()


def test_openfda_not_found_does_not_open_circuit(monkeypatch):
    openfda.label_cache.clear()

    def not_found(name):
        raise openfda.DrugLabelNotFound(name)

    monkeypatch.setattr(openfda, "fetch_label", not_found)
    for _ in range(10):
        with pytest.raises(openfda.DrugLabelNotFound):
            openfda.get_label_cached("Glifor")
    assert cb.get_breaker(openfda.OPENFDA_BREAKER).state == cb.CLOSED


def test_fetch_label_http_error_maps_to_unavailable():
    transport = httpx.MockTransport(lambda req: httpx.Response(503))
    with httpx.Client(transport=transport) as c, pytest.raises(openfda.OpenFDAUnavailable):
        openfda.fetch_label("Glifor", client=c)
