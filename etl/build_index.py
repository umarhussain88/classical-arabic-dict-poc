"""Build the full-corpus Classical Arabic POC index from Lane XML + OpenITI Lisān al-ʿArab.

Outputs:
  1. data/search_index.json       — Compact (~4 MB) in-RAM prefix + prominence search index
  2. data/typesense_schema.json   — Ready-to-use Typesense collection schema
  3. data/typesense_roots.jsonl   — Ready-to-import Typesense JSONL documents
  4. data/entries_store.sqlite    — O(1) key-value entry store for full side-by-side Lane + Lisān views
"""

from __future__ import annotations

import csv
import glob
import html
import json
import math
import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from etl.normalize import (
    canonicalize_lisan_root,
    clean_root_letters,
    format_root_spaced,
    normalize_arabic,
    resolve_lane_div_roots,
)
from etl.pdf_links import lane_pdf_info, lisan_pdf_info, taj_pdf_info
from etl.translit import (
    arabic_to_buckwalter,
    clean_perseus_lemma,
    fallback_root_phonetic,
    perseus_lemma_to_latin,
    perseus_to_arabic,
)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data"

# Verified classical authorities cited by E. W. Lane in his Preface
LANE_ABBREVIATIONS: dict[str, str] = {
    "S": "al-Ṣiḥāḥ — Ismāʿīl b. Ḥammād al-Jawharī (d. 393 AH)",
    "K": "al-Qāmūs al-Muḥīṭ — Majd al-Dīn al-Fīrūzābādī (d. 817 AH)",
    "TA": "Tāj al-ʿArūs — Muḥammad Murtaḍā al-Zabīdī (d. 1205 AH)",
    "L": "Lisān al-ʿArab — Ibn Manẓūr (d. 711 AH)",
    "M": "al-Muḥkam — Ibn Sīdah al-Andalusī (d. 458 AH)",
    "A": "Asās al-Balāgha — al-Zamakhsharī (d. 538 AH)",
    "Msb": "al-Miṣbāḥ al-Munīr — Aḥmad b. Muḥammad al-Fayyūmī (d. 770 AH)",
    "O": "al-ʿUbāb al-Zākhir — al-Ḥasan b. Muḥammad al-Ṣāghānī (d. 650 AH)",
    "T": "Tahdhīb al-Lugha — Abū Manṣūr al-Azharī (d. 370 AH)",
    "Mgh": "al-Mughrib fī Tartīb al-Muʿrib — Nāṣir b. ʿAbd al-Sayyid al-Muṭarrizī (d. 610 AH)",
    "IAar": "Ibn al-Aʿrābī (d. 231 AH)",
    "Lth": "al-Layth b. al-Muẓaffar (Kitāb al-ʿAyn transmission)",
    "Az": "Abū Manṣūr al-Azharī (d. 370 AH)",
    "As": "al-Aṣmaʿī (d. 216 AH)",
    "AZ": "Abū Zayd al-Anṣārī (d. 215 AH)",
    "Lh": "al-Liḥyānī (d. c. 220 AH)",
    "Fr": "Abū Zakariyyāʾ al-Farrāʾ (d. 207 AH)",
    "AA": "Abū ʿAmr al-Shaybānī / Abū ʿAmr b. al-ʿAlāʾ",
    "ISd": "Ibn Sīdah (d. 458 AH)",
    "IDrd": "Ibn Durayd — Jamharat al-Lugha (d. 321 AH)",
    "ISk": "Ibn al-Sikkīt — Iṣlāḥ al-Manṭiq (d. 244 AH)",
    "IAth": "Ibn al-Athīr — al-Nihāya fī Gharīb al-Ḥadīث (d. 606 AH)",
    "AHn": "Abū Ḥanīfa al-Dīnawarī — Kitāb al-Nabāt (d. 282 AH)",
    "Sgh": "al-Ṣāghānī (d. 650 AH)",
    "Bd": "Tafsīr al-Bayḍāwī (d. 685 AH)",
    "CK": "Calcutta printed edition of al-Qāmūs al-Muḥīṭ",
    "MF": "Muḥammad b. al-Ṭayyib al-Fāsī — Glosses on al-Qāmūs (d. 1170 AH)",
    "TK": "Turkish translation of al-Qāmūs al-Muḥīṭ (al-Oqyānūs)",
    "KL": "Kanz al-Lugha (Persian-Arabic lexicon used by Lane)",
    "JK": "Kitāb al-Jīm — Abū ʿAmr al-Shaybānī",
    "Kur": "The Qurʾān",
}

