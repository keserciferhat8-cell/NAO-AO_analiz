# CMIP6 Model Seçimi ve İndirme Workflow

Bu dosyayı Claude Code'a ver: "Bu workflow'u baştan sona uygula."

---

## Sabit Değişkenler

```
EXISTING_DIR  = /media/ferhat/My Passport/cmip6          # Mevcut 4 model
NEW_DIR       = /media/ferhat/[USB_DISK]/cmip6_new       # Yeni modeller — mount noktasını kontrol et
```

**İlk adım olarak USB diski bul:**
```bash
lsblk -o NAME,FSTYPE,SIZE,MOUNTPOINT
ls /media/ferhat/
```
1.4 TB'lık diski tespit et, NEW_DIR'i ona göre ayarla.

---

## Mevcut 4 Model — Sadece Envanter Al, Tekrar İndirme

| Model | Variant | Grid |
|-------|---------|------|
| MPI-ESM1-2-LR | r1i1p1f1 | gn |
| IPSL-CM6A-LR  | r1i1p1f1 | gr |
| UKESM1-0-LL   | r1i1p1f2 | gn |
| CNRM-ESM2-1   | r1i1p1f2 | gr |

Envanter scripti: `python scripts/inventory.py --datadir "$EXISTING_DIR"`

---

## Yeni 8 Aday Model

| Model | Variant | Grid |
|-------|---------|------|
| MIROC6        | r1i1p1f1 | gn  |
| MRI-ESM2-0    | r1i1p1f1 | gn  |
| CESM2         | r1i1p1f1 | gn  |
| GFDL-ESM4     | r1i1p1f1 | gr1 |
| CanESM5       | r1i1p1f1 | gn  |
| NorESM2-LM    | r1i1p1f1 | gn  |
| BCC-CSM2-MR   | r1i1p1f1 | gn  |
| EC-Earth3     | r1i1p1f1 | gr  |

---

## FAZ 1 — Minimum Screening Paketi İndir

**Değişkenler:** tas, pr, snc, snw, rsds, rsus, mrsos
**FX:** areacella, sftlf, orog
**Deneyler:** historical, ssp245, ssp585
**hfss ve hfls bu aşamada İNDİRME**

```bash
python scripts/phase1_download_candidates.py \
  --outdir "$NEW_DIR" \
  --models all
```

Tek model için:
```bash
python scripts/phase1_download_candidates.py \
  --outdir "$NEW_DIR" \
  --models MIROC6
```

Klasör yapısı:
```
$NEW_DIR/
  historical/MODEL/VARIABLE/*.nc
  ssp245/MODEL/VARIABLE/*.nc
  ssp585/MODEL/VARIABLE/*.nc
  fx/MODEL/VARIABLE/*.nc
  logs/
  screening/
```

---

## FAZ 2 — 10 Adım Screening

Faz 1 bittikten sonra:
```bash
python scripts/phase2_screening.py \
  --existing "$EXISTING_DIR" \
  --newdir "$NEW_DIR" \
  --outdir "$NEW_DIR/screening"
```

### Adım 1 — Envanter ve Eksik Dosya Kontrolü
- Tüm model × değişken × deney kombinasyonlarını listele
- Eksik .nc dosyalarını raporla
- Sıfır boyutlu (.tmp) dosyaları temizle

### Adım 2 — Historical 1950-2014 Merge ve Time-Axis Kontrolü
- Çok parçalı dosyaları birleştir (xarray concat)
- time axis sürekliliğini kontrol et (boşluk, duplikat)
- 1950-01 ile 2014-12 arası tam mı?

### Adım 3 — Grid Yeterliliği (Türkiye Bölgeleri)
Bölgeler:
- Türkiye: 36-42°N, 26-45°E
- Doğu Anadolu: 38-40°N, 38-44°E
- >1500m maskesi: sftlf + orog ile üret
- >2000m maskesi: aynı şekilde

Her model için grid nokta sayısını raporla:
- Türkiye içinde kaç grid noktası var
- >1500m maskesinde kaç nokta
- >2000m maskesinde kaç nokta
- Minimum eşik: Türkiye >50 nokta, >1500m >10 nokta

### Adım 4 — TAS Historical Skill
Referans: ERA5 veya CRU TS4 (1950-2014, Türkiye ortalaması)
Metrikler:
- Pearson korelasyonu (aylık anomali)
- RMSE
- Bias (°C)
- Trend farkı (°C/dekad)

