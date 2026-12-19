from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.config import get_settings
from app.deps import DB, CurrentUser, get_patient_for_read, get_patient_for_write
from app.models import DoseLog, DrugCatalog, Medication, MedicationSchedule
from app.schemas import MedicationIn, MedicationOut, MedicationUpdate
from app.services import drug_catalog
from app.services.ratelimit import check_rate_limit

router = APIRouter(prefix="/patients/{patient_id}/medications", tags=["medications"])


def _catalog_entry(db, catalog_id: int) -> DrugCatalog:
    entry = db.get(DrugCatalog, catalog_id)
    if entry is None:
        raise HTTPException(422, "Seçilen ilaç katalogda bulunamadı")
    return entry


def _link_catalog(db, med: Medication, catalog_id: int | None, *, explicit: bool) -> None:
    """Katalogdan seçildiyse bağlar (etken madde katalogdan); açıkça seçilmediyse adı birebir eşleşen
    katalog satırına bağlar, eşleşme yoksa ilaç doğrulanmamış kalır."""
    if catalog_id is not None:
        drug_catalog.apply_catalog(med, _catalog_entry(db, catalog_id))
    elif explicit:
        drug_catalog.apply_catalog(med, None)
    else:
        drug_catalog.apply_catalog(med, drug_catalog.find_exact(db, med.name))


def _check_change_limit(patient_id: int) -> None:
    check_rate_limit(f"medication-change:patient:{patient_id}", get_settings().medication_changes_per_day, 86400)


def _get_med(db, patient_id: int, med_id: int, *, lock: bool = False) -> Medication:
    query = select(Medication).where(Medication.id == med_id, Medication.patient_id == patient_id)
    med = db.scalar(query.with_for_update() if lock else query)
    if med is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlaç bulunamadı")
    return med


def _local_now() -> datetime:
    return datetime.now(UTC).astimezone(ZoneInfo(get_settings().timezone)).replace(tzinfo=None)


def _update_schedules(db, med: Medication, data: MedicationUpdate, now: datetime) -> None:
    current = {(s.time_of_day, s.days_of_week): s for s in med.current_schedules}
    wanted = current.keys() if data.schedules is None else dict.fromkeys(
        (s.time_of_day, s.days_of_week) for s in data.schedules
    ).keys()
    removed = [schedule for key, schedule in current.items() if key not in wanted]
    for schedule in removed:
        schedule.is_current = False
        if schedule.ended_at is None:
            schedule.ended_at = now

    today = now.date()
    weekday = str(today.isoweekday())
    due_today = any(s.start_date <= today and weekday in s.days_of_week and s.time_of_day <= now.time()
                    for s in removed)
    logged_today = bool(removed) and db.scalar(
        select(DoseLog.id).where(
            DoseLog.schedule_id.in_([s.id for s in removed]), DoseLog.scheduled_date == today
        ).limit(1)
    ) is not None
    for scheduled_time, days in wanted:
        schedule = current.get((scheduled_time, days))
        if schedule is not None and (not med.active or schedule.ended_at is None):
            continue
        if schedule is not None:
            schedule.is_current = False
        start = today
        closed_today = schedule is not None and schedule.ended_at.date() == today
        if closed_today or due_today or logged_today or scheduled_time < now.time():
            start += timedelta(days=1)
        med.schedules.append(MedicationSchedule(
            time_of_day=scheduled_time, days_of_week=days, start_date=start,
            ended_at=None if med.active else now,
        ))
    if not med.active:
        _close_schedules(med, now)


def _close_schedules(med: Medication, now: datetime) -> None:
    for schedule in med.current_schedules:
        if schedule.ended_at is None:
            schedule.ended_at = now


@router.get("", response_model=list[MedicationOut])
def list_medications(patient_id: int, db: DB, user: CurrentUser, include_inactive: bool = False):
    get_patient_for_read(db, user, patient_id)
    q = select(Medication).where(Medication.patient_id == patient_id)
    if not include_inactive:
        q = q.where(Medication.active.is_(True))
    return db.scalars(q.order_by(Medication.name)).all()


@router.post("", response_model=MedicationOut, status_code=status.HTTP_201_CREATED)
def create_medication(patient_id: int, data: MedicationIn, db: DB, user: CurrentUser):
    get_patient_for_write(db, user, patient_id)
    _check_change_limit(patient_id)
    count = db.scalar(select(func.count()).select_from(Medication).where(Medication.patient_id == patient_id))
    if count >= get_settings().max_medications_per_patient:
        raise HTTPException(422, "En fazla ilaç sayısına ulaşıldı")
    med = Medication(patient_id=patient_id, **data.model_dump(exclude={"schedules", "catalog_id"}))
    today = _local_now().date()
    med.schedules = [
        MedicationSchedule(time_of_day=t, days_of_week=d, start_date=today)
        for t, d in dict.fromkeys((s.time_of_day, s.days_of_week) for s in data.schedules)
    ]
    _link_catalog(db, med, data.catalog_id, explicit=False)
    db.add(med)
    db.commit()
    db.refresh(med)
    return med


@router.get("/{med_id}", response_model=MedicationOut)
def get_medication(patient_id: int, med_id: int, db: DB, user: CurrentUser):
    get_patient_for_read(db, user, patient_id)
    return _get_med(db, patient_id, med_id)


@router.patch("/{med_id}", response_model=MedicationOut)
def update_medication(patient_id: int, med_id: int, data: MedicationUpdate, db: DB, user: CurrentUser):
    get_patient_for_write(db, user, patient_id)
    _check_change_limit(patient_id)
    med = _get_med(db, patient_id, med_id, lock=True)
    if "active" in data.model_fields_set and data.active is None:
        raise HTTPException(422, "İlaç durumu boş olamaz")
    payload = data.model_dump(exclude_unset=True, exclude={"schedules", "catalog_id"})
    for k, v in payload.items():
        setattr(med, k, v)
    if "catalog_id" in data.model_fields_set:
        # Listeden seçim (id) ya da "listede yok, yine de ekle" (null)
        _link_catalog(db, med, data.catalog_id, explicit=data.catalog_id is None)
    elif "name" in payload:
        _link_catalog(db, med, None, explicit=False)
    elif med.catalog is not None:
        med.active_ingredient = med.catalog.generic_name  # doğrulanmış ilacın etken maddesi katalogdan gelir
    if data.schedules is not None or data.active is not None:
        _update_schedules(db, med, data, _local_now())
    db.commit()
    db.refresh(med)
    return med


@router.delete("/{med_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_medication(patient_id: int, med_id: int, db: DB, user: CurrentUser):
    """Geçmiş uyum verisi kaybolmasın diye ilaç silinmez, pasife alınır."""
    get_patient_for_write(db, user, patient_id)
    med = _get_med(db, patient_id, med_id, lock=True)
    med.active = False
    _close_schedules(med, _local_now())
    db.commit()
