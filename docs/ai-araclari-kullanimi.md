# AI Tools Usage — çalışma kaydı

Final rapordaki zorunlu "AI Tools Usage" bölümü bu kayıttan derlenecektir. Her teslimde hangi aracın hangi amaçla kullanıldığı ve hangi kısımların kendi katkım olduğu yazılır.

## Kullanılan araçlar

| Araç | Ne için |
|---|---|
| Claude Code (Anthropic) | Belge metinlerinin yazılması, mimari öneriler, Mermaid diyagramları, kodun yazılması ve testlerin çalıştırılması; büyük işlerde paralel alt ajanlarla |
| Mermaid CLI | Diyagramların PNG'ye çevrilmesi (Claude Code tarafından çalıştırıldı) |

## Teslim bazında kayıt

| Teslim | Araç | Kullanım amacı | Kendi katkım |
|---|---|---|---|
| M1 | Claude Code | Proje tanımına göre M1 belgelerinin (öneri, kullanıcı akışları, guardrail politikası, veri gizliliği, sistem mimarisi, taslak ER diyagramı) metinlerinin yazılması; 18 diyagramın Mermaid ile çizilmesi ve PNG'ye çevrilmesi; belgelerin proje tanımını karşılayıp karşılamadığının denetlenmesi; reverse proxy, load balancing, rate limit, idempotency, circuit breaker, kuyruk/DLQ gibi backend özelliklerinin önerilmesi; LLM seçenekleri (DeepSeek, Claude, ücretsiz modeller) için fiyat ve yetenek araştırması | Teslimleri tek seferde değil, takvime göre parça parça ve yeni bir repoda yürütme kararı; backend'in derinliğini gösterecek özelliklerin (load balancer, rate limit, reverse proxy vb.) eklenmesini isteyip mimariye dahil edilmelerine karar vermem; LLM'in baştan sabitlenmeyip adaylar denenerek seçilmesi kararı ve DeepSeek'i maliyet açısından aday olarak önermem; diyagramların görsel olarak eklenmesini istemem; belgeleri ve diyagramları gözden geçirip mimarideki değişiklikleri sorgulamam |
| M2–M4 hazırlığı (geliştirme) | Claude Code (5 paralel alt ajan) | İlaç kataloğu ve openFDA senkronu, API platform katmanı (`/v1`, token bucket rate limit, Idempotency-Key, ETag, sayfalama, sağlık uçları), Nginx + 3 API kopyası, gözlemlenebilirlik (Prometheus, Grafana, Jaeger) ve k6 yük testi, circuit breaker, DLQ, lider worker, haftalık özet, koç değerlendirme seti, hekim paneli klinik özet kartı ve eğitim içeriği onay ekranı kodlarının ve testlerinin yazılması; dalların birleştirilmesi ve doğrulama (656 test) | İlaç eklerken serbest metin girilip openFDA'dan bilgi gelmemesi sorununu fark etmem ve ilacın listeden seçilmesi fikrini önermem; eksiklerin hepsinin tamamlanmasını istemem; ajanlarla çalışma ve kesintide devam edilebilmesi için yapılacakların bir dosyaya yazılması kararı; GitHub'daki iki farklı sürümden hangisinin tutulacağına karar vermem |
| M2 | Claude Code (alt ajan) | M2 kodunun kaynak geliştirme dalından ayrıştırılıp bu repoya küçük commit'lerle taşınması; M4 koduna bağımlılıkların koparılması (metin normalleştirmenin `services/text.py`'ye, vektör sütun tipinin `db_types.py`'ye alınması, `/drugs/label`'dan RAG eklemesinin ve hasta uçlarından koç/klinik içgörü bağımlılıklarının çıkarılması); M2 kapsamına uygun testlerin, PostgreSQL testlerinin (model ↔ migration uyumu), CI iş akışının, Docker Compose + nginx yapılandırmasının, duman testi betiğinin ve `docs/M2` belgelerinin hazırlanması | M2'ye yalnızca veritabanı ve backend'in girmesi, koç/LLM/RAG ile arayüzün sonraki teslimlere bırakılması kararı; serbest metinle eklenen ilaçlara bilgi gelmemesi sorununa karşı ilacın katalogdan seçilmesi fikri ve bilinen sınırlılıkların (elle derlenmiş ilaç listesi, gerçek API'ye karşı denenmemiş openFDA senkronu) giderilmesini istemem; Türkçe ilaç listesinin resmî TİTCK listesine dayandırılması kararı; commit'lerde AI imzası olmaması kuralını koymam ve imzalı commit'i fark etmem |
| M3 | Codex (OpenAI) | Arayüz ve MVP servislerini M3 kapsamına uyarlama, teslim belgeleri, migration ve testleri yürütme | M3 aktarımını parçalara bölme ve her paketin hangi aşamada teslim reposuna gönderileceğini belirleme |
| M4 | Claude Code (1 alt ajan) | Geliştirme reposu ile teslim reposunun karşılaştırılıp birleştirilmesi (iki tarafta yalnız birinde olan güvenlik işlerinin ve testlerin taşınması); alt ajanla M1–M3 yüzeylerinde güvenlik taraması (kimlik doğrulama, rol/IDOR, CSRF, push, proxy, girdi doğrulama, compose); bulunan açıkların küçük commit'lerle düzeltilmesi ve her düzeltme için regresyon testi; bağımlılık yamaları (Next.js, postcss, semver, OpenTelemetry) ve CI'a pip-audit / npm audit eklenmesi | İki reponun bir kereliğine eşitlenmesi, bundan sonra işin önce geliştirme reposunda yapılıp teslim reposuna takvime göre aktarılması kararı; M4 kapsamında M1–M3'teki güvenlik açıklarının da aranmasını istemem; tüm işlerin küçük commit'lerle yapılmasını istemem |
| M5 | | | |

## Notlar

- Commit'lerde AI imzası kullanılmaması kuralı konmuştur. Bir istisna: M2'deki `c0bdb6a` commit'inin mesajında alt ajanın eklediği `Co-Authored-By: Claude` satırı kalmıştır. Ana dal korumalı olduğu için geçmiş yeniden yazılamamıştır; tekrar etmemesi için yerelde imzalı commit mesajını reddeden bir `commit-msg` kancası kullanılmaktadır. AI kullanımı bu belgede ve final raporda beyan edilir.
- Yapay zekânın ürettiği kod, teslim edilmeden önce okunup anlaşılarak repoya alınacaktır; her teslimde bu tabloya o teslime ait satır eklenecektir.
