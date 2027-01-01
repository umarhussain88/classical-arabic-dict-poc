"""Classical Arabic morphological root candidate generator.

Extracts ranked triliteral and quadriliteral root candidates from inflected
verbs, participles, masdars, broken plurals, and weak/geminate/hamzated forms,
filtering strictly against attested lexicon roots.
"""

from __future__ import annotations

from dataclasses import dataclass

from etl.normalize import clean_root_letters, normalize_arabic


@dataclass(frozen=True)
class RootCandidate:
    root_ar: str
    reason: str
    confidence: float


# High-frequency irregular / orthographic classical mappings
_IRREGULAR_MAP: dict[str, list[tuple[str, str]]] = {
    "الله": [("أله", "Divine Name")],
    "اللهم": [("أله", "Divine Name")],
    "صلاه": [("صلو", "orthographic و -> ا")],
    "زكاه": [("زكو", "orthographic و -> ا")],
    "حياه": [("حيي", "orthographic ي -> ا")],
    "غداه": [("غدو", "orthographic و -> ا")],
    "نجاه": [("نجو", "orthographic و -> ا")],
    "تراه": [("رأي", "dropped hamza")],
    "يري": [("رأي", "dropped hamza")],
    "يرون": [("رأي", "dropped hamza")],
    "اريت": [("رأي", "dropped hamza")],
    "ناس": [("أنس", "dropped initial hamza"), ("نوس", "alternate classical derivation")],
    "خير": [("خير", "direct")],
    "شر": [("شرر", "geminate")],
    "ماء": [("موه", "classical root of ماء"), ("مأي", "alternate")],
    "فم": [("فوه", "classical root of فم")],
    "دم": [("دمي", "biliteral/defective"), ("دمو", "alternate")],
    "يد": [("يدي", "biliteral/defective")],
    "سنه": [("سنو", "defective"), ("سنه", "direct")],
    "اب": [("أبو", "biliteral/defective")],
    "اخ": [("أخو", "biliteral/defective")],
    "ابن": [("بني", "initial alif wasla"), ("بنو", "alternate")],
    "اسم": [("سمو", "initial alif wasla")],
}

_PROCLITICS = ("", "و", "ف", "ب", "ك", "ل", "س", "وب", "وف", "ول", "وس", "فب", "فل", "فس")
_OBJ_SUFFIXES = ("", "كم", "هم", "هما", "هن", "كن", "نا", "ها", "ني", "ه", "ك")
_INFL_SUFFIXES = ("", "ون", "ين", "ان", "ات", "يه", "تم", "تن", "تما", "نا", "وا", "تا", "ت", "ن", "ا", "ه", "ي")