# Victorian -> Modern English search synonym bridge (strictly for search indexing, never modifies text)
_VICTORIAN_SYNONYMS: dict[str, list[str]] = {
    "aided": ["help", "helped", "support", "assist"],
    "assisted": ["help", "helped", "aid", "support"],
    "succoured": ["help", "rescued", "saved"],
    "pardoned": ["forgive", "forgave", "forgiveness"],
    "forgave": ["forgive", "forgiveness", "pardon"],
    "prescribed": ["ordain", "command", "decree", "obligatory"],
    "ordained": ["decree", "command", "prescribe"],
    "uttered": ["say", "speak", "spoke"],
    "slaughtered": ["kill", "sacrifice"],
    "slew": ["kill", "killed", "slay"],
    "smote": ["strike", "hit", "beat"],
    "struck": ["hit", "beat", "strike"],
    "went": ["go", "walk", "depart"],
    "journeyed": ["travel", "trip"],
    "abode": ["live", "dwell", "stay", "home"],
    "dwelt": ["live", "stay", "reside"],
    "comprehended": ["understand", "know"],
    "knew": ["know", "knowledge", "science", "learn"],
    "wrote": ["write", "writing", "book"],
    "beheld": ["see", "look", "watch"],
    "looked": ["look", "see", "gaze", "consider"],
    "descended": ["reveal", "send down", "come down", "alighted"],
    "supplicated": ["pray", "prayer", "dua", "call"],
    "worshipped": ["worship", "serve", "obey"],
}

_PAGE_MARKER_RE = re.compile(r"PageV(\d+)P(\d+)")
_MILESTONE_RE = re.compile(r"\bms\d+\b")
_SENSE_SPLIT_RE = re.compile(r"\s+(?:―\s*)?(-[Ab]\d+-)\s+")
_ABBR_TOKEN_RE = re.compile(r"\b(" + "|".join(sorted(LANE_ABBREVIATIONS.keys(), key=len, reverse=True)) + r")\b")

_FORM_ROMAN = {
    "1": "I",
    "2": "II",
    "3": "III",
    "4": "IV",
    "5": "V",
    "6": "VI",
    "7": "VII",
    "8": "VIII",
    "9": "IX",
    "10": "X",
    "11": "XI",
    "12": "XII",
    "Q. 1": "Q.I",
    "Q. 2": "Q.II",
    "Q. 3": "Q.III",
    "Q. 4": "Q.IV",
    "R. Q. 1": "RQ.I",
    "R. Q. 2": "RQ.II",
}


def load_lisan345_meta() -> dict[str, dict]:
    """Load root inventory and consonant count metadata from lisan345."""
    meta: dict[str, dict] = {}
    for fn, count in (("lisan3.csv", 3), ("lisan4.csv", 4), ("lisan5.csv", 5)):
        path = RAW_DIR / "lisan345" / "data" / fn
        if not path.exists():
            continue
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                r = canonicalize_lisan_root(row["LAB_ar"])
                meta[r] = {
                    "lisan345_tr": row.get("LAB_tr", "").strip(),
                    "letter_count": count,
                }
    return meta


def parse_openiti_lisan() -> tuple[dict[str, list[dict]], Counter]:
    """Parse OpenITI Lisān al-ʿArab mARkdown into root entries + corpus word frequencies."""
    path = RAW_DIR / "openiti_lisan" / "lisan.mARkdown"
    text = path.read_text(encoding="utf-8")

    # Word frequency across classical prose for prominence scoring
    norm_tokens = Counter(re.findall(r"[\u0621-\u063A\u0641-\u064A]{3,7}", normalize_arabic(text)))

    entries_by_root: dict[str, list[dict]] = {}
    current_vol_page = "Vol. 1, p. 1"
    current_chapter = ""
    current_root: str | None = None
    current_start_page = current_vol_page
    buf_raw: list[str] = []

    def flush() -> None:
        nonlocal current_root, buf_raw
        if not current_root or not buf_raw:
            buf_raw = []
            return
        raw_block = "\n".join(buf_raw).strip()
        paragraphs = _format_lisan_paragraphs(buf_raw)
        q_refs = len(re.findall(r"التنزيل|قال الله|قوله تعالى|القرآن|في الحديث", raw_block))
        entries_by_root.setdefault(current_root, []).append(
            {
                "heading_ar": current_root,
                "chapter": current_chapter,
                "page_start": current_start_page,
                "page_end": current_vol_page,
                "quran_hadith_refs": q_refs,
                "paragraphs": paragraphs,
                "raw_text": raw_block,
            }
        )
        buf_raw = []

    for line in text.splitlines():
        for pm in _PAGE_MARKER_RE.finditer(line):
            v, p = int(pm.group(1)), int(pm.group(2))
            current_vol_page = f"Vol. {v}, p. {p}"

        if line.startswith(("### | ", "### || ")):
            flush()
            current_root = None
            current_chapter = line.lstrip("#| ").strip()
            continue

        if line.startswith("### $"):
            flush()
            after = line[5:].strip()
            head, _, rest = after.partition(":")
            current_root = canonicalize_lisan_root(head)
            current_start_page = current_vol_page
            buf_raw = []
            if rest.strip():
                buf_raw.append("# " + rest.strip())
            continue

        if current_root is not None:
            buf_raw.append(line)

    flush()
    return entries_by_root, norm_tokens


