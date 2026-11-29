from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from sqlalchemy import or_, select

from app.config import get_settings
from app.deps import DB, CurrentUser, get_patient_for_read, get_patient_for_write
from app.models import DoseLog, Medication, MedicationSchedule
from app.pagination import MAX_LIMIT, paginate, set_next_cursor_headers
from app.schemas import DoseLogIn, DoseLogOut, TodayDoseOut

router = APIRouter(prefix="/patients/{patient_id}/doses", tags=["doses"])


def local_today() -> date:
    return datetime.now(UTC).astimezone(ZoneInfo(get_settings().timezone)).date()


@router.get("/today", response_model=list[TodayDoseOut])
def today(patient_id: int, db: DB, user: CurrentUser, day: date | None = None):
    """Hastanın 'Bugün' ekranı: o günün planlı dozları ve durumları."""
    get_patient_for_read(db, user, patient_id)
    day = day or local_today()
    rows = db.execute(
        select(MedicationSchedule, Medication)
        .join(Medication)
        .where(
            Medication.patient_id == patient_id,
            MedicationSchedule.start_date <= day,
            or_(MedicationSchedule.ended_at.is_(None), MedicationSchedule.ended_at >= datetime.combine(day, time.min)),
        )
        .order_by(MedicationSchedule.time_of_day)
    ).all()
    logs = {
        lg.schedule_id: lg.status
        for lg in db.scalars(select(DoseLog).where(DoseLog.patient_id == patient_id, DoseLog.scheduled_date == day))
    }
    return [
        TodayDoseOut(
            schedule_id=s.id, medication_id=m.id, medication_name=m.name, dose_text=m.dose_text,
            time_of_day=s.time_of_day, status=logs.get(s.id),
        )
        for s, m in rows
        if str(day.isoweekday()) in s.days_of_week
        and (s.ended_at is None or datetime.combine(day, s.time_of_day) < s.ended_at
             or (day <= s.ended_at.date() and s.id in logs))
    ]


@router.put("", response_model=DoseLogOut)
@router.post("", response_model=DoseLogOut)
def log_dose(patient_id: int, data: DoseLogIn, db: DB, user: CurrentUser):
    """'Aldım / almadım' işaretleme. Aynı gün aynı doz için tekrar çağrılırsa kaydı günceller (idempotent).
    PUT ve POST eşdeğerdir; `Idempotency-Key` başlığı desteklenir (app/platform.py)."""
    get_patient_for_write(db, user, patient_id)
    medication_id = db.scalar(
        select(Medication.id).join(MedicationSchedule).where(
            MedicationSchedule.id == data.schedule_id, Medication.patient_id == patient_id
        ).with_for_update(of=Medication)
    )
    if medication_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doz planı bulunamadı")
    sched = db.get(MedicationSchedule, data.schedule_id)
    today_ = local_today()
    if data.scheduled_date > today_:
        raise HTTPException(422, "Gelecek tarihli doz işaretlenemez")
    if data.scheduled_date < today_ - timedelta(days=7):
        raise HTTPException(422, "7 günden eski dozlar değiştirilemez")
    if data.scheduled_date < sched.start_date or str(data.scheduled_date.isoweekday()) not in sched.days_of_week:
        raise HTTPException(422, "Bu gün için planlı doz yok")

    log = db.scalar(
        select(DoseLog).where(DoseLog.schedule_id == sched.id, DoseLog.scheduled_date == data.scheduled_date)
    )
    scheduled_at = datetime.combine(data.scheduled_date, sched.time_of_day)
    if sched.ended_at and scheduled_at >= sched.ended_at and (log is None or data.scheduled_date > sched.ended_at.date()):
        raise HTTPException(422, "Bu gün için planlı doz yok")
    if log is None:
        log = DoseLog(patient_id=patient_id, schedule_id=sched.id, scheduled_date=data.scheduled_date)
        db.add(log)
    log.status = data.status
    log.reason = data.reason
    log.logged_at = datetime.now(UTC)
    db.commit()
    db.refresh(log)
    return log


@router.get("", response_model=list[DoseLogOut])
def list_doses(
    patient_id: int, db: DB, user: CurrentUser, days: Annotated[int, Query(ge=1, le=90)] = 30,
    limit: Annotated[int | None, Query(ge=1, le=MAX_LIMIT)] = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    *, request: Request, response: Response,
):
    """Son `days` günün doz kayıtları, yeniden eskiye. `limit`/`cursor` verilirse sayfalı; sonraki sayfa
    `X-Next-Cursor` / `Link` başlığında."""
    get_patient_for_read(db, user, patient_id)
    since = local_today() - timedelta(days=days - 1)
    q = select(DoseLog).where(DoseLog.patient_id == patient_id, DoseLog.scheduled_date >= since)
    if limit is None and cursor is None:
        return db.scalars(q.order_by(DoseLog.scheduled_date.desc())).all()
    items, next_cursor = paginate(db, q, DoseLog.scheduled_date, DoseLog.id, limit=limit or 50, cursor=cursor)
    set_next_cursor_headers(request, response, next_cursor)
    return items
