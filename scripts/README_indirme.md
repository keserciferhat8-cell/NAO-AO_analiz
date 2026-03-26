# CMIP6 ESGF İndirme Kılavuzu

## Klasör Yapısı (F:\cmip6\)

```
F:\cmip6\
├── historical\
│   ├── MPI-ESM1-2-LR\
│   │   ├── tas\   ← tas_Amon_MPI-ESM1-2-LR_historical_r1i1p1f1_gn_*.nc
│   │   ├── pr\
│   │   ├── rsds\  ... (toplam 9 değişken)
│   │   └── mrsos\
│   ├── IPSL-CM6A-LR\
│   ├── UKESM1-0-LL\
│   └── CNRM-ESM2-1\
├── ssp245\
│   └── (aynı model/değişken yapısı)
├── ssp585\
│   └── (aynı model/değişken yapısı)
├── fx\
│   ├── MPI-ESM1-2-LR\
│   │   ├── areacella\
│   │   ├── sftlf\
│   │   └── orog\
│   ├── IPSL-CM6A-LR\
│   ├── UKESM1-0-LL\
│   └── CNRM-ESM2-1\
├── logs\
└── scripts\
    ├── urls_phase1_*.txt
    ├── wget_phase1_*.sh   ← Linux/Mac
    ├── wget_phase1_*.bat  ← Windows
    └── aria2c_phase1_*.txt
```

## İndirme Planı

| Faz | Modeller                          | Değişkenler              |
|-----|-----------------------------------|--------------------------|
| 1   | MPI-ESM1-2-LR, IPSL-CM6A-LR, UKESM1-0-LL | tas, pr, rsds, rsus, hfss, hfls, snc, snw, mrsos |
| 2   | CNRM-ESM2-1                       | aynı 9 değişken          |
| 3   | Tüm modeller                      | areacella, sftlf, orog   |

Tüm modeller için: `historical`, `ssp245`, `ssp585`

## Model / Variant / Grid

| Model            | Variant   | Grid |
|------------------|-----------|------|
| MPI-ESM1-2-LR    | r1i1p1f1  | gn   |
| IPSL-CM6A-LR     | r1i1p1f1  | gr   |
| UKESM1-0-LL      | r1i1p1f2  | gn   |
| CNRM-ESM2-1      | r1i1p1f2  | gr   |

---

## Kullanım — Yöntem 1: Önce URL Topla, Sonra İndir (Önerilen)

```bash
# Faz 1 — URL listesi üret (indirme yok, hızlı)
python scripts/esgf_url_collector.py --phase 1 --outdir F:/cmip6

# Sonra oluşan .bat dosyasını Windows'ta çalıştır:
F:\cmip6\scripts\wget_phase1_*.bat

# Veya Linux'ta .sh ile:
bash F:/cmip6/scripts/wget_phase1_*.sh

# Veya aria2c ile paralel (daha hızlı):
aria2c -i F:/cmip6/scripts/aria2c_phase1_*.txt -x4 -s4

# Faz 2 — CNRM
python scripts/esgf_url_collector.py --phase 2 --outdir F:/cmip6

# Faz 3 — FX (dikkat: CNRM dar sorgu otomatik uygulanıyor)
python scripts/esgf_url_collector.py --phase 3 --outdir F:/cmip6
```

## Kullanım — Yöntem 2: Doğrudan İndir

```bash
# Faz 1 — indir
python scripts/esgf_download.py --phase 1 --outdir F:/cmip6

# Faz 2 — CNRM indir
python scripts/esgf_download.py --phase 2 --outdir F:/cmip6

# Faz 3 — FX indir
python scripts/esgf_download.py --phase 3 --outdir F:/cmip6

# Sadece tek model:
python scripts/esgf_download.py --phase 1 --model IPSL-CM6A-LR --outdir F:/cmip6
```

---

## Beklenen Parça Sayıları

| Model         | historical | ssp245 | ssp585 |
|---------------|-----------|--------|--------|
| MPI-ESM1-2-LR | ~9 parça  | ~5     | ~5     |
| IPSL-CM6A-LR  | ~1 parça  | ~1     | ~2     |
| UKESM1-0-LL   | ~2 parça  | ~2     | ~2     |
| CNRM-ESM2-1   | ~1 parça  | ~1     | ~1     |

`mrsos` bazı modellerde fazla parça olabilir.

---

## Gereksinimler

```
pip install requests  # (opsiyonel, urllib kullanıldığı için zorunlu değil)
```

wget (Windows için): https://eternallybored.org/misc/wget/
aria2 (Windows için): https://github.com/aria2/aria2/releases

---

## Önemli Notlar

- **CNRM-ESM2-1 fx**: Dar sorgu otomatik uygulanıyor (`esgf_url_collector.py`'de
  `variant_label` + `grid_label` zorunlu ekleniyor). `hist-1950HC` / `AerChemMIP`
  koluna girme riski azaltılmış durumda.
- **MPI-ESM1-2-LR**: `historical` zaten indirildi (F:\cmip6\historical\). Script
  zaten var olan dosyaları atlıyor.
- **Timeout**: CNRM düğümü (`esg1.umr-cnrm.fr`) yavaş olabilir; script 4 kez
  yeniden dener, sonra diğer düğüme geçer.
