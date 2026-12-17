# ER Diyagramı (M2)

Kaynak: `backend/app/models.py` (SQLAlchemy 2.0) ve `backend/alembic/versions/` (M2 teslimi sırasında 0001 → 0011; güncel şema ve 0012–0013 için [../er-diyagrami.md](../er-diyagrami.md)). Model ile migration'ların
aynı şemayı ürettiği CI'da `tests/test_postgres.py::test_models_match_migrations` ile denetlenir (tek fark: yalnız
migration'da tanımlı HNSW vektör indeksi).

M1'deki taslak: [../M1/06-er-diyagrami.md](../M1/06-er-diyagrami.md). Aşağıdaki diyagram uygulanmış şemadır.

## 1. M2'de API'nin kullandığı tablolar

```mermaid
erDiagram
    users ||--o| patients : "hasta profili"
    users ||--o| clinicians : "hekim profili"
    clinicians |o--o{ patients : "takip eder (SET NULL)"
    patients ||--o{ patient_caregivers : ""
    users ||--o{ patient_caregivers : "bakım veren"
    patients ||--o{ medications : ""
    drug_catalog |o--o{ medications : "doğrulanmış ilaç (SET NULL)"
    medications ||--o{ medication_schedules : ""
    medication_schedules ||--o{ dose_logs : ""
    patients ||--o{ dose_logs : ""
    patients ||--o{ measurements : ""
    patients ||--o{ alerts : ""
    users ||--o{ refresh_tokens : "oturum"
    users |o--o{ access_logs : "eriştiren (SET NULL)"
    patients ||--o{ access_logs : "erişilen"
    users ||--o{ idempotency_keys : ""

    users {
        int id PK
        string email UK "küçük harf"
        string password_hash "bcrypt"
        string full_name
        enum role "patient | clinician | caregiver"
        datetime created_at
    }
    clinicians {
        int id PK
        int user_id FK,UK
        string title
        string institution
    }
    patients {
        int id PK
        int user_id FK,UK
        int clinician_id FK "NULL olabilir"
        int birth_year "yalnız yıl"
        bool has_diabetes
        bool has_hypertension
        datetime consent_at "veri işleme onayı"
    }
    patient_caregivers {
        int patient_id PK,FK
        int caregiver_user_id PK,FK
    }
    medications {
        int id PK
        int patient_id FK
        string name
        string active_ingredient
        string dose_text "hekimin yazdığı hâli"
        text notes
        bool active "silinmez, pasife alınır"
        int catalog_id FK
        bool verified
        datetime created_at
    }
    drug_catalog {
        int id PK
        string generic_name UK "etken madde anahtarı"
        string display_name
        json brand_names
        json tr_brand_names
        string pharm_class
        string source "tr_curated | openfda"
        bool openfda_available
        text search_text "normalize edilmiş"
        datetime updated_at
    }
    medication_schedules {
        int id PK
        int medication_id FK
        time time_of_day "yerel duvar saati"
        string days_of_week "1234567"
        date start_date
    }
    dose_logs {
        int id PK
        int patient_id FK
        int schedule_id FK
        date scheduled_date "UQ(schedule_id, scheduled_date)"
        enum status "taken | skipped"
        string reason
        datetime logged_at
    }
    measurements {
        int id PK
        int patient_id FK
        enum type "glucose_fasting | glucose_postprandial | blood_pressure"
        float value
        float value2 "diyastolik"
        string unit
        string note
        datetime measured_at
    }
    alerts {
        int id PK
        int patient_id FK
        enum severity "info | warning | critical"
        string kind
        text message
        datetime created_at
        datetime acknowledged_at
    }
    refresh_tokens {
        int id PK
        int user_id FK
        string token_hash UK "SHA-256"
        datetime expires_at
        datetime revoked_at
        int replaced_by
        datetime created_at
    }
    access_logs {
        int id PK
        int actor_user_id FK
        string actor_role
        int patient_id FK
        string action "read | write"
        string path
        datetime created_at
    }
    idempotency_keys {
        int id PK
        int user_id FK
        string key "UQ(user_id, key)"
        string request_hash
        int response_status
        json response_body
        datetime created_at
    }
```

## 2. Şemada hazır, sonraki teslimlerde kullanılacak tablolar

Proje tanımındaki 10 tablonun tamamı (`coach_messages` ve `education_contents` dahil) ve M3/M4 tabloları migration
zincirinde bulunur; M2 API'si bunlara yazmaz.

```mermaid
erDiagram
    patients ||--o{ coach_messages : "M4 koç"
    patients |o--o{ llm_usage : "M4 maliyet (SET NULL)"
    patients ||--o{ coach_jobs : "M4 kuyruk"
    patients ||--o{ weekly_summaries : "M4 haftalık özet"
    users ||--o{ push_subscriptions : "M3 web push"
    medication_schedules ||--o{ reminder_logs : "M3 hatırlatma"
    users |o--o{ education_contents : "M4 hekim onayı (reviewed_by)"

    coach_messages {
        int id PK
        int patient_id FK
        enum sender "patient | coach"
        text content
        enum risk_level "low | medium | high | emergency"
        bool escalate_to_clinician
        json sources
        string guardrail_action
        datetime created_at
    }
    education_contents {
        int id PK
        string title
        text body
        string source_name
        string source_url
        string tags
        string kind "curated | openfda"
        string drug_key UK
        bool reviewed
        string review_status "pending | approved | rejected"
        int reviewed_by FK
        datetime reviewed_at
        vector embedding "vector(384), HNSW"
        string embedding_model
        datetime created_at
    }
    llm_usage {
        int id PK
        int patient_id FK
        string purpose
        string model
        int input_tokens
        int output_tokens
        int cache_read_tokens
        int cache_write_tokens
        float cost_usd
        datetime created_at
    }
    coach_jobs {
        string id PK "uuid4"
        int patient_id FK
        text message
        string status
        json reply
        string error
        int attempts
        datetime created_at
        datetime started_at
        datetime finished_at
    }
    weekly_summaries {
        int id PK
        int patient_id FK
        date period_start
        date period_end "UQ(patient_id, period_end)"
        json data
        string narrative_source
        datetime generated_at
    }
    push_subscriptions {
        int id PK
        int user_id FK
        text endpoint UK
        string p256dh
        string auth
        datetime created_at
    }
    reminder_logs {
        int id PK
        int schedule_id FK
        date scheduled_date "UQ(schedule_id, scheduled_date)"
        datetime sent_at
    }
```

## 3. Silme davranışları

| İlişki | ON DELETE | Gerekçe |
|---|---|---|
| `users` → `patients`, `clinicians`, `refresh_tokens`, `idempotency_keys`, `push_subscriptions` | CASCADE | Hesap silinince kişisel veri kalmaz |
| `patients` → ilaç, doz, ölçüm, uyarı, erişim kaydı, koç mesajı, iş, özet | CASCADE | Silme hakkı (KVKK) |
| `clinicians` → `patients.clinician_id` | SET NULL | Hekim ayrılırsa hasta verisi kalır |
| `drug_catalog` → `medications.catalog_id` | SET NULL | Katalog yenilense de ilaç kaybolmaz (doğrulanmamış kalır) |
| `users` → `access_logs.actor_user_id` | SET NULL | Erişim kaydı hesap verebilirlik için kalır |
| `patients` → `llm_usage.patient_id` | SET NULL | Maliyet toplamı anonim kalır |
