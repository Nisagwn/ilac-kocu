# M4 Güvenlik İncelemesi

İnceleme kapsamı: LLM istemcisi, araç çağrıları, RAG araması, maliyet kontrolü ve sohbet/özet akışları (ilk bölüm) ile M1–M3 yüzeyleri: kimlik doğrulama, rol bazlı erişim, CSRF, web push, Next.js proxy, girdi doğrulama ve Docker Compose (ikinci bölüm).

## Bulgu ve düzeltme

- **OpenRouter hedef adresinin yapılandırılabilir olması (orta, anahtar sızıntısı riski):** istemci `OPENROUTER_BASE_URL` değerine Bearer API anahtarını ekliyordu. Dağıtım ortamı yanlış ya da kötü niyetli bir URL içerirse anahtar resmi servis dışındaki hosta gidebilirdi. Hedef uygulamada adres `https://openrouter.ai/api/v1` olarak sabitlendi; `.env` üzerinden değiştirilemiyor. Regresyon testi istemcinin resmi HTTPS adresini kullandığını kontrol ediyor.
- **LLM aktarımının kullanıcıya açıklanmaması ve anahtarla kendiliğinden açılması (orta, sağlık verisi mahremiyeti):** API anahtarını eklemek koçun serbest metnini ve hasta özetlerini harici sağlayıcıya gönderiyordu; ekranda bu aktarım açıklanmıyordu. `LLM_PROCESSING_ENABLED` varsayılanı `false` yapıldı, koçta aktarım bildirimi gösteriliyor ve günlük not açıklaması düzeltildi. Kullanıcı başına ayrı LLM onay kaydı hâlâ yok; gerçek hasta verisiyle kullanımdan önce bu akış eklenmelidir.

## İncelenen kontroller

- LLM araçları hasta kimliğini model girdisinden almaz; istek sahibinin hasta kimliği sunucu tarafından araca bağlanır.
- Araçların tarih aralığı 7 veya 30 günle sınırlandırılır; kaynak kimlikleri yalnızca gerçekten aranan eğitim içeriklerinden kabul edilir.
- Bilinen e-posta, telefon, T.C. kimlik numarası ve hastanın kayıtlı adı/e-postası sağlayıcı çağrısından önce maskelenir. Serbest metindeki her kimliği yakalama garantisi yoktur.
- Acil belirti ve doz sorusu filtreleri LLM'den önce çalışır; LLM yanıtı da deterministik çıktı filtresinden geçer.
- Model/sağlayıcı hata ve zaman aşımında kural tabanlı yedek kullanılır. API anahtarları loglanmaz; provider hata mesajının gövdesi loglanmaz.

## Sınır

Aylık harcama denetimi, sağlayıcı çağrısından önce kaydedilmiş kullanımı kontrol eder ve yanıt sonrasında kullanımı yazar. Aynı anda başlayan çağrılar bütçe kaydı oluşmadan önce denetimden geçebileceğinden bu değer mutlak harcama tavanı değildir; dağıtımda sağlayıcı tarafındaki kota da etkinleştirilmelidir.

## M1–M3 yüzeylerinin incelenmesi (M4 kapsamında)

Kimlik doğrulama, refresh token rotasyonu, rol kontrolü ve IDOR tarafında açık bulunmadı (yetkisiz erişim 404, rol veritabanından okunur, alt kaynaklarda `patient_id` eşleşmesi denetlenir). Bulunan sorunlar kötüye kullanım ve bilgi sızıntısı türündendir; her biri regresyon testiyle düzeltildi.

| Önem | Bulgu | Düzeltme |
|---|---|---|
| Orta | Acil belirti / kendine zarar mesajları her seferinde yeni kritik uyarı açıyordu; mesaj döngüsüyle hekim paneli sahte uyarılarla doldurulup gerçek aciller gömülebilirdi | Hasta 112 yanıtını her mesajda alır; aynı türde açık kritik uyarı 30 dk içinde varsa yenisi açılmaz (doz sorusu için 24 saat) |
| Orta | Parolası bilinen `@demo.local` hesapları her ortamda açılabiliyordu | `DEMO_MODE` (varsayılan `false`): kapalıyken demo hesapları giriş yapamaz, token'ları ve yenilemeleri reddedilir, seed demo hesabı oluşturmaz, giriş ekranında demo düğmeleri görünmez |
| Orta | Harici LLM aktarımı yalnızca API anahtarı eklenince açılıyordu | `LLM_PROCESSING_ENABLED` açık onayı (ilk bölüme bakınız) |
| Orta-düşük | Push aboneliği sayısında sınır yoktu (deneme bildirimi ve zamanlayıcı her biri için dış istek atar) | Kullanıcı başına en çok 10 abonelik; fazlasında en eskisi silinir |
| Düşük | Endpoint URL'sini bilen biri başka kullanıcının push aboneliğini kendine çekebiliyordu | Başka kullanıcıdaki abonelik yalnızca şifreleme anahtarları da aynıysa (aynı tarayıcı) devredilir, değilse 409 |
| Düşük | Hekim atama / bakım veren ekleme yanıtı e-postanın kayıtlı olup olmadığını gösteriyordu | Bu uçlarda hasta başına saatte 10 deneme sınırı |
| Düşük | Uyarı onay ucu, atanmamış hastanın uyarısı için farklı mesaj döndürerek uyarı id'lerinin varlığını sızdırıyordu | İki durumda da aynı 404 yanıtı |
| Düşük | Yan etkili GET uçları (openFDA etiketi ortak tabloya yazılır, canlı özet LLM bütçesi tüketir) CSRF denetiminin dışındaydı | `/api/proxy` başka siteden gelen GET'i de reddeder |
| Düşük | Proxy `..` segmentlerini iletebiliyordu (`/v1` dışına yol geçişi olasılığı) | `.`/`..` içeren yollar 400 |
| Düşük | Ölçümlerde fizyolojik sınır ve geçmiş tarih sınırı yoktu | Kan şekeri 20–600 mg/dL, tansiyon 50–300 / 30–200 mmHg ve diyastolik < sistolik, en çok 1 yıl geriye; günlük not için de 1 yıl |
| Düşük | Next.js yenileme önbelleği 30 sn boyunca eski token'a yeni çift veriyordu | Pencere 5 sn |
| Düşük | Compose'da PostgreSQL `ilac/ilac`, Grafana `admin/admin` varsayılanları | `POSTGRES_PASSWORD` ve `GRAFANA_ADMIN_PASSWORD` zorunlu; boşsa compose başlamaz |
| Düşük | openFDA arama ifadesine kullanıcı girdisinden tırnak/operatör girebiliyordu | Bileşenler harf, rakam, boşluk ve tireye indirgenir |
| Düşük | Push hata logu servis yanıtını/endpoint URL'sini içerebiliyordu | Yalnızca abonelik kimliği ve hata türü loglanır |
| Düşük | Yalnızca boşluktan oluşan koç mesajı kabul ediliyordu | 422 |
| Bağımlılık | Next.js, postcss, semver ve OpenTelemetry güvenlik bildirimleri | Sürümler yükseltildi; CI'da `pip-audit` ve `npm audit --audit-level=moderate` |

**Kabul edilen risk:** Çıkış anında Redis erişilemezse erişim token'ının iptali yalnızca isteği işleyen API kopyasında tutulur; diğer kopyalarda token en çok 15 dk geçerli kalabilir. Redis okunamadığında istekleri reddetmek kesinti boyunca tüm oturumları düşüreceği için bu risk bilerek kabul edildi (README → Sınırlılıklar).
