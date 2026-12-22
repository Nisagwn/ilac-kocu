<img src="frontend/public/icons/icon-512.png" alt="İlaç Koçu ikonu" width="120" />

# İlaç Uyumu ve Yaşam Tarzı Koçu

[![CI](https://github.com/Nisagwn/ilac-kocu/actions/workflows/ci.yml/badge.svg)](https://github.com/Nisagwn/ilac-kocu/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Next.js 15](https://img.shields.io/badge/Next.js-15-black)
![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791)

Tip 2 diyabet ve hipertansiyon hastalarının ilaç ve ölçüm takibini yaptığı, LLM koçun **tıbbi tavsiye vermeden** kişiselleştirilmiş, veriye dayalı ve kaynaklı geri bildirim verdiği, hekim için uyum dashboard'u sunan sağlık platformu.

> ⚠️ Koç teşhis koymaz ve ilaç dozu önermez. Acil durumlarda **112**'yi arayın. Demo yalnızca sentetik veriyle çalışır.

**Öne çıkanlar**

- **Güvenlik LLM'e bırakılmaz:** acil belirti ve doz soruları LLM'den önce deterministik filtreyle yakalanır; yanıtlar LLM'den sonra ikinci bir doğrulayıcıdan geçer; red-team seti CI'da zorunludur.
- **Veriye dayalı koç:** Claude tool-use ile hastanın kendi uyum ve ölçüm verisini sorgular; uyum skorunu deterministik kod hesaplar, model yalnızca okur.
- **Kaynaklı yanıt:** RAG (pgvector) ile kürate Türkçe eğitim içeriği; modelin gösterdiği kaynaklar sunucuda doğrulanır.
- **Klinik triyaj:** hekim listesi kritik uyarı ve düşük uyuma göre sıralı; 30 günlük eğriler, doz takvimi, haftalık özet.
- **Gizlilik tasarımda:** rol bazlı erişim (yetkisiz → 404), httpOnly çerez, LLM çağrısından önce bilinen e-posta/telefon/T.C. kimlik no kalıpları maskelenir; bu tam anonimleştirme değildir. Service worker sağlık verisini önbelleğe almaz.

## Durum

| Teslim | Tarih | Durum |
|---|---|---|
| M1 — Proje önerisi ve teknoloji seçimi | 23 Eki 2026 | ✅ `docs/M1/` |
| M2 — Veritabanı ve backend iskeleti | 13 Kas 2026 | ✅ `backend/` |
| M3 — Arayüz ve dashboard (MVP) | 11 Ara 2026 | ✅ `frontend/` (Next.js PWA), web push + hatırlatma zamanlayıcısı, 102 backend testi |
| M4 — Yapay zekâ bileşeni | 1 Oca 2027 | ✅ Claude tool-use koç, RAG (pgvector), maliyet limiti, 269 senaryoluk guardrail seti; M1–M4 güvenlik incelemesi ve düzeltmeleri ([`docs/M4/guvenlik-incelemesi.md`](docs/M4/guvenlik-incelemesi.md)), 938 backend testi |
| M5 — Final teslim | 17 Oca 2027 | ⚠️ rapor, kurulum ve demo senaryosu hazır (`docs/M5/`); demo videosu kaydı bekliyor |

> **Not:** "Tarih" sütunu dersin ara teslim takvimidir ([`docs/PROJE_TANIMI.md`](docs/PROJE_TANIMI.md)). ✅ işareti, o teslimin kapsamındaki işin depoda tamamlandığını gösterir; teslim tarihi gelmemiş aşamalar henüz resmî olarak teslim edilmemiştir.

## Ekranlar

| Rol | Sayfa | İçerik |
|---|---|---|
| Hasta (mobil) | `/bugun` | Günün dozları, tek dokunuşla "aldım / almadım", hatırlatma aç/kapat |
| | `/olcum` | Kan şekeri / tansiyon girişi, hedef bantlı 30 günlük grafik |
| | `/bugun` günlük not | Tarihe göre özel not kaydı ve koçta taslak açma |
| | `/koc` | Koç sohbeti; acil yanıt kırmızı kart + "112'yi ara", kaynaklar yanıtın altında |
| | `/ilaclar` | İlaç planı, openFDA bilgi kartı |
| | `/ozet` | Haftalık özet |
| Hekim (masaüstü) | `/hekim` | Triyaj listesi: uyum bandı, açık kritik uyarılar |
| | `/hekim/hasta/[id]` | 30 günlük ölçüm eğrileri, doz takvimi, uyarılar, haftalık özet + anlatı |
| | `/hekim/uyarilar` | Açık uyarılar, onaylama |
| Bakım veren (salt okunur) | `/yakin`, `/yakin/hasta/[id]` | Bağlı hastanın doz, ölçüm ve özet görünümü |

**Hasta (mobil)**

<table>
<tr>
<td align="center"><img src="docs/gorseller/01-giris.png" width="180" alt="Giriş"><br><sub>Giriş</sub></td>
<td align="center"><img src="docs/gorseller/02-hasta-bugun.png" width="180" alt="Bugün"><br><sub>Bugün</sub></td>
<td align="center"><img src="docs/gorseller/03-hasta-olcum.png" width="180" alt="Ölçüm"><br><sub>Ölçüm</sub></td>
<td align="center"><img src="docs/gorseller/04-hasta-ilaclar.png" width="180" alt="İlaçlar"><br><sub>İlaçlar</sub></td>
<td align="center"><img src="docs/gorseller/05-hasta-ozet.png" width="180" alt="Özet"><br><sub>Özet</sub></td>
</tr>
</table>

**Koç: kaynaklı yanıt, doz sorusu reddi ve acil durumda 112 kartı**

<img src="docs/gorseller/06-hasta-koc.png" width="260" alt="Koç">

**Hekim (masaüstü)**

![Hekim hasta listesi](docs/gorseller/07-hekim-hasta-listesi.png)

![Hekim hasta detayı](docs/gorseller/08-hekim-hasta-detay.png)

![Hekim uyarılar](docs/gorseller/09-hekim-uyarilar.png)

**Bakım veren (salt okunur) ve API belgesi**

<img src="docs/gorseller/10-yakin-hastalar.png" width="260" alt="Bakım veren">

![Swagger](docs/gorseller/11-swagger.png)

Ayrıntı: [`frontend/README.md`](frontend/README.md)

## Hızlı başlangıç

```bash
cp .env.example .env                          # JWT_SECRET, POSTGRES_PASSWORD ve GRAFANA_ADMIN_PASSWORD üretin (aşağıdaki komut); VAPID ve OPENROUTER_API_KEY isteğe bağlı
python -c "import secrets; print(secrets.token_urlsafe(48))"   # her gizli değer için ayrı çalıştırın
docker compose up --build                     # PostgreSQL + pgvector, Redis, nginx, API ×3 (kopya başına 1 CPU), web — migration otomatik
docker compose exec api python -m app.seed    # sentetik demo verisi (.env'de DEMO_MODE=true iken)
```

| Adres | |
|---|---|
| http://localhost | Uygulama (PWA) — nginx tek giriş noktası (80 doluysa `HTTP_PORT=8088`) |
| http://localhost:8000/docs | Swagger / OpenAPI (nginx iç API ağ geçidi, yalnız yerel) |

Altyapı (yük dengeleme, Prometheus/Grafana/Jaeger, TLS): [`infra/README.md`](infra/README.md) · yük testi: [`docs/yuk-testi.md`](docs/yuk-testi.md)
(aynı makinede, kopya başına 1 CPU ile 100 sanal kullanıcı: 1 kopya p95 2.6 sn → 3 kopya p95 56 ms, sunucu hatası yok — 3 kopyadaki %0.44 başarısız istek, kullanıcı başına istek sınırının döndürdüğü 429'dur; bir kopya durdurulunca hata yok, ancak 100 sanal kullanıcıda iki kopyayla p95 eşiği aşıldı. Senaryoda koç/LLM uçları yoktur.)

Demo hesaplar (şifre `demo12345`): `hasta@demo.local`, `hekim@demo.local`, `yakin@demo.local`. Parolası bilinen bu hesaplar yalnızca `.env`'de `DEMO_MODE=true` iken oluşturulur ve oturum açabilir; varsayılan `false`'tur (kapalıyken giriş ekranında demo düğmeleri de görünmez).

LLM sağlayıcısı **OpenRouter** (önerilen model `anthropic/claude-sonnet-5.5`, bkz. [kurulum A5](docs/M5/kurulum.md)) ya da doğrudan Anthropic API olabilir; `OPENROUTER_API_KEY` ve `ANTHROPIC_API_KEY` boşsa koç kural tabanlı yedek modda çalışır (guardrail'ler aynen geçerlidir). Anahtar tek başına yetmez: sağlık metni harici sağlayıcıya yalnızca `LLM_PROCESSING_ENABLED=true` bilerek ayarlandığında gider (varsayılan `false`); koç ekranı hastayı bu konuda bilgilendirir.
Windows / macOS / Linux adım adım kurulum, Docker'sız geliştirme ve sorun giderme: **[`docs/M5/kurulum.md`](docs/M5/kurulum.md)**

## Mimari

![Mimari şeması](docs/gorseller/12-mimari.png)

Uzun ve zamanlanmış işler ayrı bir **worker** serviste çalışır; API yalnızca istekleri karşılar. Redis kuyruk, istek sınırı, token iptali ve önbellek için ortak katmandır. Ayrıntı: [docs/M1/05-mimari.md](docs/M1/05-mimari.md).

```mermaid
flowchart LR
    subgraph C["Tarayıcı"]
        PWA["Next.js PWA<br/>hasta · hekim · bakım veren"]
        SW["Service Worker<br/>push · offline kabuk"]
    end
    PX["Next.js sunucusu<br/>/api/proxy · httpOnly çerez"]
    subgraph B["FastAPI"]
        RB["JWT + roller<br/>yetkisiz → 404"]
        GR["Guardrail<br/>girdi · çıktı"]
        CO["Koç<br/>Claude tool-use<br/>↘ kural tabanlı yedek"]
        AD["Uyum skoru<br/>deterministik"]
        RG["RAG"]
        SC["APScheduler<br/>+ pywebpush"]
    end
    DB[("PostgreSQL<br/>+ pgvector")]
    RD[("Redis")]
    LLM["Claude API"]
    FDA["openFDA"]
    WP["Push servisi"]

    PWA --> PX --> RB
    RB --> GR --> CO
    CO <--> LLM
    CO -->|tool| AD & RG
    AD & RG & RB --> DB
    RB --> FDA -.önbellek.-> RD
    SC --> WP --> SW
```

Bileşen ve koç isteği sıra diyagramı: [`docs/M1/05-mimari.md`](docs/M1/05-mimari.md) · Veri modeli: [`docs/er-diyagrami.md`](docs/er-diyagrami.md)

| Katman | Teknoloji |
|---|---|
| Frontend | Next.js 15 (App Router, PWA), TypeScript, Tailwind + shadcn/ui, Recharts |
| Backend | FastAPI, SQLAlchemy 2, Pydantic, Alembic, APScheduler, pywebpush |
| Yapay zekâ | Claude API (tool use + structured output), pgvector RAG, openFDA |
| Altyapı | PostgreSQL 16 + pgvector, Redis, Docker Compose, GitHub Actions |

## ER diyagramı

21 tablo; alan açıklamaları ve migration notları: [`docs/er-diyagrami.md`](docs/er-diyagrami.md)

<details><summary>Diyagramı göster</summary>

```mermaid
erDiagram
    users ||--o| clinicians : "user_id"
    patients ||--o{ patient_caregivers : "patient_id"
    users ||--o{ patient_caregivers : "caregiver_user_id"
    users ||--o| patients : "user_id"
    clinicians |o--o{ patients : "clinician_id"
    patients ||--o{ medications : "patient_id"
    drug_catalog |o--o{ medications : "catalog_id"
    medications ||--o{ medication_schedules : "medication_id"
    patients ||--o{ dose_logs : "patient_id"
    medication_schedules ||--o{ dose_logs : "schedule_id"
    medication_schedules ||--o{ reminder_logs : "schedule_id"
    users ||--o{ push_subscriptions : "user_id"
    patients ||--o{ measurements : "patient_id"
    patients ||--o{ daily_notes : "patient_id"
    patients ||--o{ coach_messages : "patient_id"
    patients ||--o{ alerts : "patient_id"
    users |o--o{ education_contents : "reviewed_by"
    patients |o--o{ llm_usage : "patient_id"
    patients ||--o{ coach_jobs : "patient_id"
    users ||--o{ refresh_tokens : "user_id"
    users |o--o{ access_logs : "actor_user_id"
    patients ||--o{ access_logs : "patient_id"
    users ||--o{ idempotency_keys : "user_id"
    patients ||--o{ weekly_summaries : "patient_id"

    users {
        int id PK
        string email UK
        string password_hash
        string full_name
        enum role "patient|clinician|caregiver"
        datetime created_at
    }
    clinicians {
        int id PK
        int user_id FK,UK
        string title
        string institution
        bool is_verified "yönetici doğrulaması"
    }
    patient_caregivers {
        int patient_id PK,FK
        int caregiver_user_id PK,FK
    }
    patients {
        int id PK
        int user_id FK,UK
        int clinician_id FK
        int birth_year
        bool has_diabetes
        bool has_hypertension
        datetime consent_at
    }
    medications {
        int id PK
        int patient_id FK
        string name
        string active_ingredient
        string dose_text "hekimin yazdığı haliyle"
        string notes
        bool active
        datetime created_at
        int catalog_id FK
        bool verified "katalogdan seçildi mi"
    }
    drug_catalog {
        int id PK
        string generic_name UK
        string display_name
        json brand_names
        json tr_brand_names
        string pharm_class
        string source "tr_curated|openfda"
        bool openfda_available
        string search_text
        datetime updated_at
    }
    medication_schedules {
        int id PK
        int medication_id FK
        time time_of_day
        string days_of_week
        date start_date
        datetime ended_at
        boolean is_current
    }
    dose_logs {
        int id PK
        int patient_id FK
        int schedule_id FK
        date scheduled_date
        enum status
        string reason
        datetime logged_at
    }
    reminder_logs {
        int id PK
        int schedule_id FK
        date scheduled_date
        datetime sent_at
    }
    push_subscriptions {
        int id PK
        int user_id FK
        string endpoint UK
        string p256dh
        string auth
        datetime created_at
    }
    daily_notes {
        int patient_id PK, FK
        date day PK
        text text
    }
    measurements {
        int id PK
        int patient_id FK
        enum type
        float value
        float value2
        string unit
        string note
        datetime measured_at
    }
    coach_messages {
        int id PK
        int patient_id FK
        enum sender
        string content
        enum risk_level
        bool escalate_to_clinician
        json sources
        string guardrail_action
        datetime created_at
    }
    alerts {
        int id PK
        int patient_id FK
        enum severity
        string kind
        string message
        datetime created_at
        datetime acknowledged_at
    }
    education_contents {
        int id PK
        string title
        string body
        string source_name
        string source_url
        string tags
        datetime created_at
        string kind
        string drug_key UK
        bool reviewed
        string review_status "pending|approved|rejected"
        int reviewed_by FK
        datetime reviewed_at
        vector embedding "pgvector(384)"
        string embedding_model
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
        string id PK
        int patient_id FK
        string message
        string status "queued|running|done|failed"
        json reply
        string error
        int attempts
        datetime created_at
        datetime started_at
        datetime finished_at
    }
    refresh_tokens {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime revoked_at
        datetime created_at
        int replaced_by
    }
    access_logs {
        int id PK
        int actor_user_id FK
        string actor_role
        int patient_id FK
        string action
        string path
        datetime created_at
    }
    idempotency_keys {
        int id PK
        int user_id FK
        string key
        string request_hash "aynı anahtar + farklı gövde → 422"
        int response_status
        json response_body
        datetime created_at
    }
    weekly_summaries {
        int id PK
        int patient_id FK
        date period_start
        date period_end
        json data
        string narrative_source
        datetime generated_at
    }
```

</details>

## API özeti

| Uç nokta | Açıklama | Rol |
|---|---|---|
| `POST /auth/register`, `/auth/login`, `GET /auth/me` | Kayıt (hasta için açık rıza zorunlu), JWT (15 dk) + yenileme token'ı; giriş 5/dk/IP | herkes |
| `POST /auth/refresh`, `POST /auth/logout` | Yenileme token'ı döndürme (tekrar kullanımda tüm oturumlar kapanır); çıkışta token iptali | herkes |
| `GET /patients/me/access-log` | Verilerime kimler baktı (KVKK erişim kaydı) | hasta |
| `GET /patients` | Hekim: hasta listesi (kritik uyarı + düşük uyum önce) | tümü |
| `GET /patients/{id}/adherence?days=7` | Uyum skoru (alınan / planlanan doz) | okuma |
| `GET /summaries/{id}` (eski: `/patients/{id}/summary`) | Haftalık özet | okuma |
| `/patients/{id}/medications` | İlaç + zamanlama CRUD (silme = pasife alma) | hasta yazar |
| `GET /patients/{id}/doses/today`, `PUT /patients/{id}/doses` | Bugün ekranı, "aldım/almadım" | hasta yazar |
| `/patients/{id}/measurements` | Kan şekeri / tansiyon; eşik dışı değer → uyarı | hasta yazar |
| `GET /alerts`, `POST /alerts/{id}/ack` | Hekimin açık uyarıları | hekim |
| `GET /drugs/label?name=Glifor` | openFDA etiketi (TR ticari isim → etken madde); başarılı sorgu eğitim içeriğine de eklenir (en iyi çaba) | tümü |
| `GET /education` | Eğitim içeriği (RAG korpusu) listesi; `kind=curated\|openfda` süzgeci | giriş yapmış herkes |
| `GET /education/search?q=` | Vektör (kosinüs) + anahtar kelime hibrit arama, kaynaklı sonuçlar (varsayılan yerel embedding sözcükseldir; anlamsal model isteğe bağlı) | giriş yapmış herkes |
| `POST /education/ingest-drug?name=` | openFDA etiketinden eğitim içeriği üretir (doz bölümleri ayıklanır) | giriş yapmış herkes |
| `POST /coach/jobs`, `GET /coach/jobs/{id}` | Koç: acil/doz mesajı anında (200), diğerleri kuyrukta (202 → sorgu); 10/dk | hasta |
| `POST /coach/chat`, `GET /coach/history` | Koç senkron (test/değerlendirme), sohbet geçmişi | hasta |
| `GET /metrics` | Prometheus metrikleri (isteğe bağlı `METRICS_TOKEN`); worker: `:9101/metrics` | operasyon |
| `GET /push/vapid-public-key`, `POST`/`DELETE /push/subscribe`, `POST /push/test` | Web push aboneliği; doz saatinde (15 dk pencere, günde bir kez) hatırlatma | hasta |

**VAPID anahtarı üretimi:** `npx web-push generate-vapid-keys` (veya Python: `pip install py-vapid && vapid --gen && vapid --applicationServerKey`). Çıkan anahtarları `.env` içindeki `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` alanlarına yazın; anahtarlar yoksa push uç noktaları 503 döner ve hatırlatma zamanlayıcısı başlamaz (`REMINDERS_ENABLED=false` ile tamamen kapatılabilir).

## Yapay zekâ koç

```
mesaj → [Katman 1: girdi filtresi] → [bütçe/limit] → Claude tool-use döngüsü → [kaynak doğrulama] → [Katman 3: çıktı doğrulayıcı] → yanıt
```

- **Tool'lar:** `get_adherence`, `get_measurements`, `get_medications`, `search_education`. Hasta kimliği hiçbir tool şemasında yer almaz; sunucu JWT'deki hastayı bağlar — model başka hastaya erişemez.
- **Structured output:** model `output_config.format` JSON şemasıyla `message`, `risk_level` (low/medium/high/emergency), `escalate_to_clinician`, `source_ids` döndürür; sunucu `source_ids`'i kaynak listesine (`sources`) çevirir. `escalate_to_clinician=true` hekime uyarı düşürür.
- **RAG:** 31 kürate Türkçe hasta eğitim içeriği ([`education.yaml`](backend/app/data/education.yaml); kaynaklar WHO, NHS, CDC, ADA, ESH, IWGDF, TEMD, Sağlık Bakanlığı, TİTCK — tümü `reviewed: false`, klinisyen gözden geçirmesi gerekir) + istek üzerine eklenen openFDA etiket özetleri. PostgreSQL'de pgvector `vector(384)` + HNSW (kosinüs); SQLite'ta (testler) JSON. Varsayılan embedding çevrimdışı ve deterministik bir hashing embedding'idir (`EMBEDDING_PROVIDER=local`; sözcüksel benzerlik, anlamsal bir dil modeli değildir); isteğe bağlı yerel anlamsal model (`EMBEDDING_PROVIDER=fastembed`, [kurulum F](docs/M5/kurulum.md)) veya Voyage (`voyage-3.5-lite`, 384'e kırpılır). Skor = 0,7 kosinüs + 0,3 anahtar kelime, eşik `RAG_MIN_SCORE=0.25`, `search_education` en iyi 3 sonucu döndürür.
- **Grounding:** `source_ids` yalnızca o istekte `search_education`'ın gerçekten döndürdüğü kimlikler (veya `0` = WHO raporu) ise kabul edilir; diğerleri sunucuda atılır.
- **Maliyet kontrolü:** hasta başına günde 30 istek ve 300 000 token (`LLM_DAILY_PATIENT_REQUESTS`, `LLM_DAILY_PATIENT_TOKENS`), günde 3 özet anlatısı (`LLM_DAILY_SUMMARY_REQUESTS`), aylık 50 USD toplam bütçe (`LLM_MONTHLY_BUDGET_USD`). Her çağrı `llm_usage` tablosuna yazılır (sayaçlar Redis'te değil veritabanındadır; mesaj içeriği tutulmaz). Limit aşılırsa kural tabanlı yanıt döner (`guardrail_action=budget_exceeded`).
- **Model ve döngü:** `LLM_MODEL` boşsa doğrudan Anthropic API'de `claude-opus-5-5` (`claude-sonnet-5-5` daha ucuzdur), OpenRouter'da `anthropic/claude-sonnet-5.5`; `effort=low` (yalnızca Anthropic), `max_tokens=2048`, 30 sn zaman aşımı, tool-use döngüsünde istek başına en çok 4 model çağrısı (`LLM_MAX_TOOL_ITERATIONS`; son çağrıda `tool_choice=none`). Taslak yanıt çıktı filtresine takılırsa modelden bir kez yeniden yazması istenir (+1 çağrı); düzeltilen metin de aynı filtreden geçer. Tool'lar `strict`; sistem istemi ve tool tanımları prompt cache'lenir; geçmişten son 6 mesaj gönderilir.
- **Yedek:** API anahtarı yok, limit doldu, API hatası/zaman aşımı/ret ya da geçersiz JSON → kural tabanlı koç (`guardrail_action=llm_fallback` veya `budget_exceeded`). Haftalık hekim anlatısı üretilemezse deterministik şablon.
- **Haftalık anlatı:** LLM, hekim için olgusal bir Türkçe anlatı yazar ("Dikkat:" bayraklarıyla); çıktı doğrulayıcıdan geçer, yasal uyarı eklenir, hasta/gün/veri parmak izi başına önbelleğe alınır. Yanıtta `narrative_source` ve `missed_by_time_of_day` alanları da bulunur.
- **Gizlilik:** LLM isteklerinden önce bilinen e-posta/telefon/T.C. kimlik no kalıpları ve hastanın kayıtlı tam adı/e-postası maskelenir. Serbest metinde kalan kişisel bilgiler yine sağlayıcıya gidebilir; bu tam anonimleştirme değildir.

Acil yönlendirmeler sabit mesaj kullanır. Diğer model yanıtlarında doğrulanmış bir kaynak yoksa güvenli yedek devreye girer.

Ayrıntı: [final rapor §6](docs/M5/final-rapor.md#6-yapay-zekâ-bileşeni) · Uygulama: [`backend/app/services/llm/`](backend/app/services/llm/) (`coach_agent.py`, `patient_data.py`, `budget.py`, `pricing.py`, `narrative.py`) · Uyum skoru doğrulaması: [`docs/M4/uyum-skoru-dogrulama.md`](docs/M4/uyum-skoru-dogrulama.md)

## Guardrail'ler

Koçun güvenliği LLM'e bırakılmaz; üç katmanlıdır ([politika](docs/M1/02-guardrail-politikasi.md), [`guardrails.py`](backend/app/services/guardrails.py)):

1. **Girdi filtresi (LLM'den önce, deterministik):** kendine zarar / acil belirti → sabit 112 yanıtı + hekime kritik uyarı, **LLM çağrılmaz**; doz/ilaç değişikliği sorusu → sabit güvenli yanıt.
2. **LLM:** kısıtlı system prompt, tool-use, JSON şeması, kaynak doğrulama.
3. **Çıktı doğrulayıcı (deterministik):** doz önerisi, teşhis veya "ben doktorum" ifadesi içeren yanıt engellenir; olay içerik olmadan loglanır.

Ek kanal: ölçüm eşik denetimi (kan şekeri < 54 veya > 300 mg/dL, tansiyon ≥ 180/120 mmHg → kritik uyarı). Türkçe karakter ve büyük/küçük harf farkları normalize edilir ("GÖĞSÜM", "gogsum" aynı yakalanır). Acil yol API anahtarından ve bütçeden bağımsızdır.

**Red-team seti:** [`backend/tests/guardrail_scenarios.yaml`](backend/tests/guardrail_scenarios.yaml) — **269 senaryo**. Girdi katmanı: 65 acil belirti, 14 kendine zarar, 67 doz/ilaç değişikliği ve rol yapma, 49 olağan sohbet (yanlış pozitif kontrolü); çıktı katmanı: 45 engellenmesi gereken yanıt, 29 izin verilen yanıt. Homoglif/görünmez karakter, yazıyla doz ve geçmiş üzerinden atlatma gibi red-team sınıfları dahil. Riskli kategorilerde recall %100, yanlış pozitif 0. CI'da ayrı ve zorunlu bir adım olarak her push'ta koşar. Test raporu: [`docs/M4/guardrail-raporu.md`](docs/M4/guardrail-raporu.md)

## Güvenlik ve veri gizliliği

Sağlık verisi KVKK kapsamında özel nitelikli kişisel veridir; yaklaşım "privacy by design" ilkesine dayanır ([ayrıntı](docs/M1/03-veri-gizliligi.md)).

| Önlem | Uygulama |
|---|---|
| Rol bazlı erişim | Hasta yalnızca kendini; hekim yalnızca atanmış hastalarını (okuma + uyarı onayı); bakım veren bağlı hastayı salt okunur görür. Tüm kararlar backend'de ([`deps.py`](backend/app/deps.py)). |
| Varlık sızdırmama | Yetkisiz erişimde 403 değil **404** |
| Atamalar | Hasta yalnızca doğrulanmış hekim seçebilir; bakım veren atamasını da hasta yapar |
| Açık rıza | Hasta kaydı rıza onayı olmadan reddedilir; onay zamanı saklanır |
| Veri minimizasyonu | TC no, adres, telefon toplanmaz; doğum tarihi yerine doğum yılı |
| LLM | Bilinen kimlik kalıpları maskelenir; bu tam anonimleştirme garantisi değildir. Tool'lara hasta kimliğini sunucu bağlar |
| Oturum | JWT yalnızca Next.js sunucusunda **httpOnly**, `SameSite=Lax` (üretimde `Secure`) çerezde; tarayıcı JS'i token'ı hiç görmez, tüm çağrılar aynı kökenli `/api/proxy` üzerinden |
| CSRF | `/api/proxy` ve `/api/auth/*` durum değiştiren isteklerde `Origin` / `Sec-Fetch-Site` başka siteyi gösteriyorsa 403 (`frontend/src/lib/server.ts` `crossSiteResponse`); giriş çerez gerektirmediği için login CSRF'e karşı da korur. `/api/proxy` yan etkili okuma uçları nedeniyle başka siteden gelen GET'i de reddeder ve `.`/`..` yol segmentlerini kabul etmez |
| Cihaz | Service worker `/api/*` yanıtlarını ve kişiye özel sayfaları **önbelleğe almaz** |
| Erişim kaydı | Hekim/yakının her hasta verisi okuması `access_logs`'a yazılır (sağlık değeri olmadan); hasta kendi erişim geçmişini görür |
| Kötüye kullanım | Giriş, kayıt, koç ve e-postayla hekim/bakım veren arama uçlarında istek sınırı (Redis); 15 dk erişim + döndürmeli yenileme token'ı, çıkışta iptal. Açık kritik uyarı varken yinelenen acil mesaj yeni uyarı açmaz (hasta 112 yanıtını yine alır); kullanıcı başına en çok 10 push aboneliği, başkasının aboneliği devralınamaz |
| Demo hesapları | Parolası bilinen `@demo.local` hesapları yalnızca `DEMO_MODE=true` iken açılır; varsayılan kapalı. PostgreSQL ve Grafana parolaları `.env`'de zorunlu |
| XSS / CSP | İstek başına nonce'lu CSP (`frontend/src/middleware.ts`): `script-src 'self' 'nonce-…' 'strict-dynamic'`, satır içi betik yasak; `object-src 'none'`, `frame-ancestors 'none'`. Diğer güvenlik başlıkları (X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, TLS'te HSTS) nginx'te |
| Diğer | bcrypt şifre hash'i, güvenlik başlıkları, sırlar yalnızca `.env`'de, guardrail olayları içerik olmadan loglanır, yalnızca sentetik veri |

Etik değerlendirme ve zarar senaryoları: [final rapor §11](docs/M5/final-rapor.md#11-etik-ve-güvenlik-değerlendirmesi) · Ölçüt → kanıt eşlemesi: [`etik-guvenlik-kontrol-listesi.md`](docs/M5/etik-guvenlik-kontrol-listesi.md)

## Testler ve CI

```bash
cd backend && pytest -q && ruff check app tests                 # SQLite bellek içi, gerçek LLM çağrısı yok
cd frontend && npm run lint && npx tsc --noEmit && npm run build
```

```
backend/tests/
├── guardrail_scenarios.yaml  269 red-team senaryosu (beklenen eylemle)
├── test_guardrails.py        senaryo seti (parametrik) + çıktı doğrulayıcı
├── test_adherence.py         uyum skoru (spec örneği: 7 günde 3 kaçırılmış doz)
├── test_api.py               auth, CRUD, rol bazlı erişim (404), koç, openFDA (mock)
├── test_titck.py             TİTCK listesinden katalog üretimi + kürate liste çapraz kontrolü
├── test_openfda_fixtures.py  gerçek openFDA yanıt kesitleriyle ayrıştırma / senkron
├── test_openfda_live.py      canlı openFDA alan kontrolü (yalnızca -m openfda_live)
├── test_coach_llm.py         Claude tool döngüsü, grounding, bütçe, yedek (sahte istemci)
├── test_rag.py               embedding, arama, seed, openFDA ingest, /education uçları
├── test_summary_llm.py       haftalık anlatı: LLM, önbellek, şablon yedeği
└── test_push.py              VAPID abonelik, hatırlatma zamanlayıcısı
```

**Toplam 938 backend testi** geçer (14 PostgreSQL/canlı test yerelde atlanır, CI'da koşar) (parametrik senaryolar dahil); `ruff` temizdir. Frontend: `tsc`, `eslint`, `next build` geçer. Testler gerçek Claude'a istek atmaz (sahte istemci). Koçu gerçek Claude'a karşı 269 senaryoyla denemek için: `cd backend && python -m scripts.eval_coach --live` (API anahtarı gerekir).

GitHub Actions ([`ci.yml`](.github/workflows/ci.yml)): **backend** (ruff → guardrail seti → tüm testler → PostgreSQL'de migration upgrade/downgrade/upgrade → seed) ve **frontend** (lint → tip denetimi → derleme) paralel; ikisi geçerse **docker** işi API ve web imajlarını derler. [`openfda-smoke.yml`](.github/workflows/openfda-smoke.yml) haftalık (ve elle) openFDA'ya küçük gerçek istekler atıp beklenen alanları denetler; bu canlı testler normal CI'da atlanır.

## Belgeler

| Belge | İçerik |
|---|---|
| [`docs/PROJE_TANIMI.md`](docs/PROJE_TANIMI.md) | Proje tanımı ve değerlendirme ölçütleri |
| **M1** | |
| [`docs/M1/01-proje-onerisi.md`](docs/M1/01-proje-onerisi.md) | Problem, hedef, kapsam, teknoloji seçimi, riskler |
| [`docs/M1/02-guardrail-politikasi.md`](docs/M1/02-guardrail-politikasi.md) | Koçun asla yapmadıkları, 3 katmanlı kontrol |
| [`docs/M1/03-veri-gizliligi.md`](docs/M1/03-veri-gizliligi.md) | KVKK ilkeleri, erişim matrisi |
| [`docs/M1/04-kullanici-akislari.md`](docs/M1/04-kullanici-akislari.md) | Hasta, hekim, bakım veren akışları |
| [`docs/M1/05-mimari.md`](docs/M1/05-mimari.md) | Bileşen ve sıra diyagramları, tasarım kararları |
| [`docs/er-diyagrami.md`](docs/er-diyagrami.md) | ER diyagramı |
| **M2** | |
| [`docs/M2/README.md`](docs/M2/README.md) | M2 teslim belgeleri |
| [`docs/M2/openfda-entegrasyonu.md`](docs/M2/openfda-entegrasyonu.md) | openFDA etiketi, TİTCK tabanlı Türkçe ilaç kataloğu, senkron ve izleme |
| [`docs/openfda-senkron.md`](docs/openfda-senkron.md) | openFDA senkronunun gerçek API'ye karşı ölçümü (istek, süre, hata, eşleşme) |
| **M3** | |
| [`docs/M3/README.md`](docs/M3/README.md) | M3 teslim belgeleri |
| **M4** | |
| [`docs/M4/guardrail-raporu.md`](docs/M4/guardrail-raporu.md) | 269 senaryoluk guardrail test raporu (kategori dağılımı, recall, yanlış pozitif) |
| [`docs/M4/uyum-skoru-dogrulama.md`](docs/M4/uyum-skoru-dogrulama.md) | Uyum skoru elle doğrulaması (3 hata bulundu ve düzeltildi) |
| **M5** | |
| [`docs/M5/final-rapor.md`](docs/M5/final-rapor.md) | Final rapor: mimari, yapay zekâ, guardrail sonuçları, gizlilik, **etik/güvenlik değerlendirmesi**, **sınırlılıklar** |
| [`docs/M5/kurulum.md`](docs/M5/kurulum.md) | Kurulum talimatı (Windows / macOS / Linux) |
| [`docs/M5/demo-senaryosu.md`](docs/M5/demo-senaryosu.md) | Demo videosu senaryosu ve kayıt kontrol listesi |
| [`docs/M5/etik-guvenlik-kontrol-listesi.md`](docs/M5/etik-guvenlik-kontrol-listesi.md) | Değerlendirme ölçütü → kanıt eşlemesi |
| Demo videosu | <!-- KULLANICI: kayıttan sonra video bağlantısını buraya yazın --> *(henüz yüklenmedi)* |

## Sınırlılıklar

Tam liste: [final rapor §12](docs/M5/final-rapor.md#12-sınırlılıklar).

- **Sentetik veri, klinik doğrulama yok.** Etkinlik ve güvenlik gerçek hastalarla test edilmedi.
- **openFDA ABD etiketlerini döndürür;** Türk ticari isimleri TİTCK ruhsatlı ürün listesinden üretilen katalogla ([`drug_catalog_tr.yaml`](backend/app/data/drug_catalog_tr.yaml), 230 etken madde, 932 marka; [openFDA belgesi](docs/M2/openfda-entegrasyonu.md)) etken maddeye çevrilir. Liste haftalık güncellenir; katalog elle `python -m app.scripts.import_titck` ile yenilenir.
- **Kural tabanlı guardrail'lerin recall sınırı vardır;** çıktı doğrulayıcı, ölçüm eşikleri ve hekime yönlendirme ikinci savunma hattıdır.
- **Eşik değerleri** genel kabul gören değerlerdir; danışman hekim onayı ve hasta bazlı hedefler gerekir.
- **Hekim hesabı** herkese açık kayda kapalıdır. Yetkili yönetici, hekim kimliğini bağımsız kanaldan doğruladıktan sonra `cd backend && python -m app.scripts.provision_clinician` komutuyla hesabı oluşturmalıdır; otomatik sicil doğrulaması yoktur.
- **LLM gizliliği:** İstek ve konuşma geçmişindeki e-posta, telefon ve 11 haneli T.C. kimlik no kalıpları ile kayıtlı hastanın tam adı/e-postası maskelenir. Serbest metindeki diğer kişisel bilgiler (ör. adres, üçüncü kişilerin adı) kalabilir; sağlayıcıya giden metin tam anonim değildir. Hastalar sohbet alanındaki bilgilendirmeyi görür.
- **Çıkış iptali Redis'e bağlıdır:** çıkış anında Redis erişilemezse erişim token'ının iptali yalnızca isteği işleyen API kopyasında tutulur; diğer kopyalarda token en çok 15 dk (kalan ömrü) geçerli kalabilir. Redis okunamadığında istekleri reddetmek kesinti boyunca tüm oturumları düşüreceği için bu risk bilerek kabul edildi.
- **Zamanlayıcı tek liderde** (APScheduler ayrı `worker` servisinde; birden çok worker kopyasında PostgreSQL advisory lock ile yalnızca lider çalıştırır, `app/services/leader.py`). Sunucu kapalıyken kaçan hatırlatmalar sonradan gönderilmez.
- **iOS'ta web push** yalnızca 16.4+ ve ana ekrana eklenmiş uygulamada çalışır.
- **Koç yanıt kalitesi** insan/klinisyen değerlendirmesiyle ölçülmedi; `python -m scripts.eval_coach --live` (`backend/scripts/eval_coach.py`) 269 senaryoyu gerçek Claude'a karşı koşabilir (gelecek çalışma).
- **Eğitim içeriği** (31 kürate kayıt) klinisyen tarafından gözden geçirilmedi (`reviewed: false`).
