#!/usr/bin/env python3
"""
FAZ 4/5 — Seçilen Modeller İçin Ek Değişken İndir
===================================================
Faz 4: hfss, hfls
Faz 5: prsn, snd  (gerekirse)

Kullanım:
    python phase4_download_extra.py \
        --outdir   "/media/ferhat/DISK/cmip6_new" \
        --selected "/media/ferhat/DISK/cmip6_new/screening/selected_models.txt" \
        --variables hfss hfls
"""

import argparse, json, logging, os, subprocess, sys, time
import urllib.parse, urllib.request
from pathlib import Path

ALL_MODELS = {
    "MPI-ESM1-2-LR": ("r1i1p1f1", "gn"),
    "IPSL-CM6A-LR":  ("r1i1p1f1", "gr"),
    "UKESM1-0-LL":   ("r1i1p1f2", "gn"),
    "CNRM-ESM2-1":   ("r1i1p1f2", "gr"),
    "MIROC6":        ("r1i1p1f1", "gn"),
    "MRI-ESM2-0":    ("r1i1p1f1", "gn"),
    "CESM2":         ("r1i1p1f1", "gn"),
    "GFDL-ESM4":     ("r1i1p1f1", "gr1"),
    "CanESM5":       ("r1i1p1f1", "gn"),
    "NorESM2-LM":    ("r1i1p1f1", "gn"),
    "BCC-CSM2-MR":   ("r1i1p1f1", "gn"),
    "EC-Earth3":     ("r1i1p1f1", "gr"),
}

EXPERIMENTS = ["historical", "ssp245", "ssp585"]

ESGF_NODES = [
    "https://esgf-node.llnl.gov/esg-search/search",
    "https://esgf-data.dkrz.de/esg-search/search",
    "https://esgf.nci.org.au/esg-search/search",
]

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)-8s  %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)


def esgf_search(params, retries=3):
    base = {"project": "CMIP6", "type": "File",
            "format": "application/solr+json", "limit": "500", "distrib": "true"}
    base.update(params)
    for node in ESGF_NODES:
        url = f"{node}?{urllib.parse.urlencode(base)}"
        for attempt in range(retries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "CMIP6-phase4/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    docs = json.loads(r.read())["response"]["docs"]
                if docs:
                    return docs
                break
            except:
                time.sleep(2 ** attempt)
    return []


def get_http_urls(doc):
    return [u.split("|")[0] for u in doc.get("url", []) if "|HTTPServer|" in u]


def download(url, dest, retries=4):
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0:
        log.info(f"SKIP  {dest.name}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        r = subprocess.run(
            ["wget", "--no-check-certificate", "--tries=2", "--timeout=120",
             "--waitretry=10", "--continue", "-q", "-O", str(dest), url],
            capture_output=True)
        if r.returncode == 0 and dest.exists() and dest.stat().st_size > 0:
            log.info(f"OK    {dest.name}  ({dest.stat().st_size/1e6:.1f} MB)")
            return True
        if dest.exists() and dest.stat().st_size == 0:
            dest.unlink()
        time.sleep(2 ** attempt)
    log.error(f"FAIL  {url}")
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir",    required=True)
    parser.add_argument("--selected",  required=True,
                        help="Seçilen modeller txt dosyası (satır başına bir model)")
    parser.add_argument("--variables", nargs="+", required=True,
                        help="İndirilecek değişkenler, örn: hfss hfls")
    args = parser.parse_args()

    outdir = Path(args.outdir)

    # Seçilen modelleri oku
    selected_file = Path(args.selected)
    if not selected_file.exists():
        log.error(f"Seçim dosyası bulunamadı: {selected_file}")
        sys.exit(1)
    models = [l.strip() for l in selected_file.read_text().splitlines() if l.strip()]
    log.info(f"Seçilen modeller: {models}")
    log.info(f"Değişkenler: {args.variables}")

    stats = {"ok": 0, "skip": 0, "fail": 0, "not_found": 0}

    for model in models:
        if model not in ALL_MODELS:
            log.warning(f"Bilinmeyen model: {model}")
            continue
        variant, grid = ALL_MODELS[model]
        log.info(f"\n{'='*60}\n{model}  ({variant}, {grid})\n{'='*60}")

        for exp in EXPERIMENTS:
            for var in args.variables:
                log.info(f"  {exp} / {var}")
                params = {"source_id": model, "variant_label": variant,
                          "grid_label": grid, "experiment_id": exp,
                          "variable_id": var, "frequency": "mon"}
                docs = esgf_search(params)
                if not docs:
                    log.warning(f"  BULUNAMADI: {model}/{exp}/{var}")
                    stats["not_found"] += 1
                    continue

                dest_dir = outdir / exp / model / var
                for doc in docs:
                    for url in get_http_urls(doc):
                        fname = doc.get("title", url.split("/")[-1])
                        ok = download(url, dest_dir / fname)
                        stats["ok" if ok else "fail"] += 1
                        break

    log.info(f"\n{'='*60}")
    log.info(f"ÖZET: OK={stats['ok']} SKIP={stats['skip']} "
             f"FAIL={stats['fail']} NOT_FOUND={stats['not_found']}")


if __name__ == "__main__":
    main()
