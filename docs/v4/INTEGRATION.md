# Entegrasyon (mevcut yayın sistemini durdurmadan)

Mevcut dosyalar görülmediği için satır bazlı diff verilmedi; aşağıdakiler uygulanacak NOKTALARDIR. ChatGPT gerçek dosyalarla eşleştirmelidir.

## Aşama 0 – Hazırlık (davranış değişmez)
1. Bu paketin `production/*.py`, `config/`, `schemas/`, testlerini depoya ekleyin; `quality-engine-tests.yml` yeşil olsun.
2. Depo Secret'ı: `QUALITY_RECORD_KEY` (rastgele ≥32 bayt). Yalnızca kalite işi/Environment'ına verin.
3. `quality_check.py` mevcut sonucunu pakete `technical_report.json` olarak yazsın:
   `{"passed": true|false, "video_sha256": "<yüklenecek videonun sha256'sı>", "checks": {...}}` (`video_sha256` ZORUNLU).
4. Üretim hattı her video için paket klasörü üretsin (`render_generic.py` bunu yapar; eski renderer'lar için `package.json` +
   video/subtitles/script/metadata en az). `claims.json` (+ `sources/*.txt` anlık görüntüler) ve `assets.json` araştırma/üretim adımında yazılmalı.

## Aşama 1 – Gölge mod (yayın davranışı DEĞİŞMEZ)
`publish-queue.yml` içinde, yükleme adımından hemen önce, `continue-on-error: true` ile ekleyin:
```yaml
      - name: Kalite denetimi (GÖLGE – yayını etkilemez)
        continue-on-error: true
        env:
          QUALITY_GATE_MODE: shadow
          QUALITY_RECORD_KEY: ${{ secrets.QUALITY_RECORD_KEY }}
        run: |
          python production/quality_orchestrator.py run --package "$PACKAGE_DIR" --out quality_out
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: quality-record-${{ github.run_id }}-${{ github.run_attempt }}
          path: quality_out/
          retention-days: 90
```
Aynısı `daily-production.yml` üretim sonrası adımına (kayıt arşivi için) eklenebilir. Not: kayıt yayın anında yeniden üretilir; böylece
yüklenen dosyalarla birebir bağlıdır ve iş akışları arası kayıt aktarımı/bayatlama sorunu olmaz.
`record_batch.py`: kuyruk girdisine yalnızca `quality_decision` özeti (decision, would_block, run_id) yazılsın; durum alanı değiştirilmesin.
Kuyruk yazımında `content_inventory.merge_queue(local, remote)` + atomik yazım (`quality_policy.save_json`) kullanın; `git pull --rebase` sonrası birleştirme yapın.

## Aşama 2 – Hazırlık kontrolü
Gölge artifact'ları indirilip `python production/check_enforce_readiness.py <klasör>` çalıştırılır (veya `quality-enforce-readiness.yml`, henüz Actions'ta denenmedi).
Ölçütler: ≥10 koşu, ≥3 farklı video, ERROR/CHECKER_CRASH yok, tüm imzalar geçerli, dört boyutun her biri en az bir kayıtta PASSED olmuş.
Ek olarak `would_block` oranını insan olarak inceleyin: bu, zorunlu modda durdurulacak videoların oranıdır.

## Aşama 3 – Zorunlu mod (YALNIZCA aşama 2 "HAZIR" ve insan onayından sonra)
`publish-queue.yml`'de gölge adımı şu ile DEĞİŞTİRİLİR (continue-on-error YOK):
```yaml
      - name: Kalite kapısı (ZORUNLU)
        env:
          QUALITY_GATE_MODE: enforce
          QUALITY_RECORD_KEY: ${{ secrets.QUALITY_RECORD_KEY }}
        run: |
          python production/quality_orchestrator.py run --package "$PACKAGE_DIR" --out quality_out --mode enforce
          python production/quality_policy.py --record quality_out/quality_record.json --package "$PACKAGE_DIR" --mode enforce
```
Yükleme adımı bu adımdan SONRA gelmeli ve başarısızlıkta çalışmamalı (varsayılan). Geri alma: adımı gölge sürümüne döndürmek
veya `QUALITY_GATE_MODE`'u `shadow` yapmak yeterlidir; veri kaybı olmaz.

## Durum geçişleri
Kuyrukta `qa_passed` durumuna yalnızca `decision == ALLOW` olan kayıtla geçilir; `published` durumu yalnızca YouTube'dan doğrulanmış video ID ile.
Manuel inceleme: `python production/quality_orchestrator.py review --record R --package P --dimension visual --reviewer <ad> --note "..."`
(imza anahtarı gerekir; dosyalar değişmişse reddedilir).
