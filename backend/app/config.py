from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "İlaç Uyumu Koçu API"
    timezone: str = "Europe/Istanbul"  # ilaç saatleri bu saat diliminde yorumlanır
    database_url: str = "postgresql+psycopg://ilac:ilac@localhost:5432/ilac_kocu"

    # Senkron uçların koştuğu iş parçacığı havuzu (anyio; varsayılan 40). Veritabanı havuzundan (5+10) çok
    # daha büyük olmalı: aksi halde yük altında tüm iş parçacıkları bağlantı beklerken, bağlantıyı tutan
    # istekler devam etmek için iş parçacığı bulamaz ve pool_timeout (30 sn) dolana kadar kilitlenir.
    # Süreç başına eşzamanlı istek ayrıca uvicorn --limit-concurrency ile sınırlanır (docker-compose.yml).
    threadpool_tokens: int = 200

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 15  # erişim token'ı kısa ömürlü; oturum yenileme token'ıyla sürer
    refresh_token_days: int = 14  # yenileme token'ı ömrü (her kullanımda döndürülür)
    # Bilinen parolalı sentetik demo hesapları (@demo.local) yalnızca yerel demo ortamında açılır
    demo_mode: bool = False

    # --- Giriş/kayıt istek sınırı ---
    login_ip_limit: int = 5  # IP başına, login_ip_window_seconds içinde
    login_ip_window_seconds: int = 60
    login_email_limit: int = 10  # e-posta başına, login_email_window_seconds içinde
    login_email_window_seconds: int = 900
    register_ip_limit: int = 5  # IP başına saatlik kayıt
    register_ip_window_seconds: int = 3600
    # Hekim atama / bakım veren ekleme (e-postayla hesap arama): hasta başına saatlik deneme. Yanıt hesabın
    # var olup olmadığını gösterdiği için toplu e-posta sorgulamasını (hesap keşfi) sınırlar.
    account_lookup_limit: int = 10
    account_lookup_window_seconds: int = 3600
    # --- Kullanıcı başına genel istek sınırı (token bucket, app/platform.py) ---
    rate_limit_enabled: bool = True  # testlerde kapalı (tests/conftest.py)
    rate_limit_write_per_minute: int = 60  # POST/PUT/PATCH/DELETE
    rate_limit_read_per_minute: int = 300  # GET/HEAD
    rate_limit_coach_per_minute: int = 10  # POST /coach/chat ve /coach/jobs (acil belirti mesajları hariç)
    # Hasta başına kayıt sınırları: gerçek kullanımın çok üstünde; döngüyle yazılan kayıtlar hekim panosunu
    # (uyum hesabı ilaç × saat × gün ile büyür) ve uyarı listesini doldurmasın
    max_medications_per_patient: int = 100  # pasif ilaçlar dahil
    medication_changes_per_day: int = 100
    measurements_per_day: int = 200
    idempotency_ttl_hours: int = 24  # Idempotency-Key kayıtlarının saklanma süresi
    # X-Forwarded-For yalnızca bu adreslerden (IP ya da CIDR) gelen isteklerde dikkate alınır.
    # Varsayılan: aynı makinedeki Next.js sunucusu. Docker'da web konteynerinin ağı eklenmeli
    # (ör. ["172.16.0.0/12"]) ve API portu dışarıya açılmamalıdır.
    trusted_proxies: list[str] = ["127.0.0.1", "::1"]

    openfda_base_url: str = "https://api.fda.gov/drug/label.json"
    openfda_api_key: str | None = None
    redis_url: str | None = None  # varsa openFDA etiket önbelleği Redis'te, yoksa süreç içi

    # --- M4: RAG (eğitim içeriği) ---
    # "local" (çevrimdışı, deterministik) | "voyage" (VOYAGE_API_KEY gerekir)
    # | "fastembed" (anlamsal, çok dilli; requirements-ml.txt gerekir, yoksa yerel embedding'e düşer)
    embedding_provider: str = "local"
    voyage_api_key: str | None = None  # sorgu metni dışarı gider: LLM_PROCESSING_ENABLED=true da gerekir
    voyage_model: str = "voyage-3.5-lite"
    fastembed_model: str = "intfloat/multilingual-e5-small"  # 384 boyut (vector(384) sütunu, migration yok)
    fastembed_cache_dir: str | None = None  # model dosyalarının indirileceği dizin (boş = fastembed varsayılanı)
    rag_min_score: float = 0.25  # bu hibrit skorun altındaki sonuçlar döndürülmez

    # --- Gözlemlenebilirlik (app/observability.py) ---
    metrics_enabled: bool = True  # /metrics (Prometheus); false ise 404
    # Worker metrikleri: worker süreci (koç LLM çağrıları burada) bu portta Prometheus sunar; yalnız iç ağ
    worker_metrics_port: int = 9101
    metrics_token: str | None = None  # tanımlıysa /metrics için "Authorization: Bearer <token>" zorunlu

    cors_origins: list[str] = ["http://localhost:3000"]

    # Web push (VAPID) — anahtar üretimi: README "VAPID anahtarı üretimi"
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str = "mailto:admin@example.com"
    # Push aboneliği endpoint'i yalnızca bu tarayıcı push servislerine (ya da alt alan adlarına) işaret edebilir.
    # Sunucu bildirimi endpoint'e kendisi POST eder: serbest URL iç ağa istek yaptırmaya (SSRF) açık olurdu.
    push_allowed_hosts: list[str] = [
        "fcm.googleapis.com",  # Chrome, Edge, Android
        "push.services.mozilla.com",  # Firefox (updates.push.services.mozilla.com)
        "push.apple.com",  # Safari (web.push.apple.com)
        "notify.windows.com",  # eski Edge / Windows (*.notify.windows.com)
    ]
    reminders_enabled: bool = True  # doz hatırlatma zamanlayıcısı (VAPID anahtarları da gerekir)
    # Zamanlayıcı normalde kuyruk işçisinde (python -m app.worker) çalışır; tek süreçli geliştirme için True
    run_scheduler_in_api: bool = False

    # --- Asenkron koç işleri (POST /coach/jobs, app/worker.py) ---
    coach_job_stale_minutes: int = 10  # bu süreden uzun "running" kalan işler işçi açılışında kurtarılır
    # En fazla bu kadar deneme (üstel bekleme: base, 2*base, ...); sonra iş DLQ'ya (Redis "coach:jobs:dlq")
    # alınır, durumu "failed" olur ve hastaya güvenli yedek yanıt yazılır
    coach_job_max_attempts: int = 3
    coach_job_backoff_seconds: float = 2.0

    # --- Dayanıklılık: devre kesici (app/services/circuit_breaker.py) ---
    circuit_breaker_enabled: bool = True
    circuit_breaker_failure_threshold: int = 5  # window içinde bu kadar hata -> devre açılır
    circuit_breaker_window_seconds: int = 60
    circuit_breaker_recovery_seconds: int = 30  # açık kalma süresi; sonra tek deneme (yarı açık)

    # --- Worker lider seçimi (PostgreSQL advisory lock; SQLite'ta her zaman lider) ---
    leader_lock_id: int = 724_311_001  # pg_try_advisory_lock anahtarı
    leader_retry_seconds: int = 15  # lider olmayan kopya bu aralıkla kilidi yeniden dener

    # --- Zamanlanmış haftalık özet (liderde) ---
    weekly_summary_enabled: bool = True
    # APScheduler cron alanları; saat dilimi settings.timezone (varsayılan Europe/Istanbul)
    weekly_summary_day_of_week: str = "mon"
    weekly_summary_hour: int = 7
    weekly_summary_minute: int = 0

    # --- M4: LLM koç ---
    # Sağlayıcı: "auto" (OPENROUTER_API_KEY varsa OpenRouter, yoksa ANTHROPIC_API_KEY varsa Anthropic),
    # "openrouter" ya da "anthropic"
    llm_provider: str = "auto"
    anthropic_api_key: str | None = None
    openrouter_api_key: str | None = None
    # OpenRouter adresi kodda sabittir (app/services/llm/openrouter.py): API anahtarı .env'deki keyfi bir hosta gitmesin
    # Açık dağıtım onayı: yalnızca API anahtarı eklemek sağlık metninin API dışına çıkmasına yetmez.
    # Onay ve gizlilik değerlendirmesinden sonra bilerek true yapılır; false iken koç kural tabanlı çalışır.
    llm_processing_enabled: bool = False
    # Sağlık verisi: yalnızca istemleri saklamayan/eğitimde kullanmayan sağlayıcılara yönlendir ("allow" ile kapatılır)
    openrouter_data_collection: str = "deny"
    # "auto": anahtar varsa LLM, yoksa kural tabanlı; "claude": aynı (anahtar şart); "rule": daima kural tabanlı
    coach_provider: str = "auto"
    # Boşsa sağlayıcıya göre varsayılan: Anthropic "claude-opus-5-5", OpenRouter "anthropic/claude-sonnet-5.5"
    llm_model: str = ""
    llm_effort: str | None = "low"  # low|medium|high|xhigh|max; boş = model varsayılanı (Haiku 4.5'te boş bırakın)
    llm_max_tokens: int = 2048  # yanıt başına üst sınır (düşünme + metin)
    llm_max_tool_iterations: int = 4  # tool-use döngüsü en fazla bu kadar model çağrısı yapar
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 1
    llm_server_fallbacks: bool = True  # güvenlik reddinde sunucu tarafı yedek model (fallbacks="default")
    llm_history_messages: int = 6  # bağlam için gönderilen son koç sohbeti mesajı sayısı
    # Maliyet limitleri
    llm_daily_patient_requests: int = 30  # hasta başına günlük LLM koç isteği
    llm_daily_patient_tokens: int = 300_000  # hasta başına günlük token (girdi + önbellek yazma + çıktı)
    llm_daily_summary_requests: int = 3  # hasta başına günlük LLM özet üretimi
    llm_monthly_budget_usd: float = 50.0  # tüm LLM kullanımı için aylık tavan (USD)

    @property
    def vapid_configured(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)

    @property
    def llm_backend(self) -> str | None:
        """Kullanılacak LLM sağlayıcısı ("openrouter" | "anthropic") ya da anahtar yoksa None."""
        p = self.llm_provider.lower()
        if p == "openrouter":
            return "openrouter" if self.openrouter_api_key else None
        if p == "anthropic":
            return "anthropic" if self.anthropic_api_key else None
        if self.openrouter_api_key:
            return "openrouter"
        if self.anthropic_api_key:
            return "anthropic"
        return None

    @property
    def model_name(self) -> str:
        if self.llm_model:
            return self.llm_model
        return "anthropic/claude-sonnet-5.5" if self.llm_backend == "openrouter" else "claude-opus-5-5"

    @property
    def llm_enabled(self) -> bool:
        return (
            self.llm_processing_enabled
            and self.llm_backend is not None
            and self.coach_provider.lower() != "rule"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
