# DATA_AUDIT.md — Upstream Corpus, License & Coverage Audit

**Date:** 2026-12-30  
**Scope:** Phase 0 verification of open-access classical Arabic lexical corpora ingested into `classical-arabic-dict-poc`.

---

## 1. Upstream Sources & License Compatibility

| Lexicon / Dataset | Upstream Repository & File | License | Compatibility Notes |
| --- | --- | --- | --- |
| **Edward William Lane’s *Arabic-English Lexicon*** (London, 1863–1893) | [`laneslexicon/lexicon_xml`](https://github.com/laneslexicon/lexicon_xml) (`36` TEI-XML files, `5,281` `<div2 type="root">` nodes) | **CC BY-SA 3.0 US** (Perseus Digital Library + Alpheios + community fixes) | Compatible with open-source distribution with attribution + ShareAlike on XML derivatives. |
| **Ibn Manẓūr’s *Lisān al-ʿArab*** (d. 711 AH) | [`OpenITI/0725AH`](https://github.com/OpenITI/0725AH) (`0711IbnManzurIfriqi.LisanCarab.Shamela0001687-ara1.mARkdown`, `30.6 MB`, Dar Sadir 15-vol pagination) | **CC BY-NC-SA 4.0** (OpenITI corpus) | Requires **Non-Commercial** + ShareAlike; clean for a £0/month, ad-free educational open-source project. |
| **Murtaḍā al-Zabīdī’s *Tāj al-ʿArūs*** (d. 1205 AH) | [`OpenITI/1225AH`](https://github.com/OpenITI/1225AH) (`1205MurtadaZabidi.TajCarus.Shamela0007030-ara1`, `40.1 MB`, Dar al-Hidaya 40-vol pagination) | **CC BY-NC-SA 4.0** (OpenITI corpus) | Same CC BY-NC-SA 4.0 terms as *Lisān al-ʿArab*; includes `(al-Qāmūs al-Muḥīṭ)` matn in parentheses. |
| **`lisan345` Root Inventory** | [`git85hub/lisan345`](https://github.com/git85hub/lisan345) (`lisan3.csv`: `6,529`, `lisan4.csv`: `2,551`, `lisan5.csv`: `183`) | Open research dataset (Orhan Elmaz, 2011 / 2026) | Used as canonical triliteral/quadriliteral/quinquiliteral root reference & letter-count metadata. |
| **Application & ETL Code** | This repository (`app/`, `etl/`, `tests/`) | **MIT License** ([`LICENSE`](LICENSE)) | Kept distinct from upstream corpora in [`NOTICE`](NOTICE); avoids GPL-3.0 DB wrappers (`LexiconDatabase`, `wizsk/arabic_lexicons`). |

---

## 2. Observed Corpus Coverage & Alignment (`etl/build_index.py`)

Measured on the unified build (`12,876` total canonical roots):

- ***Tāj al-ʿArūs*:** `11,853` distinct root entries parsed across 40 volumes.
- ***Lisān al-ʿArab*:** `9,117` distinct root entries parsed across 15 volumes.
- **Lane’s Lexicon:** `5,202` canonical roots aligned across 36 TEI-XML files (`4,922` roots paired across English + Arabic; `4,283` attested in all three lexicons).

### Key Alignment Edge Cases Resolved
1. **Perseus Transliteration Quirks (`etl/translit.py`):**
   - Lane’s XML uses Perseus Buckwalter extensions (`A^` = `أ`, `A_` = `إ`, `A@` = `ا`, `y^` = `ئ`, `w^` = `ؤ`, `A=` = `آ`, `='` = `ء`, `aAo` = `ا`, `3` = `ع` in `$0.xml`, `P` = `پ`, `G` = `گ`, `V` = unspecified vowel).
   - Fixed `A^` ordering before `aA` so medial hamzated forms (`waA^a` → `waʾa`) decode cleanly without stray `^`.
2. **Geminate (*Muḍaʿʿaf*) Roots:**
   - Lane stores geminate roots as 2 radicals (`$d`, `rm`), whereas *Lisān* and *Tāj* store 3 (`شدد`, `رمم`). `resolve_lane_div_roots()` reconciles `c1c2` → `c1c2c2` when attested in *Lisān*/*Tāj*.
3. **Defective & Hamzated Roots:**
   - Lane uses `Y` (`rmY`) and plain `A` (`Ax*`), aligned to canonical `رمي` and `أخذ`.
4. **Lane’s Post-Qāf Incomplete Sections (`*0.xml` vs `*1.xml`):**
   - Because Lane died in 1876 while compiling letter *Qāf*, letters `ك`–`ي` split across main files (`*0.xml`) and Stanley Lane-Poole’s Supplement (`*1.xml`), and some roots appear in grouped stubs (`ktE ktf ktl ktm ktn`). The UI flags grouped entries explicitly and pairs *Lisān* + *Tāj* side-by-side to fill coverage gaps.
5. **Folded-Hamza Collisions (`باب` vs `بأب` & `قال` vs `قول`):**
   - Exact root scoring treats folded hamza (`باب` → `بأب`) and low-coverage medial-alif stubs (`قال` without Lane) below attested hollow roots (`بوب`, `قول`).

---

## 3. Print Scan Verification (`etl/pdf_links.py`)

Rather than forcing 30–50 MB PDF downloads on mobile/web users, `Verify Scan ↗` links directly to Internet Archive’s single-page BookReader viewer (`/details/<item>/<subprefix>/page/n<N>/mode/1up?view=theater`), streaming only the single ~150 KB page image:
- **Lane:** `ArabicEnglishLexicon.CopiousEasternSources.EnlargedSuppl.Kamoos.Lane.Poole.1863` (Parts 1–8 mapped via frontmatter page offsets).
- ***Lisān al-ʿArab*:** `LissanaAlArab` (Vols. 1–11, 13–15 Dar Sadir pagination; Vol. 12 falls back to `lis01804`).
- ***Tāj al-ʿArūs*:** `TajAl0Arus` (40 volumes in 13 multi-volume PDF bundles; marked `~scan` as page offset within multi-volume bundles is approximate).
