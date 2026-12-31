# PLAN.md — Open-Source Classical Arabic Dictionary (`EN / AR`)

> **Project Goal:** Build a fast, ad-free, open-source web dictionary grounded strictly in classical Arabic lexicons (*Lisān al-ʿArab*, *Edward William Lane’s Arabic-English Lexicon*, and companion classical authorities), delivering modern search UX without `almaany.com` ad clutter or `ejtaal.net` scanned-image friction.
> **Maintainer Constraints:** Solo maintainer (`4–5 hrs/week`, occasional `6h` weekend). Must remain **free to host/run (near-£0/month)**, **zero user-PII attack surface**, **low-ops**, and strictly separate from day-job hardware/hours/IP.
> **Created:** 2026-12-29

---

## 1. Multi-Persona Agent Charter (Required Lenses for Every Session)

Any agent picking up this plan must evaluate architectural, UX, and data decisions through **all 6 personas** below before writing code or modifying schemas:

### Persona 1 — UX Lead (*Arabists & Students of Knowledge*)
- **Core Tension to Solve:**
  - *Students of Knowledge* paste inflected/unvowelled words (`يستغفرون`, `مكتوب`) or search English keywords and get lost when classic tools demand raw triliteral roots (`غ-ف-ر`, `ك-ت-ب`).
  - *Arabists / Scholars* distrust simplified modern glosses and demand exact classical wording, clear *tashkeel*, morphological forms (`Form I–X`, `masdar`, plurals), and volume/page provenance.
- **UX Standards:**
  - **Smart Query Bar (`/` or `⌘K`):** Accepts unvowelled Arabic, vowelled Arabic, Buckwalter transliteration (`ktb`), or English keywords. Shows instant *"Detected root(s)"* disambiguation pills cleanly.
  - **Scannable Classical Entries:** Pair **Lane’s Lexicon (EN)** and ***Lisān al-ʿArab* (AR)** side-by-side (or stacked cleanly on mobile) with collapsible senses/sub-entries and typographic hierarchy—never a raw 2,000-word wall of Victorian prose.
  - **Interactive Cross-Navigation:** Tap any root badge or derived form to jump straight to `/root/<root>`; deep-linkable URLs for sharing citations in study circles.
  - **Reading Comfort:** High-legibility Arabic fonts (*Amiri*, *Scheherazade New*, or *Noto Naskh Arabic*), proper RTL/LTR bidirectional isolation (`dir="auto"` / `<bdi>`), dark/sepia/light themes, mobile-first layout, zero ads/trackers.

### Persona 2 — Engineering Manager & Staff Systems Architect (*Free, Secure, Scalable Backend*)
- **Core Architectural Insight:** A static-corpus classical dictionary is a bounded, **read-heavy and write-rare** dataset. You do **not** need expensive VMs, Kubernetes, or always-on Postgres clusters.
- **Target Hosting & Backend Topology (Free / Near-£0 Tier + Massive Scale):**
  - **Compute & Data:** Edge/serverless API + **SQLite (`FTS5`)** at the edge (e.g., Cloudflare Pages/Workers + **D1** or **Turso/libSQL**, or Astro/Next.js + pre-built SQLite/Pagefind shards served via CDN).
  - **Cache-First Scalability:** Every root page and search normalization query is deterministic for a given dataset version `vX`. Use aggressive CDN edge caching (`Cache-Control: public, max-age=86400, stale-while-revalidate=604800` + cache key including dataset version) so viral traffic hits CDN edges, not origin DB compute.
  - **Security-by-Omission:**
    - **Zero user accounts, logins, cookies, or PII in v1** (eliminates auth vulnerabilities, credential stuffing, and personal-data GDPR surface).
    - Strict `Content-Security-Policy` (no third-party ad/analytics scripts), `X-Content-Type-Options`, `Referrer-Policy`.
    - Parameterized SQL queries only; strict query-length/character validation (`<= 120` chars) and edge rate-limiting to prevent wildcard FTS DoS.
    - All data changes happen offline via CI-tested ETL builds—the public web app has **zero write endpoints** (except linking out to GitHub Issues for typo reports).
  - **Operational Guardrails:** Free-tier usage alerts + static-build fallback capability so traffic spikes never trigger runaway cloud bills.

