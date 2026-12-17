"""LLM'e gitmeden önce kimlik maskelemesi: sohbet metni, geçmiş ve araç sonuçları (ağ çağrısı YOK)."""

import json

from app.models import Medication, Patient
from app.services.coach import handle_message
from app.services.llm.coach_agent import CoachToolbox
from app.services.llm.privacy import redact_for_llm
from tests.test_coach_llm import final, provider_with, response, tool_use

MASK = "[kişisel bilgi]"


def test_redacts_common_identifier_formats():
    text = "Ben ali.veli@example.com, TC 12345678901, tel 0532 123 45 67 ve +90 (555) 111-22-33"
    out = redact_for_llm(text)
    assert "@" not in out and "12345678901" not in out and "532" not in out and "555" not in out
    assert out.count(MASK) == 4


def test_redacts_patient_name_and_email(db, patient):
    p = db.get(Patient, patient[0]["patient_id"])
    out = redact_for_llm(f"Merhaba ben {p.user.full_name.upper()}, e-postam {p.user.email}", p)
    assert p.user.full_name.lower() not in out.lower() and p.user.email not in out


def test_measurement_values_not_masked():
    assert redact_for_llm("açlık şekerim 135 mg/dL, tansiyon 142/88") == "açlık şekerim 135 mg/dL, tansiyon 142/88"


def test_tool_results_with_patient_free_text_are_masked(db, patient):
    p = db.get(Patient, patient[0]["patient_id"])
    db.add(Medication(patient_id=p.id, name=f"Glifor ({p.user.email})", dose_text="beni 05321234567'den ara"))
    db.commit()
    out, is_error = CoachToolbox(db, p.id, patient=p).execute("get_medications", {})
    assert not is_error and p.user.email not in out and "05321234567" not in out and MASK in out
    json.loads(out)  # maskelenmiş çıktı hâlâ geçerli JSON


def test_nothing_identifying_reaches_llm(db, patient):
    p = db.get(Patient, patient[0]["patient_id"])
    db.add(Medication(patient_id=p.id, name="Glifor", dose_text=f"{p.user.email} notu"))
    db.commit()
    provider, client = provider_with([
        response([tool_use("t1", "get_medications", {})], stop="tool_use"),
        final("İlaç planın kayıtlı görünüyor, düzenli devam et."),
    ])
    handle_message(db, p, f"Ben {p.user.full_name}, numaram 0532 111 22 33, ilaçlarım nasıl?", provider=provider)
    sent = json.dumps([c["messages"] for c in client.calls], ensure_ascii=False, default=str)
    assert p.user.email not in sent and p.user.full_name not in sent and "111 22 33" not in sent
    assert MASK in sent


def test_redaction_covers_name_and_identifier_variants():
    """ASCII yazılmış ad, yalnız ilk ad, çift boşluk, boşluklu T.C. no ve gizlenmiş e-posta da maskelenir."""
    from types import SimpleNamespace

    from app.services.llm.privacy import redact_for_llm

    p = SimpleNamespace(user=SimpleNamespace(email="ayse@demo.local", full_name="Ayşe Yılmaz"))
    for text in ["Ben Ayse Yilmaz", "Ayşe  Yılmaz", "Ayşe bugün iyi", "TC 123 456 789 01", "ayse [at] demo.local"]:
        out = redact_for_llm(text, p)
        assert "yse" not in out.lower() and "lmaz" not in out.lower() and "789" not in out and "demo" not in out, out
    # Ad başka bir kelimenin parçasıysa dokunulmaz; sağlık değerleri korunur
    assert redact_for_llm("Ayşegül kaliteli; tansiyon 120/80, şeker 110", p) == "Ayşegül kaliteli; tansiyon 120/80, şeker 110"
