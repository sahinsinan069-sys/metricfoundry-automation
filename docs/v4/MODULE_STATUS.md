# Modül durumu ve gerçek test kanıtı

Test ortamı: Python 3.12, FFmpeg, Pillow, tek çekirdekli sandbox. **107 test, 107 geçti** (`reports/test_results.txt`).
Kanıt TÜRÜ: yalnızca sandbox birim/entegrasyon testi. Gerçek depo kodu görülmedi; gerçek GitHub Actions koşusu YOK;
gerçek YouTube yüklemesi YOK. Bu yüzden hiçbir modül "TAMAMLANDI VE TEST EDİLDİ" sayılmadı.

| Modül | Durum | Test (geçen) | Açık engel / sınır |
|---|---|---|---|
| quality_policy.py | KODLANDI, TEST BEKLİYOR | 28 | Mevcut `publish_queue.py`/`record_batch.py` ile entegre edilmedi (kod görülmedi). Anahtara erişen adım sahte kayıt üretebilir (THREAT_MODEL). |
| whisper_script_match.py | KISMEN TAMAMLANDI | 10 | Metin eşleştirme + altyazı zamanlaması testli. **Whisper'ın kendisi çalıştırılmadı** (kurulu değil). Actions'ta ücretsiz CPU ile süre/kapasite doğrulanmadı → ÜCRETSİZ KAPASİTE ENGELİ (doğrulanmadı). Transkript fixture'ı gerçek Whisper çıktısı değildir. |
| visual_sampling.py | KODLANDI, TEST BEKLİYOR | 10 | Piksel düzeyinde yalnızca siyah/boş kare ve sahne zamanlaması. Görüntü–anlatım anlamsal uyumu doğrulanmaz; manifesti olmayan (eski renderer) videolar NOT_RUN → insan incelemesi. |
| factual_review.py | KISMEN TAMAMLANDI | 10 | Atıf tutarlılığı (alıntı ⊂ anlık görüntü, sayılar). Kaynakların doğruluğu ve ağdan doğrulama YOK. Kaynak anlık görüntülerini üreten araştırma adımı bu pakette YOK. Sayı sözcükleri ("three") kapsanmaz. |
| policy_check.py | KODLANDI, TEST BEKLİYOR | 7 | Beyan edilen lisansları denetler, doğruluğunu değil. `platform_policy.json` limitleri resmî belgeyle teyit EDİLMEDİ (`last_verified: null`). |
| quality_orchestrator.py | KODLANDI, TEST BEKLİYOR | (21 entegrasyon içinde) | `technical_report.json` biçimi varsayımdır; mevcut `quality_check.py` çıktısına uyarlanmalı. |
| test_quality_integration.py | TAMAMLANDI VE TEST EDİLDİ (sandbox) | 21 | Gerçek Actions'ta çalıştırılmadı. |
| check_enforce_readiness.py | KODLANDI, TEST BEKLİYOR | 3 (içinde) | `quality-enforce-readiness.yml` Actions'ta denenmedi. |
| render_generic.py | KISMEN TAMAMLANDI | 11 | Çalışıyor: kısa 1080×1920 ve uzun 1920×1080, 6 sahne türü, kamera hareketi, altyazı, manifest. **Yok:** Kokoro seslendirme entegrasyonu, karakter/Blender, 8–12 dk uzun video denemesi. Ölçüm (sandbox, 1 çekirdek): ≈1,1 sn render / 1 sn video; 10 dk video ≈ 11 dk. Actions runner'ında ölçülmedi. |
| content_inventory.py | KISMEN TAMAMLANDI | 10 | Mükerrer engelleme, dürüst puanlama, stok açığı, güvenli birleştirme testli. **Gerçek trend/araştırma kaynağı bağlı değil** (vidIQ/YouTube Analytics erişimi doğrulanmadı → ERİŞİM ENGELİ); trend yoksa "unmeasured" yazılır. Araştırma→senaryo otomasyonu yok. Katalog yalnızca 80 aday başlık. |
| Workflow YAML (3 dosya) | KODLANDI, TEST BEKLİYOR | YAML sözdizimi doğrulandı | Actions'ta hiç çalıştırılmadı. |

## Bu pakette HİÇ ele alınmayanlar (rapordaki diğer kritik eksikler)
K4 dayanıklı resumable upload, K5 uzun video üretimi/kapasite, K6 karakter motoru, K7 gerçek YouTube performans öğrenmesi, K8 çoklu platform.
Bunlar için kod yazılmadı; tamamlanmış sayılmamalıdır.

## Öncelikli açık sorunlar
1. (P0) Gerçek `quality_check.py`/`publish_queue.py` kodunu bu paketle eşleştirmek, `technical_report.json` sözleşmesini sabitlemek.
2. (P0) Gölge modu aşama 1'i Actions'ta çalıştırıp ≥10 koşu biriktirmek; `would_block` oranını incelemek.
3. (P1) Whisper'ı Actions'ta kurup süre ve doğruluk ölçmek (ücretsiz kota içinde kalıyor mu?).
4. (P1) Araştırma adımının `claims.json` + `sources/*.txt` anlık görüntülerini üretmesi.
5. (P1) Platform limitlerini resmî belgeyle teyit edip `last_verified` doldurmak.
6. (P1) K4 upload dayanıklılığı (ayrı iş).
7. (P2) render_generic için Kokoro seslendirme adımı ve 8–12 dk uzun video kapasite testi.
8. (P2) content_inventory'ye gerçek trend verisi bağlamak (erişim doğrulanınca).