### Persona 3 — Classical Arabic Lexicographer & Textual Integrity Reviewer
- **Provenance Non-Negotiable:** Every displayed definition must cite its exact source lexicon and identifier (e.g., `Lane's Lexicon, Book I / Vol. X, p. Y`; `Lisān al-ʿArab, root Z`).
- **Verbatim vs. Normalized Separation:** Never overwrite original classical Arabic strings during normalization. Store `raw_ar` / `raw_xml` verbatim for display and `norm_ar` separately for indexing.
- **No Silent AI Fabrication:** *Lisān al-ʿArab* is monolingual Arabic, and Lane’s English entries are uneven/sparse in later sections. Do **not** silently inject LLM translations as classical authority. If modern plain-English summaries are ever added in Phase 3+, keep them off by default or explicitly badged (`AI Summary — Verify against primary Arabic`).
- **Root & Morphology Edge Cases:** Explicitly validate weak, hollow, assimilated, geminate, and hamzated roots (`قال → ق-و-ل`, `رمى → ر-م-ي`, `أخذ → أ-خ-ذ`, `شدّ → ش-د-د`, `استقام → ق-و-م`) plus orthography variants (`أ/إ/آ/ا`, `ى/ي`, `ة/ه`, `ؤ/ئ/ء`).

### Persona 4 — Data & Arabic NLP Engineer (*ETL & Search Pipeline*)
- **Role:** Transform messy community XML/SQLite/OpenITI corpora into a deterministic, versioned, regression-tested search artifact (`lexicon.sqlite`).
- **Core Pipeline:**
  - Strip *tashkeel*/tatweel (`ـ`), normalize alif/hamza/ya variants cleanly.
  - Support **4 lookup paths:** (1) Direct root (`ك ت ب` / `كتب`), (2) Buckwalter / Arabizi-free ASCII transliteration (`ktb`), (3) Inflected-word stemmer / morphological root guesser (`مكتوب`, `استغفار` -> ranked root candidates), (4) English reverse full-text search across Lane’s glosses.
  - Deterministic builds + SHA-256 manifest + automated **50-query Arabic/English evaluation benchmark** checked in CI on every ETL change.

### Persona 5 — Open-Source Maintainer & License Steward
- **License Audit Before Ingest:** Verify upstream dataset licenses first (`laneslexicon/lexicon_xml` Perseus CC-BY-SA vs `laneslexicon/LexiconDatabase` GPL-3.0 vs `wizsk/arabic_lexicons` GPL-3.0 vs OpenITI *Lisān al-ʿArab* licensing). Keep application code cleanly licensed (e.g., MIT/Apache-2.0 for UI/ETL code if not linking GPL-3.0 artifacts, or GPL-3.0 intentionally if building atop GPL DB builders—document explicitly in `LICENSE` & `NOTICE`).
- **Crowdsourced Correction Loop:** Add a lightweight *"Report typo / XML issue"* button on every entry linking directly to a pre-filled GitHub Issue (`source`, `root`, `entry_id`, `citation`) so Arabists can fix OCR/parsing errors without touching code.
- **Maintainer Sustainability (`4–5 hrs/week`):** Strict CI checks (`pytest`, `ruff`, `tsc`, Playwright smoke tests), simple monorepo, zero bespoke server maintenance.

### Persona 6 — Arabist Field-Tester & Red-Team Skeptic
- **Anti-Echo-Chamber Rule:** Do not design the UI purely from developer assumptions. Test every assumption against real Arabists (including friends currently using physical *Hans Wehr* / *Lane* / *Lisān al-ʿArab* volumes, `ejtaal.net`, `hawramani.com`, or `Shamela`).
- **Key Question:** *"What is the exact moment you close a browser tab and reach back for your physical book—and what would fix that?"*

---

## 2. Target Technical Architecture (Low-Ops / Edge-First)

