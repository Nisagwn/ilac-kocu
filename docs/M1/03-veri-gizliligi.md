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

![veri-akislari-guven-sinirlari](diyagramlar/veri-akislari-guven-sinirlari.png)

<details><summary>Mermaid kaynağı</summary>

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

</details>

## 4. Teknik önlemler

- Şifreler bcrypt ile hash'lenir; erişim JWT'si kısa ömürlüdür (15 dk). Oturum, her kullanımda döndürülen bir yenileme token'ıyla sürer; çıkışta iki token da iptal edilir.
- JWT tarayıcı JavaScript'ine verilmez: Next.js sunucusunda httpOnly çerezde tutulur, tarayıcı yalnızca aynı kökenli proxy ile konuşur.
- Giriş ve kayıt uç noktalarında IP ve e-posta başına istek sınırı uygulanır (kaba kuvvet denemelerine karşı).
- Hekim veya bakım verenin hasta verisine her erişimi bir erişim kaydına yazılır (sağlık değeri olmadan); hasta "verilerime kimler baktı" listesini görebilir.
- Service worker sağlık verisini önbelleğe almaz; yalnızca kişisel veri içermeyen uygulama kabuğu saklanır.
- Tüm trafik HTTPS; TLS Nginx'te sonlandırılır. Nginx güvenlik başlıklarını ekler: HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy.
- API, web, veritabanı ve Redis dışarıya açılmaz; tek giriş noktası Nginx'tir. Nginx `X-Forwarded-For`'u istemci IP'siyle yeniden yazar, API yalnızca Nginx'ten gelen bu başlığa güvenir.
- Kullanıcı başına token bucket rate limit, hesap başına veri kazıma (scraping) girişimlerini sınırlar.
- Loglar yapılandırılmış JSON'dur ve request ID taşır; sağlık değeri, mesaj içeriği ve token loglanmaz. Dağıtık izlerde (OpenTelemetry) yalnızca rota şablonu ve süre bulunur.
- Gizli anahtarlar `.env` / ortam değişkeni, repoda yok.
- Veritabanı yedekleri şifreli; demo ortamında yalnızca sentetik veri kullanılır.
- Guardrail olayları (engellenen yanıtlar) mesaj içeriği olmadan loglanır.

## 5. Sınırlılık

Bu bir ders projesidir; gerçek hasta verisiyle kullanılmadan önce VERBİS kaydı, hukuki inceleme ve sağlık bakanlığı mevzuatına uygunluk değerlendirmesi gerekir. Demo yalnızca sentetik verilerle yapılır.

