"""Perseus / Buckwalter <-> Unicode Arabic & Phonetic Latin conversion utilities.

Handles Edward William Lane's Perseus TEI-XML transliteration quirks while keeping
raw source strings untouched in storage.
"""

from __future__ import annotations

import re

# Pre-normalization fixes on raw Perseus Arabic tokens before char-by-char mapping
_FLOATING_TANWIN_RE = re.compile(r"\s+([FNK])\b")
_TRAILING_OBJ_RE = re.compile(r"(?:hu|haA|humo|hum|humaA|hun~a|ka|ki|niY)$")

# Multi-character Perseus sequences (ordered longest-first)
_PERSEUS_MULTI: tuple[tuple[str, str], ...] = (
    ("XXX", "[…]"),                   # Editorial lacuna in Perseus XML
    ("aA='", "\u064e\u0627\u0621"),  # ـَاء (e.g. jaA='atohu -> جَاءَتْهُ)
    ("A='", "\u0627\u0621"),         # اء (e.g. t$A='m -> تشاءم)
    ("aAo", "\u064e\u0627"),         # ـَا quiescent long alif (e.g. takaAotaba -> تَكَاتَبَ)
    ("iY~", "\u0650\u064a\u0651"),   # ـِيّ (e.g. kutubiY~N -> كُتُبِيٌّ)
    ("iy~", "\u0650\u064a\u0651"),   # ـِيّ
    ("A~a^a", "\u0623\u0651\u064e"), # أَّ (Perseus &Ba; entity expansion after shadda)
    ("A~a^", "\u0623\u0651\u064e"),  # أَّ
    ("A~u^", "\u0623\u0651\u064f"),  # أُّ
    ("A~i^", "\u0625\u0651\u0650"),  # إِّ
    ("Aa^a", "\u0623\u064e"),        # أَ (Perseus &Ba; entity expansion e.g. $aAa^a, A_i$otaAa^a)
    ("Au^a", "\u0623\u064f"),        # أُ (Perseus &Bu; entity expansion e.g. $aAu^a, yaAu^a)
    ("Au^u", "\u0623\u064f"),        # أُ
    ("Aa^", "\u0623\u064e"),         # أَ
    ("Au^", "\u0623\u064f"),         # أُ
    ("Ai^", "\u0625\u0650"),         # إِ
    ("A^a", "\u0623\u064e"),         # أَ
    ("A^u", "\u0623\u064f"),         # أُ
    ("A^i", "\u0625\u0650"),         # إِ
    ("A^o", "\u0623\u0652"),         # أْ
    ("A_i", "\u0625\u0650"),         # إِ
    ("aA=", "\u0622"),               # آ (e.g. $aA=biybu -> شآبيب)
    ("A=", "\u0622"),                # آ
    ("A^", "\u0623"),                # أ
    ("A_", "\u0625"),                # إ
    ("A@", "\u0627"),                # ا (wasla)
    ("y^", "\u0626"),                # ئ
    ("w^", "\u0624"),                # ؤ
    ("='", "\u0621"),                # ء
    ("FA", "\u064b\u0627"),          # ـًا (e.g. kitaAbFA -> كِتَابًا)
    ("AF", "\u064b\u0627"),          # ـًا
    ("FY", "\u064b\u0649"),          # ـًى
)

_PERSEUS_SINGLE: dict[str, str] = {
    "'": "\u0621",  # ء
    "|": "\u0622",  # آ
    "O": "\u0623",  # أ
    "&": "\u0624",  # ؤ
    "I": "\u0625",  # إ
    "}": "\u0626",  # ئ
    "{": "\u0627",  # ا (wasla rendered cleanly)
    "A": "\u0627",  # ا
    "b": "\u0628",  # ب
    "p": "\u0629",  # ة
    "t": "\u062a",  # ت
    "v": "\u062b",  # ث
    "j": "\u062c",  # ج
    "H": "\u062d",  # ح
    "x": "\u062e",  # خ
    "d": "\u062f",  # د
    "*": "\u0630",  # ذ
    "r": "\u0631",  # ر
    "z": "\u0632",  # ز
    "s": "\u0633",  # س
    "$": "\u0634",  # ش
    "S": "\u0635",  # ص
    "D": "\u0636",  # ض
    "T": "\u0637",  # ط
    "Z": "\u0638",  # ظ
    "E": "\u0639",  # ع
    "3": "\u0639",  # ع (Perseus variant in $0.xml)
    "g": "\u063a",  # غ
    "f": "\u0641",  # ف
    "q": "\u0642",  # ق
    "k": "\u0643",  # ك
    "l": "\u0644",  # ل
    "m": "\u0645",  # م
    "n": "\u0646",  # ن
    "h": "\u0647",  # ه
    "w": "\u0648",  # و
    "Y": "\u0649",  # ى
    "y": "\u064a",  # ي
    "P": "\u067e",  # پ (Persian loanwords)
    "J": "\u0686",  # چ (Persian/Turkish loanwords in Lane e.g. JaAdaro -> چَادَرْ)
    "G": "\u06af",  # گ (Persian loanwords)
    "C": "\u062c",  # ج (Perseus variant in laACowrodo -> لَاجْوَرْد)
    "L": "\u0627",  # ا (Perseus OCR variant for alif wasla in LjotamaEatn)
    "a": "\u064e",  # َ
    "u": "\u064f",  # ُ
    "i": "\u0650",  # ِ
    "F": "\u064b",  # ً
    "N": "\u064c",  # ٌ
    "K": "\u064d",  # ٍ
    "~": "\u0651",  # ّ
    "o": "\u0652",  # ْ
    "=": "\u0653",  # ٓ (combining madda above e.g. H`m= -> حٰمٓ, A=l=m= -> آلٓمٓ)
    "^": "\u0654",  # ٔ (combining hamza above)
    "`": "\u0670",  # ٰ (dagger alif)
    "V": "",        # unspecified vowel marker in Perseus
}

