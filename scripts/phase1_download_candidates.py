#!/usr/bin/env python3
"""
FAZ 1 — 8 Aday Model Minimum Screening Paketi İndir
=====================================================
Değişkenler : tas, pr, snc, snw, rsds, rsus, mrsos
FX          : areacella, sftlf, orog
Deneyler    : historical, ssp245, ssp585
NOT         : hfss ve hfls bu aşamada indirilmez

Kullanım:
    python phase1_download_candidates.py --outdir /media/ferhat/DISK/cmip6_new
    python phase1_download_candidates.py --outdir /media/ferhat/DISK/cmip6_new --models MIROC6,CanESM5
    python phase1_download_candidates.py --outdir /media/ferhat/DISK/cmip6_new --models all
"""

import argparse, json, logging, os, subprocess, sys, time
import urllib.parse, urllib.request
from pathlib import Path

# ─── Model Konfigürasyonu ────────────────────────────────────────────────────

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

EXPERIMENTS    = ["historical", "ssp245", "ssp585"]
CORE_VARIABLES = ["tas", "pr", "rsds", "rsus", "mrsos"]
SNOW_VARIABLES = ["snc", "snw"]   # LImon önce, Lmon fallback
FX_VARIABLES   = ["areacella", "sftlf", "orog"]

# snc/snw için tablo önceliği
SNOW_TABLES = ["LImon", "Lmon"]
# mrsos için tablo önceliği
MRSOS_TABLES = ["Lmon", "LImon"]
# genel aylık değişkenler için
CORE_TABLE = "Amon"

ESGF_NODES = [
    "https://esgf-node.llnl.gov/esg-search/search",
    "https://esgf-data.dkrz.de/esg-search/search",
    "https://esgf.nci.org.au/esg-search/search",
]

# ─── Yardımcı Fonksiyonlar ───────────────────────────────────────────────────

def setup_logging(outdir: Path, model: str):
    log_dir = outdir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"{model}_phase1_{stamp}.log"
    logger = logging.getLogger(model)
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(log_file, encoding="utf-8")
    sh = logging.StreamHandler(sys.stdout)
    fmt = logging.Formatter(f"%(asctime)s  %(levelname)-8s  [{model}]  %(message)s",
                            datefmt="%Y-%m-%d %H:%M:%S")
    fh.setFormatter(fmt); sh.setFormatter(fmt)
    logger.addHandler(fh); logger.addHandler(sh)
    return logger


def esgf_search(params: dict, retries: int = 3) -> list:
    """Tüm düğümleri sırayla dene."""
    base = {"project": "CMIP6", "type": "File",
            "format": "application/solr+json", "limit": "500", "distrib": "true"}
    base.update(params)
    for node in ESGF_NODES:
        url = f"{node}?{urllib.parse.urlencode(base)}"
        for attempt in range(retries):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "CMIP6-phase1/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    docs = json.loads(r.read())["response"]["docs"]
                if docs:
                    return docs
                break  # boş sonuç — sonraki düğüme geç
            except Exception as e:
                wait = 2 ** attempt
                time.sleep(wait)
    return []


def get_http_urls(doc: dict) -> list:
    return [u.split("|")[0] for u in doc.get("url", []) if "|HTTPServer|" in u]


def search_variable(model, variant, grid, exp, var, table=None):
    params = {"source_id": model, "variant_label": variant,
              "grid_label": grid, "experiment_id": exp, "variable_id": var}
    if table:
        params["table_id"] = table
    else:
        params["frequency"] = "mon"
    return esgf_search(params)


def search_fx(model, variant, grid, var):
    params = {"source_id": model, "variable_id": var,
              "frequency": "fx", "table_id": "fx"}
    # CNRM için dar sorgu (diğerleri için de güvenli)
    params["variant_label"] = variant
    params["grid_label"] = grid
    return esgf_search(params)


def download(url: str, dest: Path, log, retries: int = 4) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        log.info(f"SKIP  {dest.name}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        result = subprocess.run(
            ["wget", "--no-check-certificate", f"--tries=2",
             "--timeout=120", "--waitretry=10", "--continue",
             "-q", "-O", str(dest), url],
            capture_output=True
        )
        if result.returncode == 0 and dest.exists() and dest.stat().st_size > 0:
            sz = dest.stat().st_size / 1e6
            log.info(f"OK    {dest.name}  ({sz:.1f} MB)")
            return True
        wait = 2 ** attempt
        log.warning(f"Deneme {attempt+1}/{retries} başarısız. {wait}s bekleniyor...")
        if dest.exists() and dest.stat().st_size == 0:
            dest.unlink()
        time.sleep(wait)
    log.error(f"FAIL  {url}")
    return False

# ─── Model İndirme ───────────────────────────────────────────────────────────

