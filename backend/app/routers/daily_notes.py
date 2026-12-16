from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.deps import DB, CurrentUser, get_own_patient
from app.models import DailyNote, Patient
from app.routers.doses import local_today

router = APIRouter(prefix="/daily-notes", tags=["daily-notes"])


class NoteIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class NoteOut(BaseModel):
    day: date
    text: str


@router.get("/{day}")
def read_note(day: date, db: DB, user: CurrentUser) -> NoteOut | None:
    patient = get_own_patient(db, user)
    note = db.get(DailyNote, (patient.id, day))
    return NoteOut(day=day, text=note.text) if note else None


@router.put("/{day}")
def save_note(day: date, data: NoteIn, db: DB, user: CurrentUser) -> NoteOut:
    patient = get_own_patient(db, user)
    if day > local_today():
        raise HTTPException(422, "Gelecek tarih için not eklenemez")
    if day < local_today() - timedelta(days=365):
        raise HTTPException(422, "En fazla 1 yıl öncesi için not eklenebilir")

    # Aynı gün için eşzamanlı iki yazmanın aynı kaydı oluşturmaya çalışmasını önler.
    db.execute(select(Patient.id).where(Patient.id == patient.id).with_for_update())
    note = db.get(DailyNote, (patient.id, day))
    if note is None:
        db.add(DailyNote(patient_id=patient.id, day=day, text=data.text))
    else:
        note.text = data.text
    db.commit()
    return NoteOut(day=day, text=data.text)


@router.delete("/{day}", status_code=204)
def delete_note(day: date, db: DB, user: CurrentUser) -> None:
    patient = get_own_patient(db, user)
    db.execute(select(Patient.id).where(Patient.id == patient.id).with_for_update())
    note = db.get(DailyNote, (patient.id, day))
    if note is not None:
        db.delete(note)
    db.commit()