_AR_TO_BW: dict[str, str] = {
    "\u0621": "'",
    "\u0622": "|",
    "\u0623": "A",
    "\u0624": "w",
    "\u0625": "A",
    "\u0626": "y",
    "\u0627": "A",
    "\u0671": "A",
    "\u0628": "b",
    "\u0629": "p",
    "\u062a": "t",
    "\u062b": "v",
    "\u062c": "j",
    "\u062d": "H",
    "\u062e": "x",
    "\u062f": "d",
    "\u0630": "*",
    "\u0631": "r",
    "\u0632": "z",
    "\u0633": "s",
    "\u0634": "$",
    "\u0635": "S",
    "\u0636": "D",
    "\u0637": "T",
    "\u0638": "Z",
    "\u0639": "E",
    "\u063a": "g",
    "\u0641": "f",
    "\u0642": "q",
    "\u0643": "k",
    "\u0644": "l",
    "\u0645": "m",
    "\u0646": "n",
    "\u0647": "h",
    "\u0648": "w",
    "\u0649": "Y",
    "\u064a": "y",
    "\u067e": "p",
    "\u0686": "j",
    "\u06af": "g",
}

# Academic ALA-LC / DMG-style consonant display & plain ASCII search equivalents
_BW_TO_ACADEMIC: dict[str, str] = {
    "'": "ʾ",
    "A": "ā",
    "b": "b",
    "p": "h",
    "t": "t",
    "v": "th",
    "j": "j",
    "H": "ḥ",
    "x": "kh",
    "d": "d",
    "*": "dh",
    "r": "r",
    "z": "z",
    "s": "s",
    "$": "sh",
    "S": "ṣ",
    "D": "ḍ",
    "T": "ṭ",
    "Z": "ẓ",
    "E": "ʿ",
    "3": "ʿ",
    "g": "gh",
    "f": "f",
    "q": "q",
    "k": "k",
    "l": "l",
    "m": "m",
    "n": "n",
    "h": "h",
    "w": "w",
    "Y": "ā",
    "y": "y",
}

_BW_TO_PLAIN_ASCII: dict[str, str] = {
    "'": "",
    "A": "a",
    "b": "b",
    "p": "a",
    "t": "t",
    "v": "th",
    "j": "j",
    "H": "h",
    "x": "kh",
    "d": "d",
    "*": "dh",
    "r": "r",
    "z": "z",
    "s": "s",
    "$": "sh",
    "S": "s",
    "D": "d",
    "T": "t",
    "Z": "z",
    "E": "'",
    "3": "'",
    "g": "gh",
    "f": "f",
    "q": "q",
    "k": "k",
    "l": "l",
    "m": "m",
    "n": "n",
    "h": "h",
    "w": "w",
    "Y": "a",
    "y": "y",
}


def perseus_to_arabic(text: str) -> str:
    """Convert a Perseus/Lane Buckwalter string into Unicode Arabic with tashkeel."""
    if not text or text == "*":
        return ""
    s = re.sub(r"~+", "~", _FLOATING_TANWIN_RE.sub(r"\1", text))
    # Word-final iY represents dotted ي in modern Arabic orthography (في, القاضي, كتابي)
    s = re.sub(r"iY(?=\s|$|[.,;:!?)\]])", "iy", s)
    for src, dst in _PERSEUS_MULTI:
        if src in s:
            s = s.replace(src, dst)
    out: list[str] = []
    for ch in s:
        out.append(_PERSEUS_SINGLE.get(ch, ch))
    return "".join(out)


def arabic_to_buckwalter(text: str) -> str:
    """Convert unvowelled/vowelled Arabic consonantal letters to simplified Buckwalter."""
    return "".join(_AR_TO_BW.get(ch, "") for ch in text if ch in _AR_TO_BW)


def clean_perseus_lemma(raw_orth: str) -> str:
    """Extract clean base verb/noun stem from a Lane Form I <orth> (e.g. naSarahu -> naSara)."""
    if not raw_orth:
        return ""
    token = raw_orth.strip().split()[0]
    # Strip trailing attached object pronoun (e.g. katabahu -> kataba, A$qAhu -> A$qA)
    if len(token) >= 6:
        stripped = _TRAILING_OBJ_RE.sub("", token)
        if len(stripped) >= 4:
            token = stripped
    return token


