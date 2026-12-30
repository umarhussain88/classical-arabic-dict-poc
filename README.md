# المعجم — Classical Arabic Lexicon (`EN / AR`)

A fast, zero-ad, zero-tracker open-source web dictionary grounded strictly in classical Arabic authorities — with zero AI-invented definitions:

- **Edward William Lane’s *Arabic-English Lexicon*** (8 parts, London 1863–1893 · 5,202 roots)
- **Ibn Manẓūr’s *Lisān al-ʿArab*** (ت ٧١١ هـ — 15-volume Dar Sadir pagination · 9,117 roots)
- **Murtaḍā al-Zabīdī’s *Tāj al-ʿArūs*** (ت ١٢٠٥ هـ — 40-volume Dar al-Hidaya pagination · 11,853 roots)

Unified across **12,876 canonical roots** (**4,922** paired English + Arabic entries; **4,283** attested in all three lexicons). Live static build: [`umarhussain88.github.io/classical-arabic-dict-poc`](https://umarhussain88.github.io/classical-arabic-dict-poc/).

## Key Features

- **Google-Clean Progressive Disclosure:** Calm single-bar search home plus a quiet **About & Sources** page (`/about`). Toggle **Scholar Mode** when you need Buckwalter codes, prominence scores, citation copy, or in-entry Arabic text highlighting.
- **Instant Prominence-Ranked Search (`< 2 ms`):** Handles inflected Arabic (`يستغفرون`, `مكتوب`, `اتّقى`, `ميثاق`), phonetic Latin (`na`, `na sa ra`, `baab`), Buckwalter (`nSr`, `ktb`), or English meanings (`help`, `forgive`, `door`) across a 4-path lookup engine.
- **`⌘K` / `Ctrl+K` Typable Arabic Pop-Up & Tap Pad:** Beginners can tap or type transliteration (`s` → `س`, `sh` → `ش`, `gh` → `غ`, `th` → `ث`, `a` → `ا`) across all 28 letters plus *hamza* forms (`أ إ آ ء ؤ ئ ة ى`) with live candidate previews.
- **Classical *Awzān* Filters & *Qāmūs* Highlighting:** Filter Lane’s entries by classical verb pattern (`فَعَلَ` *faʿala* through `اسْتَفْعَلَ` *istafʿala* plus `أسماء` nouns), adjust reader font size (`A-` / `A+`), and view *al-Qāmūs al-Muḥīṭ* *matn* highlighted inside *Tāj al-ʿArūs*.
- **Single-Page Internet Archive Verification (`Verify Scan ↗`):** Every entry links directly to the corresponding scanned page in Internet Archive BookReader — streaming only the needed page instead of downloading 30–50 MB PDFs — alongside 31 interactive classical source tooltips (`S`, `K`, `TA`, `Msb`, `M`, `A`, etc.).
- **100% Serverless Static Export (`£0/month`):** Compiles into a standalone `dist/` bundle (~4.22 MB search index + static per-root JSON files) deployable to GitHub Pages or Cloudflare Pages with strict CSP and zero cookies or tracking.

## Quickstart (Local Development)

```bash
pip install -e ".[dev]"

# 1. Download upstream open corpora into data/raw/ (cached)
python -m etl.fetch_corpora

# 2. Build unified 12,876-root index (~13s)
python -m etl.build_index

# 3. Run lint, 50-query evaluation benchmark, and static parity test
ruff check etl app tests
pytest -v
python -m etl.export_static
node tests/test_static_parity.mjs

# 4. Run local FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8765
```

## Architecture & Audit

See [`PLAN.md`](PLAN.md) for the multi-persona design charter and [`DATA_AUDIT.md`](DATA_AUDIT.md) for corpus provenance, overlap counts, and BookReader volume mapping. Pushing to `main` runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and deploys `dist/` to GitHub Pages via [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml).

## Standing on the Shoulders of Others & Licensing

This project is an indexing and reading interface built atop decades of scholarly, digital-humanities, and open-source work:

- **Lane’s *Arabic-English Lexicon*:** Digitized by the **Perseus Digital Library** (Tufts University, funded by the US Department of Education & Max Planck Society), cleaned by **Alpheios Technical Services**, and maintained by the [`laneslexicon/lexicon_xml`](https://github.com/laneslexicon/lexicon_xml) community (**CC BY-SA 3.0 US**).
- ***Lisān al-ʿArab* & *Tāj al-ʿArūs*:** Encoded and proofread by the **OpenITI** corpus initiative ([`OpenITI/0725AH`](https://github.com/OpenITI), `OpenITI/1225AH`) with classical Dar Sadir and Dar al-Hidaya pagination (**CC BY-NC-SA 4.0**).
- **`lisan345` Root List:** Compiled by **Orhan Elmaz** ([`git85hub/lisan345`](https://github.com/git85hub/lisan345), *Studien zu den koranischen Hapaxlegomena unikaler Wurzeln*, 2011).
- **Scans & Fonts:** Archival page scans hosted via **Internet Archive** BookReader; Arabic & Latin typography via **Amiri** (Khaled Hosny), **Scheherazade New** (SIL), **Newsreader**, and **Inter**.

Application & ETL code are MIT-licensed ([`LICENSE`](LICENSE)). Upstream lexical corpora carry **CC BY-SA 3.0 US** and **CC BY-NC-SA 4.0** — see [`NOTICE`](NOTICE) for full notices.
