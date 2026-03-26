"""
ESGF URL Toplayıcı — sadece URL listesi üretir, indirme yapmaz.
Sonra bu liste ile wget / aria2c kullanılabilir.

Kullanım:
    python esgf_url_collector.py --phase 1 --outdir F:/cmip6
    python esgf_url_collector.py --phase 2 --outdir F:/cmip6
    python esgf_url_collector.py --phase 3 --outdir F:/cmip6

Çıktı:
    F:/cmip6/scripts/urls_phase1_<tarih>.txt   (ham URL listesi)
    F:/cmip6/scripts/wget_phase1_<tarih>.sh    (wget scripti - Linux/Mac)
    F:/cmip6/scripts/wget_phase1_<tarih>.bat   (wget scripti - Windows)
"""

import argparse
import json
import logging
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

# ─── Sabitler ────────────────────────────────────────────────────────────────

ESGF_NODES = [
    "https://esgf-node.llnl.gov",
    "https://esgf-data.dkrz.de",
    "https://esgf.nci.org.au",
]

CORE_VARIABLES = ["tas", "pr", "rsds", "rsus", "hfss", "hfls", "snc", "snw", "mrsos"]
FX_VARIABLES   = ["areacella", "sftlf", "orog"]

MODELS = {
    "MPI-ESM1-2-LR": ("r1i1p1f1", "gn"),
    "IPSL-CM6A-LR":  ("r1i1p1f1", "gr"),
    "UKESM1-0-LL":   ("r1i1p1f2", "gn"),
    "CNRM-ESM2-1":   ("r1i1p1f2", "gr"),
}

PHASE1_MODELS = ["MPI-ESM1-2-LR", "IPSL-CM6A-LR", "UKESM1-0-LL"]
PHASE2_MODELS = ["CNRM-ESM2-1"]
EXPERIMENTS   = ["historical", "ssp245", "ssp585"]

# ─── Logging ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# ─── ESGF Arama ──────────────────────────────────────────────────────────────

def esgf_search(params: dict, node: str, retries: int = 3) -> list:
    base = {
        "project": "CMIP6",
        "type":    "File",
        "format":  "application/solr+json",
        "limit":   "1000",
        "distrib": "true",
    }
    base.update(params)
    url = f"{node}/esg-search/search?{urllib.parse.urlencode(base)}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CMIP6-collector/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())
            docs = data.get("response", {}).get("docs", [])
            logging.info(f"  {node}: {len(docs)} dosya")
            return docs
        except Exception as e:
            wait = 2 ** attempt
            logging.warning(f"  Deneme {attempt+1} başarısız: {e}. {wait}s bekleniyor...")
            time.sleep(wait)
    return []


def find_files(model, variant, grid, exp, var, freq="mon"):
    params = {
        "source_id":     model,
        "variant_label": variant,
        "grid_label":    grid,
        "experiment_id": exp,
        "variable_id":   var,
        "frequency":     freq,
    }
    for node in ESGF_NODES:
        docs = esgf_search(params, node)
        if docs:
            return docs
    return []


def find_fx(model, variant, grid, var):
    params = {
        "source_id":   model,
        "variable_id": var,
        "frequency":   "fx",
        "table_id":    "fx",
    }
    # CNRM için dar sorgu — yanlış kola girmesin
    if "CNRM" in model:
        params["variant_label"] = variant
        params["grid_label"]    = grid
    else:
        params["variant_label"] = variant

    for node in ESGF_NODES:
        docs = esgf_search(params, node)
        if docs:
            return docs
    return []


def get_http_url(doc: dict) -> str | None:
    for u in doc.get("url", []):
        if "|HTTPServer|" in u:
            return u.split("|")[0]
    urls = doc.get("url", [])
    return urls[0].split("|")[0] if urls else None

# ─── Script Yazıcılar ─────────────────────────────────────────────────────────

