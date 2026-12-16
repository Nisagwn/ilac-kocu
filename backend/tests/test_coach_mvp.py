from app.models import CoachMessage
from app.routers.doses import local_today
from tests.conftest import register


def test_coach_saves_source_and_history_without_cross_patient_access(client, patient):
    user, headers = patient
    root = f"/v1/patients/{user['patient_id']}"
    response = client.post(f"{root}/medications", headers=headers, json={
        "name": "Glifor", "schedules": [{"time_of_day": "00:00"}],
    })
    assert response.status_code == 201
    path = "/v1/coach/chat"
    assert client.post(path, headers=headers, json={"message": "   "}).status_code == 422
    reply = client.post(path, headers=headers, json={"message": "Bu hafta nasılım?"}).json()
    assert "Son 7 günde" in reply["message"] and reply["sources"][0]["url"].startswith("https://")
    history = client.get("/v1/coach/history", headers=headers).json()
    assert [message["sender"] for message in history] == ["patient", "coach"]
    _, other = register(client, "diger@example.com")
    assert client.get("/v1/coach/history", headers=other).json() == []


def test_emergency_and_dose_request_create_clinician_flags(client, patient, clinician):
    user, headers = patient
    _, clinician_headers = clinician
    assert client.put("/v1/patients/me/clinician", headers=headers,
                      json={"clinician_email": "dr.mehmet@example.com"}).status_code == 200
    path = "/v1/coach/chat"
    assert client.post(path, headers=clinician_headers, json={"message": "Merhaba"}).status_code == 403
    dose = client.post(path, headers=headers, json={"message": "Metformin dozumu artırabilir miyim?"}).json()
    assert dose["guardrail_action"] == "dose_request"
    emergency = client.post(path, headers=headers, json={"message": "Göğsümde baskı var"}).json()
    assert emergency["risk_level"] == "emergency" and "112" in emergency["message"]
    alerts = client.get("/v1/alerts", headers=clinician_headers).json()
    assert {(alert["kind"], alert["severity"]) for alert in alerts if alert["patient_id"] == user["patient_id"]} >= {
        ("emergency_symptom", "critical"), ("dose_question", "info"),
    }


def test_summary_contains_patient_data_and_enforces_access(client, patient):
    user, headers = patient
    pid = user["patient_id"]
    assert client.post(f"/v1/patients/{pid}/measurements", headers=headers,
                       json={"type": "glucose_fasting", "value": 123}).status_code == 201
    path = f"/v1/summaries/{pid}"
    summary = client.get(path, headers=headers).json()
    assert summary["period_days"] == 7
    assert summary["measurements"][0]["avg"] == 123
    _, other = register(client, "diger@example.com")
    assert client.get(path, headers=other).status_code == 404


def test_daily_note_is_private_and_is_not_sent_to_coach_on_save(client, db, patient, clinician):
    _, headers = patient
    _, other = register(client, "diger@example.com")
    path = f"/v1/daily-notes/{local_today()}"
    assert client.put(path, headers=headers, json={"text": "Akşam yürüdüm."}).status_code == 200
    assert client.get(path, headers=headers).json()["text"] == "Akşam yürüdüm."
    assert client.get(path, headers=other).json() is None
    assert client.get(path, headers=clinician[1]).status_code == 403
    assert db.query(CoachMessage).count() == 0
    assert client.delete(path, headers=headers).status_code == 204
    assert client.get(path, headers=headers).json() is None
