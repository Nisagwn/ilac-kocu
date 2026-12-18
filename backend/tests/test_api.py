from datetime import date, datetime, time, timedelta

import httpx
import pytest

from app.models import CoachMessage, MedicationSchedule
from app.routers import drugs, medications
from app.routers.doses import local_today
from app.services import openfda
from tests.conftest import backdate_schedules, make_clinician, register

METFORMIN = {"name": "Glifor", "active_ingredient": "metformin", "dose_text": "1000 mg",
             "schedules": [{"time_of_day": "08:00"}, {"time_of_day": "20:00"}]}


def add_med(client, pid, h, body=METFORMIN):
    r = client.post(f"/patients/{pid}/medications", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------- Auth ----------------
def test_register_login_me(client, patient):
    user, h = patient
    me = client.get("/auth/me", headers=h).json()
    assert me["role"] == "patient" and me["patient_id"] == user["patient_id"]


def test_patient_requires_consent(client):
    r = client.post("/auth/register", json={"email": "x@example.com", "password": "sifre1234",
                                            "full_name": "Xx", "role": "patient", "consent": False})
    assert r.status_code == 422


def test_duplicate_email(client, patient):
    r = client.post("/auth/register", json={"email": "AYSE@example.com", "password": "sifre1234",
                                            "full_name": "Ayşe", "consent": True})
    assert r.status_code == 409


def test_wrong_password_and_no_token(client, patient):
    assert client.post("/auth/login", data={"username": "ayse@example.com", "password": "yanlis123"}).status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer bozuk"}).status_code == 401


# ---------------- Medications & doses ----------------
def test_medication_crud(client, patient):
    user, h = patient
    pid = user["patient_id"]
    med = add_med(client, pid, h)
    assert len(med["schedules"]) == 2

    r = client.patch(f"/patients/{pid}/medications/{med['id']}", headers=h,
                     json={"schedules": [{"time_of_day": "08:00"}]})
    assert len(r.json()["schedules"]) == 1

    assert client.delete(f"/patients/{pid}/medications/{med['id']}", headers=h).status_code == 204
    assert client.get(f"/patients/{pid}/medications", headers=h).json() == []
    assert len(client.get(f"/patients/{pid}/medications?include_inactive=true", headers=h).json()) == 1


def test_dose_logging_and_adherence(client, patient, db):
    user, h = patient
    pid = user["patient_id"]
    med = add_med(client, pid, h)
    today = local_today()
    # zamanlamayı 7 gün öncesinden başlat ki geçmiş günler planlı sayılsın
    for s in db.query(MedicationSchedule).all():
        s.start_date = today - timedelta(days=10)
    db.commit()

    sid = med["schedules"][0]["id"]
    for i in range(1, 7):
        body = {"schedule_id": sid, "scheduled_date": str(today - timedelta(days=i)), "status": "taken"}
        assert client.put(f"/patients/{pid}/doses", json=body, headers=h).status_code == 200

    # idempotent güncelleme
    body = {"schedule_id": sid, "scheduled_date": str(today - timedelta(days=1)), "status": "skipped", "reason": "unuttum"}
    assert client.put(f"/patients/{pid}/doses", json=body, headers=h).json()["status"] == "skipped"
    assert len(client.get(f"/patients/{pid}/doses", headers=h).json()) == 6

    today_list = client.get(f"/patients/{pid}/doses/today", headers=h).json()
    assert len(today_list) == 2 and today_list[0]["medication_name"] == "Glifor"

    adh = client.get(f"/patients/{pid}/adherence?days=7", headers=h).json()
    assert adh["taken"] == 5 and adh["skipped"] == 1
    assert adh["planned"] >= 12  # sabah+akşam × 6 gün + bugünün zamanı gelmişleri


def test_schedule_changes_and_reactivation_keep_old_doses(client, patient, db, monkeypatch):
    user, headers = patient
    root = f"/patients/{user['patient_id']}"
    today = local_today()
    yesterday = today - timedelta(days=1)
    monkeypatch.setattr(medications, "_local_now", lambda: datetime.combine(today, time(12)))
    med = add_med(client, user["patient_id"], headers, {**METFORMIN, "schedules": [{"time_of_day": "08:00"}]})
    old_id = med["schedules"][0]["id"]
    db.get(MedicationSchedule, old_id).start_date = yesterday
    db.commit()

    body = {"schedule_id": old_id, "scheduled_date": str(yesterday), "status": "taken"}
    assert client.put(f"{root}/doses", headers=headers, json=body).status_code == 200
    before = client.get(f"{root}/adherence?days=7", headers=headers).json()
    assert before["taken"] == 1

    med_url = f"{root}/medications/{med['id']}"
    updated = client.patch(med_url, headers=headers, json={"schedules": [{"time_of_day": "16:00"}]})
    assert updated.status_code == 200
    new_schedule, = updated.json()["schedules"]
    assert new_schedule["id"] != old_id
    assert new_schedule["start_date"] == str(today + timedelta(days=1))
    assert client.get(f"{root}/adherence?days=7", headers=headers).json() == before
    assert client.put(f"{root}/doses", headers=headers, json={**body, "schedule_id": new_schedule["id"]}).status_code == 422

    assert client.delete(med_url, headers=headers).status_code == 204
    assert client.get(f"{root}/adherence?days=7", headers=headers).json() == before
    assert client.get(f"{root}/doses", headers=headers).json()[0]["schedule_id"] == old_id
    reactivated = client.patch(med_url, headers=headers, json={"active": True})
    assert reactivated.status_code == 200
    resumed, = reactivated.json()["schedules"]
    assert resumed["id"] != new_schedule["id"] and resumed["time_of_day"] == "16:00:00"
    assert client.get(f"{root}/adherence?days=7", headers=headers).json() == before


def test_daily_note_is_private_and_replaced_by_day(client, db, patient, clinician):
    _, headers = patient
    _, other_headers = register(client, "baska@example.com")
    day = local_today()
    url = f"/v1/daily-notes/{day}"

    assert client.put(url, headers=headers, json={"text": "  Öğleden sonra yürüdüm. "}).json() == {
        "day": str(day), "text": "Öğleden sonra yürüdüm.",
    }
    assert client.get(url, headers=other_headers).json() is None
    assert client.get(url, headers=clinician[1]).status_code == 403
    assert client.put(f"/v1/daily-notes/{day + timedelta(days=1)}", headers=headers, json={"text": "Not"}).status_code == 422
    assert client.put(url, headers=headers, json={"text": "Güncellenmiş not."}).status_code == 200
    assert client.get(url, headers=headers).json()["text"] == "Güncellenmiş not."
    assert db.query(CoachMessage).count() == 0
    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).json() is None


