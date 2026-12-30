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
- [ ] **License & Source Inspection:** Clone and inspect `laneslexicon/lexicon_xml`, `laneslexicon/LexiconDatabase`, `git85hub/lisan345`, and OpenITI *Lisān al-ʿArab*. Document exact licenses and choose repo license structure cleanly.
- [ ] **Coverage Check:** Audit how Lane’s entries align with *Lisān al-ʿArab* roots (check root representation formats, weak-letter conventions, and late-letter Lane coverage gaps).
- [ ] **Build Golden Benchmark (`tests/eval_queries.json`):** Curate **50 real test queries** across: raw roots, inflected verbs/nouns (`Form I–X`, broken plurals), hollow/defective/hamzated roots, Buckwalter queries, and English keywords.
- **Exit Gate:** Written `DATA_AUDIT.md` confirming exact sources, compatible licensing, and top 3 UX requirements validated by Arabists.

### Phase 1 — Deterministic ETL & Search Evaluation CLI *(Weekends 2–3)*
- [ ] Implement Python normalization & Buckwalter module (`etl/normalize.py`) keeping raw classical strings untouched.
- [ ] Parse Lane XML + *Lisān al-ʿArab* into normalized SQLite schema + `FTS5` indexes (`etl/build_db.py`).
- [ ] Integrate open Arabic morphological stemmer/root candidate generator (`etl/stemmer.py`) so inflected words rank the true root in Top 3.
- [ ] Run automated benchmark against the 50 golden queries (`pytest tests/test_eval.py`); iterate ranking weights until Top-3 root accuracy hits `>= 90%` on benchmark suite.
- **Exit Gate:** Reproducible `lexicon.sqlite` built cleanly by script + benchmark passing locally.

### Phase 2 — High-Craft Web UI & Edge Backend MVP *(Weekends 4–6)*
- [ ] Scaffold frontend + edge API (`web/`) with strict TypeScript, CSP headers, and zero third-party trackers.
- [ ] Build core pages:
  - `/` — Instant focused search bar (`/` / `⌘K`), sample queries, zero visual noise.
  - `/root/[root]` — Clean split/tabbed view of **Lane’s Lexicon (EN)** + ***Lisān al-ʿArab* (AR)** with collapsible sense blocks, form pills, exact volume/page citations, and permalink copy.
- [ ] Add query disambiguation UX (*"Searched `استغفار` -> Matched root `غ-ف-ر` (also check ...)"*).
- [ ] Deploy read-only staging build to free edge tier (e.g., Cloudflare Pages + D1/Turso), verify cold/warm latency (`< 100ms`), rate-limiting, and mobile RTL rendering.
- **Exit Gate:** Public staging URL works seamlessly on mobile & desktop for 50 benchmark lookups.

### Phase 3 — Arabist Beta, Typo Loop & Polish *(Weekends 7–8)*
- [ ] Put staging URL in front of the 3–5 Arabist friends from Phase 0; log every failed lookup, confusing classical abbreviation in Lane’s entries, and readability complaint.
- [ ] Add **hover/tap abbreviation glossary** for Lane’s classical source abbreviations (*al-Ṣiḥāḥ*, *al-Qāmūs al-Muḥīṭ*, *Tāj al-ʿArūs*, etc.—huge UX win for non-specialists!).
- [ ] Wire *"Report entry error"* GitHub Issue template deep links on each entry card.
- **Exit Gate:** At least 2 Arabists bookmark and prefer it over `almaany.com` / `ejtaal.net` for a real study session.

### Phase 4 — Public Open-Source Release & Low-Ops Hardening
- [ ] Add `README.md`, `CONTRIBUTING.md`, `LICENSE` + `NOTICE`, reproducible `make build-db` instructions, and GitHub Actions CI (`ruff`, `pytest`, `tsc`, Playwright smoke check).
- [ ] Verify edge caching headers, abuse/rate-limit rules, and free-tier quota alerts.
- [ ] Publish v1 open-source release.

---

## 4. Cloud Planner / Local Worker Split (`AGENTS.md` Compatible)

- **Cloud Planner (Next Agent):**
  - Owns Phase 0 licensing/data audit, SQLite/FTS5 schema design, ranking evaluation logic, UI/RTL architecture, and security review.
- **Local Worker (`ask_local_worker`, strictly scoped):**
  - Drafts isolated Python normalization helpers (`etl/normalize.py`), unit test fixtures for Arabic diacritic/hamza edge cases, or pure UI presentational components once schema & spec are locked.
  - Every generated file must pass syntax & unit tests (`python -m py_compile`, `pytest`, `tsc --noEmit`) before integration.