def download_model(model: str, variant: str, grid: str, outdir: Path):
    log = setup_logging(outdir, model)
    log.info("=" * 60)
    log.info(f"MODEL: {model}  |  {variant}  |  {grid}")
    log.info("=" * 60)

    stats = {"ok": 0, "skip": 0, "fail": 0, "not_found": 0}

    # ── Çekirdek Değişkenler (Amon) ──────────────────────────────────────────
    for exp in EXPERIMENTS:
        for var in CORE_VARIABLES:
            log.info(f"\n  {exp} / {var}")

            # mrsos için tablo fallback
            if var == "mrsos":
                tables = MRSOS_TABLES
            else:
                tables = [CORE_TABLE]

            docs = []
            for tbl in tables:
                docs = search_variable(model, variant, grid, exp, var, table=tbl)
                if docs:
                    log.info(f"    Tablo={tbl}, {len(docs)} dosya bulundu")
                    break
            if not docs:
                log.warning(f"    BULUNAMADI: {model}/{exp}/{var}")
                stats["not_found"] += 1
                continue

            dest_dir = outdir / exp / model / var
            for doc in docs:
                for url in get_http_urls(doc):
                    fname = doc.get("title", url.split("/")[-1])
                    ok = download(url, dest_dir / fname, log)
                    if ok == "skip":
                        stats["skip"] += 1
                    elif ok:
                        stats["ok"] += 1
                    else:
                        stats["fail"] += 1
                    break  # dosya başına ilk URL yeterli

    # ── Kar Değişkenleri (LImon → Lmon fallback) ─────────────────────────────
    for exp in EXPERIMENTS:
        for var in SNOW_VARIABLES:
            log.info(f"\n  {exp} / {var}")
            docs = []
            used_table = None
            for tbl in SNOW_TABLES:
                docs = search_variable(model, variant, grid, exp, var, table=tbl)
                if docs:
                    used_table = tbl
                    log.info(f"    Tablo={tbl}, {len(docs)} dosya bulundu")
                    break
            if not docs:
                log.warning(f"    BULUNAMADI: {model}/{exp}/{var}")
                stats["not_found"] += 1
                continue

            dest_dir = outdir / exp / model / var
            for doc in docs:
                for url in get_http_urls(doc):
                    fname = doc.get("title", url.split("/")[-1])
                    ok = download(url, dest_dir / fname, log)
                    if ok:
                        stats["ok"] += 1
                    else:
                        stats["fail"] += 1
                    break

    # ── FX Değişkenleri ───────────────────────────────────────────────────────
    log.info(f"\n  FX dosyaları")
    for var in FX_VARIABLES:
        log.info(f"  fx / {var}")
        docs = search_fx(model, variant, grid, var)
        if not docs:
            log.warning(f"    BULUNAMADI: {model}/fx/{var}")
            stats["not_found"] += 1
            continue

        dest_dir = outdir / "fx" / model / var
        # FX dosyası küçük, genellikle tek — ilkini al
        doc = docs[0]
        urls = get_http_urls(doc)
        if not urls:
            log.warning(f"    URL yok: {doc.get('id','?')}")
            continue
        fname = doc.get("title", urls[0].split("/")[-1])
        ok = download(urls[0], dest_dir / fname, log)
        if ok:
            stats["ok"] += 1
        else:
            stats["fail"] += 1

    log.info(f"\n{'='*60}")
    log.info(f"ÖZET {model}: OK={stats['ok']} SKIP={stats['skip']} "
             f"FAIL={stats['fail']} NOT_FOUND={stats['not_found']}")
    log.info(f"{'='*60}")
    return stats

# ─── Ana Giriş ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="FAZ 1 — Aday Model İndirme")
    parser.add_argument("--outdir",  required=True, help="Çıktı kök dizini (USB disk)")
    parser.add_argument("--models",  default="all",
                        help="Virgülle ayrılmış model listesi veya 'all'")
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    # USB disk boş alan kontrolü
    import shutil
    total, used, free = shutil.disk_usage(outdir)
    free_tb = free / 1e12
    print(f"\nDisk bilgisi: {free_tb:.2f} TB boş alan mevcut")
    if free_tb < 0.1:
        print("UYARI: Disk dolmak üzere!")
        sys.exit(1)

    # Model listesi
    if args.models == "all":
        models = list(CANDIDATE_MODELS.keys())
    else:
        models = [m.strip() for m in args.models.split(",")]
        for m in models:
            if m not in CANDIDATE_MODELS:
                print(f"Bilinmeyen model: {m}. Geçerli modeller: {list(CANDIDATE_MODELS.keys())}")
                sys.exit(1)

    print(f"\nİndirilecek modeller: {models}")
    print(f"Değişkenler: {CORE_VARIABLES + SNOW_VARIABLES}")
    print(f"FX: {FX_VARIABLES}")
    print(f"Deneyler: {EXPERIMENTS}")
    print(f"NOT: hfss ve hfls bu aşamada İNDİRİLMİYOR\n")

    all_stats = {}
    for model in models:
        variant, grid = CANDIDATE_MODELS[model]
        all_stats[model] = download_model(model, variant, grid, outdir)

    # Genel özet
    print("\n" + "=" * 70)
    print("GENEL ÖZET")
    print("=" * 70)
    print(f"{'Model':<20} {'OK':>6} {'SKIP':>6} {'FAIL':>6} {'NOT_FOUND':>10}")
    print("-" * 70)
    for model, s in all_stats.items():
        print(f"{model:<20} {s['ok']:>6} {s['skip']:>6} {s['fail']:>6} {s['not_found']:>10}")

    # Sonraki adım
    print("\n" + "=" * 70)
    print("SONRAKI ADIM:")
    print(f"  python scripts/phase2_screening.py --newdir {outdir}")
    print("=" * 70)


if __name__ == "__main__":
    main()