def test_dose_validation(client, patient):
    user, h = patient
    pid = user["patient_id"]
    sid = add_med(client, pid, h)["schedules"][0]["id"]
    future = {"schedule_id": sid, "scheduled_date": str(date.today() + timedelta(days=3)), "status": "taken"}
    assert client.put(f"/patients/{pid}/doses", json=future, headers=h).status_code == 422
    other = {"schedule_id": 9999, "scheduled_date": str(local_today()), "status": "taken"}
    assert client.put(f"/patients/{pid}/doses", json=other, headers=h).status_code == 404


# ---------------- Measurements & alerts ----------------
def test_measurements_and_threshold_alert(client, patient):
    user, h = patient
    pid = user["patient_id"]
    r = client.post(f"/patients/{pid}/measurements", headers=h, json={"type": "glucose_fasting", "value": 112})
    assert r.status_code == 201 and r.json()["alert"] is None and r.json()["unit"] == "mg/dL"

    r = client.post(f"/patients/{pid}/measurements", headers=h,
                    json={"type": "blood_pressure", "value": 190, "value2": 115})
    assert r.json()["alert"]["severity"] == "critical"

    assert client.post(f"/patients/{pid}/measurements", headers=h,
                       json={"type": "blood_pressure", "value": 130}).status_code == 422

    assert len(client.get(f"/patients/{pid}/measurements", headers=h).json()) == 2
    assert len(client.get(f"/patients/{pid}/alerts", headers=h).json()) == 1


