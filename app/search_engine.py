"""In-RAM Typesense-style prefix, phonetic, English-gloss, and Arabic-morphology search engine.

Holds all 12,876 root documents in RAM for sub-2ms search-as-you-type autocomplete
sorted by deterministic Classical Prominence Score, while retrieving full side-by-side
Lane + Lisān al-ʿArab + Tāj al-ʿArūs entries in O(1) by primary key from entries_store.sqlite.
"""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path

from etl.constants import LANE_ABBREVIATIONS, VICTORIAN_SYNONYMS
from etl.normalize import clean_root_letters, format_root_spaced, normalize_arabic
from etl.stemmer import guess_roots

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_CONSONANTS_ONLY_RE = re.compile(r"^[bcdfghjklmnpqrstvwxyz*$'|&{}]+$", re.IGNORECASE)
_EN_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "his", "her", "him",
    "its", "was", "were", "are", "has", "had", "not", "but", "one", "upon",
    "into", "out", "off", "over", "under", "than", "also", "became", "thing",
}


def _latin_wazn_candidates(compact: str) -> list[tuple[str, str]]:
    """Extract plausible base verb/consonant skeletons from Romanized Arabic awzān.

    Examples:
        istdaraba  -> [('daraba', 'wazn استـ'), ('drb', 'wazn استـ')]
        ifdaraba   -> [('daraba', 'wazn افتـ'), ('drb', 'wazn افتـ')]
        istaghfara -> [('aghfara', ...), ('ghfara', ...), ('ghfr', ...)]
        maktub     -> [('ktb', 'wazn مفعول')]
        iktataba   -> [('kataba', 'wazn افتعل'), ('ktb', 'wazn افتعل')]
    """
    if len(compact) < 5:
        return []
    out: list[tuple[str, str]] = []
    seen: set[str] = set()

    def push(stem: str, label: str) -> None:
        if len(stem) >= 3 and stem not in seen:
            seen.add(stem)
            out.append((stem, label))
        # Also push vowel-stripped consonant skeleton (e.g. maktub -> ktb, daraba -> drb)
        cons = re.sub(r"[aeiou]", "", stem)
        if len(cons) >= 3 and cons not in seen:
            seen.add(cons)
            out.append((cons, label))

    # Form X & active/imperfect variants: ista-/ist-/yast-/tast-/nast-/musta-/must-
    for pref, lbl in (
        ("musta", "wazn مُسْتَفْعِل"),
        ("must", "wazn مُسْتَفْعِل"),
        ("yast", "wazn يَسْتَفْعِل"),
        ("tast", "wazn تَسْتَفْعِل"),
        ("nast", "wazn نَسْتَفْعِل"),
        ("ista", "wazn اسْتَفْعَلَ"),
        ("ist", "wazn اسْتَفْعَلَ"),
    ):
        if compact.startswith(pref) and len(compact) - len(pref) >= 3:
            rem = compact[len(pref) :]
            push(rem, lbl)
            if rem.startswith("a") and len(rem) >= 4:
                push(rem[1:], lbl)

    # Form VII / V / VI / II / III / participles
    for pref, lbl in (
        ("muta", "wazn مُتَفَعِّل"),
        ("yata", "wazn يَتَفَعَّلُ"),
        ("in", "wazn انْفَعَلَ"),
        ("if", "wazn افْتَعَلَ"),
        ("ta", "wazn تَفَعَّلَ / تَفَاعَلَ"),
        ("mu", "wazn مُفَعِّل / مُفَاعِل"),
        ("ma", "wazn مَفْعُول / مَفْعَل"),
        ("ya", "wazn يَفْعَلُ"),
        ("a", "wazn أَفْعَلَ"),
    ):
        if compact.startswith(pref) and len(compact) - len(pref) >= 3:
            rem = compact[len(pref) :]
            push(rem, lbl)
            # Form VIII -t- infix after first radical (iktataba -> kataba, ifta'ala -> fa'ala)
            if pref in ("if", "a", "mu", "ya", "i") or compact.startswith("i"):
                m_t = re.match(r"^([bcdfghjklmnpqrstvwxyz]+?)[aeiou]?t([aeiou].+)$", rem)
                if m_t:
                    push(m_t.group(1) + m_t.group(2), "wazn افْتَعَلَ")
                # Check direct i + C1 + t + rest on full compact (e.g. iktataba -> C1=k, rest=ataba)
                if compact.startswith(("i", "mu", "ya")):
                    core = compact[2:] if compact.startswith(("mu", "ya")) else compact[1:]
                    m_inf = re.match(r"^([bcdfghjklmnpqrstvwxyz]{1,2})[aeiou]?t(.{3,})$", core)
                    if m_inf:
                        push(m_inf.group(1) + m_inf.group(2), "wazn افْتَعَلَ")

    return out


