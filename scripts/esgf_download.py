"""
CMIP6 ESGF İndirme Scripti
============================
Faz 1: MPI-ESM1-2-LR, IPSL-CM6A-LR, UKESM1-0-LL  (çekirdek değişkenler)
Faz 2: CNRM-ESM2-1                                  (çekirdek değişkenler)
Faz 3: areacella, sftlf, orog                        (sabit alanlar)

Kullanım:
    python esgf_download.py --phase 1 --outdir F:/cmip6
    python esgf_download.py --phase 2 --outdir F:/cmip6
    python esgf_download.py --phase 3 --outdir F:/cmip6
    python esgf_download.py --phase all --outdir F:/cmip6

    # Sadece URL listesi üret, indirme yapma:
    python esgf_download.py --phase 1 --outdir F:/cmip6 --dry-run

    # Belirli bir model için:
    python esgf_download.py --phase 1 --model IPSL-CM6A-LR --outdir F:/cmip6
"""

import argparse
import json
import logging
import os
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

SEARCH_ENDPOINT = "/esg-search/search"

CORE_VARIABLES = ["tas", "pr", "rsds", "rsus", "hfss", "hfls", "snc", "snw", "mrsos"]
FX_VARIABLES   = ["areacella", "sftlf", "orog"]

# model → (variant, grid)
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

def setup_logging(outdir: Path, phase: str):
    log_dir = outdir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"download_phase{phase}_{time.strftime('%Y%m%d_%H%M%S')}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    logging.info(f"Log dosyası: {log_file}")

# ─── ESGF Arama ──────────────────────────────────────────────────────────────