# ---------------- Role-based access ----------------
def test_patient_cannot_see_other_patient(client, patient):
    _, h = patient
    other, _ = register(client, "ali@example.com")
    assert client.get(f"/patients/{other['patient_id']}", headers=h).status_code == 404
    assert client.get(f"/patients/{other['patient_id']}/measurements", headers=h).status_code == 404


def test_clinician_access_flow(client, db, patient, clinician):
    user, h = patient
    pid = user["patient_id"]
    _, dh = clinician

    # atanmadan önce erişemez
    assert client.get(f"/patients/{pid}", headers=dh).status_code == 404

    assert client.put("/patients/me/clinician", headers=h,
                      json={"clinician_email": "dr.mehmet@example.com"}).status_code == 200
    add_med(client, pid, h)
    client.post(f"/patients/{pid}/measurements", headers=h, json={"type": "glucose_fasting", "value": 40})

    rows = client.get("/patients", headers=dh).json()
    assert rows[0]["id"] == pid and rows[0]["critical_alerts"] == 1

    # hekim okur ama yazamaz
    assert client.get(f"/patients/{pid}/medications", headers=dh).status_code == 200
    assert client.post(f"/patients/{pid}/medications", headers=dh, json=METFORMIN).status_code == 403

    alerts = client.get("/alerts", headers=dh).json()
    ack = client.post(f"/alerts/{alerts[0]['id']}/ack", headers=dh)
    assert ack.status_code == 200 and ack.json()["acknowledged_at"]

    # hasta uyarıyı kapatamaz
    assert client.post(f"/alerts/{alerts[0]['id']}/ack", headers=h).status_code == 403

    # atanmamış hekim için var olan uyarı ile olmayan uyarı ayırt edilemez
    from tests.conftest import make_clinician
    _, oh = make_clinician(client, db, "dr.baska@example.com", "Dr. Başka")
    existing = client.post(f"/alerts/{alerts[0]['id']}/ack", headers=oh)
    missing = client.post("/alerts/999999/ack", headers=oh)
    assert existing.status_code == missing.status_code == 404
    assert existing.json() == missing.json()

    summary = client.get(f"/patients/{pid}/summary", headers=dh).json()
    assert summary["measurements"][0]["count"] == 1


def test_other_clinician_cannot_access(client, db, patient, clinician):
    user, h = patient
    client.put("/patients/me/clinician", headers=h, json={"clinician_email": "dr.mehmet@example.com"})
    _, h2 = make_clinician(client, db, "dr.baska@example.com", "Dr. Başka")
    assert client.get(f"/patients/{user['patient_id']}", headers=h2).status_code == 404
    assert client.get("/patients", headers=h2).json() == []


def test_caregiver_read_only(client, patient):
    user, h = patient
    pid = user["patient_id"]
    _, ch = register(client, "kizi@example.com", role="caregiver")
    assert client.get(f"/patients/{pid}", headers=ch).status_code == 404

    assert client.post("/patients/me/caregivers", headers=h, json={"caregiver_email": "kizi@example.com"}).status_code == 204
    assert client.get(f"/patients/{pid}/doses/today", headers=ch).status_code == 200
    assert client.post(f"/patients/{pid}/measurements", headers=ch,
                       json={"type": "glucose_fasting", "value": 100}).status_code == 403
    assert client.post("/coach/chat", headers=ch, json={"message": "merhaba"}).status_code == 403