### Adım 5 — PR Historical Skill
Referans: GPCC veya CRU (1950-2014)
Metrikler:
- Pearson korelasyonu
- RMSE
- Bias (mm/ay)
- Mevsimsel döngü benzerliği (1-12 ay korelasyonu)

### Adım 6 — SNC/SNW Mevsimsel Döngü ve Trend Skill
- Türkiye >1500m ortalama snc mevsimsel döngüsü (1980-2014)
- Referans: ERA5-Land snc veya MOD10CM (MODIS)
- Trend: 1980-2014 Mart snc trendi (%/dekad)
- Metrikler: döngü korelasyonu, trend yönü uyumu

### Adım 7 — Albedo Proxy Üret
```python
albedo_proxy = rsus / rsds  # sıfıra bölünmeyi önle: rsds > 5 W/m2
```
- Türkiye >1500m için aylık albedo_proxy hesapla (1980-2014)
- Kış (DJF) ve İlkbahar (MAM) ortalamalarını kaydet

### Adım 8 — Kar Azalması → Albedo Azalması İlişkisi
- snc (veya snw) ile albedo_proxy arasında Pearson r hesapla
- Türkiye >1500m, Mart-Nisan, 1980-2014
- Beklenti: r > 0.5 (pozitif korelasyon)
- Skora ekle: r > 0.7 → +2, r > 0.5 → +1, r < 0.3 → -1

### Adım 9 — Kar Azalması → Toprak Nemi Azalması İlişkisi
- snc (veya snw) ile mrsos arasında lag korelasyonu
- Lag = 0, 1, 2 ay; Türkiye >1500m, İlkbahar-Yaz
- Beklenti: kar erirken mrsos artar (lag 1-2 ay), yaz kuraklığı takip eder
- Skora ekle: anlamlı lag korelasyonu varsa +2

### Adım 10 — Model Suitability Score
Her model için 0-10 arası puan üret:

| Kriter | Ağırlık | Açıklama |
|--------|---------|----------|
| Grid yeterliliği | 1 | Türkiye ve >1500m nokta sayısı yeterli mi |
| TAS skill | 2 | Korelasyon ve bias |
| PR skill | 2 | Korelasyon ve bias |
| SNC skill | 2 | Mevsimsel döngü ve trend |
| Kar-Albedo ilişkisi | 1.5 | Adım 8 |
| Kar-Toprak nemi ilişkisi | 1.5 | Adım 9 |

Çıktı: `$NEW_DIR/screening/suitability_scores.csv`

---

## FAZ 3 — Model Seçimi

Screening bittikten sonra:
```bash
python scripts/phase3_select_models.py \
  --scores "$NEW_DIR/screening/suitability_scores.csv" \
  --existing "$EXISTING_DIR"
```

Çıktı:
- **Genel ensemble** için en iyi 8-10 model
- **Mekanizma analizi** için en iyi 6-8 model
- Seçim gerekçesi raporu: `$NEW_DIR/screening/model_selection_report.txt`

---

## FAZ 4 — Ek Değişkenler (Seçilen Modeller İçin)

Sadece seçilen modeller için:
```bash
python scripts/phase4_download_extra.py \
  --outdir "$NEW_DIR" \
  --selected "$NEW_DIR/screening/selected_models.txt" \
  --variables hfss hfls
```

---

## FAZ 5 — Gerekirse (İleride)

```bash
python scripts/phase4_download_extra.py \
  --outdir "$NEW_DIR" \
  --selected "$NEW_DIR/screening/selected_models.txt" \
  --variables prsn snd
```

---

## Önemli Notlar

1. **CNRM fx** için dar sorgu: `variant_label` + `grid_label` zorunlu ekle
2. **snc/snw** için önce `LImon` tablo dene, bulamazsa `Lmon`
3. **mrsos** için önce `Lmon`, bulamazsa `LImon`
4. Her indirme sonrası `find ... -name "*.tmp" -delete` ile yarım dosyaları temizle
5. Log dosyaları: `$NEW_DIR/logs/MODEL_VARIABLE_EXPERIMENT.log`
6. Zaten indirilmiş dosyaları atla (`os.path.exists` + `size > 0` kontrolü)
