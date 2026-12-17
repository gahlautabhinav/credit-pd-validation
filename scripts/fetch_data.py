"""Download the Lending Club Kaggle mirror into data/raw/ and check it against data/checksums.sha256.

Usage:
    .venv/Scripts/python scripts/fetch_data.py            # download (if missing), unzip, verify
    .venv/Scripts/python scripts/fetch_data.py --record   # write checksums.sha256 (done once, before the prereg tag)

Auth: a Kaggle API token in KAGGLE_API_TOKEN or ~/.kaggle/access_token (sent as a Bearer token).
The raw data is never committed (data/raw/ is gitignored).
"""
import hashlib
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

DATASET = "wordsforthewise/lending-club"
URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ZIP = RAW / "lending-club.zip"
SUMS = ROOT / "data" / "checksums.sha256"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download() -> None:
    token = os.environ.get("KAGGLE_API_TOKEN") or (Path.home() / ".kaggle" / "access_token").read_text().strip()
    req = urllib.request.Request(URL, headers={"Authorization": f"Bearer {token}"})
    RAW.mkdir(parents=True, exist_ok=True)
    tmp = ZIP.with_suffix(".part")
    with urllib.request.urlopen(req) as r, open(tmp, "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
    tmp.replace(ZIP)


def files() -> list[Path]:
    return [ZIP] + sorted(p for p in RAW.rglob("*") if p.is_file() and p != ZIP and p.suffix != ".part")


def main() -> None:
    if not ZIP.exists():
        download()
    with zipfile.ZipFile(ZIP) as z:
        if not all((RAW / n).exists() for n in z.namelist()):
            z.extractall(RAW)
    rows = [f"{sha256(p)}  {p.relative_to(ROOT).as_posix()}" for p in files()]
    if "--record" in sys.argv:
        SUMS.write_text("\n".join(rows) + "\n")
        print(f"wrote {SUMS.relative_to(ROOT)}")
    expected = set(SUMS.read_text().splitlines()) - {""}
    missing = expected - set(rows)
    if missing:
        sys.exit("checksum mismatch:\n" + "\n".join(sorted(missing)))
    print("\n".join(rows))
    print("checksums OK")


if __name__ == "__main__":
    main()