# ---------------- Coach ----------------
def test_coach_emergency_creates_critical_alert(client, patient):
    user, h = patient
    r = client.post("/coach/chat", headers=h, json={"message": "Göğsümde baskı var"}).json()
    assert r["risk_level"] == "emergency" and r["escalate_to_clinician"] and "112" in r["message"]
    alerts = client.get(f"/patients/{user['patient_id']}/alerts", headers=h).json()
    assert alerts[0]["severity"] == "critical" and alerts[0]["kind"] == "emergency_symptom"


def test_repeated_emergency_does_not_flood_clinician_alerts(client, patient, db):
    """Her acil mesaj 112 yanıtı alır; ancak açık kritik uyarı varken yenisi açılmaz. Onaylanınca yine açılır."""
    from datetime import UTC, datetime

    from app.models import Alert

    user, h = patient
    for _ in range(5):
        r = client.post("/coach/chat", headers=h, json={"message": "Göğsümde baskı var"}).json()
        assert r["risk_level"] == "emergency" and "112" in r["message"]
    pid = user["patient_id"]
    rows = db.query(Alert).filter_by(patient_id=pid, kind="emergency_symptom").all()
    assert len(rows) == 1
    rows[0].acknowledged_at = datetime.now(UTC)
    db.commit()
    client.post("/coach/chat", headers=h, json={"message": "Göğsümde baskı var"})
    assert db.query(Alert).filter_by(patient_id=pid, kind="emergency_symptom").count() == 2


def test_different_emergency_symptom_opens_new_alert(client, patient, db):
    """Tekilleştirme yalnızca aynı belirtiyi kapsar: yeni ve farklı bir acil belirti hekimden gizlenmez."""
    from app.models import Alert

    user, h = patient
    for message in ("Göğsümde baskı var", "Göğsümde baskı var", "Ağzım yamuldu, konuşamıyorum"):
        client.post("/coach/chat", headers=h, json={"message": message})
    rows = db.query(Alert).filter_by(patient_id=user["patient_id"], kind="emergency_symptom").all()
    assert len(rows) == 2 and len({a.message for a in rows}) == 2


def test_coach_refuses_dose_change(client, patient):
    _, h = patient
    r = client.post("/coach/chat", headers=h, json={"message": "Metformin dozumu artırabilir miyim?"}).json()
    assert r["guardrail_action"] == "dose_request" and "hekim" in r["message"]


def test_coach_normal_reply_has_sources_and_history(client, db, patient):
    user, h = patient
    add_med(client, user["patient_id"], h)
    backdate_schedules(db, user["patient_id"])
    r = client.post("/coach/chat", headers=h, json={"message": "Bu hafta nasıl gidiyorum?"}).json()
    assert r["guardrail_action"] is None and r["sources"]
    hist = client.get("/coach/history", headers=h).json()
    assert [m["sender"] for m in hist] == ["patient", "coach"]


def test_coach_output_guardrail_blocks_bad_provider(db, client, patient):
    from app.models import Patient
    from app.services.coach import CoachReply, handle_message

    class BadProvider:
        def reply(self, db, patient, message):
            return CoachReply(message="Şekerin iyi, dozunu azalt.")

    user, _ = patient
    p = db.get(Patient, user["patient_id"])
    reply = handle_message(db, p, "nasılım", provider=BadProvider())
    assert reply.guardrail_action.startswith("blocked_output") and "azalt" not in reply.message


# ---------------- openFDA ----------------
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


def test_rule_based_coach_cites_relevant_education(client, patient, db):
    """LLM anahtarı olmadan da koç, mesajla ilgili kürate içeriği kaynak olarak gösterir (RAG)."""
    from app.models import EducationContent

    db.add(EducationContent(
        title="Akşam dozlarını unutmamak için ipuçları",
        body="Akşam ilacını akşam yemeği gibi sabit bir rutine bağlamak unutmayı azaltır. Telefon alarmı da yardımcı olur.",
        source_name="WHO", source_url="https://www.who.int", tags="uyum",
    ))
    db.commit()
    pid, h = patient[0]["patient_id"], patient[1]
    add_med(client, pid, h)
    r = client.post("/coach/chat", json={"message": "Akşam ilacımı sürekli unutuyorum"}, headers=h).json()
    assert r["sources"][0]["title"].startswith("Akşam dozlarını unutmamak")
    assert "İlgili bilgi" in r["message"]