def parse_openiti_taj() -> dict[str, list[dict]]:
    """Parse OpenITI Tāj al-ʿArūs (Shamela0007030, 40 vols) into canonical root entries."""
    path = RAW_DIR / "openiti_taj" / "taj.mARkdown"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")

    entries_by_root: dict[str, list[dict]] = {}
    current_vol_page = "Vol. 1, p. 1"
    current_chapter = ""
    current_root: str | None = None
    current_start_page = current_vol_page
    started_lexicon = False
    buf_raw: list[str] = []

    def flush() -> None:
        nonlocal current_root, buf_raw
        if not current_root or not buf_raw:
            buf_raw = []
            return
        raw_block = "\n".join(buf_raw).strip()
        paragraphs = _format_lisan_paragraphs(buf_raw)
        if paragraphs:
            entries_by_root.setdefault(current_root, []).append(
                {
                    "heading_ar": current_root,
                    "chapter": current_chapter,
                    "page_start": current_start_page,
                    "page_end": current_vol_page,
                    "paragraphs": paragraphs,
                    "raw_text": raw_block,
                }
            )
        buf_raw = []

    for line in text.splitlines():
        for pm in _PAGE_MARKER_RE.finditer(line):
            v, p = int(pm.group(1)), int(pm.group(2))
            if v > 0:
                current_vol_page = f"Vol. {v}, p. {p}"

        if line.startswith("### |"):
            flush()
            heading = line[5:].strip()
            if "باب الهمزة" in heading:
                started_lexicon = True
                current_chapter = heading.strip("() ")
                current_root = None
                continue
            if not started_lexicon:
                current_root = None
                continue
            if (
                heading.startswith("(")
                or "باب " in heading
                or "فصل " in heading
                or "المقصد" in heading
                or len(heading) > 18
            ):
                current_chapter = heading.strip("() ")
                current_root = None
                continue

            head_part, _, rest = heading.partition(":")
            cleaned = canonicalize_lisan_root(clean_root_letters(head_part))
            if 2 <= len(cleaned) <= 6:
                current_root = cleaned
                current_start_page = current_vol_page
                buf_raw = []
                if rest.strip():
                    buf_raw.append("# " + rest.strip())
            else:
                current_root = None
            continue

        if current_root is not None:
            buf_raw.append(line)

    flush()
    return entries_by_root


def _format_lisan_paragraphs(lines: list[str]) -> list[dict]:
    """Turn OpenITI mARkdown lines (`# `, `~~`, `PageV..P..`) into clean paragraphs & poetry blocks."""
    joined: list[str] = []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith(("#META#", "######")):
            continue
        s = _PAGE_MARKER_RE.sub("", s)
        s = _MILESTONE_RE.sub("", s)
        s = re.sub(r"\s{2,}", " ", s).strip()
        if not s:
            continue
        if s.startswith("~~"):
            piece = s[2:].strip()
            if joined:
                joined[-1] = f"{joined[-1]} {piece}".strip()
            elif piece:
                joined.append(piece)
        elif s.startswith("#"):
            piece = s.lstrip("#").strip()
            if piece:
                joined.append(piece)
        else:
            if joined:
                joined[-1] = f"{joined[-1]} {s}".strip()
            else:
                joined.append(s)

    blocks: list[dict] = []
    for para in joined:
        if " ... " in para and len(para) < 180:
            sadr, _, ajuz = para.partition(" ... ")
            blocks.append({"type": "verse", "sadr": sadr.strip(), "ajuz": ajuz.strip()})
        else:
            blocks.append({"type": "prose", "text": para})
    return blocks


