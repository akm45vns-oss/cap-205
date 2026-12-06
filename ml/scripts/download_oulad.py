r"""
Download and extract the official Open University Learning Analytics Dataset (OULAD)
into ml/data/oulad/.

Official sources:
- Open University: https://research.stem.open.ac.uk/ouanalyse/dataset/
- UCI ML Repository: https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset

Run from repository root:
    .\.venv\Scripts\python.exe ml\scripts\download_oulad.py
"""

import zipfile
from pathlib import Path

import httpx

OULAD_URL = (
    "https://archive.ics.uci.edu/static/public/349/"
    "open+university+learning+analytics+dataset.zip"
)
REQUIRED_CSVS = [
    "studentInfo.csv",
    "studentAssessment.csv",
    "assessments.csv",
    "studentVle.csv",
    "studentRegistration.csv",
]


def download_and_extract_oulad() -> None:
    target_dir = Path(__file__).resolve().parents[1] / "data" / "oulad"
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "oulad.zip"

    if all((target_dir / name).exists() for name in REQUIRED_CSVS):
        print(f"All required OULAD CSV files already present in {target_dir}")
        return

    print(f"Downloading OULAD from {OULAD_URL} ...")
    timeout = httpx.Timeout(20.0, read=180.0)
    with httpx.stream("GET", OULAD_URL, follow_redirects=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=65536):
                f.write(chunk)

    print(f"Downloaded {zip_path.stat().st_size / (1024 * 1024):.2f} MB. Extracting...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)

    for inner_zip in target_dir.glob("*.zip"):
        if inner_zip.name != "oulad.zip":
            with zipfile.ZipFile(inner_zip, "r") as izf:
                izf.extractall(target_dir)

    for sub_csv in target_dir.glob("*/*.csv"):
        dest = target_dir / sub_csv.name
        if not dest.exists():
            sub_csv.rename(dest)

    present = [name for name in REQUIRED_CSVS if (target_dir / name).exists()]
    print(f"Extracted OULAD CSVs present ({len(present)}/{len(REQUIRED_CSVS)}): {present}")


if __name__ == "__main__":
    download_and_extract_oulad()
