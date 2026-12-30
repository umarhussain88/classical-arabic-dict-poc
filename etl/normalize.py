"""Arabic text normalization and classical root canonicalization.

Follows Persona 3 rule: never overwrite verbatim source text; compute normalized
keys separately for indexing and alignment between Lane and Lisān al-ʿArab.
"""

from __future__ import annotations

import re

from etl.translit import perseus_to_arabic

_TASHKEEL_RE = re.compile(r"[\u0610-\u061A\u0640\u064B-\u065F\u0670\u06D6-\u06ED]")
_NON_ARABIC_LETTERS_RE = re.compile(r"[^\u0621-\u063A\u0641-\u064A\u0671\u067E\u06AF]")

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
      - '$kw and $kY' -> ['شكو', 'شكي']
      - 'ktE ktf ktl' -> ['كتع', 'كتف', 'كتل']
      - '$d' (geminate) -> ['شدد']
      - 'rmY' (defective) -> ['رمي']
      - 'Ax*' (initial hamza written 'A' in Lane) -> ['أخذ']
    """
    s = lane_n.strip()
    if s.startswith("Quasi "):
        s = s[len("Quasi ") :].strip()
    parts = [p.strip() for p in re.split(r"\s+and\s+|\s+", s) if p.strip()]
    resolved: list[str] = []
    for part in parts:
        ar = clean_root_letters(perseus_to_arabic(part))
        if not ar:
            continue
        if ar.endswith("\u0649"):
            ar = ar[:-1] + "\u064a"
        cand = _match_canonical(ar, known_lisan_roots, norm_to_lisan)
        if cand not in resolved:
            resolved.append(cand)
    return resolved


def _match_canonical(ar: str, known_lisan_roots: set[str], norm_to_lisan: dict[str, str]) -> str:
    if ar in known_lisan_roots:
        return ar
    # Initial alif in Lane root labels represents hamza (أخذ, أكل, أمر)
    if ar.startswith("\u0627"):
        with_hamza = "\u0623" + ar[1:]
        if with_hamza in known_lisan_roots:
            return with_hamza
    # Geminate roots in Lane are written with 2 letters ($d -> شدد, rm -> رمم)
    if len(ar) == 2:
        gem = ar + ar[1]
        if gem in known_lisan_roots:
            return gem
        if ar.startswith("\u0627"):
            gem_h = "\u0623" + ar[1] + ar[1]
            if gem_h in known_lisan_roots:
                return gem_h
    norm = normalize_arabic(ar)
    if norm in norm_to_lisan:
        return norm_to_lisan[norm]
    return ar