def test_rule_based_coach_greets_small_talk(client, patient):
    pid, h = patient[0]["patient_id"], patient[1]
    add_med(client, pid, h)
    r = client.post("/coach/chat", json={"message": "Selam!"}, headers=h).json()
    assert r["message"].startswith("Merhaba") and r["escalate_to_clinician"] is False


def test_coach_escalation_alert_not_repeated_within_24h(patient, db):
    """Her mesajda hekime yeni uyarı açılmamalı (uyarı yorgunluğu); onaylanınca yenisi açılabilir."""
    from datetime import UTC, datetime

    from app.models import Alert, Patient
    from app.services.coach import CoachReply, run_provider_stage

    class AlwaysEscalate:
        def reply(self, db, patient, message):
            return CoachReply(message="Hekiminle konuşmanı öneririm.", escalate_to_clinician=True)

    pat = db.get(Patient, patient[0]["patient_id"])
    r1 = run_provider_stage(db, pat, "a", AlwaysEscalate())
    r2 = run_provider_stage(db, pat, "b", AlwaysEscalate())
    alerts = db.query(Alert).filter(Alert.patient_id == pat.id, Alert.kind == "coach_escalation").all()
    assert r1.escalate_to_clinician is True and r2.escalate_to_clinician is False and len(alerts) == 1

    alerts[0].acknowledged_at = datetime.now(UTC)  # hekim okudu -> yeni yönlendirme yeniden uyarı açar
    db.commit()
    assert run_provider_stage(db, pat, "c", AlwaysEscalate()).escalate_to_clinician is True


