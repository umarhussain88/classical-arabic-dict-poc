"""Arabic text normalization and classical root canonicalization.

Follows Persona 3 rule: never overwrite verbatim source text; compute normalized
keys separately for indexing and alignment between Lane and Lisān al-ʿArab.
"""

from __future__ import annotations

import re

from etl.translit import perseus_to_arabic

_TASHKEEL_RE = re.compile(r"[\u0610-\u061A\u0640\u064B-\u065F\u0670\u06D6-\u06ED]")
_NON_ARABIC_LETTERS_RE = re.compile(r"[^\u0621-\u063A\u0641-\u064A\u0671\u067E\u0686\u06AF]")

# Closed-class 2-letter particles & letter-name headings in Lane that are genuinely biliteral
_BILITERAL_PARTICLES = frozenset(
    {
        "ال", "أو", "لو", "في", "ذو", "ذا", "ذي", "ما", "لا",
        "با", "تا", "ثا", "حا", "خا", "را", "زا", "سا", "فا", "ها", "وا",
    }
)

_NORM_MAP = str.maketrans(
    {
        "\u0622": "\u0627",  # آ -> ا
        "\u0623": "\u0627",  # أ -> ا
        "\u0625": "\u0627",  # إ -> ا
        "\u0671": "\u0627",  # ٱ -> ا
        "\u0649": "\u064a",  # ى -> ي
        "\u0629": "\u0647",  # ة -> ه
        "\u0624": "\u0621",  # ؤ -> ء
        "\u0626": "\u0621",  # ئ -> ء
    }
)


def strip_tashkeel(text: str) -> str:
    """Remove Arabic diacritics (harakat) and tatweel while keeping hamza seats intact."""
    return _TASHKEEL_RE.sub("", text)


def normalize_arabic(text: str) -> str:
    """Normalize Arabic text for forgiving search indexing."""
    return strip_tashkeel(text).translate(_NORM_MAP)


def clean_root_letters(text: str) -> str:
    """Keep only Arabic letters (stripping spaces, dashes, punctuation, and tashkeel)."""
    s = strip_tashkeel(text)
    return _NON_ARABIC_LETTERS_RE.sub("", s)


def format_root_spaced(root_ar: str) -> str:
    """Format a compact root like 'نصر' as 'ن-ص-ر'."""
    return "-".join(root_ar)


def canonicalize_lisan_root(raw_heading: str) -> str:
    """Clean a Lisān al-ʿArab `### $ <heading>:` token into a canonical Arabic root."""
    r = strip_tashkeel(raw_heading.strip())
    # Standardize final alif maqsura in defective root labels to ي (e.g. رمى -> رمي)
    if len(r) >= 3 and r.endswith("\u0649"):
        r = r[:-1] + "\u064a"
    return r


def resolve_lane_div_roots(lane_n: str, known_lisan_roots: set[str], norm_to_lisan: dict[str, str]) -> list[str]:
    """Map a Lane `<div2 n='...'>` attribute to 1 or more canonical Arabic roots.

    Handles:
      - 'Quasi $dqm' -> ['شدقم']
      - '$kw and $kY' / 'Dbw or DbY' -> ['شكو', 'شكي'] / ['ضبو', 'ضبي']
      - 'ytm &c.' -> ['يتم'] (strips English '&c.', 'accord. to some', ': see ...')
      - 'ktE ktf ktl' -> ['كتع', 'كتف', 'كتل']
      - '$d' / 'Hl' / 'Am' (geminate) -> ['شدد'] / ['حلل'] / ['أمم']
      - 'TA^' / 'wl' (reduplicated) -> ['طأطأ'] / ['ولول']
      - 'rmY' (defective) -> ['رمي']
      - 'Ax*' (initial hamza written 'A' in Lane) -> ['أخذ']
    """
    s = lane_n.strip()
    s = re.sub(r":\s*see\s+.*$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"&c\.?", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\baccord\.\s*to\s*some\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\bQuasi\b", " ", s)
    s = re.sub(r"[(),;:]", " ", s)
    parts = [p.strip() for p in re.split(r"\s+(?:and|or)\s+|\s+", s) if p.strip()]
    resolved: list[str] = []
    for part in parts:
        # Preserve explicit hamza distinction on 2-letter roots (lA='لا' vs lA^='لأ'->'لألأ')
        had_explicit_hamza = "^" in part or "'" in part or "O" in part or "I" in part
        ar = clean_root_letters(perseus_to_arabic(part))
        if not ar:
            continue
        if ar.endswith("\u0649"):
            ar = ar[:-1] + "\u064a"
        cand = _match_canonical(ar, known_lisan_roots, norm_to_lisan, had_explicit_hamza=had_explicit_hamza)
        if cand not in resolved:
            resolved.append(cand)
    return resolved


def _match_canonical(
    ar: str,
    known_lisan_roots: set[str],
    norm_to_lisan: dict[str, str],
    *,
    had_explicit_hamza: bool = False,
) -> str:
    # 1. Lane writes geminate (Hl -> حلل, Am -> أمم) and reduplicated (TA^ -> طأطأ, wl -> ولول)
    # roots with 2 radicals. Resolve these BEFORE checking 2-letter stubs in known_lisan_roots.
    if len(ar) == 2 and (had_explicit_hamza or ar not in _BILITERAL_PARTICLES):
        bases = [ar]
        if ar.startswith("\u0627"):
            bases.append("\u0623" + ar[1])
        # (a) Triliteral geminate: حل -> حلل, ام -> أمم
        for b in bases:
            gem = b + b[1]
            if gem in known_lisan_roots:
                return gem
        # (b) Reduplicated quadriliteral: طأ -> طأطأ, ول -> ولول, ده -> دهده
        for b in bases:
            redup = b + b
            if redup in known_lisan_roots:
                return redup
        # (c) Defective 3rd radical: عو -> عوي, أي -> أيي
        for b in bases:
            for weak in ("\u064a", "\u0648"):
                cand_w = b + weak
                if cand_w in known_lisan_roots:
                    return cand_w
        # (d) Normalized fallback on geminate / reduplicated
        for b in bases:
            for synth in (b + b[1], b + b):
                ns = normalize_arabic(synth)
                if ns in norm_to_lisan:
                    return norm_to_lisan[ns]
        # (e) Synthesize canonical 3-letter geminate for Lane-only geminates (e.g. Sh -> صهه)
        if ar[1] not in ("\u0627", "\u0648", "\u064a", "\u0623", "\u0621"):
            b0 = "\u0623" + ar[1] if ar.startswith("\u0627") else ar
            return b0 + b0[1]

    if ar in known_lisan_roots:
        return ar
    # Initial alif in Lane root labels represents hamza (أخذ, أكل, أمر)
    if ar.startswith("\u0627"):
        with_hamza = "\u0623" + ar[1:]
        if with_hamza in known_lisan_roots:
            return with_hamza
    norm = normalize_arabic(ar)
    if norm in norm_to_lisan:
        return norm_to_lisan[norm]
    return ar