```text
  [ Upstream Open Corpora ]
   ├─ laneslexicon/lexicon_xml (Perseus TEI/XML — Lane EN/AR)
   ├─ git85hub/lisan345 (Lisān al-ʿArab root index)
   └─ OpenITI / clean public-domain Lisān al-ʿArab text
             │
             ▼  (Offline Python ETL — scripts/etl/, CI-tested)
  [ Versioned Read-Only Build Artifact: lexicon_vX.sqlite + FTS5 ]
   ├─ roots (root_id, root_ar, root_buckwalter, letter_count, summary_meta)
   ├─ entries (entry_id, root_id, source, volume_page, raw_ar, raw_en, struct_json)
   ├─ forms (form_id, root_id, surface_ar, norm_ar, pattern_tag)
   └─ search_fts (FTS5 virtual table: norm_ar, en_gloss, root_tokens)
             │
             ▼  (Deployed via CI to Edge DB + CDN Cache)
  [ Public Web App (Next.js / Astro / SvelteKit + Edge API) ]
   ├─ GET /api/search?q=...     -> Normalize -> Root/Stem/FTS5 -> Ranked candidates
   ├─ GET /api/root/[slug]      -> Cached immutable JSON/SSR for Lane + Lisān side-by-side
   └─ Zero auth, zero PII, CSP + rate-limiting, GitHub typo deep-links
```

---

## 3. Phased Execution Plan & Checkpoints

### Phase 0 — Arabist Discovery & Upstream Data/License Audit *(Weekend 1 — Zero UI Code)*
- [ ] **Field Interviews (3–5 Arabists / students):** Ask what physical books vs apps/sites they currently use, why `almaany.com` / `ejtaal.net` / `hawramani.com` annoy them, and what 3 lookup habits happen most (root lookup, reading classical text lookup, English-to-Arabic lookup).
- [x] **License & Source Inspection:** Clone and inspect `laneslexicon/lexicon_xml`, `git85hub/lisan345`, OpenITI *Lisān al-ʿArab*, and OpenITI *Tāj al-ʿArūs*. Document exact licenses in `LICENSE` + `NOTICE`.
- [x] **Coverage Check:** Audit how Lane’s entries align with *Lisān al-ʿArab* & *Tāj al-ʿArūs* roots (weak-letter, geminate, hamzated, and post-Qāf coverage gaps).
- [x] **Build Golden Benchmark (`tests/eval_queries.json`):** Curate **50 real test queries** across: raw roots, inflected verbs/nouns (`فَعَلَ`–`اسْتَفْعَلَ`, broken plurals), hollow/defective/hamzated roots, Romanized *awzān*, Buckwalter queries, and English keywords.
- **Exit Gate:** Written `DATA_AUDIT.md` confirming exact sources, compatible licensing, and alignment findings (`✅` `DATA_AUDIT.md` added; field interviews ongoing via live POC).

### Phase 1 — Deterministic ETL & Search Evaluation CLI *(Weekends 2–3)*
- [x] Implement Python normalization & Buckwalter/Perseus module (`etl/normalize.py`, `etl/translit.py`) keeping raw classical strings untouched.
- [x] Parse Lane XML + *Lisān al-ʿArab* + *Tāj al-ʿArūs* into normalized O(1) SQLite entry store + in-RAM prominence index + static JSON export (`etl/build_index.py`, `etl/export_static.py`).
- [x] Integrate open Arabic morphological stemmer/root candidate generator (`etl/stemmer.py` + `app/static/search_client.js`) so inflected words rank the true root in Top 3.
- [x] Run automated benchmark against the 50 golden queries (`pytest` + `tests/test_static_parity.mjs`); Top-3 >= 100% and Top-1 >= 94% on benchmark suite.
- **Exit Gate:** Reproducible index built cleanly by script + benchmark passing locally & in CI.

