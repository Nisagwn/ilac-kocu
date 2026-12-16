"""Veri modeli ve migration zinciri (SQLite üzerinde; PostgreSQL testleri: tests/test_postgres.py)."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (tabloları metadata'ya kaydeder)
from app.db import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Proje tanımındaki (docs/PROJE_TANIMI.md) zorunlu tablolar
SPEC_TABLES = {
    "users", "patients", "clinicians", "medications", "medication_schedules", "dose_logs", "measurements",
    "coach_messages", "alerts", "education_contents",
}


def _script() -> ScriptDirectory:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return ScriptDirectory.from_config(cfg)


def test_spec_tables_exist_in_metadata():
    assert SPEC_TABLES <= set(Base.metadata.tables)


def test_create_all_on_sqlite():
    eng = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    tables = set(inspect(eng).get_table_names())
    assert SPEC_TABLES <= tables
    assert {"drug_catalog", "refresh_tokens", "access_logs", "idempotency_keys"} <= tables
    Base.metadata.drop_all(eng)


def test_migration_chain_is_linear_with_single_head():
    script = _script()
    heads = script.get_heads()
    assert heads == ["0013_clinician_verification"]
    revisions = list(script.walk_revisions())  # head -> base
    assert revisions[-1].revision == "0001" and revisions[-1].down_revision is None
    for rev in revisions:
        assert not isinstance(rev.down_revision, tuple), f"{rev.revision}: birleştirme (merge) beklenmiyor"
    assert len(revisions) == 12


def test_every_model_table_is_created_by_some_migration():
    """Her model tablosu en az bir migration dosyasında create_table ile oluşturulur."""
    sources = "".join(p.read_text(encoding="utf-8") for p in (BACKEND_DIR / "alembic" / "versions").glob("*.py"))
    missing = [t for t in Base.metadata.tables if f"'{t}'" not in sources and f'"{t}"' not in sources]
    assert not missing, f"migration'da olmayan tablolar: {missing}"


def test_unique_dose_per_schedule_day():
    from app.models import DoseLog

    names = {c.name for c in DoseLog.__table__.constraints}
    assert "uq_dose_per_schedule_day" in names
