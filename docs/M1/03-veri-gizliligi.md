# Veri Gizliliği Yaklaşımı

Platform özel nitelikli kişisel veri (sağlık verisi) işler. Yaklaşım KVKK'nın sağlık verisine ilişkin ilkelerini ve "privacy by design" ilkesini temel alır.

## 1. İlkeler

| İlke | Uygulama |
|---|---|
| Veri minimizasyonu | TC kimlik no, adres, telefon toplanmaz. Hasta için yalnızca ad, e-posta, doğum yılı, hastalık türü tutulur. |
| Amaçla sınırlılık | Veri yalnızca uyum takibi ve hekim bilgilendirmesi için kullanılır; reklam/analitik üçüncü taraf yok. |
| Açık rıza | Hasta verisi için kayıt onayı alınır. LLM aktarımı ayrıca sunucuda `LLM_PROCESSING_ENABLED=true` ile açılır; kullanıcı başına LLM onayı henüz uygulanmamıştır. Gerçek hasta verisi bu ders demosunda kullanılmamalıdır. |
| Erişim kontrolü | Rol bazlı yetki (aşağıda), tüm yetki kontrolleri backend'de yapılır. |
| Silme hakkı | Hasta hesabını sildiğinde kişisel veriler silinir, istatistik için yalnızca anonim toplamlar kalır. |

## 2. Rol bazlı erişim matrisi

| Kaynak | Hasta | Hekim | Bakım veren |
|---|---|---|---|
| Kendi profil | Oku/Yaz | — | — |
| İlaç planı | Oku/Yaz (kendi) | Oku (atanmış hastalar) | Oku (bağlı hasta) |
| Doz kayıtları | Oku/Yaz (kendi) | Oku | Oku |
| Ölçümler | Oku/Yaz (kendi) | Oku | Oku |
| Koç mesajları | Oku/Yaz (kendi) | Yalnızca risk bayraklı mesajlar | — |
| Uyarılar (alerts) | Oku | Oku / Kapat | Oku |
| Haftalık özet | Oku | Oku | Oku |

Yetkisiz erişimde kaynak varlığını sızdırmamak için **404** döner.

## 3. LLM'e giden veri

- Kayıtlı ad/e-posta ve bilinen Türkiye telefon/T.C. kimlik numarası biçimleri maskelenir. Bu en iyi çabadır; serbest metindeki tüm kimlikleri tespit etmez. Koç ayrıca mesaj metnini, ilaç adlarını, ilaç planı alanlarını ve gerekli sayısal özetleri alabilir.
- Tool'lar yalnızca o oturumdaki hastanın verisine erişebilir (hasta kimliği sunucu tarafında bağlanır, model parametre olarak veremez).
- LLM aktarımı varsayılan olarak kapalıdır. Yalnızca yetkili dağıtım yöneticisi `LLM_PROCESSING_ENABLED=true` ile açabilir; OpenRouter seçilirse veri toplama tercihi `deny` gönderilir. Bu tercih sağlayıcı sözleşmesi ve veri konumu denetiminin yerini tutmaz.
- **Veri konumu ve kullanıcı onayı:** sağlayıcı Anthropic veya OpenRouter olabilir; gerçek yönlendirme/işleme konumu sağlayıcı ve seçilen modele bağlıdır. Kullanıcı başına ayrı LLM onay kaydı henüz yoktur. Gerçek hasta verisiyle kullanım öncesinde sağlayıcı/ülke açıklaması ve kullanıcı onay akışı eklenmelidir.

## Veri akışları ve güven sınırları

```mermaid
flowchart LR
    subgraph T1["Güvenilmeyen bölge: kullanıcı cihazı"]
        BR["Tarayıcı / PWA<br/>JWT'ye erişemez"]
    end
    subgraph T2["Uygulama sunucuları: güvenilen bölge"]
        PX["Next.js proxy<br/>httpOnly çerez → Bearer"]
        API["FastAPI<br/>rol kontrolü + guardrail"]
        DB[("PostgreSQL + pgvector<br/>tüm sağlık verisi burada")]
        RD[("Redis<br/>önbellek ve sayaç")]
    end
    subgraph T3["Üçüncü taraf servisler"]
        LLM["LLM sağlayıcısı<br/>yalnızca açık sunucu ayarıyla<br/>maskelenmiş ama sağlık içerebilen metin"]
        FDA["openFDA<br/>yalnızca ilaç etken madde adı"]
        PUSH["Web push servisi<br/>sağlık verisi YOK<br/>genel hatırlatma metni"]
    end
    BR -- "HTTPS" --> PX
    PX -- "Authorization Bearer" --> API
    API <--> DB
    API <--> RD
    API -- "özet sayılar, mesaj" --> LLM
    API -- "ilaç adı" --> FDA
    API -- "bildirim yükü" --> PUSH
    PUSH -.-> BR
```