def parse_lane_xml(
    known_lisan_roots: set[str], norm_to_lisan: dict[str, str]
) -> dict[str, list[dict]]:
    """Parse all 36 Lane TEI-XML files into structured entries mapped to canonical Arabic roots."""
    lane_by_root: dict[str, list[dict]] = {}
    xml_files = sorted(glob.glob(str(RAW_DIR / "laneslexicon_xml" / "*.xml")))

    for fpath in xml_files:
        fname = os.path.basename(fpath)
        is_supplement = fname.endswith("1.xml")
        tree = ET.parse(fpath)
        root_el = tree.getroot()
        current_page = ""

        # Walk body elements to track <pb n="..."/> page numbers accurately
        body = root_el.find(".//body")
        if body is None:
            continue

        for div1 in body.findall("div1"):
            for child in div1:
                if child.tag == "pb":
                    current_page = child.attrib.get("n", current_page)
                    continue
                if child.tag != "div2" or child.attrib.get("type") != "root":
                    continue

                lane_n = child.attrib.get("n", "").strip()
                if not lane_n:
                    continue

                # Skip single alphabetical letter intro entries like n="k" (1 Buckwalter char)
                if len(lane_n) == 1:
                    for pb in child.findall(".//pb"):
                        current_page = pb.attrib.get("n", current_page)
                    continue

                canonical_roots = resolve_lane_div_roots(lane_n, known_lisan_roots, norm_to_lisan)
                if not canonical_roots:
                    continue

                div_entries: list[dict] = []
                for ef in child.findall("entryFree"):
                    entry_start_page = current_page
                    for pb in ef.findall(".//pb"):
                        if not entry_start_page:
                            entry_start_page = pb.attrib.get("n", "")
                        current_page = pb.attrib.get("n", current_page)

                    parsed_ef = _parse_lane_entry_free(ef, entry_start_page, is_supplement)
                    if parsed_ef:
                        div_entries.append(parsed_ef)

                if not div_entries:
                    continue

                for c_root in canonical_roots:
                    lane_by_root.setdefault(c_root, []).append(
                        {
                            "lane_root_bw": lane_n,
                            "source_file": fname,
                            "is_supplement": is_supplement,
                            "is_grouped": len(canonical_roots) > 1,
                            "entries": div_entries,
                        }
                    )

    return lane_by_root


def _parse_lane_entry_free(ef: ET.Element, start_page: str, is_supplement: bool) -> dict | None:
    """Convert one `<entryFree>` XML node into clean HTML + metadata + plain glosses."""
    itype_el = ef.find("./form/itype")
    raw_itype = (itype_el.text or "").strip() if itype_el is not None else ""
    if raw_itype == "alphabetical letter":
        return None
    form_badge = _FORM_ROMAN.get(raw_itype, raw_itype)

    orth_bw = ""
    for orth in ef.findall("./form/orth"):
        t = (orth.text or "").strip()
        if t and t != "*":
            orth_bw = t
            break
    if not orth_bw:
        orth_bw = ef.attrib.get("key", "").strip()

    headword_ar = perseus_to_arabic(orth_bw)
    headword_clean_ar = perseus_to_arabic(clean_perseus_lemma(orth_bw))
    italics = [
        " ".join((h.text or "").split()).strip(" ,;:.")
        for h in ef.findall(".//hi[@rend='ital']")
        if (h.text or "").strip()
    ]
    glosses = [g for g in italics if len(g) >= 2]

    rendered_html, plain_text, pages_seen = _render_lane_node_html(ef, start_page)
    senses_html = _split_lane_senses(rendered_html)

    return {
        "entry_id": ef.attrib.get("id", ""),
        "form_tag": form_badge,
        "raw_itype": raw_itype,
        "orth_bw": orth_bw,
        "headword_ar": headword_ar,
        "headword_clean_ar": headword_clean_ar,
        "page": pages_seen[0] if pages_seen else start_page,
        "is_supplement": is_supplement,
        "glosses": glosses[:28],
        "senses_html": senses_html,
        "plain_text": plain_text,
    }


