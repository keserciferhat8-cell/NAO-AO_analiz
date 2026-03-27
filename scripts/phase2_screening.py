#!/usr/bin/env python3
"""
FAZ 2 — 10 Adım Screening
==========================
Her model için suitability score üretir.

Kullanım:
    python phase2_screening.py \
        --existing "/media/ferhat/My Passport/cmip6" \
        --newdir   "/media/ferhat/DISK/cmip6_new" \
        --outdir   "/media/ferhat/DISK/cmip6_new/screening"

Çıktılar:
    screening/inventory.csv
    screening/step03_grid_check.csv
    screening/step04_tas_skill.csv
    screening/step05_pr_skill.csv
    screening/step06_snc_skill.csv
    screening/step07_albedo_proxy/
    screening/step08_snow_albedo.csv
    screening/step09_snow_mrsos.csv
    screening/suitability_scores.csv
    screening/model_selection_report.txt
"""

import argparse
import json
import logging
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

try:
    import xarray as xr
except ImportError:
    print("xarray gerekli: conda install xarray")
    sys.exit(1)

# ─── Sabitler ────────────────────────────────────────────────────────────────

# Türkiye bölge sınırları
TURKEY     = dict(lat=slice(36, 42),  lon=slice(26, 45))
EAST_ANAT  = dict(lat=slice(38, 40),  lon=slice(38, 44))

HIST_START = "1950"
HIST_END   = "2014"
TREND_START = "1980"

EXISTING_MODELS = {
    "MPI-ESM1-2-LR": ("r1i1p1f1", "gn"),
    "IPSL-CM6A-LR":  ("r1i1p1f1", "gr"),
    "UKESM1-0-LL":   ("r1i1p1f2", "gn"),
    "CNRM-ESM2-1":   ("r1i1p1f2", "gr"),
}