def write_scripts(entries: list[tuple[str, Path]], outdir: Path, tag: str):
    """entries = [(url, local_dest_path), ...]"""
    script_dir = outdir / "scripts"
    script_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")

    # Ham URL listesi
    url_file = script_dir / f"urls_{tag}_{stamp}.txt"
    with open(url_file, "w") as f:
        for url, _ in entries:
            f.write(url + "\n")
    logging.info(f"URL listesi: {url_file}  ({len(entries)} URL)")

    # Linux/Mac wget script
    sh_file = script_dir / f"wget_{tag}_{stamp}.sh"
    with open(sh_file, "w", newline="\n") as f:
        f.write("#!/bin/bash\n# CMIP6 wget indirme — Linux/Mac\nset -e\n\n")
        for url, dest in entries:
            dest_str = str(dest).replace("\\", "/")
            f.write(f'mkdir -p "{dest.parent}"\n')
            f.write(f'wget -c --retry-connrefused --tries=4 --timeout=120'
                    f' --waitretry=10 \\\n'
                    f'  -O "{dest_str}" \\\n'
                    f'  "{url}"\n\n')
    logging.info(f"Linux wget  : {sh_file}")

    # Windows .bat script
    bat_file = script_dir / f"wget_{tag}_{stamp}.bat"
    with open(bat_file, "w", newline="\r\n") as f:
        f.write("@echo off\n")
        f.write("REM CMIP6 wget indirme — Windows\n\n")
        for url, dest in entries:
            dest_win = str(dest).replace("/", "\\")
            parent_win = str(dest.parent).replace("/", "\\")
            f.write(f'if not exist "{parent_win}" mkdir "{parent_win}"\n')
            f.write(f'wget -c --retry-connrefused --tries=4 --timeout=120'
                    f' --waitretry=10 ^^\n'
                    f'  -O "{dest_win}" ^^\n'
                    f'  "{url}"\n\n')
    logging.info(f"Windows bat : {bat_file}")

    # aria2c girdi dosyası (daha hızlı paralel indirme için)
    aria_file = script_dir / f"aria2c_{tag}_{stamp}.txt"
    with open(aria_file, "w") as f:
        for url, dest in entries:
            dest_str = str(dest).replace("\\", "/")
            f.write(f"{url}\n")
            f.write(f"  dir={str(dest.parent).replace(chr(92), '/')}\n")
            f.write(f"  out={dest.name}\n\n")
    logging.info(f"aria2c list : {aria_file}")
    logging.info("  → Kullanım: aria2c -i aria2c_*.txt -x4 -s4")

# ─── Faz Fonksiyonları ────────────────────────────────────────────────────────

def collect_core(models, outdir, model_filter=None):
    all_entries = []
    missing = []

    for model in models:
        if model_filter and model != model_filter:
            continue
        variant, grid = MODELS[model]
        logging.info(f"\n{'='*60}\nMODEL: {model}  ({variant}, {grid})\n{'='*60}")

        for exp in EXPERIMENTS:
            for var in CORE_VARIABLES:
                logging.info(f"  Aranıyor: {exp} / {var}")
                docs = find_files(model, variant, grid, exp, var)
                if not docs:
                    logging.warning(f"  !! BULUNAMADI: {model}/{exp}/{var}")
                    missing.append(f"{model}/{exp}/{var}")
                    continue

                dest_dir = outdir / exp / model / var
                for doc in docs:
                    url = get_http_url(doc)
                    if url:
                        fname = doc.get("title", url.split("/")[-1])
                        all_entries.append((url, dest_dir / fname))

    tag = "phase1" if set(models) == set(PHASE1_MODELS) else "phase2"
    write_scripts(all_entries, outdir, tag)

    if missing:
        logging.warning(f"\nBulunamayan kombinasyonlar ({len(missing)}):")
        for m in missing:
            logging.warning(f"  - {m}")
    return all_entries


def collect_fx(outdir, model_filter=None):
    all_entries = []
    missing = []

    for model, (variant, grid) in MODELS.items():
        if model_filter and model != model_filter:
            continue
        logging.info(f"\n{'='*60}\nFX — MODEL: {model}\n{'='*60}")

        for var in FX_VARIABLES:
            logging.info(f"  Aranıyor: fx / {var}")
            docs = find_fx(model, variant, grid, var)
            if not docs:
                logging.warning(f"  !! BULUNAMADI: {model}/fx/{var}")
                missing.append(f"{model}/fx/{var}")
                continue

            dest_dir = outdir / "fx" / model / var
            for doc in docs:
                url = get_http_url(doc)
                if url:
                    fname = doc.get("title", url.split("/")[-1])
                    all_entries.append((url, dest_dir / fname))

    write_scripts(all_entries, outdir, "phase3_fx")
    if missing:
        logging.warning(f"\nBulunamayan fx kombinasyonlar ({len(missing)}):")
        for m in missing:
            logging.warning(f"  - {m}")
    return all_entries

# ─── Ana Giriş ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="ESGF URL toplayıcı")
    parser.add_argument("--phase",  required=True,
                        choices=["1", "2", "3", "all"])
    parser.add_argument("--outdir", default="F:/cmip6")
    parser.add_argument("--model",  default=None)
    args = parser.parse_args()

    outdir = Path(args.outdir)

    if args.phase in ("1", "all"):
        logging.info("\n>>> FAZ 1: MPI + IPSL + UKESM <<<")
        collect_core(PHASE1_MODELS, outdir, args.model)

    if args.phase in ("2", "all"):
        logging.info("\n>>> FAZ 2: CNRM <<<")
        collect_core(PHASE2_MODELS, outdir, args.model)

    if args.phase in ("3", "all"):
        logging.info("\n>>> FAZ 3: FX dosyaları <<<")
        collect_fx(outdir, args.model)

    logging.info("\nTamamlandı. scripts/ klasörüne bakınız.")


if __name__ == "__main__":
    main()