def _render_lane_node_html(ef: ET.Element, start_page: str) -> tuple[str, str, list[str]]:
    """Render mixed Arabic/English XML inside `<entryFree>` into safe semantic HTML."""
    html_parts: list[str] = []
    text_parts: list[str] = []
    pages: list[str] = [start_page] if start_page else []

    def append_en(s: str | None) -> None:
        if not s:
            return
        escaped = html.escape(s)
        # Wrap recognized classical abbreviations inside parentheses with hover tooltips
        escaped = _annotate_abbreviations(escaped)
        html_parts.append(escaped)
        text_parts.append(s)

    def walk(node: ET.Element, skip_lead_form: bool = False) -> None:
        for idx, ch in enumerate(node):
            if skip_lead_form and idx == 0 and ch.tag == "form" and ch.attrib.get("n") != "infl":
                append_en(ch.tail)
                continue
            if ch.tag == "pb":
                pno = ch.attrib.get("n", "").strip()
                if pno:
                    if pno not in pages:
                        pages.append(pno)
                    p_esc = html.escape(pno)
                    html_parts.append(
                        f' <span class="page-chip" title="Lane print edition page {p_esc}">'
                        f'[p. {p_esc}]</span> '
                    )
                append_en(ch.tail)
            elif ch.tag in ("foreign", "orth") and ch.attrib.get("lang") == "ar":
                raw = (ch.text or "").strip()
                if raw and raw != "*":
                    ar = perseus_to_arabic(raw)
                    html_parts.append(f'<bdi class="ar-inline" lang="ar" dir="rtl">{html.escape(ar)}</bdi>')
                    text_parts.append(ar)
                append_en(ch.tail)
            elif ch.tag == "hi" and ch.attrib.get("rend") == "ital":
                inner_txt = "".join(ch.itertext()).strip()
                if inner_txt:
                    html_parts.append(f'<em class="lane-gloss">{html.escape(inner_txt)}</em>')
                    text_parts.append(inner_txt)
                append_en(ch.tail)
            else:
                append_en(ch.text)
                walk(ch, skip_lead_form=False)
                append_en(ch.tail)

    append_en(ef.text)
    walk(ef, skip_lead_form=True)

    full_html = re.sub(r"\s{2,}", " ", "".join(html_parts)).strip(" ,")
    # Merge adjacent RTL Arabic spans split across XML line breaks so multi-word phrases
    # and two-hemistich verses stay in proper right-to-left reading order inside LTR prose.
    adj_bdi_re = re.compile(
        r'<bdi class="ar-inline" lang="ar" dir="rtl">([^<]+)</bdi>\s+'
        r'<bdi class="ar-inline" lang="ar" dir="rtl">([^<]+)</bdi>'
    )
    while adj_bdi_re.search(full_html):
        full_html = adj_bdi_re.sub(
            r'<bdi class="ar-inline" lang="ar" dir="rtl">\1 \2</bdi>',
            full_html,
        )
    full_html = re.sub(r"</bdi>\s+([,.;:!?])", r"</bdi>\1", full_html)
    full_text = re.sub(r"\s{2,}", " ", "".join(text_parts)).strip()
    return full_html, full_text, pages


def _annotate_abbreviations(escaped_en: str) -> str:
    """Annotate parenthetical source citations like `(S, K, TA)` with `<abbr>` tooltips."""
    def repl_paren(m: re.Match) -> str:
        inner = m.group(1)
        annotated = _ABBR_TOKEN_RE.sub(
            lambda am: (
                f'<abbr class="lex-abbr" title="{html.escape(LANE_ABBREVIATIONS[am.group(1)])}">'
                f"{am.group(1)}</abbr>"
            ),
            inner,
        )
        return f"({annotated})"

    return re.sub(r"\(([^()]{1,45})\)", repl_paren, escaped_en)


def _split_lane_senses(entry_html: str) -> list[dict]:
    """Break a long Lane `<entryFree>` HTML string on `-A2-`, `-b2-`, etc. into structured sense rows."""
    tokens = _SENSE_SPLIT_RE.split(entry_html)
    if not tokens:
        return []
    senses: list[dict] = []
    lead = tokens[0].lstrip(" :;,").strip()
    if lead:
        senses.append({"marker": "A1", "tier": "primary", "html": lead})
    for i in range(1, len(tokens) - 1, 2):
        marker = tokens[i].strip("-")
        body = tokens[i + 1].strip()
        if body:
            tier = "major" if marker.startswith("A") else "sub"
            senses.append({"marker": marker, "tier": tier, "html": body})
    return senses


def compute_prominence_score(
    root_ar: str,
    corpus_freq: Counter,
    lisan_blocks: list[dict],
    lane_groups: list[dict],
) -> float:
    """Compute deterministic Classical Arabic prominence score (0..100).

    Combines:
      1. Corpus occurrence frequency across Lisān al-ʿArab (3M classical words)
      2. Qurʾānic & Ḥadīth citation count
      3. Morphological productivity (number of verb forms & sub-entries in Lane + Lisān)
      4. Attestation in both Lane (non-grouped) and Lisān al-ʿArab
    """
    norm_r = normalize_arabic(root_ar)
    # Direct root + common verbal/nominal prefix occurrences in 3M-word corpus
    raw_hits = (
        corpus_freq.get(norm_r, 0)
        + corpus_freq.get("ال" + norm_r, 0)
        + corpus_freq.get("ي" + norm_r, 0)
        + corpus_freq.get("م" + norm_r, 0)
    )
    # Hollow / geminate roots often appear in 2-letter or alif-medial forms in unvowelled corpus
    if len(norm_r) == 3 and norm_r[1] in ("و", "ي"):
        hollow_alif = norm_r[0] + "ا" + norm_r[2]
        raw_hits += corpus_freq.get(hollow_alif, 0) + corpus_freq.get("ي" + norm_r, 0)
    elif len(norm_r) == 3 and norm_r[1] == norm_r[2]:
        gem2 = norm_r[:2]
        raw_hits += corpus_freq.get(gem2, 0) + corpus_freq.get("ال" + gem2, 0)

    freq_component = min(40.0, math.log1p(raw_hits) * 5.2)

    q_refs = sum(b.get("quran_hadith_refs", 0) for b in lisan_blocks)
    q_component = min(22.0, math.log1p(q_refs) * 7.5)

    lisan_chars = sum(len(b.get("raw_text", "")) for b in lisan_blocks)
    lisan_component = min(15.0, math.log1p(lisan_chars) * 1.45)

    lane_entry_count = sum(len(g["entries"]) for g in lane_groups if not g["is_grouped"])
    lane_forms = {
        e["form_tag"]
        for g in lane_groups
        if not g["is_grouped"]
        for e in g["entries"]
        if e["form_tag"]
    }
    lane_component = min(18.0, math.log1p(lane_entry_count) * 3.5 + len(lane_forms) * 0.9)

    both_bonus = 5.0 if (lisan_blocks and any(not g["is_grouped"] for g in lane_groups)) else 0.0
    return round(min(100.0, freq_component + q_component + lisan_component + lane_component + both_bonus), 2)