def _expand_gloss_words(gloss_text: str) -> set[str]:
    words: set[str] = set()
    for tok in re.findall(r"[a-zA-Z]{3,}", gloss_text.lower()):
        words.add(tok)
        for syn in VICTORIAN_SYNONYMS.get(tok, ()):
            for sub in syn.split():
                if len(sub) >= 3:
                    words.add(sub)
    return words


class LexiconSearchEngine:
    """Fast in-memory lexicon search & O(1) entry reader."""

    def __init__(self, index_path: Path | None = None, db_path: Path | None = None) -> None:
        self.index_path = index_path or (DATA_DIR / "search_index.json")
        self.db_path = db_path or (DATA_DIR / "entries_store.sqlite")
        self.docs: list[dict] = []
        self.by_root: dict[str, dict] = {}
        self.by_bw: dict[str, str] = {}
        self.known_roots: set[str] = set()
        self.norm_to_roots: dict[str, list[str]] = {}
        self.prominence_map: dict[str, float] = {}
        self.has_lane_map: dict[str, bool] = {}
        # Precomputed fast-scan tuples for <1.5ms keystroke search
        self._fast_rows: list[tuple] = []
        self._tls = threading.local()
        self._conn_lock = threading.Lock()
        self._open_conns: list[sqlite3.Connection] = []
        self._load()

    def _load(self) -> None:
        raw_docs = json.loads(self.index_path.read_text(encoding="utf-8"))
        # Guarantee prominence descending order
        raw_docs.sort(key=lambda d: d["prominence_score"], reverse=True)
        self.docs = raw_docs

        for d in self.docs:
            r = d["root_ar"]
            self.by_root[r] = d
            self.known_roots.add(r)
            self.norm_to_roots.setdefault(d["root_norm"], []).append(r)
            self.prominence_map[r] = d["prominence_score"]
            self.has_lane_map[r] = bool(d.get("has_lane"))

            # Precompute compact phonetic keys ("na sa ra" -> "nasara")
            p_compacts: list[str] = []
            for pk in d.get("phonetic_keys", ()):
                c = re.sub(r"[^a-z]", "", pk.lower())
                if c and c not in p_compacts:
                    p_compacts.append(c)

            # Primary sense keywords: top-ranked 18 en_keywords (weighted by Form I + frequency) + primary_gloss
            top_weighted_en = set(d.get("en_keywords", ())[:18]) | _expand_gloss_words(d.get("primary_gloss", ""))
            # Head-gloss words (first 7 English tokens of primary_gloss) get precision boost
            head_gloss_en = _expand_gloss_words(" ".join(re.findall(r"[a-zA-Z]+", d.get("primary_gloss", ""))[:7]))
            all_en = set(d.get("en_keywords", ())) | top_weighted_en

            bw_raw = d.get("root_bw", "")
            if bw_raw:
                self.by_bw.setdefault(bw_raw, r)
            bw_lower = bw_raw.lower()
            has_real_lemma = bool(d.get("has_lane") and d.get("lemma_ar") != r)

            self._fast_rows.append(
                (
                    d,
                    r,
                    d["root_norm"],
                    bw_raw,
                    bw_lower,
                    tuple(p_compacts),
                    head_gloss_en,
                    top_weighted_en,
                    all_en,
                    d["prominence_score"],
                    has_real_lemma,
                )
            )

    def stats(self) -> dict:
        both = sum(1 for d in self.docs if d["has_lane"] and (d["has_lisan"] or d.get("has_taj")))
        lane_only = sum(1 for d in self.docs if d["has_lane"])
        lisan_only = sum(1 for d in self.docs if d["has_lisan"])
        taj_only = sum(1 for d in self.docs if d.get("has_taj"))
        return {
            "total_roots": len(self.docs),
            "lane_roots": lane_only,
            "lisan_roots": lisan_only,
            "taj_roots": taj_only,
            "paired_roots": both,
            "abbreviations_count": len(LANE_ABBREVIATIONS),
        }

    def search(self, query: str, limit: int = 16) -> dict:
        """Execute sub-2ms search across Arabic morphology, phonetic Latin, Buckwalter, and English."""
        t0 = time.perf_counter()
        q = (query or "").strip()[:120]

        if not q:
            top = [self._public_doc(d, "featured", "High-frequency classical root") for d in self.docs[:limit]]
            return {
                "query": "",
                "mode": "featured",
                "detected_roots": [],
                "results": top,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        res = self._search_arabic(q, limit) if _ARABIC_CHAR_RE.search(q) else self._search_latin(q, limit)

        res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return res

    def _search_arabic(self, q: str, limit: int) -> dict:
        letters = clean_root_letters(q)
        norm_q = normalize_arabic(letters)
        scored: dict[str, tuple[float, str, str]] = {}
        detected_pills: list[dict] = []

        has_shadda = "\u0651" in q
        is_two_char_word = len(norm_q) == 2 and (
            has_shadda or norm_q in {"يد", "دم", "فم", "اب", "اخ", "شر"}
        )

        # 1. Prefix autocomplete for 1–2 Arabic letters (with geminate boost on 2-letter roots)
        if len(norm_q) == 1 or (len(norm_q) == 2 and not is_two_char_word):
            gem_norm = (norm_q + norm_q[1]) if len(norm_q) == 2 else ""
            gem_exact = (letters + letters[1]) if len(letters) == 2 else ""
            for _d, r, r_norm, *_rest, prom, _has_lemma in self._fast_rows:
                if r.startswith(letters) or r_norm.startswith(norm_q):
                    exact_prefix_bonus = 8.0 if r.startswith(letters) else 0.0
                    gem_bonus = 22.0 if (gem_norm and (r == gem_exact or r_norm == gem_norm)) else 0.0
                    kind = "geminate_root" if gem_bonus else "arabic_prefix"
                    note = "Geminate root (مضعّف)" if gem_bonus else f"Starts with {letters}"
                    scored[r] = (100.0 + exact_prefix_bonus + gem_bonus + prom, kind, note)
        else:
            # 2. Morphological root candidates for 3+ letter Arabic input (and 2-letter geminates/irregulars)
            candidates = guess_roots(
                q,
                self.known_roots,
                self.norm_to_roots,
                prominence=self.prominence_map,
                has_lane_map=self.has_lane_map,
                limit=6,
            )
            for idx, cand in enumerate(candidates):
                doc = self.by_root.get(cand.root_ar)
                if not doc:
                    continue
                detected_pills.append(
                    {
                        "root_ar": cand.root_ar,
                        "root_spaced": format_root_spaced(cand.root_ar),
                        "lemma_ar": doc["lemma_ar"],
                        "lemma_latin": doc["lemma_latin"],
                        "primary_gloss": doc["primary_gloss"],
                        "reason": cand.reason,
                        "confidence": cand.confidence,
                    }
                )
                is_strong_exact = (
                    cand.reason == "exact root"
                    and doc["prominence_score"] >= 20.0
                    and (
                        doc["has_lane"]
                        or (len(letters) >= 3 and (len(letters) != 3 or "ا" not in (letters[1], letters[2])))
                    )
                )
                tier = 225.0 if is_strong_exact else (198.0 - idx * 14.0)
                scored[cand.root_ar] = (
                    tier + cand.confidence * 25.0 + doc["prominence_score"] * 0.22,
                    "morphology" if cand.reason != "exact root" else "exact_root",
                    cand.reason,
                )

            # 3. Also include direct prefix matches on root_norm (e.g. typing 3 letters of a 4-letter root)
            for _d, r, r_norm, *_rest, prom, _has_lemma in self._fast_rows:
                if r not in scored and (r.startswith(letters) or r_norm.startswith(norm_q)):
                    scored[r] = (110.0 + prom, "arabic_prefix", "Root prefix")

        ranked = sorted(scored.items(), key=lambda kv: kv[1][0], reverse=True)[:limit]
        results = [
            self._public_doc(self.by_root[r], info[1], info[2])
            for r, info in ranked
            if r in self.by_root
        ]
        return {
            "query": q,
            "mode": "arabic",
            "detected_roots": detected_pills,
            "results": results,
        }

    def _search_latin(self, q: str, limit: int) -> dict:
        en_clean = re.sub(r"^to\s+", "", q.lower().strip())
        en_tokens = [t for t in re.findall(r"[a-z]{3,}", en_clean) if t not in _EN_STOPWORDS]
        compact_raw = re.sub(r"[^a-z0-9]", "", q.lower())
        # Fold everyday double-vowels (baab -> bab, kitaab -> kitab, salaam -> salam, noor -> nur)
        compact = (
            compact_raw.replace("aa", "a")
            .replace("ee", "i")
            .replace("ii", "i")
            .replace("oo", "u")
            .replace("uu", "u")
            .replace("ou", "u")
        )
        raw_nospace = q.replace("-", "").replace(" ", "")
        is_consonant_skeleton = bool(_CONSONANTS_ONLY_RE.match(raw_nospace)) and not re.search(
            r"[aeiou]", q, re.IGNORECASE
        )
        wazn_cands = _latin_wazn_candidates(compact) if len(compact) >= 5 else []

        scored: list[tuple[float, dict, str, str]] = []

        for (
            d,
            _r,
            _r_norm,
            bw_raw,
            bw_lower,
            p_compacts,
            head_gloss_en,
            primary_en,
            all_en,
            prom,
            has_real_lemma,
        ) in self._fast_rows:
            best_score = -1.0
            match_kind = ""
            match_note = ""

            # 1. Exact Buckwalter root (case-sensitive e.g. nSr, ktb, Ax*, $d)
            if raw_nospace and raw_nospace == bw_raw:
                best_score = 240.0 + prom
                match_kind = "buckwalter"
                match_note = f"Buckwalter root ({bw_raw})"
            elif is_consonant_skeleton and len(compact) >= 2 and compact == bw_lower:
                best_score = 225.0 + prom
                match_kind = "consonant_root"
                match_note = f"Root consonants ({compact})"

            # 2. Exact phonetic Latin lemma ("nasara" -> naṣara; >=4 chars so "na" stays prefix)
            if len(compact) >= 4 and compact in p_compacts:
                sc = 235.0 + prom + (6.0 if has_real_lemma else 0.0)
                if sc > best_score:
                    best_score = sc
                    match_kind = "phonetic_exact"
                    match_note = f"Phonetic match ({d['lemma_latin']})"

            # 2b. Romanized derived wazn lookup (e.g. istdaraba, ifdaraba, istaghfara, maktub)
            if wazn_cands and best_score < 210.0:
                for w_stem, w_label in wazn_cands:
                    if w_stem in p_compacts or (len(w_stem) >= 3 and w_stem == re.sub(r"[aeiou]", "", bw_lower)):
                        sc = 212.0 + prom + (6.0 if has_real_lemma else 0.0)
                        if sc > best_score:
                            best_score = sc
                            match_kind = "latin_wazn"
                            match_note = f"{w_label} ({d['lemma_latin']})"
                            break
                    # Also match stripped consonant skeleton against phonetic lemma consonants (e.g. ktb == ktb)
                    elif len(w_stem) >= 3 and any(
                        re.sub(r"[aeiou]", "", pk) == w_stem for pk in p_compacts[:2]
                    ):
                        sc = 188.0 + prom + (6.0 if has_real_lemma else 0.0)
                        if sc > best_score:
                            best_score = sc
                            match_kind = "latin_wazn"
                            match_note = f"{w_label} ({d['lemma_latin']})"
                            break

            # 3. English gloss match (exact token in top/Form-I senses vs secondary senses)
            if en_tokens:
                if len(en_tokens) == 1:
                    tok0 = en_tokens[0]
                    if tok0 in head_gloss_en:
                        sc = 212.0 + prom
                        if sc > best_score:
                            best_score = sc
                            match_kind = "english_primary"
                            match_note = f"Lead English sense ('{tok0}')"
                    elif tok0 in primary_en:
                        sc = 195.0 + prom
                        if sc > best_score:
                            best_score = sc
                            match_kind = "english_primary"
                            match_note = f"Primary English sense ('{tok0}')"
                    elif tok0 in all_en:
                        sc = 145.0 + prom * 0.7
                        if sc > best_score:
                            best_score = sc
                            match_kind = "english_gloss"
                            match_note = f"English sense ('{tok0}')"
                else:
                    if all(t in primary_en for t in en_tokens):
                        sc = 205.0 + prom
                        if sc > best_score:
                            best_score = sc
                            match_kind = "english_primary"
                            match_note = "Multi-word English sense"
                    elif all(t in all_en for t in en_tokens):
                        sc = 160.0 + prom * 0.8
                        if sc > best_score:
                            best_score = sc
                            match_kind = "english_gloss"
                            match_note = "English gloss keywords"

            # 4. Phonetic prefix autocomplete ("na" / "nas" / "na sa" -> naṣara, naẓara, ...)
            if compact and best_score < 190.0:
                if any(pk.startswith(compact) for pk in p_compacts):
                    lemma_bonus = 10.0 if has_real_lemma else 0.0
                    paired_bonus = 5.0 if (d["has_lane"] and d["has_lisan"]) else 0.0
                    sc = 120.0 + lemma_bonus + paired_bonus + prom
                    if sc > best_score:
                        best_score = sc
                        match_kind = "phonetic_prefix"
                        match_note = f"Phonetic prefix ({d['lemma_latin']})"
                elif is_consonant_skeleton and bw_lower.startswith(compact):
                    sc = 115.0 + prom
                    if sc > best_score:
                        best_score = sc
                        match_kind = "buckwalter_prefix"
                        match_note = f"Root prefix ({bw_raw})"

            # 5. English prefix match for >= 4 chars ("forgiv" -> forgive -> غفر)
            if (
                len(compact_raw) >= 4
                and best_score < 120.0
                and any(w.startswith(compact_raw) for w in primary_en)
            ):
                sc = 108.0 + prom
                if sc > best_score:
                    best_score = sc
                    match_kind = "english_prefix"
                    match_note = "English sense prefix"

            # 6. Lightweight 1-edit typo/vowel-drop match on phonetic lemma (e.g. "nasra" -> "nasara")
            if len(compact) >= 4 and best_score < 0:
                for pk in p_compacts[:3]:
                    if abs(len(pk) - len(compact)) <= 1 and _within_one_edit(compact, pk):
                        best_score = 80.0 + prom
                        match_kind = "fuzzy_phonetic"
                        match_note = f"Close to {d['lemma_latin']}"
                        break

            if best_score >= 0:
                scored.append((best_score, d, match_kind, match_note))

        scored.sort(key=lambda item: item[0], reverse=True)
        results = [self._public_doc(d, kind, note) for _sc, d, kind, note in scored[:limit]]
        return {
            "query": q,
            "mode": "latin",
            "detected_roots": [],
            "results": results,
        }

    def _get_ro_conn(self) -> sqlite3.Connection:
        conn: sqlite3.Connection | None = getattr(self._tls, "conn", None)
        if conn is None:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, check_same_thread=False)
            conn.execute("PRAGMA query_only = ON;")
            self._tls.conn = conn
            with self._conn_lock:
                self._open_conns.append(conn)
        return conn

    def close(self) -> None:
        """Close any pooled thread-local read-only SQLite connections."""
        with self._conn_lock:
            conns = list(self._open_conns)
            self._open_conns.clear()
        self._tls = threading.local()
        for c in conns:
            with contextlib.suppress(sqlite3.Error):
                c.close()

    def get_root_entry(self, root_slug: str) -> dict | None:
        """Fetch full side-by-side Lane + Lisān + Tāj entry in O(1) from SQLite store."""
        raw_slug = (root_slug or "").strip()
        cleaned = clean_root_letters(raw_slug) or raw_slug
        target = cleaned
        if target not in self.by_root:
            # Fallback 1: normalized Arabic lookup (e.g. /root/اخذ -> أخذ, /root/رمى -> رمي)
            norm = normalize_arabic(cleaned)
            cands = self.norm_to_roots.get(norm, [])
            if cands:
                target = cands[0]
            elif raw_slug in self.by_bw:
                # Fallback 2: O(1) Buckwalter slug lookup (e.g. /root/nSr or /root/ktb)
                target = self.by_bw[raw_slug]

        row = self._get_ro_conn().execute(
            "SELECT payload_json FROM root_entries WHERE root_ar = ?",
            (target,),
        ).fetchone()

        if not row:
            return None
        payload = json.loads(row[0])
        payload["abbreviations"] = LANE_ABBREVIATIONS
        return payload

    @staticmethod
    def _public_doc(d: dict, match_kind: str, match_note: str) -> dict:
        return {
            "root_ar": d["root_ar"],
            "root_spaced": d["root_spaced"],
            "root_bw": d["root_bw"],
            "letter_count": d["letter_count"],
            "lemma_ar": d["lemma_ar"],
            "lemma_latin": d["lemma_latin"],
            "primary_gloss": d["primary_gloss"],
            "lisan_preview": d["lisan_preview"],
            "forms": d["forms"],
            "has_lane": d["has_lane"],
            "has_lisan": d["has_lisan"],
            "has_taj": d.get("has_taj", False),
            "lane_page": d["lane_page"],
            "lisan_page": d["lisan_page"],
            "taj_page": d.get("taj_page", ""),
            "prominence_score": d["prominence_score"],
            "match_kind": match_kind,
            "match_note": match_note,
        }


def _within_one_edit(a: str, b: str) -> bool:
    """Fast O(L) check for Levenshtein/Damerau distance <= 1."""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diffs = [i for i in range(la) if a[i] != b[i]]
        if len(diffs) <= 1:
            return True
        if len(diffs) == 2 and diffs[1] == diffs[0] + 1:
            i = diffs[0]
            return a[i] == b[i + 1] and a[i + 1] == b[i]
        return False
    # Insertion/deletion
    short, long_s = (a, b) if la < lb else (b, a)
    i = j = edits = 0
    while i < len(short) and j < len(long_s):
        if short[i] == long_s[j]:
            i += 1
            j += 1
        else:
            edits += 1
            if edits > 1:
                return False
            j += 1
    return True
