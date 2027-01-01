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

Measured on the unified build (`12,851` total canonical roots after merging phantom/biliteral geminate stubs):

- ***Tāj al-ʿArūs*:** `11,853` distinct root entries parsed across 40 volumes.
- ***Lisān al-ʿArab*:** `9,117` distinct root entries parsed across 15 volumes.
- **Lane’s Lexicon:** `5,198` canonical roots aligned across 36 TEI-XML files (`44,783` `<entryFree>` headword nodes; `4,943` roots paired across English + Arabic; `4,312` attested in all three lexicons).

### Key Alignment Edge Cases Resolved
1. **Perseus Transliteration Quirks (`etl/translit.py`):**
   - Lane’s XML uses Perseus Buckwalter extensions (`A^` = `أ`, `A_` = `إ`, `A@` = `ا`, `y^` = `ئ`, `w^` = `ؤ`, `A=` = `آ`, `='` = `ء`, `aAo` = `ا`, `Aa^` / `Au^` = `&Ba;` / `&Bu;` entity expansions, `=` = `\u0653` combining *madda*, `3` = `ع` in `$0.xml`, `P` = `پ`, `J` = `چ`, `G` = `گ`, `C` = `ج`, `XXX` = `[…]`, `V` = unspecified vowel).
   - Verified **0 leaked ASCII/Perseus symbols** across every `<orth>` and `<foreign lang="ar">` node in all 36 TEI-XML files.
2. **Geminate (*Muḍaʿʿaf*) & Reduplicated Roots (`etl/normalize.py`):**
   - Lane stores geminate and reduplicated roots as 2 radicals (`$d`, `Hl`, `sr`, `mn`, `Am`, `TA^`, `wl`), whereas *Lisān* and *Tāj* store 3 or 4 (`شدد`, `حلل`, `سرر`, `منن`, `أمم`, `طأطأ`, `ولول`). `resolve_lane_div_roots()` resolves geminate (`c1c2c2`) and reduplicated (`c1c2c1c2`) roots *before* checking 2-letter stubs, and strips English editorial markers (`&c.`, `or`, `accord. to some`, `: see ...`) so no phantom 1-letter roots (`ؤ`, `ر`, `ت`) are created.
3. **Defective & Hamzated Roots:**
   - Lane uses `Y` (`rmY`) and plain `A` (`Ax*`), aligned to canonical `رمي` and `أخذ`.
4. **Lane’s Post-Qāf Incomplete Sections (`*0.xml` vs `*1.xml`):**
   - Because Lane died in 1876 while compiling letter *Qāf*, letters `ك`–`ي` split across main files (`*0.xml`) and Stanley Lane-Poole’s Supplement (`*1.xml`), and some roots appear in grouped stubs (`ktE ktf ktl ktm ktn`). The UI flags grouped entries explicitly and pairs *Lisān* + *Tāj* side-by-side to fill coverage gaps.
5. **Folded-Hamza & Weak-Alif Stub Collisions (`باب` vs `بأب`, `قال` vs `قول`, `شقا` vs `شقو`):**
   - Exact root scoring ranks folded hamza (`باب` → `بأب`) and Lane-less medial/final-alif stubs (`قال`, `شقا`, `ضحا`) below attested canonical hollow and defective roots (`بوب`, `قول`, `شقو`/`شقي`, `ضحو`/`ضحي`).

---

## 3. Blind 360-Word Stratified Audit Against Raw Lane TEI-XML (`2027-01-01`)

Sampled **360 `<entryFree>` entries** deterministically (`seed=20270101`) directly from all **36 raw Perseus TEI-XML files** across all 28 Arabic letters (`91` sound, `76` geminate, `54` hollow, `53` quadriliteral, `40` defective, `32` hamzated/weak, `12` assimilated, `2` doubly weak; `84` Form I, `118` derived Forms II–X / `Q.` / `R. Q.`, `158` nouns/particles):

| Independent Check | Result |
| --- | --- |
| **1. Entry Reachability & Static `dist/` Parity** | **360 / 360 (`100.0%`)** |
| **2. Arabic Transliteration & Diacritic Hygiene** | **360 / 360 (`100.0%`)** (`0` leaks across all `44,783` XML entries) |
| **3. Verbatim Italic English Gloss Integrity** | **360 / 360 (`100.0%`)** |
| **4. Print Page `<pb>` & Archive.org BookReader Provenance** | **360 / 360 (`100.0%`)** |
| **5. Blind Surface-Word Search (`295` single-word headwords, no root hint)** | **274 / 295 (`92.9%`) Top-5** · **265 / 295 (`89.8%`) Top-3** *(322 / 360 `89.4%` including multi-word idioms)* |
| **6. Blind Buckwalter Root Search** | **360 / 360 (`100.0%`)** |

---

## 4. Print Scan Verification (`etl/pdf_links.py`)

Rather than forcing 30–50 MB PDF downloads on mobile/web users, `Verify Scan ↗` links directly to Internet Archive’s single-page BookReader viewer (`/details/<item>/<subprefix>/page/n<N>/mode/1up?view=theater`), streaming only the single ~150 KB page image:
- **Lane:** `ArabicEnglishLexicon.CopiousEasternSources.EnlargedSuppl.Kamoos.Lane.Poole.1863` (Parts 1–8 mapped via frontmatter page offsets).
- ***Lisān al-ʿArab*:** `LissanaAlArab` (Vols. 1–11, 13–15 Dar Sadir pagination; Vol. 12 falls back to `lis01804`).
- ***Tāj al-ʿArūs*:** `TajAl0Arus` (40 volumes in 13 multi-volume PDF bundles; marked `~scan` as page offset within multi-volume bundles is approximate).