def guess_roots(
    surface_query: str,
    known_roots: set[str],
    norm_to_roots: dict[str, list[str]],
    prominence: dict[str, float] | None = None,
    has_lane_map: dict[str, bool] | None = None,
    limit: int = 6,
) -> list[RootCandidate]:
    """Return ranked Classical Arabic root candidates for an inflected Arabic word."""
    # Detect explicit shadda (ّ) and alif madda (آ) before normalization strips/folds them
    has_shadda = "\u0651" in surface_query
    has_madda = "\u0622" in surface_query
    cleaned = clean_root_letters(surface_query)
    if not cleaned:
        return []

    prom = prominence or {}
    has_lane_flag = has_lane_map or {}
    best: dict[str, tuple[float, str]] = {}

    def add(raw_cand: str, conf: float, reason: str) -> None:
        # Exact root letters match at full confidence; folded hamza/alif variants (باب -> بأب)
        # score lower so true hollow/weak roots (بوب) outrank accidental hamza collisions.
        if raw_cand in known_roots:
            is_alif_stub = (
                not has_lane_flag.get(raw_cand, True)
                and len(raw_cand) == 3
                and ("ا" in (raw_cand[1], raw_cand[2]))
            )
            stub_pen = -0.14 if is_alif_stub else 0.0
            p_bonus = min(prom.get(raw_cand, 0.0) / 100.0, 1.0) * 0.14
            score = conf + stub_pen + p_bonus
            prev = best.get(raw_cand)
            if prev is None or score > prev[0]:
                best[raw_cand] = (score, reason)
        if "\u0621" in raw_cand:
            with_alif_hamza = raw_cand.replace("\u0621", "\u0623")
            if with_alif_hamza in known_roots:
                p_bonus = min(prom.get(with_alif_hamza, 0.0) / 100.0, 1.0) * 0.14
                score = conf + p_bonus
                prev = best.get(with_alif_hamza)
                if prev is None or score > prev[0]:
                    best[with_alif_hamza] = (score, reason)
        norm_c = normalize_arabic(raw_cand)
        for kr in norm_to_roots.get(norm_c, ()):
            if kr == raw_cand:
                continue
            # If query omitted hamza (e.g. باب vs بأب), keep folded match below hollow/weak candidates
            folded_conf = min(conf, 0.78) if reason == "exact root" else min(conf, 0.84)
            p_bonus = min(prom.get(kr, 0.0) / 100.0, 1.0) * 0.10
            score = folded_conf + p_bonus
            why = "orthographic variant" if reason == "exact root" else reason
            prev = best.get(kr)
            if prev is None or score > prev[0]:
                best[kr] = (score, why)

    # 0. Exact root match (penalize tiny <20-prominence, 2-letter stubs, or shadda-geminate words)
    if cleaned in known_roots and not (has_shadda and len(cleaned) == 2):
        is_stub = not has_lane_flag.get(cleaned, True) and (
            len(cleaned) <= 2 or (len(cleaned) == 3 and ("ا" in (cleaned[1], cleaned[2])))
        )
        exact_base = 1.00 if (prom.get(cleaned, 0.0) >= 20.0 and not is_stub) else 0.78
        add(cleaned, exact_base, "exact root")
    elif not (has_shadda and len(cleaned) == 2):
        add(cleaned, 1.00, "exact root")

    norm_word = normalize_arabic(cleaned)

    # 0b. Explicit Alif Madda (آ -> أ + ا): قرآن -> قرأ, آمن -> أمن, آخر -> أخر
    if has_madda and "آ" in cleaned:
        idx_m = cleaned.find("آ")
        # e.g. قرآن (q + r + آ + n) -> قرأ ; آمن -> أمن ; آخر -> أخر
        before = cleaned[:idx_m]
        after = cleaned[idx_m + 1 :]
        if len(before) == 2 and after in ("ن", ""):
            add(before + "أ", 0.98, "alif madda (آ <- أا)")
        if not before and len(after) >= 2:
            norm_after = normalize_arabic(after)
            add("أ" + norm_after[:2], 0.96, "initial alif madda (آ <- أا)")
            if norm_after[1] in ("ا", "ي"):
                add("أ" + norm_after[0] + "و", 0.94, "initial alif madda defective")

    # 1. Irregular / orthographic lookup (with or without ال / proclitics)
    for stem_try in _strip_outer_affixes(norm_word):
        if stem_try in _IRREGULAR_MAP:
            for r_ar, why in _IRREGULAR_MAP[stem_try]:
                add(r_ar, 1.05, why)

    # 2. Generate stripped stems across proclitic + article + suffix combinations
    stems = _generate_stems(norm_word)
    for stem, penalty in stems:
        base_conf = max(0.45, 0.92 - penalty)
        if has_shadda and len(stem) == 2:
            add(stem + stem[1], min(1.0, base_conf + 0.06), "explicit shadda geminate (مضعّف)")
        _analyze_templatic_stem(stem, base_conf, add, has_shadda=has_shadda)

    ranked = sorted(best.items(), key=lambda kv: kv[1][0], reverse=True)[:limit]
    return [RootCandidate(root_ar=r, reason=info[1], confidence=round(min(info[0], 1.0), 3)) for r, info in ranked]