def esgf_search(params: dict, node: str, retries: int = 3) -> list:
    """ESGF REST API'den dosya listesi çeker."""
    base_params = {
        "project":    "CMIP6",
        "type":       "File",
        "format":     "application/solr+json",
        "limit":      "1000",
        "distrib":    "true",
    }
    base_params.update(params)
    url = f"{node}{SEARCH_ENDPOINT}?{urllib.parse.urlencode(base_params)}"

    for attempt in range(retries):
        try:
            logging.debug(f"Sorgu: {url}")
            req = urllib.request.Request(url, headers={"User-Agent": "CMIP6-downloader/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())
            docs = data.get("response", {}).get("docs", [])
            logging.info(f"  {node} → {len(docs)} dosya bulundu")
            return docs
        except Exception as e:
            wait = 2 ** attempt
            logging.warning(f"  Deneme {attempt+1}/{retries} başarısız ({e}). {wait}s bekleniyor...")
            time.sleep(wait)

    logging.error(f"  {node} yanıt vermedi. Sonraki düğüm deneniyor...")
    return []


def find_files(source_id: str, variant: str, grid: str,
               experiment_id: str, variable_id: str,
               frequency: str = "mon") -> list:
    """Tüm ESGF düğümlerini deneyerek dosya listesi döndürür."""
    params = {
        "source_id":     source_id,
        "variant_label": variant,
        "grid_label":    grid,
        "experiment_id": experiment_id,
        "variable_id":   variable_id,
        "frequency":     frequency,
    }
    for node in ESGF_NODES:
        docs = esgf_search(params, node)
        if docs:
            return docs
    return []


def find_fx_files(source_id: str, variant: str, grid: str,
                  variable_id: str) -> list:
    """Sabit alan (fx) dosyalarını arar. CNRM için dar sorgu."""
    params = {
        "source_id":     source_id,
        "variable_id":   variable_id,
        "frequency":     "fx",
        "table_id":      "fx",
    }
    # CNRM için variant ve grid ekle (yanlış koldan girmemek için)
    if "CNRM" in source_id:
        params["variant_label"] = variant
        params["grid_label"]    = grid
    else:
        params["variant_label"] = variant

    for node in ESGF_NODES:
        docs = esgf_search(params, node)
        if docs:
            return docs
    return []

# ─── İndirme ─────────────────────────────────────────────────────────────────

def get_download_url(doc: dict) -> str | None:
    """Dosya doc kaydından en iyi HTTP URL'yi seçer."""
    urls = doc.get("url", [])
    http_urls = [u.split("|")[0] for u in urls if "|HTTPServer|" in u]
    if http_urls:
        return http_urls[0]
    # Fallback: doğrudan url alanı
    if isinstance(urls, list) and urls:
        return urls[0].split("|")[0]
    return None


def download_file(url: str, dest_path: Path, retries: int = 4) -> bool:
    """Dosyayı indirir. Zaten varsa atlar."""
    if dest_path.exists():
        logging.info(f"  Zaten var, atlanıyor: {dest_path.name}")
        return True

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")

    for attempt in range(retries):
        try:
            logging.info(f"  İndiriliyor ({attempt+1}/{retries}): {dest_path.name}")
            req = urllib.request.Request(url, headers={"User-Agent": "CMIP6-downloader/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, \
                 open(tmp_path, "wb") as fout:
                total = int(resp.headers.get("Content-Length", 0))
                downloaded = 0
                block = 1024 * 1024  # 1 MB
                while True:
                    chunk = resp.read(block)
                    if not chunk:
                        break
                    fout.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded / total * 100
                        print(f"\r    {pct:5.1f}%  {downloaded/1e6:.1f}/{total/1e6:.1f} MB", end="", flush=True)
            print()
            tmp_path.rename(dest_path)
            logging.info(f"  Tamamlandı: {dest_path.name}")
            return True
        except Exception as e:
            wait = 2 ** attempt
            logging.warning(f"  Hata: {e}. {wait}s beklenip yeniden deneniyor...")
            if tmp_path.exists():
                tmp_path.unlink()
            time.sleep(wait)

    logging.error(f"  İNDİRİLEMEDİ: {url}")
    return False

# ─── URL Listesi Kaydet ───────────────────────────────────────────────────────

def save_url_list(urls: list[tuple[str, Path]], outdir: Path, tag: str):
    """wget ile kullanılabilecek URL + çıktı yolu listesi yazar."""
    script_dir = outdir / "scripts"
    script_dir.mkdir(parents=True, exist_ok=True)
    fname = script_dir / f"wget_{tag}_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    with open(fname, "w") as f:
        for url, dest in urls:
            # wget -P ile kullanım için sadece URL
            f.write(url + "\n")
    logging.info(f"URL listesi kaydedildi: {fname}")

    # Ayrıca wget script olarak da kaydet
    sh_fname = fname.with_suffix(".sh")
    with open(sh_fname, "w") as f:
        f.write("#!/bin/bash\n")
        f.write("# CMIP6 wget indirme scripti\n\n")
        for url, dest in urls:
            f.write(f'wget -c --retry-connrefused --tries=4 --timeout=120 \\\n')
            f.write(f'  -O "{dest}" \\\n')
            f.write(f'  "{url}"\n\n')
    logging.info(f"wget script kaydedildi: {sh_fname}")

# ─── Faz İşlemleri ───────────────────────────────────────────────────────────

def run_phase_core(models: list, outdir: Path, dry_run: bool,
                   model_filter: str | None = None):
    """Çekirdek değişkenleri indirir."""
    all_urls = []
    stats = {"ok": 0, "fail": 0, "skip": 0}

    for model in models:
        if model_filter and model != model_filter:
            continue
        variant, grid = MODELS[model]
        logging.info(f"\n{'='*60}")
        logging.info(f"MODEL: {model}  ({variant}, {grid})")
        logging.info(f"{'='*60}")

        for exp in EXPERIMENTS:
            for var in CORE_VARIABLES:
                logging.info(f"\n  → {exp} / {var}")
                docs = find_files(model, variant, grid, exp, var)
                if not docs:
                    logging.warning(f"    BULUNAMADI: {model}/{exp}/{var}")
                    stats["fail"] += 1
                    continue

                dest_dir = outdir / exp / model / var
                for doc in docs:
                    url = get_download_url(doc)
                    if not url:
                        logging.warning(f"    URL yok: {doc.get('id','?')}")
                        continue
                    filename = doc.get("title", url.split("/")[-1])
                    dest_path = dest_dir / filename
                    all_urls.append((url, dest_path))

                    if dry_run:
                        logging.info(f"    [DRY-RUN] {filename}")
                        stats["skip"] += 1
                    else:
                        ok = download_file(url, dest_path)
                        if ok:
                            stats["ok"] += 1
                        else:
                            stats["fail"] += 1

    tag = "_".join(m.replace("-","") for m in models if not model_filter or m == model_filter)
    save_url_list(all_urls, outdir, f"core_{tag}")
    return stats


def run_phase_fx(outdir: Path, dry_run: bool, model_filter: str | None = None):
    """Sabit alan (fx) dosyalarını indirir."""
    all_urls = []
    stats = {"ok": 0, "fail": 0, "skip": 0}

    for model, (variant, grid) in MODELS.items():
        if model_filter and model != model_filter:
            continue
        logging.info(f"\n{'='*60}")
        logging.info(f"FX — MODEL: {model}")
        logging.info(f"{'='*60}")

        for var in FX_VARIABLES:
            logging.info(f"\n  → fx / {var}")
            # CNRM için dar sorgu (uyarı gereği)
            docs = find_fx_files(model, variant, grid, var)
            if not docs:
                logging.warning(f"    BULUNAMADI: {model}/fx/{var}")
                stats["fail"] += 1
                continue

            dest_dir = outdir / "fx" / model / var
            for doc in docs:
                url = get_download_url(doc)
                if not url:
                    continue
                filename = doc.get("title", url.split("/")[-1])
                dest_path = dest_dir / filename
                all_urls.append((url, dest_path))

                if dry_run:
                    logging.info(f"    [DRY-RUN] {filename}")
                    stats["skip"] += 1
                else:
                    ok = download_file(url, dest_path)
                    if ok:
                        stats["ok"] += 1
                    else:
                        stats["fail"] += 1

    save_url_list(all_urls, outdir, "fx_all")
    return stats

# ─── Ana Giriş ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="CMIP6 ESGF indirme scripti",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--phase",   required=True,
                        choices=["1", "2", "3", "all"],
                        help="İndirme fazı: 1=MPI+IPSL+UKESM, 2=CNRM, 3=fx, all=hepsi")
    parser.add_argument("--outdir",  default="F:/cmip6",
                        help="Çıktı kök dizini (varsayılan: F:/cmip6)")
    parser.add_argument("--model",   default=None,
                        help="Sadece bu modeli indir (opsiyonel filtre)")
    parser.add_argument("--dry-run", action="store_true",
                        help="İndirme yapma, sadece URL listesini yaz")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    setup_logging(outdir, args.phase)
    logging.info(f"Çıktı dizini : {outdir}")
    logging.info(f"Faz          : {args.phase}")
    logging.info(f"Dry-run      : {args.dry_run}")
    if args.model:
        logging.info(f"Model filtresi: {args.model}")

    total = {"ok": 0, "fail": 0, "skip": 0}

    def merge(s):
        for k in total:
            total[k] += s[k]

    if args.phase in ("1", "all"):
        logging.info("\n\n>>> FAZ 1: MPI-ESM1-2-LR, IPSL-CM6A-LR, UKESM1-0-LL <<<")
        merge(run_phase_core(PHASE1_MODELS, outdir, args.dry_run, args.model))

    if args.phase in ("2", "all"):
        logging.info("\n\n>>> FAZ 2: CNRM-ESM2-1 <<<")
        merge(run_phase_core(PHASE2_MODELS, outdir, args.dry_run, args.model))

    if args.phase in ("3", "all"):
        logging.info("\n\n>>> FAZ 3: FX (areacella, sftlf, orog) <<<")
        merge(run_phase_fx(outdir, args.dry_run, args.model))

    logging.info(f"\n{'='*60}")
    logging.info(f"ÖZET  →  Başarılı: {total['ok']}  |  Başarısız: {total['fail']}  |  Atlanan: {total['skip']}")
    logging.info(f"{'='*60}")


if __name__ == "__main__":
    main()