### Phase 2 — High-Craft Web UI & Edge Backend MVP *(Weekends 4–6)*
- [x] Scaffold frontend + FastAPI & serverless static export (`app/`, `etl/export_static.py`) with strict CSP headers and zero third-party trackers.
- [x] Build core pages:
  - `/` — Google-clean search bar (`/`), `⌘K`/`Ctrl+K` typable + tappable Arabic keyboard, progressive `Scholar Mode`.
  - `/root/[root]` — Clean split/tabbed view of **Lane’s Lexicon (EN)** + ***Lisān al-ʿArab* / *Tāj al-ʿArūs* (AR)** with *awzān* filter pills, font-size controls, single-page Archive.org BookReader `Verify Scan ↗` links, and permalink copy.
- [x] Add query disambiguation UX (*"Root of `استغفر`: `غ ف ر`"*).
- [x] Deploy read-only static build to free edge tier (GitHub Pages CI/CD; Cloudflare Pages `_headers`/`_redirects` ready).
- **Exit Gate:** Public staging URL works seamlessly on mobile & desktop for 50 benchmark lookups.

### Phase 3 — Arabist Beta, Typo Loop & Polish *(Weekends 7–8)*
- [ ] Put staging URL in front of the 3–5 Arabist friends from Phase 0; log every failed lookup, confusing classical abbreviation in Lane’s entries, and readability complaint.
- [x] Add **hover/tap abbreviation glossary** for Lane’s classical source abbreviations (*al-Ṣiḥāḥ*, *al-Qāmūs al-Muḥīṭ*, *Tāj al-ʿArūs*, etc.).
- [x] Wire *"Report entry error"* GitHub Issue template deep links on each entry card.
- **Exit Gate:** At least 2 Arabists bookmark and prefer it over `almaany.com` / `ejtaal.net` for a real study session.

### Phase 4 — Public Open-Source Release & Low-Ops Hardening
- [x] Add `README.md`, `LICENSE` + `NOTICE`, reproducible build instructions, and GitHub Actions CI (`ruff`, `pytest`, static JS parity check, GitHub Pages CD).
- [x] **Stack Hardening & Payload Optimization Audit (2026-12-31):**
  - Decouple FastAPI runtime from offline XML ETL via shared `etl/constants.py`.
  - Strip build-only duplicate prose (`raw_text`, `plain_text`, `glosses`) from `entries_store.sqlite` & static JSON payloads (~50% storage reduction), finalize SQLite out of WAL mode, and emit `data/manifest.json` (SHA-256 + counts).
  - Add thread-local read-only SQLite pooling, `O(1)` Buckwalter slug lookup, `GZipMiddleware`, `/api/health`, and `Permissions-Policy` / `COOP` headers.
  - Close Python ↔ Static JS parity gaps (`VICTORIAN_SYNONYMS`, irregular roots, Form VIII `-t-` *wazn*, empty-query featured roots) and auto-switch Arabic reader tab to *Tāj al-ʿArūs* for the 2,736 *Tāj*-only roots.
- [ ] Add `CONTRIBUTING.md`, Playwright browser smoke check, and verify free-tier quota alerts.
- [ ] Publish v1 open-source release.

### Phase 5 — Future Next-Gen Stack & Community Roadmap *(Deferred Post-POC)*
- [ ] Split 35k archival volume pages into single-page scans on Cloudflare R2 (`£0` egress) via `etl/pdf_links.py`.
- [ ] Add open CC-licensed concise modern gloss layer (`kaikki.org` / Wiktionary + reCAPTCHA-style calibrated 1-tap community consensus loop).

---

## 4. Cloud Planner / Local Worker Split (`AGENTS.md` Compatible)

- **Cloud Planner (Next Agent):**
  - Owns Phase 0 licensing/data audit, SQLite/FTS5 schema design, ranking evaluation logic, UI/RTL architecture, and security review.
- **Local Worker (`ask_local_worker`, strictly scoped):**
  - Drafts isolated Python normalization helpers (`etl/normalize.py`), unit test fixtures for Arabic diacritic/hamza edge cases, or pure UI presentational components once schema & spec are locked.
  - Every generated file must pass syntax & unit tests (`python -m py_compile`, `pytest`, `tsc --noEmit`) before integration.