def _strip_outer_affixes(word: str) -> list[str]:
    """Strip proclitics and definite article ال / لل."""
    out: list[str] = [word]
    for p in _PROCLITICS:
        if p and word.startswith(p) and len(word) - len(p) >= 2:
            rem = word[len(p) :]
            out.append(rem)
            if rem.startswith("ال") and len(rem) >= 4:
                out.append(rem[2:])
    if word.startswith("ال") and len(word) >= 4:
        out.append(word[2:])
    if word.startswith("لل") and len(word) >= 4:
        out.append(word[2:])
    return list(dict.fromkeys(out))


def _generate_stems(word: str) -> list[tuple[str, float]]:
    """Produce candidate core stems with small affix-stripping penalties."""
    stems: dict[str, float] = {}

    def record(s: str, pen: float) -> None:
        if len(s) >= 2 and (s not in stems or pen < stems[s]):
            stems[s] = pen

    outer = _strip_outer_affixes(word)
    for idx, w in enumerate(outer):
        p_pen = 0.0 if idx == 0 else 0.03
        record(w, p_pen)
        for obj in _OBJ_SUFFIXES:
            if obj and not w.endswith(obj):
                continue
            w1 = w[: len(w) - len(obj)] if obj else w
            o_pen = p_pen + (0.03 if obj else 0.0)
            record(w1, o_pen)
            for infl in _INFL_SUFFIXES:
                if infl and w1.endswith(infl) and len(w1) - len(infl) >= 2:
                    w2 = w1[: len(w1) - len(infl)]
                    # Stripping single 'ا' leaving '...و' on a plural verb ending in 'وا' is noisy (قالوا -> قلو)
                    extra_pen = 0.07 if (infl == "ا" and w1.endswith("وا")) else 0.03
                    record(w2, o_pen + extra_pen)
    return sorted(stems.items(), key=lambda kv: kv[1])


