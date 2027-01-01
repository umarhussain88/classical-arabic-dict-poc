/**
 * Zero-server Client-Side Classical Arabic Search & Morphological Stemmer.
 * Powers 100% static deployments (GitHub Pages / Cloudflare Pages) in <1ms per keystroke.
 */
window.MujamStaticClient = (() => {
  "use strict";

  const TASHKEEL_RE = /[\u0610-\u061A\u0640\u064B-\u065F\u0670\u06D6-\u06ED]/g;
  const NON_AR_RE = /[^\u0621-\u063A\u0641-\u064A\u0671\u067E\u0686\u06AF]/g;
  const ARABIC_CHAR_RE = /[\u0600-\u06FF]/;
  const CONSONANTS_ONLY_RE = /^[bcdfghjklmnpqrstvwxyz*$'|&{}]+$/i;

  const EN_STOPWORDS = new Set([
    "the", "and", "for", "with", "from", "that", "this", "his", "her", "him",
    "its", "was", "were", "are", "has", "had", "not", "but", "one", "upon",
    "into", "out", "off", "over", "under", "than", "also", "became", "thing",
  ]);

  const VICTORIAN_SYNONYMS = {
    aided: ["help", "helped", "support", "assist"],
    assisted: ["help", "helped", "aid", "support"],
    succoured: ["help", "rescued", "saved"],
    pardoned: ["forgive", "forgave", "forgiveness"],
    forgave: ["forgive", "forgiveness", "pardon"],
    prescribed: ["ordain", "command", "decree", "obligatory"],
    ordained: ["decree", "command", "prescribe"],
    said: ["say", "speak", "tell"],
    spoke: ["say", "speak", "tell"],
    uttered: ["say", "speak", "spoke"],
    slaughtered: ["kill", "sacrifice"],
    slew: ["kill", "killed", "slay"],
    smote: ["strike", "hit", "beat"],
    struck: ["hit", "beat", "strike"],
    went: ["go", "walk", "depart"],
    journeyed: ["travel", "trip"],
    abode: ["live", "dwell", "stay", "home"],
    dwelt: ["live", "stay", "reside"],
    comprehended: ["understand", "know"],
    knew: ["know", "knowledge", "science", "learn"],
    wrote: ["write", "writing", "book"],
    beheld: ["see", "look", "watch"],
    looked: ["look", "see", "gaze", "consider"],
    descended: ["reveal", "send down", "come down", "alighted"],
    supplicated: ["pray", "prayer", "dua", "call"],
    worshipped: ["worship", "serve", "obey"],
  };

  function expandGlossWords(glossText) {
    const words = new Set();
    const toks = String(glossText || "").toLowerCase().match(/[a-z]{3,}/g) || [];
    for (const tok of toks) {
      words.add(tok);
      const syns = VICTORIAN_SYNONYMS[tok];
      if (syns) {
        for (const syn of syns) {
          for (const sub of syn.split(/\s+/)) {
            if (sub.length >= 3) words.add(sub);
          }
        }
      }
    }
    return words;
  }

  const IRREGULAR_MAP = {
    "الله": [["أله", "Divine Name"]],
    "اللهم": [["أله", "Divine Name"]],
    "صلاه": [["صلو", "orthographic و -> ا"]],
    "زكاه": [["زكو", "orthographic و -> ا"]],
    "حياه": [["حيي", "orthographic ي -> ا"]],
    "غداه": [["غدو", "orthographic و -> ا"]],
    "نجاه": [["نجو", "orthographic و -> ا"]],
    "تراه": [["رأي", "dropped hamza"]],
    "يري": [["رأي", "dropped hamza"]],
    "يرون": [["رأي", "dropped hamza"]],
    "اريت": [["رأي", "dropped hamza"]],
    "ناس": [["أنس", "dropped initial hamza"], ["نوس", "alternate classical derivation"]],
    "خير": [["خير", "direct"]],
    "شر": [["شرر", "geminate"]],
    "ماء": [["موه", "classical root of ماء"], ["مأي", "alternate"]],
    "فم": [["فوه", "classical root of فم"]],
    "دم": [["دمي", "biliteral/defective"], ["دمو", "alternate"]],
    "يد": [["يدي", "biliteral/defective"]],
    "سنه": [["سنو", "defective"], ["سنه", "direct"]],
    "اب": [["أبو", "biliteral/defective"]],
    "اخ": [["أخو", "biliteral/defective"]],
    "ابن": [["بني", "initial alif wasla"], ["بنو", "alternate"]],
    "اسم": [["سمو", "initial alif wasla"]],
  };

  const PROCLITICS = ["", "و", "ف", "ب", "ك", "ل", "س", "وب", "وف", "ول", "وس", "فب", "فل", "فس"];
  const OBJ_SUFFIXES = ["", "كم", "هم", "هما", "هن", "كن", "نا", "ها", "ني", "ه", "ك"];
  const INFL_SUFFIXES = ["", "ون", "ين", "ان", "ات", "يه", "تم", "تن", "تما", "نا", "وا", "تا", "ت", "ن", "ا", "ه", "ي"];

  let docs = null;
  let byRoot = new Map();
  let byBw = new Map();
  let normToRoots = new Map();
  let loadPromise = null;

  function stripTashkeel(s) {
    return String(s || "").replace(TASHKEEL_RE, "");
  }

  function normalizeArabic(s) {
    return stripTashkeel(s)
      .replace(/[\u0622\u0623\u0625\u0671]/g, "\u0627")
      .replace(/\u0649/g, "\u064a")
      .replace(/\u0629/g, "\u0647")
      .replace(/[\u0624\u0626]/g, "\u0621");
  }

  function cleanRootLetters(s) {
    return stripTashkeel(s).replace(NON_AR_RE, "");
  }

  async function tryInit() {
    if (docs) return true;
    if (loadPromise) return loadPromise;
    loadPromise = (async () => {
      try {
        const resp = await fetch("./data/search_index_slim.json");
        if (!resp.ok) return false;
        const raw = await resp.json();
        raw.sort((a, b) => b.p - a.p);
        docs = raw.map((d) => {
          const pCompacts = [];
          (d.pk || []).forEach((pk) => {
            const c = pk.toLowerCase().replace(/[^a-z]/g, "");
            if (c && !pCompacts.includes(c)) pCompacts.push(c);
          });
          const primaryEn = new Set((d.ek || []).slice(0, 18));
          for (const w of expandGlossWords(d.g || "")) primaryEn.add(w);
          const firstSeven = ((d.g || "").match(/[a-zA-Z]+/g) || []).slice(0, 7).join(" ");
          const headGlossEn = expandGlossWords(firstSeven);
          const allEn = new Set([...(d.ek || []), ...primaryEn]);

          const hydrated = {
            id: d.i,
            root_ar: d.r,
            root_spaced: Array.from(d.r).join("-"),
            root_norm: d.n,
            root_bw: d.b,
            lemma_ar: d.la,
            lemma_latin: d.ll,
            primary_gloss: d.g,
            forms: d.f || [],
            has_lane: Boolean(d.s[0]),
            has_lisan: Boolean(d.s[1]),
            has_taj: Boolean(d.s[2]),
            lane_page: (d.pg && d.pg[0]) || "",
            lisan_page: (d.pg && d.pg[1]) || "",
            taj_page: (d.pg && d.pg[2]) || "",
            prominence_score: d.p,
            _pCompacts: pCompacts,
            _headGlossEn: headGlossEn,
            _primaryEn: primaryEn,
            _allEn: allEn,
            _bwLower: (d.b || "").toLowerCase(),
            _hasRealLemma: Boolean(d.s[0] && d.la !== d.r),
          };
          byRoot.set(d.r, hydrated);
          if (d.b && !byBw.has(d.b)) byBw.set(d.b, hydrated);
          if (!normToRoots.has(d.n)) normToRoots.set(d.n, []);
          normToRoots.get(d.n).push(d.r);
          return hydrated;
        });
        return true;
      } catch (_) {
        return false;
      }
    })();
    return loadPromise;
  }

  function stripOuterAffixes(word) {
    const out = [word];
    for (const p of PROCLITICS) {
      if (p && word.startsWith(p) && word.length - p.length >= 2) {
        const rem = word.slice(p.length);
        if (!out.includes(rem)) out.push(rem);
        if (rem.startsWith("ال") && rem.length >= 4 && !out.includes(rem.slice(2))) {
          out.push(rem.slice(2));
        }
      }
    }
    if ((word.startsWith("ال") || word.startsWith("لل")) && word.length >= 4) {
      const s = word.slice(2);
      if (!out.includes(s)) out.push(s);
    }
    return out;
  }

  function generateStems(word) {
    const stems = new Map();
    const record = (s, pen) => {
      if (s.length >= 2 && (!stems.has(s) || pen < stems.get(s))) {
        stems.set(s, pen);
      }
    };
    const outer = stripOuterAffixes(word);
    outer.forEach((w, idx) => {
      const pPen = idx === 0 ? 0 : 0.03;
      record(w, pPen);
      for (const obj of OBJ_SUFFIXES) {
        if (obj && !w.endsWith(obj)) continue;
        const w1 = obj ? w.slice(0, -obj.length) : w;
        const oPen = pPen + (obj ? 0.03 : 0);
        record(w1, oPen);
        for (const infl of INFL_SUFFIXES) {
          if (infl && w1.endsWith(infl) && w1.length - infl.length >= 2) {
            const w2 = w1.slice(0, -infl.length);
            const extra = infl === "ا" && w1.endsWith("وا") ? 0.07 : 0.03;
            record(w2, oPen + extra);
          }
        }
      }
    });
    return [...stems.entries()].sort((a, b) => a[1] - b[1]);
  }

  function analyzeTemplaticStem(stem, conf, add, hasShadda = false) {
    const n = stem.length;
    if (n === 3 || n === 4) add(stem, conf, "direct stem");

    if (n === 2) {
      const [c1, c2] = [stem[0], stem[1]];
      const gemBoost = hasShadda ? 0.05 : -0.04;
      add(c1 + c2 + c2, Math.min(0.99, conf + gemBoost), "geminate (مضعّف)");
      add("و" + c1 + c2, conf - 0.06, "assimilated (مثال واوي)");
      add("أ" + c1 + c2, conf - 0.07, "initial hamza");
      add(c1 + "و" + c2, conf - 0.06, "hollow (أجوف واوي)");
      add(c1 + "ي" + c2, conf - 0.06, "hollow (أجوف يائي)");
      add(c1 + c2 + "ي", conf - 0.06, "defective (ناقص يائي)");
      add(c1 + c2 + "و", conf - 0.06, "defective (ناقص واوي)");
      return;
    }

    if (n === 3) {
      const [c1, c2, c3] = [stem[0], stem[1], stem[2]];
      if (c2 === "ا" || c2 === "ء") {
        add(c1 + "و" + c3, conf - 0.02, "hollow (أجوف واوي)");
        add(c1 + "ي" + c3, conf - 0.02, "hollow (أجوف يائي)");
        add(c1 + "أ" + c3, conf - 0.03, "medial hamza");
        if (c2 === "ا") {
          add(c1 + c3 + c3, conf - (hasShadda ? 0.01 : 0.03), "geminate participle (فاعّ)");
        }
        if (c3 === "ء") {
          add(c1 + "ي" + "أ", conf - 0.01, "hollow + final hamza");
          add(c1 + "و" + "أ", conf - 0.01, "hollow + final hamza");
        }
      } else if (c2 === "ي") {
        add(c1 + "و" + c3, conf - 0.03, "hollow iʿlāl (فِعل <- و)");
      }
      if (c3 === "ا" || c3 === "ي" || c3 === "ء") {
        add(c1 + c2 + "ي", conf - 0.02, "defective (ناقص يائي)");
        add(c1 + c2 + "و", conf - 0.02, "defective (ناقص واوي)");
        add(c1 + c2 + "أ", conf - 0.03, "final hamza");
      }
      if ("يتنام".includes(c1)) analyzeTemplaticStem(stem.slice(1), conf - 0.05, add, hasShadda);
    }

    for (const pref of ["است", "يست", "تست", "نست", "مست"]) {
      if (stem.startsWith(pref) && n - pref.length >= 2) {
        const rem = stem.slice(pref.length);
        if (rem.length === 4 && rem[2] === "ا") add(rem[0] + rem[1] + rem[3], conf, "Form X masdar");
        if (rem.length === 3 && rem[1] === "ا") {
          add(rem[0] + "و" + rem[2], conf, "Form X hollow");
          add(rem[0] + "ي" + rem[2], conf, "Form X hollow");
        }
        analyzeTemplaticStem(rem, conf - 0.01, add, hasShadda);
      }
    }

    for (const pref of ["ان", "ين", "تن", "من"]) {
      if (stem.startsWith(pref) && n - pref.length >= 3) {
        const rem = stem.slice(pref.length);
        if (rem.length === 4 && rem[2] === "ا") add(rem[0] + rem[1] + rem[3], conf - 0.01, "Form VII masdar");
        analyzeTemplaticStem(rem, conf - 0.03, add, hasShadda);
      }
    }

    for (const pref of ["يت", "تت", "نت", "مت", "ت"]) {
      if (stem.startsWith(pref) && n - pref.length >= 3) {
        const rem = stem.slice(pref.length);
        if (rem.length === 4 && rem[1] === "ا") add(rem[0] + rem[2] + rem[3], conf - 0.01, "Form VI");
        if (rem.length === 4 && rem[2] === "ي") add(rem[0] + rem[1] + rem[3], conf - 0.01, "Form II masdar");
        analyzeTemplaticStem(rem, conf - 0.03, add, hasShadda);
      }
    }

    for (const pref of ["ا", "ي", "ت", "ن", "م"]) {
      if (!stem.startsWith(pref) || n - 1 < 3) continue;
      const rem = stem.slice(1);
      if (rem.startsWith("ت") && rem.length >= 2) {
        let tail = rem.slice(1);
        if (tail.length === 3 && tail[1] === "ا") tail = tail[0] + tail[2];
        if (tail.length === 2) {
          add("و" + tail, conf - 0.01, "Form VIII assimilated");
          add("أ" + tail, conf - 0.02, "Form VIII hamzated");
        }
      }
      if ((rem.startsWith("صط") || rem.startsWith("ضط")) && rem.length >= 3) {
        let rest = rem.slice(2);
        if (rest.length === 3 && rest[1] === "ا") rest = rest[0] + rest[2];
        analyzeTemplaticStem(rem[0] + rest, conf - 0.01, add, hasShadda);
      }
      if (rem.startsWith("زد") && rem.length >= 3) {
        let rest = rem.slice(2);
        if (rest.length === 3 && rest[1] === "ا") rest = rest[0] + rest[2];
        analyzeTemplaticStem("ز" + rest, conf - 0.01, add, hasShadda);
      }
      if (rem.length === 4 && rem[1] === "ت") analyzeTemplaticStem(rem[0] + rem[2] + rem[3], conf - 0.01, add, hasShadda);
      if (rem.length === 5 && rem[1] === "ت" && rem[3] === "ا") {
        add(rem[0] + rem[2] + rem[4], conf - 0.01, "Form VIII masdar");
      }
    }

    if (n === 4) {
      if (stem[1] === "ا") {
        add(stem[0] + stem[2] + stem[3], conf - 0.01, "active participle / Form III");
        if (stem[2] === "ء") {
          add(stem[0] + "و" + stem[3], conf - 0.01, "hollow participle");
          add(stem[0] + "ي" + stem[3], conf - 0.01, "hollow participle");
        }
      }
      if ("يو".includes(stem[1])) add(stem[0] + stem[2] + stem[3], conf - 0.03, "augmented pattern (فيعل/فوعل)");
      if ("اوي".includes(stem[2])) {
        add(stem[0] + stem[1] + stem[3], conf - 0.02, "nominal pattern");
        if (stem[2] === "ا" && stem[3] === "ء") {
          add(stem[0] + stem[1] + "و", conf - 0.01, "defective masdar (فعال <- و)");
          add(stem[0] + stem[1] + "ي", conf - 0.01, "defective masdar (فعال <- ي)");
          add(stem[0] + stem[1] + "أ", conf - 0.02, "final hamza");
        }
      }
      if (stem[0] === "م" && stem[2] === "ا") add(stem[1] + stem[3] + stem[3], conf - 0.01, "geminate participle");
      if (stem[0] === "ا" && "ايء".includes(stem[3])) {
        const boost = "اي".includes(stem[3]) ? 0.02 : -0.01;
        add(stem[1] + stem[2] + "و", conf + boost, "Form IV defective");
        add(stem[1] + stem[2] + "ي", conf + boost, "Form IV defective");
      }
      if (stem[0] === stem[2] && stem[1] === stem[3]) {
        add(stem[0] + stem[1] + stem[1], conf - 0.03, "reduplicated geminate (R. Q.)");
      }
      if ("ايتنم".includes(stem[0])) {
        if (stem[0] === "م" && stem[1] === "ء") add("أ" + stem[2] + stem[3], conf, "Form IV participle (مُفْعِل <- أ)");
        analyzeTemplaticStem(stem.slice(1), conf - 0.02, add, hasShadda);
      }
    }

    if (n === 5) {
      if (stem[0] === "م" && stem[3] === "و") add(stem[1] + stem[2] + stem[4], conf, "passive participle");
      if (stem[0] === "م" && "اي".includes(stem[3])) {
        if (stem[1] === "ي") add("و" + stem[2] + stem[4], conf, "instrumental (ميثاق <- و)");
        add(stem[1] + stem[2] + stem[4], conf - 0.01, "pattern (مفعال)");
      }
      if (stem[0] === "م" && stem[2] === "ا") add(stem[1] + stem[3] + stem[4], conf - 0.01, "Form III / plural");
      if (stem[0] === "ا" && stem[3] === "ا") add(stem[1] + stem[2] + stem[4], conf - 0.01, "Form IV / plural");
      if (stem[1] === "و" && stem[2] === "ا") add(stem[0] + stem[3] + stem[4], conf - 0.02, "broken plural");
      if (stem[2] === "ا" && stem[3] === "ء") add(stem[0] + stem[1] + stem[4], conf - 0.02, "broken plural");
      if (stem.endsWith("ان")) add(stem.slice(0, 3), conf - 0.02, "masdar (فعلان)");
      if ("اوي".includes(stem[2])) add(stem.slice(0, 2) + stem.slice(3), conf - 0.02, "quadriliteral pattern");
      if ("اوي".includes(stem[3])) {
        const q4 = stem.slice(0, 3) + (stem[4] === "ء" ? "أ" : stem[4]);
        add(q4, conf - 0.01, "quadriliteral pattern");
        if (q4[0] === q4[2] && q4[1] === q4[3]) {
          add(q4[0] + q4[1] + q4[1], conf - 0.01, "reduplicated masdar");
        } else if (q4[0] === q4[2] && q4[1] === "ا" && q4[3] === "أ") {
          add(q4[0] + "أ" + q4[0] + "أ", conf - 0.01, "reduplicated hamza masdar");
        }
      }
      if ("ايتنم".includes(stem[0])) analyzeTemplaticStem(stem.slice(1), conf - 0.02, add, hasShadda);
    }

    if (n === 6) {
      if ((stem[0] === "م" || stem[0] === "ا") && stem[2] === "ا" && stem[4] === "ي") {
        add(stem[1] + stem[3] + stem[5], conf, "broken plural (مفاعيل)");
      }
    }
  }

  function guessRoots(surfaceQuery, limit = 6) {
    const hasShadda = String(surfaceQuery || "").includes("\u0651");
    const hasMadda = String(surfaceQuery || "").includes("\u0622");
    const cleaned = cleanRootLetters(surfaceQuery);
    if (!cleaned) return [];

    const best = new Map();
    const add = (rawCand, conf, reason) => {
      if (byRoot.has(rawCand)) {
        const doc = byRoot.get(rawCand);
        const isAlifStub =
          doc && !doc.has_lane && rawCand.length === 3 && (rawCand[1] === "ا" || rawCand[2] === "ا");
        const stubPen = isAlifStub ? -0.14 : 0;
        const pBonus = Math.min((doc ? doc.prominence_score : 0) / 100, 1) * 0.14;
        const sc = conf + stubPen + pBonus;
        if (!best.has(rawCand) || sc > best.get(rawCand).sc) best.set(rawCand, { sc, reason });
      }
      if (rawCand.includes("\u0621")) {
        const withAlifHamza = rawCand.replace(/\u0621/g, "\u0623");
        if (byRoot.has(withAlifHamza)) {
          const doc = byRoot.get(withAlifHamza);
          const pBonus = Math.min((doc ? doc.prominence_score : 0) / 100, 1) * 0.14;
          const sc = conf + pBonus;
          if (!best.has(withAlifHamza) || sc > best.get(withAlifHamza).sc) {
            best.set(withAlifHamza, { sc, reason });
          }
        }
      }
      const nc = normalizeArabic(rawCand);
      for (const kr of normToRoots.get(nc) || []) {
        if (kr === rawCand) continue;
        const foldedConf = reason === "exact root" ? Math.min(conf, 0.78) : Math.min(conf, 0.84);
        const doc = byRoot.get(kr);
        const pBonus = Math.min((doc ? doc.prominence_score : 0) / 100, 1) * 0.1;
        const sc = foldedConf + pBonus;
        const why = reason === "exact root" ? "orthographic variant" : reason;
        if (!best.has(kr) || sc > best.get(kr).sc) best.set(kr, { sc, reason: why });
      }
    };

    if (byRoot.has(cleaned) && !(hasShadda && cleaned.length === 2)) {
      const doc = byRoot.get(cleaned);
      const p = doc.prominence_score || 0;
      const isStub =
        !doc.has_lane &&
        (cleaned.length <= 2 || (cleaned.length === 3 && (cleaned[1] === "ا" || cleaned[2] === "ا")));
      add(cleaned, p >= 20 && !isStub ? 1.0 : 0.78, "exact root");
    } else if (!(hasShadda && cleaned.length === 2)) {
      add(cleaned, 1.0, "exact root");
    }
    const normWord = normalizeArabic(cleaned);

    if (hasMadda && cleaned.includes("آ")) {
      const idxM = cleaned.indexOf("آ");
      const before = cleaned.slice(0, idxM);
      const after = cleaned.slice(idxM + 1);
      if (before.length === 2 && (after === "ن" || after === "")) add(before + "أ", 0.98, "alif madda");
      if (!before && after.length >= 2) {
        const normAfter = normalizeArabic(after);
        add("أ" + normAfter.slice(0, 2), 0.96, "initial alif madda");
        if ("اي".includes(normAfter[1])) add("أ" + normAfter[0] + "و", 0.94, "initial alif madda defective");
      }
    }

    for (const st of stripOuterAffixes(normWord)) {
      if (IRREGULAR_MAP[st]) {
        for (const [rAr, why] of IRREGULAR_MAP[st]) add(rAr, 1.05, why);
      }
    }

    for (const [stem, pen] of generateStems(normWord)) {
      const baseConf = Math.max(0.45, 0.92 - pen);
      if (hasShadda && stem.length === 2) add(stem + stem[1], Math.min(1, baseConf + 0.06), "geminate (مضعّف)");
      analyzeTemplaticStem(stem, baseConf, add, hasShadda);
    }

    return [...best.entries()]
      .sort((a, b) => b[1].sc - a[1].sc)
      .slice(0, limit)
      .map(([root_ar, info]) => ({
        root_ar,
        reason: info.reason,
        confidence: Math.min(1, Number(info.sc.toFixed(3))),
      }));
  }

  function withinOneEdit(a, b) {
    const la = a.length, lb = b.length;
    if (Math.abs(la - lb) > 1) return false;
    if (la === lb) {
      const diffs = [];
      for (let i = 0; i < la; i++) if (a[i] !== b[i]) diffs.push(i);
      if (diffs.length <= 1) return true;
      if (diffs.length === 2 && diffs[1] === diffs[0] + 1) {
        const i = diffs[0];
        return a[i] === b[i + 1] && a[i + 1] === b[i];
      }
      return false;
    }
    const [sh, lg] = la < lb ? [a, b] : [b, a];
    let i = 0, j = 0, ed = 0;
    while (i < sh.length && j < lg.length) {
      if (sh[i] === lg[j]) { i++; j++; }
      else { if (++ed > 1) return false; j++; }
    }
    return true;
  }

  function latinWaznCandidates(compact) {
    if (compact.length < 5) return [];
    const out = [];
    const seen = new Set();

    const push = (stem, label) => {
      if (stem.length >= 3 && !seen.has(stem)) {
        seen.add(stem);
        out.push([stem, label]);
      }
      const cons = stem.replace(/[aeiou]/g, "");
      if (cons.length >= 3 && !seen.has(cons)) {
        seen.add(cons);
        out.push([cons, label]);
      }
    };

    const formXPrefs = [
      ["musta", "wazn مُسْتَفْعِل"],
      ["must", "wazn مُسْتَفْعِل"],
      ["yast", "wazn يَسْتَفْعِل"],
      ["tast", "wazn تَسْتَفْعِل"],
      ["nast", "wazn نَسْتَفْعِل"],
      ["ista", "wazn اسْتَفْعَلَ"],
      ["ist", "wazn اسْتَفْعَلَ"],
    ];
    for (const [pref, lbl] of formXPrefs) {
      if (compact.startsWith(pref) && compact.length - pref.length >= 3) {
        const rem = compact.slice(pref.length);
        push(rem, lbl);
        if (rem.startsWith("a") && rem.length >= 4) push(rem.slice(1), lbl);
      }
    }

    const otherPrefs = [
      ["muta", "wazn مُتَفَعِّل"],
      ["yata", "wazn يَتَفَعَّلُ"],
      ["in", "wazn انْفَعَلَ"],
      ["if", "wazn افْتَعَلَ"],
      ["ta", "wazn تَفَعَّلَ / تَفَاعَلَ"],
      ["mu", "wazn مُفَعِّل / مُفَاعِل"],
      ["ma", "wazn مَفْعُول / مَفْعَل"],
      ["ya", "wazn يَفْعَلُ"],
      ["a", "wazn أَفْعَلَ"],
    ];
    for (const [pref, lbl] of otherPrefs) {
      if (compact.startsWith(pref) && compact.length - pref.length >= 3) {
        const rem = compact.slice(pref.length);
        push(rem, lbl);
        if (["if", "a", "mu", "ya", "i"].includes(pref) || compact.startsWith("i")) {
          const mT = rem.match(/^([bcdfghjklmnpqrstvwxyz]+?)[aeiou]?t([aeiou].+)$/);
          if (mT) push(mT[1] + mT[2], "wazn افْتَعَلَ");
          if (compact.startsWith("i") || compact.startsWith("mu") || compact.startsWith("ya")) {
            const core = compact.startsWith("mu") || compact.startsWith("ya") ? compact.slice(2) : compact.slice(1);
            const m = core.match(/^([bcdfghjklmnpqrstvwxyz]{1,2})[aeiou]?t(.{3,})$/);
            if (m) push(m[1] + m[2], "wazn افْتَعَلَ");
          }
        }
      }
    }
    return out;
  }

  function search(query, limit = 14) {
    const t0 = performance.now();
    const q = String(query || "").trim().slice(0, 120);
    if (!docs) {
      return { query: q, mode: "loading", detected_roots: [], results: [], elapsed_ms: 0 };
    }
    if (!q) {
      return {
        query: "",
        mode: "featured",
        detected_roots: [],
        results: docs.slice(0, limit),
        elapsed_ms: Number((performance.now() - t0).toFixed(2)),
      };
    }

    if (ARABIC_CHAR_RE.test(q)) {
      const letters = cleanRootLetters(q);
      const normQ = normalizeArabic(letters);
      const scored = new Map();
      const detected = [];

      const hasShadda = q.includes("\u0651");
      const isTwoCharWord =
        normQ.length === 2 && (hasShadda || ["يد", "دم", "فم", "اب", "اخ", "شر"].includes(normQ));

      if (normQ.length === 1 || (normQ.length === 2 && !isTwoCharWord)) {
        const gemNorm = normQ.length === 2 ? normQ + normQ[1] : "";
        const gemExact = letters.length === 2 ? letters + letters[1] : "";
        for (const d of docs) {
          if (d.root_ar.startsWith(letters) || d.root_norm.startsWith(normQ)) {
            const exactBonus = d.root_ar.startsWith(letters) ? 8 : 0;
            const gemBonus = gemNorm && (d.root_ar === gemExact || d.root_norm === gemNorm) ? 22 : 0;
            scored.set(d.root_ar, 100 + exactBonus + gemBonus + d.prominence_score);
          }
        }
      } else {
        const cands = guessRoots(q, 6);
        cands.forEach((c, idx) => {
          const doc = byRoot.get(c.root_ar);
          if (!doc) return;
          detected.push({
            root_ar: c.root_ar,
            root_spaced: doc.root_spaced,
            lemma_ar: doc.lemma_ar,
            lemma_latin: doc.lemma_latin,
            primary_gloss: doc.primary_gloss,
            reason: c.reason,
            confidence: c.confidence,
          });
          const isStrongExact =
            c.reason === "exact root" &&
            doc.prominence_score >= 20 &&
            (doc.has_lane ||
              (letters.length >= 3 && (letters.length !== 3 || (letters[1] !== "ا" && letters[2] !== "ا"))));
          const tier = isStrongExact ? 225 : 198 - idx * 14;
          scored.set(c.root_ar, tier + c.confidence * 25 + doc.prominence_score * 0.22);
        });
        for (const d of docs) {
          if (!scored.has(d.root_ar) && (d.root_ar.startsWith(letters) || d.root_norm.startsWith(normQ))) {
            scored.set(d.root_ar, 110 + d.prominence_score);
          }
        }
      }

      const results = [...scored.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, limit)
        .map(([r]) => byRoot.get(r))
        .filter(Boolean);

      return {
        query: q,
        detected_roots: detected,
        results,
        elapsed_ms: Number((performance.now() - t0).toFixed(2)),
      };
    }

    // Latin query
    const enClean = q.toLowerCase().replace(/^to\s+/, "");
    const enTokens = (enClean.match(/[a-z]{3,}/g) || []).filter((t) => !EN_STOPWORDS.has(t));
    const compactRaw = q.toLowerCase().replace(/[^a-z0-9]/g, "");
    const compact = compactRaw
      .replace(/aa/g, "a")
      .replace(/ee/g, "i")
      .replace(/ii/g, "i")
      .replace(/oo/g, "u")
      .replace(/uu/g, "u")
      .replace(/ou/g, "u");
    const rawNoSpace = q.replace(/[-\s]/g, "");
    const isConsonantSkel = CONSONANTS_ONLY_RE.test(rawNoSpace) && !/[aeiou]/i.test(q);
    const waznCands = latinWaznCandidates(compact);

    const scored = [];
    for (const d of docs) {
      let best = -1;
      const prom = d.prominence_score;

      if (rawNoSpace && rawNoSpace === d.root_bw) best = 240 + prom;
      else if (isConsonantSkel && compact.length >= 2 && compact === d._bwLower) best = 225 + prom;

      if (compact.length >= 4 && d._pCompacts.includes(compact)) {
        const sc = 235 + prom + (d._hasRealLemma ? 6 : 0);
        if (sc > best) best = sc;
      }

      if (waznCands.length && best < 210) {
        const bwCons = d._bwLower.replace(/[aeiou]/g, "");
        for (const [wStem] of waznCands) {
          if (d._pCompacts.includes(wStem) || (wStem.length >= 3 && wStem === bwCons)) {
            best = Math.max(best, 212 + prom + (d._hasRealLemma ? 6 : 0));
            break;
          } else if (
            wStem.length >= 3 &&
            d._pCompacts.slice(0, 2).some((pk) => pk.replace(/[aeiou]/g, "") === wStem)
          ) {
            best = Math.max(best, 188 + prom + (d._hasRealLemma ? 6 : 0));
            break;
          }
        }
      }

      if (enTokens.length === 1) {
        const tok0 = enTokens[0];
        if (d._headGlossEn.has(tok0)) best = Math.max(best, 212 + prom);
        else if (d._primaryEn.has(tok0)) best = Math.max(best, 195 + prom);
        else if (d._allEn.has(tok0)) best = Math.max(best, 145 + prom * 0.7);
      } else if (enTokens.length >= 2) {
        if (enTokens.every((t) => d._primaryEn.has(t))) best = Math.max(best, 205 + prom);
        else if (enTokens.every((t) => d._allEn.has(t))) best = Math.max(best, 160 + prom * 0.8);
      }

      if (compact && best < 190) {
        if (d._pCompacts.some((pk) => pk.startsWith(compact))) {
          best = Math.max(best, 120 + (d._hasRealLemma ? 10 : 0) + (d.has_lane && d.has_lisan ? 5 : 0) + prom);
        } else if (isConsonantSkel && d._bwLower.startsWith(compact)) {
          best = Math.max(best, 115 + prom);
        }
      }

      if (compactRaw.length >= 4 && best < 120) {
        for (const w of d._primaryEn) {
          if (w.startsWith(compactRaw)) { best = Math.max(best, 108 + prom); break; }
        }
      }

      if (compact.length >= 4 && best < 0) {
        for (const pk of d._pCompacts.slice(0, 3)) {
          if (Math.abs(pk.length - compact.length) <= 1 && withinOneEdit(compact, pk)) {
            best = 80 + prom;
            break;
          }
        }
      }

      if (best >= 0) scored.push([best, d]);
    }

    scored.sort((a, b) => b[0] - a[0]);
    return {
      query: q,
      detected_roots: [],
      results: scored.slice(0, limit).map((x) => x[1]),
      elapsed_ms: Number((performance.now() - t0).toFixed(2)),
    };
  }

  async function getRootEntry(rootSlug) {
    if (!docs) return null;
    const cleaned = cleanRootLetters(rootSlug) || String(rootSlug || "").trim();
    let doc = byRoot.get(cleaned);
    if (!doc) {
      const cands = normToRoots.get(normalizeArabic(cleaned));
      if (cands && cands.length) doc = byRoot.get(cands[0]);
    }
    if (!doc) {
      doc = byBw.get(String(rootSlug || "").trim()) || null;
    }
    if (!doc) return null;
    const resp = await fetch(`./data/entries/${doc.id}.json`);
    if (!resp.ok) return null;
    return resp.json();
  }

  return { tryInit, search, getRootEntry };
})();