CANDIDATE_MODELS = {
    "MIROC6":       ("r1i1p1f1", "gn"),
    "MRI-ESM2-0":   ("r1i1p1f1", "gn"),
    "CESM2":        ("r1i1p1f1", "gn"),
    "GFDL-ESM4":    ("r1i1p1f1", "gr1"),
    "CanESM5":      ("r1i1p1f1", "gn"),
    "NorESM2-LM":   ("r1i1p1f1", "gn"),
    "BCC-CSM2-MR":  ("r1i1p1f1", "gn"),
    "EC-Earth3":    ("r1i1p1f1", "gr"),
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ─── Yardımcılar ─────────────────────────────────────────────────────────────

def find_nc_files(datadir: Path, model: str, var: str, exp: str) -> list:
    pattern = f"{exp}/{model}/{var}/*.nc"
    files = sorted(datadir.glob(pattern))
    if not files:
        # fx kontrolü
        fx_pattern = f"fx/{model}/{var}/*.nc"
        files = sorted(datadir.glob(fx_pattern))
    return files


def load_variable(datadir: Path, model: str, var: str, exp: str,
                  time_slice=None) -> xr.DataArray | None:
    files = find_nc_files(datadir, model, var, exp)
    if not files:
        return None
    try:
        ds = xr.open_mfdataset(files, combine="by_coords", use_cftime=True)
        da = ds[var]
        if time_slice:
            da = da.sel(time=time_slice)
        # lon isimlerini normalize et
        if "longitude" in da.dims:
            da = da.rename({"longitude": "lon", "latitude": "lat"})
        # 0-360 → -180-180
        if da.lon.max() > 180:
            da = da.assign_coords(lon=(da.lon + 180) % 360 - 180).sortby("lon")
        return da
    except Exception as e:
        log.warning(f"  Yüklenemedi {model}/{var}/{exp}: {e}")
        return None


def turkey_mean(da: xr.DataArray, mask=None) -> xr.DataArray:
    """Türkiye alan ortalaması."""
    tr = da.sel(**TURKEY)
    if mask is not None:
        tr = tr.where(mask)
    weights = np.cos(np.deg2rad(tr.lat))
    return tr.weighted(weights).mean(dim=["lat", "lon"])


def pearson_r(x, y):
    """NaN toleranslı Pearson korelasyonu."""
    mask = ~(np.isnan(x) | np.isnan(y))
    if mask.sum() < 10:
        return np.nan
    return float(np.corrcoef(x[mask], y[mask])[0, 1])


def linear_trend(ts: np.ndarray) -> float:
    """°C/dekad veya %/dekad trend."""
    x = np.arange(len(ts))
    mask = ~np.isnan(ts)
    if mask.sum() < 5:
        return np.nan
    p = np.polyfit(x[mask], ts[mask][mask], 1)
    return float(p[0] * 120)  # aylık → dekad


# ─── ADIM 1 — Envanter ───────────────────────────────────────────────────────

def step01_inventory(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 1: Envanter ===")
    rows = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}
    vars_to_check = ["tas", "pr", "snc", "snw", "rsds", "rsus", "mrsos",
                     "areacella", "sftlf", "orog"]

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir
        for exp in ["historical", "ssp245", "ssp585"]:
            for var in vars_to_check:
                files = find_nc_files(datadir, model, var, exp)
                total_mb = sum(f.stat().st_size for f in files) / 1e6
                rows.append({
                    "model": model, "experiment": exp, "variable": var,
                    "n_files": len(files), "total_mb": round(total_mb, 1),
                    "status": "OK" if files else "MISSING"
                })

    df = pd.DataFrame(rows)
    missing = df[df["status"] == "MISSING"]
    out_file = outdir / "step01_inventory.csv"
    df.to_csv(out_file, index=False)

    log.info(f"  Toplam kombinasyon: {len(df)}")
    log.info(f"  Eksik           : {len(missing)}")
    if len(missing) > 0:
        log.info("  Eksik listesi:")
        for _, r in missing.iterrows():
            log.info(f"    {r['model']:20s} {r['experiment']:12s} {r['variable']}")

    return df


# ─── ADIM 2 — Time Axis Kontrolü ─────────────────────────────────────────────

def step02_time_axis(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 2: Time-Axis Kontrolü ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir
        da = load_variable(datadir, model, "tas", "historical",
                           time_slice=slice(HIST_START, HIST_END))
        if da is None:
            results.append({"model": model, "status": "MISSING", "note": ""})
            continue

        times = pd.DatetimeIndex(da.time.values)
        expected = pd.date_range("1950-01", "2014-12", freq="MS")
        missing_months = len(expected) - len(times)
        diffs = times[1:] - times[:-1]
        has_gap = bool((diffs > pd.Timedelta("35D")).any())

        status = "OK" if (missing_months == 0 and not has_gap) else "WARN"
        results.append({
            "model": model, "n_timesteps": len(times),
            "missing_months": missing_months, "has_gap": has_gap,
            "status": status
        })
        log.info(f"  {model:20s}  {len(times)} zaman adımı  gap={has_gap}  status={status}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step02_time_axis.csv", index=False)
    return df


# ─── ADIM 3 — Grid Yeterliliği ───────────────────────────────────────────────

def step03_grid(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 3: Grid Yeterliliği ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir

        # orog ile yükseklik maskesi yap
        orog_files = find_nc_files(datadir, model, "orog", "historical")
        orog_da = None
        if orog_files:
            try:
                ds_orog = xr.open_dataset(orog_files[0])
                orog_da = ds_orog["orog"]
                if orog_da.lon.max() > 180:
                    orog_da = orog_da.assign_coords(
                        lon=(orog_da.lon + 180) % 360 - 180).sortby("lon")
            except:
                pass

        # tas ile grid noktaları say
        da = load_variable(datadir, model, "tas", "historical",
                           time_slice=slice("2000", "2001"))
        if da is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        tr_da = da.sel(**TURKEY).isel(time=0)
        n_turkey = int((~np.isnan(tr_da.values)).sum())

        n_1500 = n_2000 = 0
        if orog_da is not None:
            try:
                orog_tr = orog_da.sel(**TURKEY)
                n_1500 = int((orog_tr > 1500).values.sum())
                n_2000 = int((orog_tr > 2000).values.sum())
            except:
                pass

        sufficient = (n_turkey >= 50) and (n_1500 >= 10)
        results.append({
            "model": model, "n_turkey": n_turkey,
            "n_above_1500m": n_1500, "n_above_2000m": n_2000,
            "sufficient": sufficient,
            "status": "OK" if sufficient else "LOW_RES"
        })
        log.info(f"  {model:20s}  Türkiye={n_turkey:3d}  >1500m={n_1500:3d}  "
                 f">2000m={n_2000:3d}  {'OK' if sufficient else 'LOW_RES'}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step03_grid_check.csv", index=False)
    return df


# ─── ADIM 4 — TAS Historical Skill ──────────────────────────────────────────

def step04_tas_skill(existing_dir: Path, new_dir: Path, outdir: Path):
    """
    Basit self-consistency testi: 1950-2014 Türkiye TAS trend ve
    mevsimsel döngü tutarlılığı (referans verisi olmadan).
    NOT: Gerçek skill için ERA5/CRU verisi gerekir.
    """
    log.info("\n=== ADIM 4: TAS Skill (self-consistency) ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir
        da = load_variable(datadir, model, "tas", "historical",
                           time_slice=slice(HIST_START, HIST_END))
        if da is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        ts = turkey_mean(da).values - 273.15  # K → °C
        trend = linear_trend(ts)

        # Mevsimsel döngü
        monthly_clim = pd.Series(ts).groupby(pd.Series(ts).index % 12).mean()
        season_range = float(monthly_clim.max() - monthly_clim.min())

        results.append({
            "model": model,
            "trend_C_per_decade": round(trend, 3),
            "seasonal_range_C": round(season_range, 1),
            "mean_C": round(float(np.nanmean(ts)), 1),
            "status": "OK"
        })
        log.info(f"  {model:20s}  trend={trend:.3f}°C/dek  "
                 f"mevsimsel_aralık={season_range:.1f}°C  ort={np.nanmean(ts):.1f}°C")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step04_tas_skill.csv", index=False)
    return df


# ─── ADIM 5 — PR Historical Skill ───────────────────────────────────────────

def step05_pr_skill(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 5: PR Skill ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir
        da = load_variable(datadir, model, "pr", "historical",
                           time_slice=slice(HIST_START, HIST_END))
        if da is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        ts_kgm2s = turkey_mean(da).values
        ts_mm_day = ts_kgm2s * 86400  # kg/m2/s → mm/gün

        # Mevsimsel döngü
        n = len(ts_mm_day)
        monthly_clim = np.array([
            np.nanmean(ts_mm_day[i::12]) for i in range(12)
        ])
        # Kış/yaz yağış oranı (Akdeniz iklimi: kış > yaz)
        djf_mean = np.nanmean(monthly_clim[[11, 0, 1]])
        jja_mean = np.nanmean(monthly_clim[[5, 6, 7]])
        djf_jja_ratio = djf_mean / (jja_mean + 1e-6)

        results.append({
            "model": model,
            "annual_mean_mm_day": round(float(np.nanmean(ts_mm_day)), 2),
            "djf_mean_mm_day": round(float(djf_mean), 2),
            "jja_mean_mm_day": round(float(jja_mean), 2),
            "djf_jja_ratio": round(float(djf_jja_ratio), 2),
            "status": "OK"
        })
        log.info(f"  {model:20s}  yıllık={np.nanmean(ts_mm_day):.2f}mm/gün  "
                 f"K/Y_oran={djf_jja_ratio:.2f}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step05_pr_skill.csv", index=False)
    return df


# ─── ADIM 6 — SNC/SNW Skill ─────────────────────────────────────────────────

def step06_snc_skill(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 6: SNC/SNW Skill ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir

        # snc veya snw dene
        da = None
        used_var = None
        for var in ["snc", "snw"]:
            da = load_variable(datadir, model, var, "historical",
                               time_slice=slice(TREND_START, HIST_END))
            if da is not None:
                used_var = var
                break

        if da is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        ts = turkey_mean(da).values

        # snw kg/m2 → snc % için basit normalizasyon (sadece trend yönü önemli)
        if used_var == "snw":
            ts_max = np.nanpercentile(ts, 99)
            ts = ts / ts_max * 100 if ts_max > 0 else ts

        # Mevsimsel döngü
        monthly_clim = np.array([np.nanmean(ts[i::12]) for i in range(12)])
        peak_month = int(np.argmax(monthly_clim))  # kar zirvesi hangi ay?

        # Mart trendi (1980-2014 = 420 ay, Mart = index 2, 14, 26...)
        march_vals = ts[2::12]
        trend_march = linear_trend(march_vals)

        results.append({
            "model": model, "variable": used_var,
            "peak_month": peak_month + 1,
            "march_trend_pct_per_dec": round(trend_march, 2),
            "annual_mean": round(float(np.nanmean(ts)), 2),
            "status": "OK"
        })
        log.info(f"  {model:20s}  var={used_var}  zirve_ay={peak_month+1}  "
                 f"mart_trend={trend_march:.2f}/dek")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step06_snc_skill.csv", index=False)
    return df


# ─── ADIM 7 — Albedo Proxy ───────────────────────────────────────────────────

def step07_albedo_proxy(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 7: Albedo Proxy ===")
    proxy_dir = outdir / "albedo_proxy"
    proxy_dir.mkdir(parents=True, exist_ok=True)

    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir

        rsds = load_variable(datadir, model, "rsds", "historical",
                             time_slice=slice(TREND_START, HIST_END))
        rsus = load_variable(datadir, model, "rsus", "historical",
                             time_slice=slice(TREND_START, HIST_END))

        if rsds is None or rsus is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        # Sadece rsds > 5 W/m2 olduğu yerlerde hesapla
        albedo = rsus / rsds.where(rsds > 5)
        albedo = albedo.clip(0, 1)

        # Türkiye >1500m maskesi için orog kullan
        orog_files = find_nc_files(datadir, model, "orog", "historical")
        mask = None
        if orog_files:
            try:
                ds_orog = xr.open_dataset(orog_files[0])
                orog_da = ds_orog["orog"]
                if orog_da.lon.max() > 180:
                    orog_da = orog_da.assign_coords(
                        lon=(orog_da.lon + 180) % 360 - 180).sortby("lon")
                mask = orog_da.sel(**TURKEY) > 1500
            except:
                pass

        ts_albedo = turkey_mean(albedo, mask=mask).values

        # DJF ve MAM ortalamaları
        djf = np.nanmean([ts_albedo[i] for i in range(len(ts_albedo))
                          if (i % 12) in [11, 0, 1]])
        mam = np.nanmean([ts_albedo[i] for i in range(len(ts_albedo))
                          if (i % 12) in [2, 3, 4]])

        # NetCDF olarak kaydet
        ds_out = xr.Dataset({"albedo_proxy": turkey_mean(albedo, mask=mask)})
        ds_out.to_netcdf(proxy_dir / f"albedo_proxy_{model}_historical.nc")

        results.append({
            "model": model, "djf_mean": round(djf, 3),
            "mam_mean": round(mam, 3), "status": "OK"
        })
        log.info(f"  {model:20s}  DJF={djf:.3f}  MAM={mam:.3f}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step07_albedo_proxy.csv", index=False)
    return df


# ─── ADIM 8 — Kar → Albedo İlişkisi ─────────────────────────────────────────

def step08_snow_albedo(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 8: Kar → Albedo İlişkisi ===")
    proxy_dir = outdir / "albedo_proxy"
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir

        # Albedo proxy
        alb_file = proxy_dir / f"albedo_proxy_{model}_historical.nc"
        if not alb_file.exists():
            results.append({"model": model, "status": "NO_ALBEDO"})
            continue

        try:
            alb_ts = xr.open_dataset(alb_file)["albedo_proxy"].values
        except:
            results.append({"model": model, "status": "ERROR"})
            continue

        # Kar
        da_snc = None
        for var in ["snc", "snw"]:
            da_snc = load_variable(datadir, model, var, "historical",
                                   time_slice=slice(TREND_START, HIST_END))
            if da_snc is not None:
                break

        if da_snc is None:
            results.append({"model": model, "status": "NO_SNOW"})
            continue

        snc_ts = turkey_mean(da_snc).values
        n = min(len(snc_ts), len(alb_ts))

        # Mart-Nisan (index 2, 3, 14, 15, ...)
        mar_apr_idx = [i for i in range(n) if i % 12 in [2, 3]]
        snc_ma = snc_ts[mar_apr_idx]
        alb_ma = alb_ts[mar_apr_idx]

        r = pearson_r(snc_ma, alb_ma)

        # Puan
        if r > 0.7:
            score = 2
        elif r > 0.5:
            score = 1
        elif r < 0.3:
            score = -1
        else:
            score = 0

        results.append({
            "model": model, "pearson_r": round(r, 3),
            "score": score, "status": "OK"
        })
        log.info(f"  {model:20s}  kar-albedo r={r:.3f}  puan={score}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step08_snow_albedo.csv", index=False)
    return df


# ─── ADIM 9 — Kar → Toprak Nemi ─────────────────────────────────────────────

def step09_snow_mrsos(existing_dir: Path, new_dir: Path, outdir: Path):
    log.info("\n=== ADIM 9: Kar → Toprak Nemi (lag korelasyon) ===")
    results = []
    all_models = {**EXISTING_MODELS, **CANDIDATE_MODELS}

    for model in all_models:
        datadir = existing_dir if model in EXISTING_MODELS else new_dir

        da_mrsos = load_variable(datadir, model, "mrsos", "historical",
                                 time_slice=slice(TREND_START, HIST_END))
        da_snc = None
        for var in ["snc", "snw"]:
            da_snc = load_variable(datadir, model, var, "historical",
                                   time_slice=slice(TREND_START, HIST_END))
            if da_snc is not None:
                break

        if da_mrsos is None or da_snc is None:
            results.append({"model": model, "status": "MISSING"})
            continue

        snc_ts = turkey_mean(da_snc).values
        mrsos_ts = turkey_mean(da_mrsos).values
        n = min(len(snc_ts), len(mrsos_ts))

        lag_results = {}
        for lag in [0, 1, 2]:
            if lag == 0:
                r = pearson_r(snc_ts[:n], mrsos_ts[:n])
            else:
                r = pearson_r(snc_ts[:n-lag], mrsos_ts[lag:n])
            lag_results[f"r_lag{lag}"] = round(r, 3)

        best_lag = max(lag_results, key=lambda k: abs(lag_results[k]))
        best_r = lag_results[best_lag]
        score = 2 if abs(best_r) > 0.3 else 0

        row = {"model": model, "score": score, "best_lag": best_lag,
               "best_r": best_r, "status": "OK"}
        row.update(lag_results)
        results.append(row)
        log.info(f"  {model:20s}  en_iyi={best_lag}  r={best_r:.3f}  puan={score}")

    df = pd.DataFrame(results)
    df.to_csv(outdir / "step09_snow_mrsos.csv", index=False)
    return df


# ─── ADIM 10 — Suitability Score ─────────────────────────────────────────────

def step10_score(outdir: Path, grid_df, tas_df, pr_df, snc_df, alb_df, mrsos_df):
    log.info("\n=== ADIM 10: Suitability Score ===")

    all_models = list({**EXISTING_MODELS, **CANDIDATE_MODELS}.keys())
    rows = []

    for model in all_models:
        s = {"model": model, "total": 0}

        # Grid (0-1)
        gr = grid_df[grid_df.model == model]
        s["grid_score"] = 1 if (not gr.empty and gr.iloc[0].get("sufficient", False)) else 0
        s["total"] += s["grid_score"]

        # TAS (0-2): trend makul aralıkta mı?
        ta = tas_df[tas_df.model == model]
        if not ta.empty and ta.iloc[0]["status"] == "OK":
            trend = ta.iloc[0].get("trend_C_per_decade", 0)
            s["tas_score"] = 2 if (0.1 < abs(trend) < 0.5) else 1
        else:
            s["tas_score"] = 0
        s["total"] += s["tas_score"]

        # PR (0-2): DJF/JJA oranı > 1.2 (Akdeniz iklimi)
        pr = pr_df[pr_df.model == model]
        if not pr.empty and pr.iloc[0]["status"] == "OK":
            ratio = pr.iloc[0].get("djf_jja_ratio", 0)
            s["pr_score"] = 2 if ratio > 1.5 else (1 if ratio > 1.0 else 0)
        else:
            s["pr_score"] = 0
        s["total"] += s["pr_score"]

        # SNC (0-2): zirve ay Aralık-Şubat arası mı?
        sn = snc_df[snc_df.model == model]
        if not sn.empty and sn.iloc[0]["status"] == "OK":
            peak = sn.iloc[0].get("peak_month", 0)
            s["snc_score"] = 2 if peak in [12, 1, 2] else (1 if peak in [11, 3] else 0)
        else:
            s["snc_score"] = 0
        s["total"] += s["snc_score"]

        # Albedo (0-1.5)
        al = alb_df[alb_df.model == model] if alb_df is not None else pd.DataFrame()
        s["albedo_score"] = float(al.iloc[0]["score"]) if not al.empty and "score" in al.columns else 0
        s["total"] += s["albedo_score"]

        # Mrsos (0-1.5)
        mr = mrsos_df[mrsos_df.model == model] if mrsos_df is not None else pd.DataFrame()
        s["mrsos_score"] = float(mr.iloc[0]["score"]) * 0.75 if not mr.empty and "score" in mr.columns else 0
        s["total"] += s["mrsos_score"]

        rows.append(s)
        log.info(f"  {model:20s}  toplam={s['total']:.1f}/10")

    df = pd.DataFrame(rows).sort_values("total", ascending=False)
    df.to_csv(outdir / "suitability_scores.csv", index=False)

    # Model seçimi
    top_ensemble = df[df["total"] >= df["total"].quantile(0.25)].head(10)["model"].tolist()
    top_mechanism = df.head(8)["model"].tolist()

    report = outdir / "model_selection_report.txt"
    with open(report, "w") as f:
        f.write("CMIP6 Model Seçim Raporu\n")
        f.write("=" * 50 + "\n\n")
        f.write("Genel Ensemble (en iyi 8-10):\n")
        for m in top_ensemble:
            score = df[df.model == m]["total"].values[0]
            f.write(f"  {m:25s}  {score:.1f}\n")
        f.write("\nMekanizma Analizi (en iyi 6-8):\n")
        for m in top_mechanism[:8]:
            score = df[df.model == m]["total"].values[0]
            f.write(f"  {m:25s}  {score:.1f}\n")

    # Seçilen modelleri ayrı dosyaya yaz (faz 4 için)
    selected_file = outdir / "selected_models.txt"
    with open(selected_file, "w") as f:
        for m in top_mechanism[:8]:
            f.write(m + "\n")

    log.info(f"\nSeçilen modeller (mekanizma): {top_mechanism[:8]}")
    log.info(f"Rapor: {report}")
    log.info(f"Seçim dosyası: {selected_file}")

    return df


# ─── Ana Giriş ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="FAZ 2 — Screening")
    parser.add_argument("--existing", required=True, help="Mevcut 4 model dizini")
    parser.add_argument("--newdir",   required=True, help="Yeni model dizini")
    parser.add_argument("--outdir",   required=True, help="Screening çıktı dizini")
    parser.add_argument("--steps",    default="all",
                        help="Virgülle: 1,2,3,4,5,6,7,8,9,10 veya 'all'")
    args = parser.parse_args()

    existing_dir = Path(args.existing)
    new_dir      = Path(args.newdir)
    outdir       = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    steps = list(range(1, 11)) if args.steps == "all" else \
            [int(s) for s in args.steps.split(",")]

    grid_df = tas_df = pr_df = snc_df = alb_df = mrsos_df = None

    if 1  in steps: step01_inventory(existing_dir, new_dir, outdir)
    if 2  in steps: step02_time_axis(existing_dir, new_dir, outdir)
    if 3  in steps: grid_df  = step03_grid(existing_dir, new_dir, outdir)
    if 4  in steps: tas_df   = step04_tas_skill(existing_dir, new_dir, outdir)
    if 5  in steps: pr_df    = step05_pr_skill(existing_dir, new_dir, outdir)
    if 6  in steps: snc_df   = step06_snc_skill(existing_dir, new_dir, outdir)
    if 7  in steps: alb_df   = step07_albedo_proxy(existing_dir, new_dir, outdir)
    if 8  in steps: alb_df   = step08_snow_albedo(existing_dir, new_dir, outdir)
    if 9  in steps: mrsos_df = step09_snow_mrsos(existing_dir, new_dir, outdir)
    if 10 in steps:
        # Önceki adımların CSV dosyalarını yükle (ayrı çalışıldıysa)
        def load_csv(name):
            p = outdir / name
            return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["model","status"])

        if grid_df  is None: grid_df  = load_csv("step03_grid_check.csv")
        if tas_df   is None: tas_df   = load_csv("step04_tas_skill.csv")
        if pr_df    is None: pr_df    = load_csv("step05_pr_skill.csv")
        if snc_df   is None: snc_df   = load_csv("step06_snc_skill.csv")
        if alb_df   is None: alb_df   = load_csv("step08_snow_albedo.csv")
        if mrsos_df is None: mrsos_df = load_csv("step09_snow_mrsos.csv")

        step10_score(outdir, grid_df, tas_df, pr_df, snc_df, alb_df, mrsos_df)

    log.info("\nScreening tamamlandı.")
    log.info(f"Sonuçlar: {outdir}")
    log.info("\nSONRAKI ADIM:")
    log.info(f"  python scripts/phase4_download_extra.py \\")
    log.info(f"    --outdir {new_dir} \\")
    log.info(f"    --selected {outdir}/selected_models.txt \\")
    log.info(f"    --variables hfss hfls")


if __name__ == "__main__":
    main()
