"""Idempotent downloader for upstream classical Arabic corpora (used locally & in CI).

Sources:
  - laneslexicon/lexicon_xml (Perseus TEI-XML — CC BY-SA 3.0 US)
  - git85hub/lisan345 (Lisān al-ʿArab root inventory)
  - OpenITI Lisān al-ʿArab (0711IbnManzurIfriqi.LisanCarab — CC BY-NC-SA 4.0)
  - OpenITI Tāj al-ʿArūs (1205MurtadaZabidi.TajCarus — CC BY-NC-SA 4.0)
"""

from __future__ import annotations

import subprocess
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

GIT_REPOS = (
    ("https://github.com/laneslexicon/lexicon_xml.git", RAW_DIR / "laneslexicon_xml"),
    ("https://github.com/git85hub/lisan345.git", RAW_DIR / "lisan345"),
)

DIRECT_FILES = (
    (
        (
            "https://raw.githubusercontent.com/OpenITI/0725AH/master/data/0711IbnManzurIfriqi/"
            "0711IbnManzurIfriqi.LisanCarab/0711IbnManzurIfriqi.LisanCarab.Shamela0001687-ara1.mARkdown"
        ),
        RAW_DIR / "openiti_lisan" / "lisan.mARkdown",
    ),
    (
        (
            "https://raw.githubusercontent.com/OpenITI/1225AH/master/data/1205MurtadaZabidi/"
            "1205MurtadaZabidi.TajCarus/1205MurtadaZabidi.TajCarus.Shamela0007030-ara1"
        ),
        RAW_DIR / "openiti_taj" / "taj.mARkdown",
    ),
)


def fetch_all() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    for repo_url, dest in GIT_REPOS:
        if dest.exists() and any(dest.iterdir()):
            print(f"[cached] {dest.name}")
        else:
            print(f"[cloning] {repo_url} -> {dest}")
            subprocess.run(["git", "clone", "--depth", "1", repo_url, str(dest)], check=True)

    for url, dest_file in DIRECT_FILES:
        if dest_file.exists() and dest_file.stat().st_size > 1_000_000:
            print(f"[cached] {dest_file.relative_to(RAW_DIR)} ({dest_file.stat().st_size / 1e6:.1f} MB)")
        else:
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            print(f"[downloading] {dest_file.relative_to(RAW_DIR)} ...")
            urllib.request.urlretrieve(url, str(dest_file))
            print(f"    saved {dest_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    fetch_all()