def _analyze_templatic_stem(stem: str, conf: float, add, *, has_shadda: bool = False) -> None:
    """Apply Classical Arabic morphological templates (Forms I–X, participles, weak/geminate)."""
    n = len(stem)

    # Direct 3- or 4-letter root
    if n in (3, 4):
        add(stem, conf, "direct stem")

    # 2-letter reduced stem -> geminate (شد -> شدد), assimilated (صل -> وصل / خذ -> أخذ),
    # hollow (قل -> قول/قيل), defective (رم -> رمي/رمو)
    if n == 2:
        c1, c2 = stem[0], stem[1]
        gem_boost = 0.05 if has_shadda else -0.04
        add(c1 + c2 + c2, min(0.99, conf + gem_boost), "geminate (مضعّف)")
        add("و" + c1 + c2, conf - 0.06, "assimilated (مثال واوي)")
        add("أ" + c1 + c2, conf - 0.07, "initial hamza")
        add(c1 + "و" + c2, conf - 0.06, "hollow (أجوف واوي)")
        add(c1 + "ي" + c2, conf - 0.06, "hollow (أجوف يائي)")
        add(c1 + c2 + "ي", conf - 0.06, "defective (ناقص يائي)")
        add(c1 + c2 + "و", conf - 0.06, "defective (ناقص واوي)")
        return

    # 3-letter weak/hamzated alternations (قال -> قول/قيل, جاء -> جيأ, رمي/دعا -> رمي/دعو, سال -> سأل)
    if n == 3:
        c1, c2, c3 = stem[0], stem[1], stem[2]
        if c2 in ("ا", "ء"):
            add(c1 + "و" + c3, conf - 0.02, "hollow (أجوف واوي)")
            add(c1 + "ي" + c3, conf - 0.02, "hollow (أجوف يائي)")
            add(c1 + "أ" + c3, conf - 0.03, "medial hamza")
            if c2 == "ا":
                add(c1 + c3 + c3, conf - (0.01 if has_shadda else 0.03), "geminate participle (فاعّ)")
            if c3 == "ء":
                add(c1 + "ي" + "أ", conf - 0.01, "hollow + final hamza (جاء)")
                add(c1 + "و" + "أ", conf - 0.01, "hollow + final hamza (ساء)")
        elif c2 == "ي":
            add(c1 + "و" + c3, conf - 0.03, "hollow iʿlāl (فِعل <- و)")
        if c3 in ("ا", "ي", "ء"):
            add(c1 + c2 + "ي", conf - 0.02, "defective (ناقص يائي)")
            add(c1 + c2 + "و", conf - 0.02, "defective (ناقص واوي)")
            add(c1 + c2 + "أ", conf - 0.03, "final hamza")
        # Imperfective / mīm-noun of 2-letter weak/geminate (يشد -> شدد, محل -> حلل, مفت -> فتي)
        if c1 in ("ي", "ت", "ن", "ا", "م"):
            _analyze_templatic_stem(stem[1:], conf - 0.05, add, has_shadda=has_shadda)

    # Form X: استـ / يستـ / تستـ / نستـ / مستـ
    for pref in ("است", "يست", "تست", "نست", "مست"):
        if stem.startswith(pref) and n - len(pref) >= 2:
            rem = stem[len(pref) :]
            # استغفار -> غفار -> غفر ; استقام -> قام -> قوم ; استعد -> عد -> عدد
            if len(rem) == 4 and rem[2] == "ا":
                add(rem[0] + rem[1] + rem[3], conf, "Form X masdar (استفعال)")
            if len(rem) == 3 and rem[1] == "ا":
                add(rem[0] + "و" + rem[2], conf, "Form X hollow (استقام)")
                add(rem[0] + "ي" + rem[2], conf, "Form X hollow")
            _analyze_templatic_stem(rem, conf - 0.01, add, has_shadda=has_shadda)

    # Form VII: انـ / ينـ / تنـ / منـ
    for pref in ("ان", "ين", "تن", "من"):
        if stem.startswith(pref) and n - len(pref) >= 3:
            rem = stem[len(pref) :]
            if len(rem) == 4 and rem[2] == "ا":
                add(rem[0] + rem[1] + rem[3], conf - 0.01, "Form VII masdar (انفعال)")
            _analyze_templatic_stem(rem, conf - 0.03, add, has_shadda=has_shadda)

    # Form V / VI: تـ / يتـ / تتـ / نتـ / متـ
    for pref in ("يت", "تت", "نت", "مت", "ت"):
        if stem.startswith(pref) and n - len(pref) >= 3:
            rem = stem[len(pref) :]
            # تكاتب / متكاتب -> كاتب -> كتب
            if len(rem) == 4 and rem[1] == "ا":
                add(rem[0] + rem[2] + rem[3], conf - 0.01, "Form VI (تفاعل)")
            # تفعيل -> فعيل -> فعل (تفسير -> فسر)
            if len(rem) == 4 and rem[2] == "ي":
                add(rem[0] + rem[1] + rem[3], conf - 0.01, "Form II masdar (تفعيل)")
            _analyze_templatic_stem(rem, conf - 0.03, add, has_shadda=has_shadda)

    # Form VIII assimilated & standard: افتعل / يفتعل / مفتعل / افتعال
    for pref in ("ا", "ي", "ت", "ن", "م"):
        if not stem.startswith(pref) or n - len(pref) < 3:
            continue
        rem = stem[1:]
        # اتّقى / اتّصل / اتّخذ -> تقي / تصل / تخذ -> وقي / وصل / أخذ
        if rem.startswith("ت") and len(rem) >= 2:
            tail = rem[1:]
            if len(tail) == 3 and tail[1] == "ا":  # اتّخاذ / اتّصال
                tail = tail[0] + tail[2]
            if len(tail) == 2:
                add("و" + tail, conf - 0.01, "Form VIII assimilated (اتّعل <- و)")
                add("أ" + tail, conf - 0.02, "Form VIII hamzated (اتّخذ <- أ)")
        # اصطبر -> صبر, اضطرب -> ضرب, ازدجر -> زجر
        if rem.startswith(("صط", "ضط")) and len(rem) >= 3:
            c1 = rem[0]
            rest = rem[2:]
            if len(rest) == 3 and rest[1] == "ا":
                rest = rest[0] + rest[2]
            _analyze_templatic_stem(c1 + rest, conf - 0.01, add, has_shadda=has_shadda)
        if rem.startswith("زد") and len(rem) >= 3:
            rest = rem[2:]
            if len(rest) == 3 and rest[1] == "ا":
                rest = rest[0] + rest[2]
            _analyze_templatic_stem("ز" + rest, conf - 0.01, add, has_shadda=has_shadda)
        # Standard Form VIII: C1 + ت + C2 + (ا) + C3 (اكتتب, اكتتاب, مجتهد, يفتخر)
        if len(rem) == 4 and rem[1] == "ت":
            _analyze_templatic_stem(rem[0] + rem[2] + rem[3], conf - 0.01, add, has_shadda=has_shadda)
        if len(rem) == 5 and rem[1] == "ت" and rem[3] == "ا":
            add(rem[0] + rem[2] + rem[4], conf - 0.01, "Form VIII masdar (افتعال)")

    # 4-letter templatic patterns
    if n == 4:
        # فاعل (كاتب -> كتب, قائل -> قول/قيل)
        if stem[1] == "ا":
            c1, c2, c3 = stem[0], stem[2], stem[3]
            add(c1 + c2 + c3, conf - 0.01, "active participle / Form III (فاعل)")
            if c2 == "ء":
                add(c1 + "و" + c3, conf - 0.01, "hollow participle (قائل)")
                add(c1 + "ي" + c3, conf - 0.01, "hollow participle (بائع)")
        # فيعل / فوعل (صيدن -> صدن, جوهر -> جهر, كوثر -> كثر)
        if stem[1] in ("ي", "و"):
            add(stem[0] + stem[2] + stem[3], conf - 0.03, "augmented pattern (فيعل/فوعل)")
        # فعال / فعول / فعيل + defective ibdāl ـاء (دعاء -> دعو, بناء -> بني, حساء -> حسو, ضراء -> ضرو/ضري)
        if stem[2] in ("ا", "و", "ي"):
            add(stem[0] + stem[1] + stem[3], conf - 0.02, "nominal pattern (فعال/فعول/فعيل)")
            if stem[2] == "ا" and stem[3] == "ء":
                add(stem[0] + stem[1] + "و", conf - 0.01, "defective masdar (فعال <- و)")
                add(stem[0] + stem[1] + "ي", conf - 0.01, "defective masdar (فعال <- ي)")
                add(stem[0] + stem[1] + "أ", conf - 0.02, "final hamza")
        # مُضَارّ / مُذَارّ -> مضار / مذار -> ضرر / ذرر
        if stem[0] == "م" and stem[2] == "ا":
            add(stem[1] + stem[3] + stem[3], conf - 0.01, "geminate participle (مُفَاعّ)")
        # أفعل ناقص (أعطى / أشقاه -> اشقا -> شقو/شقي)
        if stem[0] == "ا" and stem[3] in ("ا", "ي", "ء"):
            boost = 0.02 if stem[3] in ("ا", "ي") else -0.01
            add(stem[1] + stem[2] + "و", conf + boost, "Form IV defective (أفعل <- و)")
            add(stem[1] + stem[2] + "ي", conf + boost, "Form IV defective (أفعل <- ي)")
        # Reduplicated R. Q. 1 cognate (طبطب -> طبب, زلزل -> زلل)
        if stem[0] == stem[2] and stem[1] == stem[3]:
            add(stem[0] + stem[1] + stem[1], conf - 0.03, "reduplicated geminate (R. Q.)")
        # أفعل / يفعل / تفعل / نفعل / مفعل (يكتب -> كتب, مؤمن -> أمن, مكتب -> كتب, مقام -> قوم)
        if stem[0] in ("ا", "ي", "ت", "ن", "م"):
            if stem[0] == "م" and stem[1] == "ء":
                add("أ" + stem[2] + stem[3], conf, "Form IV participle (مُفْعِل <- أ)")
            _analyze_templatic_stem(stem[1:], conf - 0.02, add, has_shadda=has_shadda)

    # 5-letter templatic patterns
    if n == 5:
        # مفعول (مكتوب -> كتب, منصور -> نصر)
        if stem[0] == "م" and stem[3] == "و":
            add(stem[1] + stem[2] + stem[4], conf, "passive participle (مفعول)")
        # مفعال / مفعيل + assimilated ميثاق -> وثق / ميزان -> وزن
        if stem[0] == "م" and stem[3] in ("ا", "ي"):
            if stem[1] == "ي":
                add("و" + stem[2] + stem[4], conf, "instrumental/masdar (ميثاق <- و)")
            add(stem[1] + stem[2] + stem[4], conf - 0.01, "pattern (مفعال/مفعيل)")
        # مفاعل (مكاتب / مقاتل / مساجد -> كتب / قتل / سجد)
        if stem[0] == "م" and stem[2] == "ا":
            add(stem[1] + stem[3] + stem[4], conf - 0.01, "Form III participle / plural (مفاعل)")
        # أفعال / إفعال (إسلام -> سلم, أقلام -> قلم)
        if stem[0] == "ا" and stem[3] == "ا":
            add(stem[1] + stem[2] + stem[4], conf - 0.01, "Form IV masdar / plural (أفعال)")
        # فواعل / فعائل (كتائب -> كتب, رسائل -> رسل, فوارس -> فرس)
        if stem[1] == "و" and stem[2] == "ا":
            add(stem[0] + stem[3] + stem[4], conf - 0.02, "broken plural (فواعل)")
        if stem[2] == "ا" and stem[3] == "ء":
            add(stem[0] + stem[1] + stem[4], conf - 0.02, "broken plural (فعائل)")
        # فعلان (رحمان / غفران -> رحم / غفر)
        if stem.endswith("ان"):
            add(stem[:3], conf - 0.02, "masdar/adjective (فعلان)")
        # Quadriliteral nominals & plurals (صمالخ / دفاتر -> صملخ / دفتر; زلزال -> زلل; فأفاء -> فأفأ)
        if stem[2] in ("ا", "و", "ي"):
            add(stem[:2] + stem[3:], conf - 0.02, "quadriliteral pattern (فعالِل)")
        if stem[3] in ("ا", "و", "ي"):
            q4 = stem[:3] + ("أ" if stem[4] == "ء" else stem[4])
            add(q4, conf - 0.01, "quadriliteral pattern (فعليل/فعلول)")
            if q4[0] == q4[2] and q4[1] == q4[3]:
                add(q4[0] + q4[1] + q4[1], conf - 0.01, "reduplicated masdar (فعلال <- فعل)")
            elif q4[0] == q4[2] and q4[1] == "ا" and q4[3] == "أ":
                add(q4[0] + "أ" + q4[0] + "أ", conf - 0.01, "reduplicated hamza masdar (فأفاء <- فأفأ)")
        # Derived quadriliteral verbs & participles (تدحرج -> دحرج, مهندس -> هندس, اطمأن -> طمأن, اكفهر -> كفهر)
        if stem[0] in ("ا", "ي", "ت", "ن", "م"):
            _analyze_templatic_stem(stem[1:], conf - 0.02, add, has_shadda=has_shadda)

    # 6-letter templatic patterns
    if n == 6:
        # مفاعيل (مفاتيح -> فتح, مصابيح -> صبح, مساكين -> سكن)
        if stem[0] == "م" and stem[2] == "ا" and stem[4] == "ي":
            add(stem[1] + stem[3] + stem[5], conf, "broken plural (مفاعيل)")
        # أفاعيل (أحاديث -> حدث, أباطيل -> بطل)
        if stem[0] == "ا" and stem[2] == "ا" and stem[4] == "ي":
            add(stem[1] + stem[3] + stem[5], conf, "broken plural (أفاعيل)")