def extract_root_summary(
    root_ar: str, lane_groups: list[dict], lisan_blocks: list[dict]
) -> tuple[str, str, list[str], str, list[str], list[str], str, str]:
    """Extract (lemma_ar, lemma_latin, phonetic_keys, primary_gloss, en_keywords, forms, lane_page, lisan_page)."""
    lemma_ar = ""
    lemma_latin = ""
    phonetic_keys: list[str] = []
    gloss_pieces: list[str] = []
    forms: list[str] = []
    lane_page = ""

    # Prefer non-supplement, non-grouped Form I verb for canonical vocalized lemma,
    # while also indexing major noun headwords (e.g. بَابٌ -> bab/baab, كِتَابٌ -> kitab)
    ordered_groups = sorted(lane_groups, key=lambda g: (g["is_grouped"], g["is_supplement"]))
    chosen_orth_bw = ""
    form1_len = 0
    best_noun_entry: dict | None = None
    extra_headwords_bw: list[str] = []

    for g in ordered_groups:
        for e in g["entries"]:
            if not lane_page and e["page"]:
                lane_page = f"p. {e['page']}"
            ft = e["form_tag"]
            if ft and ft not in forms:
                forms.append(ft)
            obw = e["orth_bw"]
            if obw and len(extra_headwords_bw) < 10 and obw not in extra_headwords_bw:
                extra_headwords_bw.append(obw)
            if not chosen_orth_bw and e["raw_itype"] == "1" and obw:
                chosen_orth_bw = obw
                form1_len = len(e.get("plain_text", ""))
            if (
                not e["raw_itype"]
                and len(e.get("glosses", [])) >= 2
                and (
                    best_noun_entry is None
                    or len(e.get("plain_text", "")) > len(best_noun_entry.get("plain_text", ""))
                )
            ):
                best_noun_entry = e
            for gl in e["glosses"]:
                if len(gloss_pieces) < 6 and gl not in gloss_pieces:
                    gloss_pieces.append(gl)
        if not chosen_orth_bw and g["entries"] and g["entries"][0]["orth_bw"]:
            chosen_orth_bw = g["entries"][0]["orth_bw"]
            form1_len = len(g["entries"][0].get("plain_text", ""))

    if chosen_orth_bw:
        clean_bw = clean_perseus_lemma(chosen_orth_bw)
        lemma_ar = perseus_to_arabic(clean_bw)
        lemma_latin, phonetic_keys = perseus_lemma_to_latin(chosen_orth_bw)

    # Also index prominent derived noun/masdar headwords (e.g. kitaAbN -> kitab, baAbN -> bab)
    sorted_entries = sorted(
        (e for g in ordered_groups for e in g["entries"] if e.get("orth_bw")),
        key=lambda e: len(e.get("plain_text", "")),
        reverse=True,
    )
    for e in sorted_entries[:18]:
        obw = e["orth_bw"]
        if obw not in extra_headwords_bw:
            extra_headwords_bw.append(obw)

    for obw in extra_headwords_bw:
        _, ex_keys = perseus_lemma_to_latin(obw)
        for ek in ex_keys:
            if ek not in phonetic_keys and len(phonetic_keys) < 22:
                phonetic_keys.append(ek)

    if not lemma_ar:
        lemma_ar = root_ar
    if not phonetic_keys:
        fb_lat, fb_keys = fallback_root_phonetic(root_ar)
        lemma_latin = lemma_latin or fb_lat
        phonetic_keys = fb_keys
    else:
        # Also ensure root consonant skeleton / fallback vocalization is searchable
        _, fb_keys = fallback_root_phonetic(root_ar)
        for fk in fb_keys:
            if fk not in phonetic_keys:
                phonetic_keys.append(fk)

    # Surface major noun headword gloss (e.g. بَابٌ: A door; a gate) when noun is prominent
    noun_gloss_str = ""
    if best_noun_entry and len(best_noun_entry.get("plain_text", "")) > max(250, form1_len):
        noun_label = best_noun_entry.get("headword_clean_ar") or best_noun_entry.get("headword_ar") or ""
        noun_bits = "; ".join(best_noun_entry["glosses"][:3])
        noun_gloss_str = f"{noun_label}: {noun_bits}" if noun_label else noun_bits

    verb_gloss_str = "; ".join(gloss_pieces[:4])
    if noun_gloss_str and verb_gloss_str:
        primary_gloss = f"{noun_gloss_str} · {verb_gloss_str}"
    else:
        primary_gloss = noun_gloss_str or verb_gloss_str
    if len(primary_gloss) > 190:
        primary_gloss = primary_gloss[:187].rsplit(" ", 1)[0] + "..."

    # Build English keyword search bag weighted by frequency across entries + Form I / primary noun priority
    en_counts: Counter = Counter()
    for g in ordered_groups:
        for e in g["entries"]:
            is_best_noun = best_noun_entry is not None and e is best_noun_entry
            weight = 4 if is_best_noun else (3 if e["raw_itype"] == "1" else 1)
            for idx_gl, gl in enumerate(e["glosses"]):
                # First 3 glosses of primary noun / Form I get extra precision boost
                g_weight = weight + (2 if idx_gl < 3 and weight >= 3 else 0)
                for tok in re.findall(r"[a-zA-Z]{3,}", gl.lower()):
                    en_counts[tok] += g_weight
                    for syn in _VICTORIAN_SYNONYMS.get(tok, ()):
                        for sub in syn.split():
                            if len(sub) >= 3:
                                en_counts[sub] += g_weight
    en_words = [w for w, _c in en_counts.most_common(90)]

    lisan_page = lisan_blocks[0]["page_start"] if lisan_blocks else ""
    return (
        lemma_ar,
        lemma_latin,
        phonetic_keys,
        primary_gloss,
        en_words[:80],
        forms[:10],
        lane_page,
        lisan_page,
    )