def perseus_lemma_to_latin(raw_orth: str) -> tuple[str, list[str]]:
    """Convert a vocalized Perseus headword (e.g. 'naSarahu', 'katabahu', 'gafara')
    into (academic_display, plain_ascii_search_keys).

    Example:
        'naSarahu' -> ('naṣara', ['nasara', 'na sa ra'])
        'gafara'   -> ('ghafara', ['ghafara', 'gafara', 'gha fa ra'])
    """
    s = re.sub(r"~+", "~", clean_perseus_lemma(raw_orth))
    if not s:
        return "", []

    # Normalize hamza seats BEFORE long-vowel aA -> ā so waA^a / na$aA^a become waʾa / nashaʾa
    s = s.replace("aA='", "āʾ").replace("A='", "āʾ")
    s = s.replace("A^a", "ʾa").replace("A^u", "ʾu").replace("A^i", "ʾi").replace("A^o", "ʾ")
    s = s.replace("A_i", "i").replace("A@", "a").replace("A^", "ʾ").replace("A_", "")
    s = s.replace("y^", "ʾ").replace("w^", "ʾ").replace("~^", "~ʾ").replace("^", "ʾ")
    s = s.replace("aAo", "ā").replace("aA=", "ā").replace("A=", "ā").replace("aA", "ā")
    s = s.replace("iy~", "iyy").replace("iY~", "iyy").replace("iY", "ī").replace("iy", "ī")
    s = s.replace("uw", "ū").replace("aY", "ā").replace("`", "ā")
    s = s.replace("FA", "an").replace("N", "").replace("K", "").replace("F", "")
    s = s.replace("o", "").replace("V", "a")

    acad: list[str] = []
    plain: list[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if i + 1 < len(s) and s[i + 1] == "~":
            c_acad = _BW_TO_ACADEMIC.get(ch, ch)
            c_plain = _BW_TO_PLAIN_ASCII.get(ch, ch)
            acad.append(c_acad * 2 if len(c_acad) == 1 else c_acad)
            plain.append(c_plain * 2 if len(c_plain) == 1 else c_plain)
            i += 2
            continue
        if ch in ("ā", "ī", "ū", "ʾ", "a", "i", "u"):
            acad.append(ch)
            plain.append({"ā": "a", "ī": "i", "ū": "u", "ʾ": ""}.get(ch, ch))
        else:
            acad.append(_BW_TO_ACADEMIC.get(ch, ch.lower()))
            plain.append(_BW_TO_PLAIN_ASCII.get(ch, ch.lower()))
        i += 1

    academic_str = "".join(acad).strip("ʾ")
    raw_plain = "".join(plain).lower()
    # Keep ayn-less key only if word didn't start with ʿayn, or keep explicit '3'/'a' prefix for ʿayn
    starts_with_ayn = raw_plain.startswith("'")
    plain_str = re.sub(r"[^a-z]", "", raw_plain)
    keys: list[str] = []
    if plain_str:
        if starts_with_ayn:
            # For initial ʿayn (e.g. ʿalima, ʿanā), index 'alima'/'3alima', never bare 'na' if vowel was missing
            if raw_plain[1:2] in "aeiou":
                keys.append(plain_str)
                keys.append("3" + plain_str)
            else:
                keys.append("a" + plain_str)
                keys.append("3" + plain_str)
        else:
            keys.append(plain_str)
        # Add loose consonant alternates (gh->g, kh->k, dh->z, sh->s)
        alt = (
            plain_str.replace("gh", "g")
            .replace("kh", "k")
            .replace("dh", "z")
            .replace("th", "t")
        )
        if alt != plain_str:
            keys.append(alt)
        # Add CV syllable-spaced variant ("nasara" -> "na sa ra")
        syllables = re.findall(
            r"(?:sh|kh|gh|th|dh|[bcdfghjklmnpqrstvwxyz])?[aeiou]+|[bcdfghjklmnpqrstvwxyz]+",
            plain_str,
        )
        if len(syllables) >= 2:
            spaced = " ".join(syllables)
            if spaced not in keys:
                keys.append(spaced)
    return academic_str, keys


def fallback_root_phonetic(root_ar: str) -> tuple[str, list[str]]:
    """Generate a fallback phonetic reading for roots without a vocalized Lane Form I verb."""
    bw = arabic_to_buckwalter(root_ar)
    if not bw:
        return "", []
    # Build simple C1aC2aC3a reading for 3-consonant strong roots so prefix autocomplete still works
    if len(bw) == 3 and all(c not in "AwYy|" for c in bw):
        synth = f"{bw[0]}a{bw[1]}a{bw[2]}a"
        _, keys = perseus_lemma_to_latin(synth)
        consonants = "-".join(_BW_TO_ACADEMIC.get(c, c) for c in bw)
        return consonants, keys
    consonants = "-".join(_BW_TO_ACADEMIC.get(c, c) for c in bw)
    plain = re.sub(r"[^a-z]", "", "".join(_BW_TO_PLAIN_ASCII.get(c, c) for c in bw).lower())
    return consonants, [plain] if plain else []