## 4. Teknik önlemler

- Şifreler bcrypt ile hash'lenir; JWT kısa ömürlü (15 dk; yenileme token rotasyonu ve çıkışta iptal — bkz. §6).
- Tüm trafik HTTPS (production); gizli anahtarlar `.env` / ortam değişkeni, repoda yok.
- Veritabanı yedekleri şifreli; demo ortamında yalnızca sentetik veri kullanılır.
- Guardrail olayları (engellenen yanıtlar) mesaj içeriği olmadan loglanır.

## 5. Sınırlılık

Bu bir ders projesidir; gerçek hasta verisiyle kullanılmadan önce VERBİS kaydı, hukuki inceleme ve sağlık bakanlığı mevzuatına uygunluk değerlendirmesi gerekir. Demo yalnızca sentetik verilerle yapılır.

## 6. Uygulanan iyileştirmeler

**Oturum güvenliği**
- Erişim JWT'si artık **15 dk** ömürlüdür (`JWT_EXPIRE_MINUTES`) ve benzersiz bir `jti` taşır. Oturum, opak bir **yenileme token'ı** (14 gün, `REFRESH_TOKEN_DAYS`) ile sürer; veritabanında (`refresh_tokens`) yalnızca SHA-256 özeti saklanır.
- Yenileme token'ı her kullanımda **döndürülür** (eskisi iptal, yenisi verilir). İptal edilmiş bir token yeniden gelirse çalınma varsayılır ve kullanıcının **tüm** yenileme token'ları iptal edilir.
- **Çıkış** (`POST /auth/logout`) yenileme token'ını iptal eder ve erişim token'ının `jti`'sini kalan ömrü kadar iptal listesine ekler (Redis `jwt:deny:<jti>`; Redis yoksa süreç içi liste). İptal listesindeki token her istekte reddedilir.
- Tarayıcıda iki token da httpOnly çerezdedir; yenileme çerezi `SameSite=Strict` ve yalnızca `/api` yoluna (Next.js route handler'ları) gönderilir. Proxy, 401 aldığında oturumu bir kez sunucu tarafında yeniler ve isteği tekrarlar.

**Giriş/kayıt istek sınırı**
- Giriş: IP başına 5 deneme/dk ve e-posta başına 10 deneme/15 dk (başarılı ya da başarısız her deneme sayılır); kayıt: IP başına 5/saat. Aşımda `429` + `Retry-After`.
- *Güven varsayımı:* IP, bağlantının karşı ucudur; `X-Forwarded-For` yalnızca `TRUSTED_PROXIES` (varsayılan `127.0.0.1`, `::1`) içindeki bir adresten (Next.js sunucusu) gelirse ve en sağdaki değeri kullanılarak dikkate alınır. Next.js giriş/proxy rotaları istemci IP'sini bu başlıkla iletir. Production'da Next.js'in önündeki ters proxy bu başlığı istemci değerinin üzerine yazmalı, API portu (8000) dışarıya açılmamalı ve Docker'da web konteynerinin ağı `TRUSTED_PROXIES`'e eklenmelidir. E-posta başına sınır IP'den bağımsızdır.

**Erişim kaydı (KVKK hesap verebilirlik)**
- Hekim veya bakım veren bir hastanın verisine eriştiğinde `access_logs` tablosuna bir satır yazılır: eriştiren kullanıcı, rolü, hasta, işlem (`read`/`write`), uç nokta yolu ve zaman. **Sağlık değeri yazılmaz.** Aynı istekte aynı hasta için tek satır oluşur; hastanın kendi erişimi kaydedilmez.
- Hasta, `GET /patients/me/access-log?days=30` ile (Özet ekranındaki "Verilerime kimler baktı" kartı) son erişimleri görür. Hasta silinince kayıtları da silinir; eriştiren hesap silinirse kayıt anonim olarak kalır.
- Sınırlılık: hekim panelindeki hasta listesi (`GET /patients`) ve toplu uyarı listesi tek tek hasta erişimi olarak kaydedilmez.