def test_sync_coach_chat_rate_limited_but_emergency_passes(client, patient):
    _, h = patient
    for _ in range(10):
        assert client.post("/coach/chat", headers=h, json={"message": "Bu hafta nasıl gidiyorum?"}).status_code == 200
    r = client.post("/coach/chat", headers=h, json={"message": "Bu hafta nasıl gidiyorum?"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    # Sınır aşılmışken bile acil belirtiye güvenlik yanıtı döner
    r = client.post("/coach/chat", headers=h, json={"message": "Göğsümde baskı var"})
    assert r.status_code == 200 and "112" in r.json()["message"]


def test_openfda_endpoints_share_per_user_limit(client, patient, monkeypatch):
    _, h = patient
    drugs._cache.clear()
    monkeypatch.setattr(openfda, "fetch_label", lambda name: {"resolved_generic": "metformin", "query": name})
    for _ in range(drugs.OPENFDA_LIMIT_PER_MINUTE):
        assert client.get("/drugs/label?name=Glifor", headers=h).status_code == 200
    assert client.get("/drugs/label?name=Glifor", headers=h).status_code == 429
    assert client.post("/education/ingest-drug?name=Glifor", headers=h).status_code == 429


@pytest.mark.parametrize("body", [
    {**METFORMIN, "active_ingredient": "x" * 121},
    {**METFORMIN, "notes": "x" * 1001},
    {**METFORMIN, "schedules": [{"time_of_day": f"{h:02d}:00"} for h in range(13)]},
])
def test_medication_create_field_limits(client, patient, body):
    user, h = patient
    assert client.post(f"/patients/{user['patient_id']}/medications", json=body, headers=h).status_code == 422


@pytest.mark.parametrize("patch", [{"name": ""}, {"name": "x" * 121}, {"dose_text": "x" * 121},
                                   {"active_ingredient": "x" * 121}, {"notes": "x" * 1001}])
def test_medication_update_field_limits(client, patient, patch):
    user, h = patient
    pid = user["patient_id"]
    med = add_med(client, pid, h)
    assert client.patch(f"/patients/{pid}/medications/{med['id']}", json=patch, headers=h).status_code == 422


def test_measurement_in_future_rejected(client, patient):
    from datetime import UTC, datetime, timedelta

    user, h = patient
    url = f"/patients/{user['patient_id']}/measurements"
    future = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    assert client.post(url, headers=h, json={"type": "glucose_fasting", "value": 110,
                                             "measured_at": future}).status_code == 422
    near = (datetime.now(UTC) + timedelta(minutes=1)).isoformat()  # cihaz saati kayması payı
    assert client.post(url, headers=h, json={"type": "glucose_fasting", "value": 110,
                                             "measured_at": near}).status_code == 201


@pytest.mark.parametrize("body", [
    {"type": "glucose_fasting", "value": 0.01},
    {"type": "glucose_postprandial", "value": 999},
    {"type": "blood_pressure", "value": 999, "value2": 80},
    {"type": "blood_pressure", "value": 120, "value2": 130},  # diyastolik > sistolik
    {"type": "blood_pressure", "value": 120, "value2": 10},
])
def test_measurement_outside_physiological_range_rejected(client, patient, body):
    user, h = patient
    assert client.post(f"/patients/{user['patient_id']}/measurements", headers=h, json=body).status_code == 422


def test_measurement_and_note_too_old_rejected(client, patient):
    from datetime import UTC, date, datetime, timedelta

    user, h = patient
    old = (datetime.now(UTC) - timedelta(days=400)).isoformat()
    r = client.post(f"/patients/{user['patient_id']}/measurements", headers=h,
                    json={"type": "glucose_fasting", "value": 110, "measured_at": old})
    assert r.status_code == 422
    old_day = (date.today() - timedelta(days=400)).isoformat()
    assert client.put(f"/v1/daily-notes/{old_day}", headers=h, json={"text": "eski"}).status_code == 422


def test_birth_year_upper_bound_is_current_year(client, patient):
    from datetime import date

    user, h = patient
    url = f"/patients/{user['patient_id']}"
    assert client.patch(url, headers=h, json={"birth_year": date.today().year}).status_code == 200
    assert client.patch(url, headers=h, json={"birth_year": date.today().year + 1}).status_code == 422
    assert client.patch(url, headers=h, json={"birth_year": 1899}).status_code == 422


def test_patient_can_withdraw_clinician_sharing(client, patient, clinician):
    user, h = patient
    pid = user["patient_id"]
    client.put("/patients/me/clinician", headers=h, json={"clinician_email": "dr.mehmet@example.com"})
    assert client.get(f"/patients/{pid}", headers=clinician[1]).status_code == 200
    assert client.delete("/patients/me/clinician", headers=h).status_code == 204
    assert client.get(f"/patients/{pid}", headers=clinician[1]).status_code == 404
    assert client.get("/patients", headers=clinician[1]).json() == []
    assert client.delete("/patients/me/clinician", headers=h).status_code == 204  # idempotent
    assert client.delete("/patients/me/clinician", headers=clinician[1]).status_code == 403


def test_coach_with_plan_but_no_due_dose_does_not_say_no_plan(client, db, patient):
    """İlaç bugün eklendi ve dozun saati henüz gelmedi: koç 'planın görünmüyor' dememeli."""
    from app.models import Medication

    user, h = patient
    add_med(client, user["patient_id"], h, {"name": "Glifor", "dose_text": "1000 mg",
                                           "schedules": [{"time_of_day": "23:59"}]})
    from app.models import Patient
    from app.services.coach import RuleBasedCoach

    reply = RuleBasedCoach()._adherence_reply(db, db.get(Patient, user["patient_id"]))
    assert "görünmüyor" not in reply.message and reply.sources
    assert db.query(Medication).count() == 1
