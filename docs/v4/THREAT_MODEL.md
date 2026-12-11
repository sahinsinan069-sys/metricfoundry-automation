# Tehdit modeli (kısa)

**Sorun:** Denetçi adı + SHA-256 sahte kayıt önlemez; kayıt JSON'unu yazabilen herkes `PASSED` yazabilir.

**Alınan önlemler (testli):**
1. Kayıt, orkestratör tarafından `QUALITY_RECORD_KEY` ile HMAC-SHA256 imzalanır; kapı imzayı doğrulamadan hiçbir alanına güvenmez.
2. Kapı, kayda bağlı HER dosyanın (video, altyazı, senaryo, metadata, claims, assets, transcript, manifest, teknik rapor) özetini diskten yeniden hesaplar.
3. `PASSED` için boyuta özel yetkili denetçi + anlamlı kanıt gerekir; engelleyici bulgu varsa `PASSED` otomatik `FAILED` olur.
4. Anlamsal boyut: Whisper eşleşmesi + factual_review birlikte `PASSED` olmalı (strict modda kontrol edilir).
5. Teknik rapor başka videoya aitse (ses düzeltmesi sonrası) `TECHNICAL_REPORT_STALE`.
6. Fail-closed: anahtar yok, kayıt yok, imza yok, şema uyumsuz, kapı çökmesi => enforce'da engel.

**Kalan riskler (çözülmedi):**
- Anahtara erişen bir workflow adımı sahte ama geçerli imzalı kayıt üretebilir. Anahtarı yalnızca kalite işine verin,
  `.github/workflows/` ve `production/` için CODEOWNERS + dal koruması açın, ayrı bir GitHub Environment (onaylı) kullanın.
- Depoya yazma yetkisi olan biri denetçi kodunu zayıflatabilir. Çözüm: kod incelemesi; bu paket bunu teknik olarak engelleyemez.
- `factual_review` kaynak doğruluğunu değil, atıf tutarlılığını denetler. Yüksek riskli iddialar insan incelemesi ister.
- Anahtar rotasyonu: `signature.key_id` saklanır; çoklu anahtar desteği YOK (yalnızca tek aktif anahtar).
