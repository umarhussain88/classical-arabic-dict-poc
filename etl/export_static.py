"""Export a 100% serverless static site (`dist/`) for GitHub Pages & Cloudflare Pages.

Creates:
  - dist/index.html + dist/404.html + dist/.nojekyll
  - dist/_headers + dist/_redirects (Cloudflare Pages CSP + SPA routing)
  - dist/static/* (CSS, app.js, search_client.js)
  - dist/data/search_index_slim.json (~3.15 MB raw / ~900 KB gzipped)
  - dist/data/entries/<id>.json (12,876 static per-root entry payloads)
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_SRC = BASE_DIR / "app" / "static"
DIST_DIR = BASE_DIR / "dist"


def export_static_site() -> None:
    t0 = time.perf_counter()
    index_path = DATA_DIR / "search_index.json"
    db_path = DATA_DIR / "entries_store.sqlite"
    if not index_path.exists() or not db_path.exists():
        raise FileNotFoundError("Run `python -m etl.build_index` before exporting static site.")

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    (DIST_DIR / "static").mkdir(parents=True)
    (DIST_DIR / "data" / "entries").mkdir(parents=True)

    # 1. Copy static assets + stamp content-hash cache busters (?v=<sha256[:8]>)
    asset_hashes: dict[str, str] = {}
    for asset in STATIC_SRC.iterdir():
        if asset.is_file() and asset.name != "index.html":
            shutil.copy2(asset, DIST_DIR / "static" / asset.name)
            asset_hashes[asset.name] = hashlib.sha256(asset.read_bytes()).hexdigest()[:8]

    index_html = (STATIC_SRC / "index.html").read_text(encoding="utf-8")
    index_html = index_html.replace('href="/static/', 'href="./static/').replace('src="/static/', 'src="./static/')
    for name, digest in asset_hashes.items():
        index_html = re.sub(
            rf"(\./static/{re.escape(name)})(?:\?v=[^\"']+)?",
            rf"\1?v={digest}",
            index_html,
        )
    (DIST_DIR / "index.html").write_text(index_html, encoding="utf-8")
    (DIST_DIR / "404.html").write_text(index_html, encoding="utf-8")
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # 2. Cloudflare Pages _headers (strict CSP + immutable entry caching) and _redirects
    headers_txt = (
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  Referrer-Policy: no-referrer\n"
        "  Permissions-Policy: interest-cohort=(), camera=(), microphone=(), geolocation=()\n"
        "  Cross-Origin-Opener-Policy: same-origin\n"
        "  Content-Security-Policy: default-src 'self'; script-src 'self'; "
        "style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'\n\n"
        "/data/entries/*\n"
        "  Cache-Control: public, max-age=86400, stale-while-revalidate=604800\n"
    )
    (DIST_DIR / "_headers").write_text(headers_txt, encoding="utf-8")
    manifest_src = DATA_DIR / "manifest.json"
    if manifest_src.exists():
        shutil.copy2(manifest_src, DIST_DIR / "data" / "manifest.json")
    (DIST_DIR / "_redirects").write_text(
        "/about          /index.html     200\n"
        "/root/static/*  /static/:splat  200\n"
        "/root/data/*    /data/:splat    200\n"
        "/root/*         /index.html     200\n",
        encoding="utf-8",
    )

    # 3. Build slim client-side search index (~900 KB gzipped)
    docs = json.loads(index_path.read_text(encoding="utf-8"))
    root_to_id: dict[str, str] = {}
    slim_docs: list[dict] = []
    for d in docs:
        doc_id = str(d["id"])
        root_to_id[d["root_ar"]] = doc_id
        slim_docs.append(
            {
                "i": int(doc_id),
                "r": d["root_ar"],
                "n": d["root_norm"],
                "b": d["root_bw"],
                "la": d["lemma_ar"],
                "ll": d["lemma_latin"],
                "pk": d["phonetic_keys"],
                "g": d["primary_gloss"],
                "ek": d["en_keywords"][:24],
                "f": d["forms"],
                "s": [int(d["has_lane"]), int(d["has_lisan"]), int(d.get("has_taj", False))],
                "pg": [d["lane_page"], d["lisan_page"], d.get("taj_page", "")],
                "p": d["prominence_score"],
            }
        )

    (DIST_DIR / "data" / "search_index_slim.json").write_text(
        json.dumps(slim_docs, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # 4. Export 12,876 individual root entry JSON files by numeric ID
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    exported = 0
    try:
        for root_ar, payload_str in conn.execute("SELECT root_ar, payload_json FROM root_entries"):
            doc_id = root_to_id.get(root_ar)
            if not doc_id:
                continue
            (DIST_DIR / "data" / "entries" / f"{doc_id}.json").write_text(payload_str, encoding="utf-8")
            exported += 1
    finally:
        conn.close()

    elapsed = time.perf_counter() - t0
    slim_mb = (DIST_DIR / "data" / "search_index_slim.json").stat().st_size / (1024 * 1024)
    print(
        f"Exported static site to {DIST_DIR} in {elapsed:.1f}s "
        f"({exported:,} root files, {slim_mb:.2f} MB index)."
    )


if __name__ == "__main__":
    export_static_site()
