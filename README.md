# المعجم — Classical Arabic Lexicon (`EN / AR`)

A fast, zero-ad, zero-tracker open-source web dictionary grounded strictly in classical Arabic authorities:

- **Edward William Lane’s *Arabic-English Lexicon*** (8 parts, London 1863–1893)
- **Ibn Manẓūr’s *Lisān al-ʿArab*** (ت ٧١١ هـ — 15-volume Dar Sadir pagination)
- **Murtaḍā al-Zabīdī’s *Tāj al-ʿArūs*** (ت ١٢٠٥ هـ — 40-volume Dar al-Hidaya pagination)

## Key Features

- **Google-Clean Progressive Disclosure:** Calm single-bar search home; toggle **Scholar Mode** to bolt on Buckwalter codes, verb forms (`I–X`), prominence scores, form filters, and in-entry Arabic text highlighting.
- **Instant Prominence-Ranked Search (`< 2 ms`):** Accepts inflected Arabic (`يستغفرون`, `مكتوب`, `اتّقى`, `ميثاق`), phonetic Latin (`na`, `na sa ra`), Buckwalter (`nSr`, `ktb`), or English meanings (`help`, `forgive`, `write`), surfacing foundational classical roots first.
- **Beginner & Mobile Friendly:** Collapsible 28-letter **`أ ب ت`** alphabetical touch pad with phonetic sound labels (`ص ṣ`, `ض ḍ`, `ط ṭ`, `ع ʿ`, `غ gh`) + **tap-any-Arabic-word** root lookup inside entries.
- **Direct Print PDF Verification:** Every entry links directly to the corresponding scanned printed volume & page on Internet Archive (`Verify PDF ↗`) alongside classical source tooltips (`S`, `K`, `TA`, `Msb`, `M`, `A`, etc.).
- **100% Serverless Static Export (`£0/month`):** Compiles into a standalone `dist/` bundle (~900 KB gzipped search index + static per-root JSON files) deployable to GitHub Pages or Cloudflare Pages with zero servers, cookies, or PII.

## Quickstart (Local Development)

```bash
pip install -e ".[dev]"

# 1. Download upstream open corpora into data/raw/ (cached)
python -m etl.fetch_corpora

# 2. Build unified 12,876-root index (~12s)
python -m etl.build_index

# 3. Run lint & evaluation benchmark
ruff check etl app tests
pytest -v

# 4. Run local FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8765
```

## Static Build & Deployment (GitHub Pages / Cloudflare Pages)

```bash
# Generate standalone serverless site in dist/
python -m etl.export_static

# Preview static build locally (no FastAPI backend!)
python -m http.server 8080 -d dist

# Or deploy directly to Cloudflare Pages:
npx wrangler pages deploy dist --project-name=al-mujam
```

Pushing to `main` automatically runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and deploys `dist/` to GitHub Pages via [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) (enable **Settings → Pages → Source: GitHub Actions** once on the repository).

## Licensing

Application & ETL code are MIT-licensed ([`LICENSE`](LICENSE)). Upstream lexical corpora carry **CC BY-SA 3.0 US** (Perseus / Lane) and **CC BY-NC-SA 4.0** (OpenITI *Lisān al-ʿArab* & *Tāj al-ʿArūs*) — see [`NOTICE`](NOTICE) for full attributions.
