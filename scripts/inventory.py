#!/usr/bin/env python3
"""
Mevcut CMIP6 Verisi Envanteri
==============================
Kullanım:
    python inventory.py --datadir "/media/ferhat/My Passport/cmip6"
    python inventory.py --datadir "/media/ferhat/My Passport/cmip6" --detail
"""

import argparse
from pathlib import Path
import pandas as pd

MODELS = {
    "MPI-ESM1-2-LR": ("r1i1p1f1", "gn"),
    "IPSL-CM6A-LR":  ("r1i1p1f1", "gr"),
    "UKESM1-0-LL":   ("r1i1p1f2", "gn"),
    "CNRM-ESM2-1":   ("r1i1p1f2", "gr"),
}
EXPERIMENTS = ["historical", "ssp245", "ssp585"]
VARIABLES   = ["tas", "pr", "rsds", "rsus", "hfss", "hfls", "snc", "snw", "mrsos"]
FX_VARS     = ["areacella", "sftlf", "orog"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--datadir", required=True)
    parser.add_argument("--detail", action="store_true")
    args = parser.parse_args()

    datadir = Path(args.datadir)
    rows = []

    for model in MODELS:
        for exp in EXPERIMENTS:
            for var in VARIABLES:
                files = sorted((datadir / exp / model / var).glob("*.nc")
                               ) if (datadir / exp / model / var).exists() else []
                sz = sum(f.stat().st_size for f in files) / 1e6
                rows.append({
                    "model": model, "experiment": exp, "variable": var,
                    "n_files": len(files), "size_mb": round(sz, 1),
                    "status": "OK" if files else "MISSING"
                })
        for var in FX_VARS:
            files = sorted((datadir / "fx" / model / var).glob("*.nc")
                           ) if (datadir / "fx" / model / var).exists() else []
            sz = sum(f.stat().st_size for f in files) / 1e6
            rows.append({
                "model": model, "experiment": "fx", "variable": var,
                "n_files": len(files), "size_mb": round(sz, 1),
                "status": "OK" if files else "MISSING"
            })

    df = pd.DataFrame(rows)
    ok      = df[df.status == "OK"]
    missing = df[df.status == "MISSING"]

    print(f"\n{'='*60}")
    print(f"CMIP6 Envanter — {datadir}")
    print(f"{'='*60}")
    print(f"Toplam kombinasyon : {len(df)}")
    print(f"Mevcut             : {len(ok)}  ({ok.size_mb.sum():.0f} MB)")
    print(f"Eksik              : {len(missing)}")

    if len(missing) > 0:
        print(f"\nEksik dosyalar:")
        for _, r in missing.iterrows():
            print(f"  {r['model']:20s}  {r['experiment']:12s}  {r['variable']}")

    if args.detail:
        print(f"\nTam liste:")
        print(df.to_string(index=False))

    out = datadir / "logs" / "inventory.csv"
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    print(f"\nCSV kaydedildi: {out}")


if __name__ == "__main__":
    main()