def build_all() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 Loading lisan345 root inventory...")
    lisan345 = load_lisan345_meta()

    print("2/5 Parsing OpenITI Lisān al-ʿArab (30.6 MB)...")
    lisan_by_root, corpus_freq = parse_openiti_lisan()
    print(f"    Parsed {len(lisan_by_root):,} distinct Lisān roots.")

    print("3/5 Parsing OpenITI Tāj al-ʿArūs (40.1 MB, 40 vols)...")
    taj_by_root = parse_openiti_taj()
    print(f"    Parsed {len(taj_by_root):,} distinct Tāj al-ʿArūs roots.")

    known_lisan_roots = set(lisan_by_root.keys()) | set(taj_by_root.keys()) | set(lisan345.keys())
    norm_to_lisan: dict[str, str] = {}
    # Prefer Lisān canonical spelling first, then lisan345, then Tāj
    for r in sorted(set(lisan_by_root.keys()) | set(lisan345.keys())):
        norm_to_lisan.setdefault(normalize_arabic(r), r)
    for r in sorted(taj_by_root.keys()):
        norm_to_lisan.setdefault(normalize_arabic(r), r)

    print("4/5 Parsing 36 Lane TEI-XML files...")
    lane_by_root = parse_lane_xml(known_lisan_roots, norm_to_lisan)
    print(f"    Aligned Lane entries across {len(lane_by_root):,} canonical roots.")

    all_roots = sorted(set(lisan_by_root.keys()) | set(taj_by_root.keys()) | set(lane_by_root.keys()))
    print(f"5/5 Building search index + O(1) entry store for {len(all_roots):,} total roots...")

    db_path = OUT_DIR / "entries_store.sqlite"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute(
        """
        CREATE TABLE root_entries (
            root_ar TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL
        );
        """
    )

    search_docs: list[dict] = []
    batch_rows: list[tuple[str, str]] = []

    for idx, root_ar in enumerate(all_roots, start=1):
        lisan_blocks = lisan_by_root.get(root_ar, [])
        taj_blocks = taj_by_root.get(root_ar, [])
        lane_groups = lane_by_root.get(root_ar, [])
        score = compute_prominence_score(root_ar, corpus_freq, lisan_blocks, lane_groups)
        if taj_blocks and not lisan_blocks:
            score = min(100.0, round(score + 4.0, 2))
        (
            lemma_ar,
            lemma_latin,
            phonetic_keys,
            primary_gloss,
            en_keywords,
            forms,
            lane_page,
            lisan_page,
        ) = extract_root_summary(root_ar, lane_groups, lisan_blocks)

        lisan_preview = ""
        if lisan_blocks and lisan_blocks[0]["paragraphs"]:
            first_p = lisan_blocks[0]["paragraphs"][0]
            lisan_preview = first_p.get("text", "") or f"{first_p.get('sadr', '')} ... {first_p.get('ajuz', '')}"
            if len(lisan_preview) > 160:
                lisan_preview = lisan_preview[:157].rsplit(" ", 1)[0] + "..."

        clean_letters = clean_root_letters(root_ar)
        meta345 = lisan345.get(root_ar, {})
        letter_count = meta345.get("letter_count") or len(clean_letters)

        taj_page = taj_blocks[0]["page_start"] if taj_blocks else ""

        doc = {
            "id": str(idx),
            "root_ar": root_ar,
            "root_spaced": format_root_spaced(clean_letters or root_ar),
            "root_norm": normalize_arabic(clean_letters or root_ar),
            "root_bw": arabic_to_buckwalter(clean_letters or root_ar),
            "letter_count": letter_count,
            "lemma_ar": lemma_ar,
            "lemma_latin": lemma_latin,
            "phonetic_keys": phonetic_keys,
            "primary_gloss": primary_gloss,
            "en_keywords": en_keywords,
            "lisan_preview": lisan_preview,
            "forms": forms,
            "has_lane": bool(lane_groups),
            "has_lisan": bool(lisan_blocks),
            "has_taj": bool(taj_blocks),
            "lane_page": lane_page,
            "lisan_page": lisan_page,
            "taj_page": taj_page,
            "prominence_score": score,
        }
        search_docs.append(doc)

        full_payload = {
            "summary": doc,
            "pdf_links": {
                "lane": lane_pdf_info(lane_page) if lane_groups else None,
                "lisan": lisan_pdf_info(lisan_page) if lisan_blocks else None,
                "taj": taj_pdf_info(taj_page) if taj_blocks else None,
            },
            "lane_groups": lane_groups,
            "lisan_entries": lisan_blocks,
            "taj_entries": taj_blocks,
        }
        batch_rows.append((root_ar, json.dumps(full_payload, ensure_ascii=False)))

    conn.executemany("INSERT INTO root_entries (root_ar, payload_json) VALUES (?, ?)", batch_rows)
    conn.commit()
    conn.close()

    # Sort search_docs by prominence descending so prefix scans inspect most prominent roots first!
    search_docs.sort(key=lambda d: d["prominence_score"], reverse=True)

    (OUT_DIR / "search_index.json").write_text(
        json.dumps(search_docs, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # Write ready-to-import Typesense collection schema + JSONL documents
    typesense_schema = {
        "name": "classical_arabic_roots",
        "fields": [
            {"name": "root_ar", "type": "string", "infix": True},
            {"name": "root_spaced", "type": "string"},
            {"name": "root_norm", "type": "string", "infix": True},
            {"name": "root_bw", "type": "string"},
            {"name": "lemma_ar", "type": "string"},
            {"name": "lemma_latin", "type": "string"},
            {"name": "phonetic_keys", "type": "string[]"},
            {"name": "primary_gloss", "type": "string"},
            {"name": "en_keywords", "type": "string[]"},
            {"name": "forms", "type": "string[]", "facet": True},
            {"name": "letter_count", "type": "int32", "facet": True},
            {"name": "has_lane", "type": "bool", "facet": True},
            {"name": "has_lisan", "type": "bool", "facet": True},
            {"name": "has_taj", "type": "bool", "facet": True},
            {"name": "prominence_score", "type": "float"},
        ],
        "default_sorting_field": "prominence_score",
        "token_separators": ["-", "ʾ", "ʿ"],
    }
    (OUT_DIR / "typesense_schema.json").write_text(
        json.dumps(typesense_schema, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with open(OUT_DIR / "typesense_roots.jsonl", "w", encoding="utf-8") as jf:
        jf.writelines(json.dumps(d, ensure_ascii=False) + "\n" for d in search_docs)

    elapsed = time.perf_counter() - t0
    idx_mb = (OUT_DIR / "search_index.json").stat().st_size / (1024 * 1024)
    db_mb = db_path.stat().st_size / (1024 * 1024)
    both_cnt = sum(1 for d in search_docs if d["has_lane"] and (d["has_lisan"] or d["has_taj"]))
    triple_cnt = sum(1 for d in search_docs if d["has_lane"] and d["has_lisan"] and d["has_taj"])
    print(
        f"Done in {elapsed:.1f}s! {len(search_docs):,} roots "
        f"({both_cnt:,} EN+AR paired, {triple_cnt:,} in all 3 lexicons). "
        f"RAM index: {idx_mb:.2f} MB | Entry store: {db_mb:.1f} MB."
    )


if __name__ == "__main__":
    build_all()
