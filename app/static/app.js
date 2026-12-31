(() => {
  "use strict";

  const bodyEl = document.body;
  const htmlEl = document.documentElement;
  const searchInput = document.getElementById("search-input");
  const keypadToggle = document.getElementById("keypad-toggle");
  const homeOpenKeypad = document.getElementById("home-open-keypad");
  const modalBackdrop = document.getElementById("arabic-modal-backdrop");
  const kpCloseBtn = document.getElementById("kp-close");
  const kpTypeInput = document.getElementById("kp-type-input");
  const kpResults = document.getElementById("kp-results");
  const modalShortcutBadge = document.getElementById("modal-shortcut-badge");
  const homeShortcutHint = document.getElementById("home-shortcut-hint");
  const keypadGrid = document.getElementById("keypad-grid");
  const kpBackspace = document.getElementById("kp-backspace");
  const kpClear = document.getElementById("kp-clear");
  const latencyBadge = document.getElementById("latency-badge");
  const aboutToggle = document.getElementById("about-toggle");
  const homeOpenAbout = document.getElementById("home-open-about");
  const aboutSection = document.getElementById("about-section");
  const aboutBackBtn = document.getElementById("about-back-btn");
  const scholarToggle = document.getElementById("scholar-toggle");
  const disambigBar = document.getElementById("disambiguation-bar");
  const resultsSection = document.getElementById("results-section");
  const resultsList = document.getElementById("results-list");
  const readerSection = document.getElementById("reader-section");
  const rootBanner = document.getElementById("root-banner");
  const toolsDrawerBtn = document.getElementById("tools-drawer-btn");
  const toolsDrawer = document.getElementById("reader-tools-drawer");
  const wordLookupBar = document.getElementById("word-lookup-bar");
  const lexiconPanes = document.getElementById("lexicon-panes");
  const laneFormPills = document.getElementById("lane-form-pills");
  const laneBody = document.getElementById("lane-body");
  const laneProvenance = document.getElementById("lane-provenance");
  const lanePdfLink = document.getElementById("lane-pdf-link");
  const tabArLisan = document.getElementById("tab-ar-lisan");
  const tabArTaj = document.getElementById("tab-ar-taj");
  const arProvenance = document.getElementById("ar-provenance");
  const arPdfLink = document.getElementById("ar-pdf-link");
  const arBody = document.getElementById("ar-body");
  const arHighlightInput = document.getElementById("ar-highlight-input");
  const arHighlightCount = document.getElementById("ar-highlight-count");
  const copyCiteBtn = document.getElementById("copy-cite-btn");
  const reportIssueLink = document.getElementById("report-issue-link");
  const fontDecBtn = document.getElementById("font-dec");
  const fontIncBtn = document.getElementById("font-inc");
  const abbrToast = document.getElementById("abbr-toast");
  const backBtn = document.getElementById("back-to-results");
  const brandLink = document.getElementById("brand-link");

  // 28 classical Arabic letters in alphabetical (هجائي) order starting with Alif (ا)
  const ARABIC_KEYS = [
    ["ا", "a"],
    ["ب", "b"],
    ["ت", "t"],
    ["ث", "th"],
    ["ج", "j"],
    ["ح", "H"],
    ["خ", "kh"],
    ["د", "d"],
    ["ذ", "dh"],
    ["ر", "r"],
    ["ز", "z"],
    ["س", "s"],
    ["ش", "sh"],
    ["ص", "S"],
    ["ض", "D"],
    ["ط", "T"],
    ["ظ", "Z"],
    ["ع", "3 / E"],
    ["غ", "g / gh"],
    ["ف", "f"],
    ["ق", "q"],
    ["ك", "k"],
    ["ل", "l"],
    ["م", "m"],
    ["ن", "n"],
    ["ه", "h"],
    ["و", "w / u"],
    ["ي", "y / i"],
  ];

  // Secondary strip for Hamza seats, Alif Maqṣūra, and Tāʾ Marbūṭa
  const ARABIC_EXTRA_KEYS = [
    ["أ", "A"],
    ["إ", "I"],
    ["آ", "|"],
    ["ؤ", "&"],
    ["ئ", "}"],
    ["ء", "'"],
    ["ى", "Y"],
    ["ة", "p"],
  ];

  // Typable Latin -> Arabic key map inside the Cmd+K / Ctrl+K popup
  const LATIN_KEY_TO_AR = {
    a: "ا",
    A: "أ",
    I: "إ",
    "|": "آ",
    "&": "ؤ",
    "}": "ئ",
    Y: "ى",
    p: "ة",
    b: "ب",
    t: "ت",
    v: "ث",
    j: "ج",
    H: "ح",
    x: "خ",
    d: "د",
    "*": "ذ",
    r: "ر",
    z: "ز",
    s: "س",
    $: "ش",
    S: "ص",
    D: "ض",
    T: "ط",
    Z: "ظ",
    3: "ع",
    E: "ع",
    g: "غ",
    f: "ف",
    q: "ق",
    k: "ك",
    l: "ل",
    m: "م",
    n: "ن",
    h: "ه",
    w: "و",
    u: "و",
    y: "ي",
    i: "ي",
    "'": "ء",
  };

  const DIGRAPH_H_UPGRADE = {
    س: "ش", // s + h -> sh (ش)
    ت: "ث", // t + h -> th (ث)
    ك: "خ", // k + h -> kh (خ)
    د: "ذ", // d + h -> dh (ذ)
    غ: "غ", // g + h -> gh (غ, keep غ without appending ه)
  };

  // Classical Arabic Awzān (patterns taught in Ṣarf, replacing Western Form I–XII labels)
  const WAZN_MAP = {
    I: { ar: "فَعَلَ", lat: "faʿala", roman: "Form I" },
    II: { ar: "فَعَّلَ", lat: "faʿʿala", roman: "Form II" },
    III: { ar: "فَاعَلَ", lat: "fāʿala", roman: "Form III" },
    IV: { ar: "أَفْعَلَ", lat: "afʿala", roman: "Form IV" },
    V: { ar: "تَفَعَّلَ", lat: "tafaʿʿala", roman: "Form V" },
    VI: { ar: "تَفَاعَلَ", lat: "tafāʿala", roman: "Form VI" },
    VII: { ar: "انْفَعَلَ", lat: "infaʿala", roman: "Form VII" },
    VIII: { ar: "افْتَعَلَ", lat: "iftaʿala", roman: "Form VIII" },
    IX: { ar: "افْعَلَّ", lat: "ifʿalla", roman: "Form IX" },
    X: { ar: "اسْتَفْعَلَ", lat: "istafʿala", roman: "Form X" },
    XI: { ar: "افْعَالَّ", lat: "ifʿālla", roman: "Form XI" },
    XII: { ar: "افْعَوْعَلَ", lat: "ifʿawʿala", roman: "Form XII" },
    13: { ar: "افْعَوَّلَ", lat: "ifʿawwala", roman: "Form XIII" },
    "Q.I": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Quad. I" },
    "Q.1": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Quad. I" },
    "Q. Q. 1": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Quad. I" },
    "RQ.I": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Redupl. Quad. I" },
    "R. Q. 1": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Redupl. Quad. I" },
    "R. Q.1": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Redupl. Quad. I" },
    "R.Q.1": { ar: "فَعْلَلَ", lat: "faʿlala", roman: "Redupl. Quad. I" },
    "Q.II": { ar: "تَفَعْلَلَ", lat: "tafaʿlala", roman: "Quad. II" },
    "Q.2": { ar: "تَفَعْلَلَ", lat: "tafaʿlala", roman: "Quad. II" },
    "Q. Q. 2": { ar: "تَفَعْلَلَ", lat: "tafaʿlala", roman: "Quad. II" },
    "Q. Q.2": { ar: "تَفَعْلَلَ", lat: "tafaʿlala", roman: "Quad. II" },
    "RQ.II": { ar: "تَفَعْلَلَ", lat: "tafaʿlala", roman: "Redupl. Quad. II" },
    "Q.III": { ar: "افْعَنْلَلَ", lat: "ifʿanlala", roman: "Quad. III" },
    "Q. Q. 3": { ar: "افْعَنْلَلَ", lat: "ifʿanlala", roman: "Quad. III" },
    "R. Q. 3": { ar: "افْعَنْلَلَ", lat: "ifʿanlala", roman: "Redupl. Quad. III" },
    "Q.IV": { ar: "افْعَلَلَّ", lat: "ifʿalalla", roman: "Quad. IV" },
    "Q. Q. 4": { ar: "افْعَلَلَّ", lat: "ifʿalalla", roman: "Quad. IV" },
    "R. Q. 4": { ar: "افْعَلَلَّ", lat: "ifʿalalla", roman: "Redupl. Quad. IV" },
  };

  function getWaznInfo(formTag) {
    if (!formTag) return null;
    return WAZN_MAP[formTag] || { ar: formTag, lat: "", roman: `Form ${formTag}` };
  }

  let activeAbort = null;
  let currentResults = [];
  let selectedIdx = -1;
  let currentRootPayload = null;
  let activeFormFilter = "ALL";
  let activeArSource = "lisan"; // "lisan" | "taj"
  let activeLayout = "split";   // "split" | "lane" | "lisan" | "taj"
  let scholarMode = false;
  let drawerManualOpen = false;
  let readerScale = 1.0;
  let keypadOpen = false;
  let kpResultsList = [];
  let kpSelectedIdx = 0;
  let kpLastChar = "";
  let kpLastWasG = false;
  let useStaticClient = false;

  const isMac = /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent || "");
  const shortcutLabel = isMac ? "⌘K" : "Ctrl+K";
  if (modalShortcutBadge) modalShortcutBadge.textContent = shortcutLabel;
  if (homeShortcutHint) homeShortcutHint.textContent = shortcutLabel;

  // Auto-detect static bundle mode (GitHub Pages / Cloudflare Pages) vs FastAPI backend
  const staticInitPromise = window.MujamStaticClient
    ? window.MujamStaticClient.tryInit().then((ready) => {
        if (ready) {
          useStaticClient = true;
          if (searchInput.value.trim() && bodyEl.classList.contains("state-search")) {
            runSearch(searchInput.value);
          }
        }
        return Boolean(ready);
      })
    : Promise.resolve(false);

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatRadicals(rootAr) {
    const clean = String(rootAr || "").replace(/[-\s]+/g, "");
    return Array.from(clean).join(" ");
  }

  function cleanGlossText(gloss) {
    if (!gloss) return "";
    return gloss
      .replace(/\b(He|She|It|They|The)\s*;\s*/g, "$1 ")
      .replace(/;\s*,/g, ";")
      .replace(/\s{2,}/g, " ")
      .trim();
  }

  function formatGlossHtml(gloss) {
    const cleaned = cleanGlossText(gloss);
    if (!cleaned) return "";
    // Isolate inline vocalized Arabic noun headwords (e.g. عَيْبَةٌ: A receptacle...)
    return cleaned
      .split(/([\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+)*)/g)
      .map((part, idx) =>
        idx % 2 === 1
          ? `<bdi class="gloss-ar" lang="ar" dir="rtl">${escapeHtml(part)}</bdi>`
          : escapeHtml(part)
      )
      .join("");
  }

  function setPageState(mode) {
    bodyEl.classList.toggle("state-home", mode === "home");
    bodyEl.classList.toggle("state-search", mode === "search");
    bodyEl.classList.toggle("state-reader", mode === "reader");
    bodyEl.classList.toggle("state-about", mode === "about");
    if (aboutToggle) {
      aboutToggle.setAttribute("aria-pressed", mode === "about" ? "true" : "false");
    }

    if (mode === "home") {
      resultsSection.classList.add("hidden");
      readerSection.classList.add("hidden");
      aboutSection.classList.add("hidden");
      disambigBar.classList.add("hidden");
    } else if (mode === "search") {
      resultsSection.classList.remove("hidden");
      readerSection.classList.add("hidden");
      aboutSection.classList.add("hidden");
    } else if (mode === "reader") {
      resultsSection.classList.add("hidden");
      readerSection.classList.remove("hidden");
      aboutSection.classList.add("hidden");
      disambigBar.classList.add("hidden");
    } else if (mode === "about") {
      resultsSection.classList.add("hidden");
      readerSection.classList.add("hidden");
      aboutSection.classList.remove("hidden");
      disambigBar.classList.add("hidden");
    }
  }

  function openAbout(pushUrl = true) {
    setKeypadOpen(false);
    if (pushUrl) {
      const nextUrl = useStaticClient ? "#/about" : "/about";
      history.pushState({ mode: "about" }, "", nextUrl);
    }
    setPageState("about");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Build mobile-friendly + typable Arabic Alphabet Modal
  function initArabicKeypad() {
    const mainHtml = ARABIC_KEYS.map(
      ([ar, lat]) => `
        <button type="button" class="kp-key" data-kp-char="${escapeHtml(ar)}">
          <span class="kp-ar" lang="ar">${escapeHtml(ar)}</span>
          <span class="kp-lat">${escapeHtml(lat)}</span>
        </button>`
    ).join("");
    const extraHtml = ARABIC_EXTRA_KEYS.map(
      ([ar, lat]) => `
        <button type="button" class="kp-key kp-key-extra" data-kp-char="${escapeHtml(ar)}">
          <span class="kp-ar" lang="ar">${escapeHtml(ar)}</span>
          <span class="kp-lat">${escapeHtml(lat)}</span>
        </button>`
    ).join("");
    keypadGrid.innerHTML = `${mainHtml}<div class="keypad-extra-row" dir="rtl">${extraHtml}</div>`;
  }
  initArabicKeypad();

  function flashKeypadChar(arChar) {
    const btn = keypadGrid.querySelector(`[data-kp-char="${arChar}"]`);
    if (!btn) return;
    btn.classList.add("flash");
    setTimeout(() => btn.classList.remove("flash"), 160);
  }

  function setKeypadOpen(open) {
    keypadOpen = Boolean(open);
    modalBackdrop.classList.toggle("hidden", !keypadOpen);
    keypadToggle.setAttribute("aria-expanded", keypadOpen ? "true" : "false");
    if (keypadOpen) {
      kpLastChar = "";
      kpLastWasG = false;
      if (/[\u0600-\u06FF]/.test(searchInput.value)) {
        kpTypeInput.value = searchInput.value;
      }
      kpTypeInput.focus();
      runModalSearch(kpTypeInput.value);
    }
  }

  async function runModalSearch(rawQ) {
    const q = (rawQ || "").trim();
    searchInput.value = rawQ;
    if (!q) {
      kpResultsList = [];
      kpResults.innerHTML = "";
      return;
    }

    let data;
    if (useStaticClient && window.MujamStaticClient) {
      data = window.MujamStaticClient.search(q, 8);
    } else {
      const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}&limit=8`);
      if (!resp.ok) return;
      data = await resp.json();
    }

    kpResultsList = data.results || [];
    kpSelectedIdx = 0;

    if (!kpResultsList.length) {
      kpResults.innerHTML = `<div class="empty-state">No roots matched «${escapeHtml(q)}» yet — keep typing or clear a letter.</div>`;
      return;
    }

    kpResults.innerHTML = kpResultsList
      .map((r, idx) => {
        const glossHtml = formatGlossHtml(r.primary_gloss || "");
        return `
        <div role="option" tabindex="0" class="kp-res-row ${idx === kpSelectedIdx ? "selected" : ""}" data-open-root="${escapeHtml(r.root_ar)}">
          <div class="kp-res-left">
            <span class="ar-radicals" lang="ar" dir="rtl">${escapeHtml(formatRadicals(r.root_ar))}</span>
            ${r.lemma_ar && r.lemma_ar !== r.root_ar ? `<span class="ar-lemma" lang="ar" dir="rtl">${escapeHtml(r.lemma_ar)}</span>` : ""}
            ${r.lemma_latin ? `<span class="lat-lemma">${escapeHtml(r.lemma_latin)}</span>` : ""}
          </div>
          ${glossHtml ? `<div class="kp-res-gloss">${glossHtml}</div>` : ""}
        </div>`;
      })
      .join("");
  }

  keypadToggle.addEventListener("click", () => {
    setKeypadOpen(!keypadOpen);
  });

  if (homeOpenKeypad) {
    homeOpenKeypad.addEventListener("click", () => {
      setKeypadOpen(true);
    });
  }

  kpCloseBtn.addEventListener("click", () => setKeypadOpen(false));
  modalBackdrop.addEventListener("click", (ev) => {
    if (ev.target === modalBackdrop) setKeypadOpen(false);
  });

  kpBackspace.addEventListener("click", () => {
    const chars = Array.from(kpTypeInput.value);
    chars.pop();
    kpTypeInput.value = chars.join("");
    kpLastChar = "";
    kpLastWasG = false;
    runModalSearch(kpTypeInput.value);
  });

  kpClear.addEventListener("click", () => {
    kpTypeInput.value = "";
    kpLastChar = "";
    kpLastWasG = false;
    runModalSearch("");
    kpTypeInput.focus();
  });

  // Phonetic Latin -> Arabic typing inside the modal input
  kpTypeInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      ev.preventDefault();
      setKeypadOpen(false);
      return;
    }
    if (ev.key === "ArrowDown" && kpResultsList.length) {
      ev.preventDefault();
      kpSelectedIdx = Math.min(kpResultsList.length - 1, kpSelectedIdx + 1);
      kpResults.querySelectorAll(".kp-res-row").forEach((el, idx) => {
        const active = idx === kpSelectedIdx;
        el.classList.toggle("selected", active);
        if (active) el.scrollIntoView({ block: "nearest" });
      });
      return;
    }
    if (ev.key === "ArrowUp" && kpResultsList.length) {
      ev.preventDefault();
      kpSelectedIdx = Math.max(0, kpSelectedIdx - 1);
      kpResults.querySelectorAll(".kp-res-row").forEach((el, idx) => {
        const active = idx === kpSelectedIdx;
        el.classList.toggle("selected", active);
        if (active) el.scrollIntoView({ block: "nearest" });
      });
      return;
    }
    if (ev.key === "Enter" && kpResultsList.length) {
      ev.preventDefault();
      const chosen = kpResultsList[kpSelectedIdx] || kpResultsList[0];
      if (chosen) openRoot(chosen.root_ar, true);
      return;
    }

    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;

    if (ev.key === "Backspace") {
      kpLastChar = "";
      kpLastWasG = false;
      return;
    }

    if (ev.key.length === 1 && LATIN_KEY_TO_AR[ev.key]) {
      ev.preventDefault();
      const ch = ev.key;
      let val = kpTypeInput.value;

      // Digraph upgrade: sh->ش, th->ث, kh->خ, dh->ذ, gh->غ
      if (ch === "h" && DIGRAPH_H_UPGRADE[kpLastChar] && (kpLastChar !== "غ" || kpLastWasG)) {
        const upgraded = DIGRAPH_H_UPGRADE[kpLastChar];
        const chars = Array.from(val);
        chars[chars.length - 1] = upgraded;
        val = chars.join("");
        kpLastChar = upgraded;
        kpLastWasG = false;
        flashKeypadChar(upgraded);
      } else {
        const mapped = LATIN_KEY_TO_AR[ch];
        val += mapped;
        kpLastChar = mapped;
        kpLastWasG = ch === "g";
        flashKeypadChar(mapped);
      }

      kpTypeInput.value = val;
      runModalSearch(val);
    }
  });

  kpTypeInput.addEventListener("input", () => {
    runModalSearch(kpTypeInput.value);
  });

  // Theme & Scholar Mode
  function applyTheme(theme) {
    htmlEl.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("mujam_theme", theme);
    } catch (_) {}
    document.querySelectorAll(".theme-opt").forEach((b) => {
      b.classList.toggle("active", b.dataset.setTheme === theme);
    });
  }

  function applyScholarMode(on) {
    scholarMode = Boolean(on);
    htmlEl.setAttribute("data-scholar", scholarMode ? "on" : "off");
    scholarToggle.setAttribute("aria-pressed", scholarMode ? "true" : "false");
    try {
      localStorage.setItem("mujam_scholar", scholarMode ? "1" : "0");
    } catch (_) {}
    syncDrawerVisibility();
  }

  function syncDrawerVisibility() {
    const show = scholarMode || drawerManualOpen;
    toolsDrawer.classList.toggle("hidden", !show);
    toolsDrawerBtn.setAttribute("aria-expanded", show ? "true" : "false");
  }

  try {
    const t = localStorage.getItem("mujam_theme");
    if (t) applyTheme(t);
    if (localStorage.getItem("mujam_scholar") === "1") applyScholarMode(true);
    const rs = parseFloat(localStorage.getItem("mujam_scale") || "1");
    if (!Number.isNaN(rs) && rs >= 0.8 && rs <= 1.45) applyReaderScale(rs);
  } catch (_) {}

  function applyReaderScale(nextScale) {
    readerScale = Math.max(0.85, Math.min(1.4, Number(nextScale.toFixed(2))));
    htmlEl.style.setProperty("--reader-scale", String(readerScale));
    try {
      localStorage.setItem("mujam_scale", String(readerScale));
    } catch (_) {}
  }

  if (fontDecBtn) fontDecBtn.addEventListener("click", () => applyReaderScale(readerScale - 0.08));
  if (fontIncBtn) fontIncBtn.addEventListener("click", () => applyReaderScale(readerScale + 0.08));

  document.querySelectorAll(".theme-opt").forEach((b) => {
    b.addEventListener("click", () => applyTheme(b.dataset.setTheme));
  });

  scholarToggle.addEventListener("click", () => applyScholarMode(!scholarMode));
  toolsDrawerBtn.addEventListener("click", () => {
    drawerManualOpen = !drawerManualOpen;
    syncDrawerVisibility();
  });

  // Instant Search
  async function runSearch(rawQuery) {
    const q = (rawQuery || "").replace(/^\/+$/, "").trim();
    if (!q) {
      if (activeAbort) activeAbort.abort();
      currentResults = [];
      selectedIdx = -1;
      setPageState("home");
      return;
    }

    if (activeAbort) activeAbort.abort();
    activeAbort = new AbortController();

    try {
      let data;
      if (useStaticClient && window.MujamStaticClient) {
        data = window.MujamStaticClient.search(q, 14);
      } else {
        const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}&limit=14`, {
          signal: activeAbort.signal,
        });
        if (!resp.ok) return;
        data = await resp.json();
      }

      latencyBadge.textContent = `${data.elapsed_ms} ms`;
      currentResults = data.results || [];
      selectedIdx = currentResults.length > 0 ? 0 : -1;

      setPageState("search");
      renderDisambiguation(data.query, data.detected_roots || []);
      renderResults(data);
    } catch (err) {
      if (err.name !== "AbortError") console.error(err);
    }
  }

  function renderDisambiguation(query, pills) {
    if (!pills.length) {
      disambigBar.classList.add("hidden");
      disambigBar.innerHTML = "";
      return;
    }
    disambigBar.classList.remove("hidden");
    const chips = pills
      .map(
        (p, idx) => `
        <button type="button" class="disambig-chip ${idx === 0 ? "primary" : ""}" data-open-root="${escapeHtml(p.root_ar)}">
          <span class="ar-radicals" lang="ar" dir="rtl">${escapeHtml(formatRadicals(p.root_ar))}</span>
          <span>${escapeHtml(p.lemma_latin || "")}</span>
          <span class="scholar-only">· ${escapeHtml(p.reason)}</span>
        </button>`
      )
      .join("");
    disambigBar.innerHTML = `<span>Root of <strong lang="ar" dir="rtl">${escapeHtml(query)}</strong>:</span>${chips}`;
  }

  function renderResults(data) {
    if (!currentResults.length) {
      resultsList.innerHTML = `<div class="empty-state">No roots matched “${escapeHtml(data.query)}”. Try tapping letters on <strong>أ ب ت</strong>, phonetic spelling (<em>na sa ra</em>), or an English meaning.</div>`;
      return;
    }

    resultsList.innerHTML = currentResults
      .map((r, idx) => {
        const radicals = formatRadicals(r.root_ar);
        const showLemma = r.lemma_ar && r.lemma_ar !== r.root_ar;
        const glossHtml = formatGlossHtml(r.primary_gloss);
        const sources = [
          r.has_lane ? "Lane" : null,
          r.has_lisan ? "Lisān" : null,
          r.has_taj ? "Tāj" : null,
        ]
          .filter(Boolean)
          .join(" · ");
        const awzanList = (r.forms || [])
          .slice(0, 6)
          .map((ft) => {
            const w = getWaznInfo(ft);
            return w ? `${w.ar} (${w.lat || ft})` : ft;
          })
          .join(" · ");

        return `
        <div class="result-row ${idx === selectedIdx ? "selected" : ""}" role="option" data-idx="${idx}" data-open-root="${escapeHtml(r.root_ar)}">
          <div class="rr-main">
            <div class="rr-head">
              <span class="ar-radicals" lang="ar" dir="rtl">${escapeHtml(radicals)}</span>
              ${showLemma ? `<span class="ar-lemma" lang="ar" dir="rtl">${escapeHtml(r.lemma_ar)}</span>` : ""}
              ${r.lemma_latin ? `<span class="lat-lemma">${escapeHtml(r.lemma_latin)}</span>` : ""}
            </div>
            <span class="rr-sources">${escapeHtml(sources)}</span>
          </div>
          ${glossHtml ? `<p class="rr-gloss">${glossHtml}</p>` : ""}
          <div class="rr-scholar-meta scholar-only">
            <span>BW: <code>${escapeHtml(r.root_bw)}</code></span>
            ${awzanList ? `<span>Awzān: ${escapeHtml(awzanList)}</span>` : ""}
            <span>Prominence: ${Math.round(r.prominence_score)}/100</span>
            ${r.lane_page ? `<span>Lane ${escapeHtml(r.lane_page)}</span>` : ""}
            ${r.lisan_page ? `<span>Lisān ${escapeHtml(r.lisan_page)}</span>` : ""}
            ${r.taj_page ? `<span>Tāj ${escapeHtml(r.taj_page)}</span>` : ""}
          </div>
        </div>`;
      })
      .join("");
  }

  // Open side-by-side Reader
  async function openRoot(rootAr, pushUrl = true) {
    const t0 = performance.now();
    if (!useStaticClient) {
      await staticInitPromise;
    }
    let payload = null;
    if (useStaticClient && window.MujamStaticClient) {
      payload = await window.MujamStaticClient.getRootEntry(rootAr);
    } else {
      const resp = await fetch(`/api/root/${encodeURIComponent(rootAr)}`);
      if (resp.ok) payload = await resp.json();
    }
    if (!payload) {
      setKeypadOpen(false);
      searchInput.value = rootAr;
      await runSearch(rootAr);
      return;
    }
    currentRootPayload = payload;
    activeFormFilter = "ALL";
    arHighlightInput.value = "";
    arHighlightCount.classList.add("hidden");
    wordLookupBar.classList.add("hidden");
    abbrToast.classList.add("hidden");
    setKeypadOpen(false);

    // Choose active Arabic source cleanly (auto-switch for the 2,736 Tāj-only roots)
    const hasLisan = (payload.lisan_entries || []).length > 0;
    const hasTaj = (payload.taj_entries || []).length > 0;
    if (activeLayout === "taj" && !hasTaj && hasLisan) {
      applyLayoutMode("lisan");
    } else if (activeLayout === "lisan" && !hasLisan && hasTaj) {
      applyLayoutMode("taj");
    } else if (activeLayout === "taj" && hasTaj) {
      activeArSource = "taj";
    } else if (activeLayout === "lisan" && hasLisan) {
      activeArSource = "lisan";
    } else if (!hasLisan && hasTaj) {
      activeArSource = "taj";
    } else if (activeArSource === "taj" && !hasTaj && hasLisan) {
      activeArSource = "lisan";
    }

    latencyBadge.textContent = `${(performance.now() - t0).toFixed(1)} ms`;

    if (pushUrl) {
      const nextUrl = useStaticClient
        ? `#/root/${encodeURIComponent(payload.summary.root_ar)}`
        : `/root/${encodeURIComponent(payload.summary.root_ar)}`;
      history.pushState({ rootAr: payload.summary.root_ar }, "", nextUrl);
    }

    setPageState("reader");
    syncDrawerVisibility();
    renderReader(payload);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function applyLayoutMode(mode) {
    activeLayout = mode;
    document.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.layout === mode);
    });
    if (mode === "split") {
      lexiconPanes.className = "lexicon-panes layout-split";
    } else if (mode === "lane") {
      lexiconPanes.className = "lexicon-panes layout-lane";
    } else if (mode === "lisan") {
      lexiconPanes.className = "lexicon-panes layout-ar-only";
      activeArSource = "lisan";
      if (currentRootPayload) renderArabicPane(currentRootPayload, arHighlightInput.value);
    } else if (mode === "taj") {
      lexiconPanes.className = "lexicon-panes layout-ar-only";
      activeArSource = "taj";
      if (currentRootPayload) renderArabicPane(currentRootPayload, arHighlightInput.value);
    }
  }

  function renderReader(payload) {
    const s = payload.summary;
    const radicals = formatRadicals(s.root_ar);
    const showLemma = s.lemma_ar && s.lemma_ar !== s.root_ar;
    const glossHtml = formatGlossHtml(s.primary_gloss);
    const citeUrl = useStaticClient
      ? `${window.location.origin}${window.location.pathname}#/root/${encodeURIComponent(s.root_ar)}`
      : `${window.location.origin}/root/${encodeURIComponent(s.root_ar)}`;

    rootBanner.innerHTML = `
      <div class="rb-identity">
        <span class="rb-radicals" lang="ar" dir="rtl">${escapeHtml(radicals)}</span>
        ${showLemma ? `<span class="rb-lemma-ar" lang="ar" dir="rtl">${escapeHtml(s.lemma_ar)}</span>` : ""}
        ${s.lemma_latin ? `<span class="rb-lemma-lat">${escapeHtml(s.lemma_latin)}</span>` : ""}
        <span class="meta-chip scholar-only">BW: <code>${escapeHtml(s.root_bw)}</code> · Prominence ${s.prominence_score}</span>
      </div>
      ${glossHtml ? `<p class="rb-gloss">${glossHtml}</p>` : ""}
    `;

    copyCiteBtn.onclick = () => {
      navigator.clipboard.writeText(citeUrl).then(() => {
        copyCiteBtn.textContent = "Copied";
        setTimeout(() => {
          copyCiteBtn.textContent = "Copy Link";
        }, 1400);
      });
    };

    const issueTitle = encodeURIComponent(`[Entry Issue] Root ${radicals} (${s.root_bw})`);
    const issueBody = encodeURIComponent(
      `Root: ${radicals} (${s.root_bw})\nLane: ${s.lane_page || "N/A"}\nLisān: ${s.lisan_page || "N/A"}\nTāj: ${s.taj_page || "N/A"}\n\nDetails:\n`
    );
    reportIssueLink.href = `https://github.com/umarhussain88/classical-arabic-dict-poc/issues/new?title=${issueTitle}&body=${issueBody}`;

    renderLanePane(payload);
    renderArabicPane(payload, arHighlightInput.value);
  }

  function renderLanePane(payload) {
    const groups = payload.lane_groups || [];
    const pdfInfo = (payload.pdf_links || {}).lane;

    if (!groups.length) {
      laneFormPills.innerHTML = "";
      laneProvenance.textContent = "Not in Lane";
      lanePdfLink.classList.add("hidden");
      laneBody.innerHTML = `<div class="empty-state">Not separately indexed in Lane’s Lexicon (see <em>Lisān al-ʿArab</em> or <em>Tāj al-ʿArūs</em>).</div>`;
      return;
    }

    laneProvenance.textContent = (pdfInfo && pdfInfo.label) || payload.summary.lane_page || "Perseus XML";
    if (pdfInfo && pdfInfo.pdf_url) {
      lanePdfLink.href = pdfInfo.pdf_url;
      lanePdfLink.classList.remove("hidden");
    } else {
      lanePdfLink.classList.add("hidden");
    }

    const allEntries = [];
    groups.forEach((g) => {
      (g.entries || []).forEach((e) => allEntries.push(e));
    });

    const formTags = [];
    let hasNouns = false;
    allEntries.forEach((e) => {
      if (e.form_tag) {
        if (!formTags.includes(e.form_tag)) formTags.push(e.form_tag);
      } else {
        hasNouns = true;
      }
    });

    const pills = [{ key: "ALL", ar: "", lat: `All (${allEntries.length})`, title: "All entries" }];
    formTags.forEach((ft) => {
      const w = getWaznInfo(ft);
      pills.push({
        key: ft,
        ar: w ? w.ar : ft,
        lat: w ? w.lat : "",
        title: w ? `${w.roman} — ${w.ar} (${w.lat})` : ft,
      });
    });
    if (hasNouns) {
      pills.push({ key: "NOUNS", ar: "أسماء", lat: "nouns", title: "Nouns, adjectives, and particles" });
    }

    laneFormPills.innerHTML =
      pills.length <= 2
        ? ""
        : pills
            .map(
              (p) => `
              <button type="button" class="form-pill ${activeFormFilter === p.key ? "active" : ""}" data-form-key="${escapeHtml(p.key)}" title="${escapeHtml(p.title)}">
                ${p.ar ? `<span class="form-pill-ar" lang="ar" dir="rtl">${escapeHtml(p.ar)}</span>` : ""}
                ${p.lat ? `<span class="form-pill-lat">${escapeHtml(p.lat)}</span>` : ""}
              </button>`
            )
            .join("");

    const filtered = allEntries.filter((e) => {
      if (activeFormFilter === "ALL") return true;
      if (activeFormFilter === "NOUNS") return !e.form_tag;
      return e.form_tag === activeFormFilter;
    });

    const groupedHeads = groups.filter((g) => g.is_grouped).map((g) => g.lane_root_bw);
    const groupedNoticeHtml = groupedHeads.length
      ? `<div class="grouped-notice">Grouped entry in Lane’s incomplete section (<code>${escapeHtml(groupedHeads.join(", "))}</code>) — consult <em>Lisān al-ʿArab</em> or <em>Tāj al-ʿArūs</em> for full root coverage.</div>`
      : "";

    laneBody.innerHTML = groupedNoticeHtml + filtered
      .map((e, i) => {
        const w = getWaznInfo(e.form_tag);
        const senses = (e.senses_html || [])
          .map(
            (sn) => `
            <div class="lane-sense-row tier-${escapeHtml(sn.tier)}">
              ${sn.marker !== "A1" ? `<span class="sense-marker">${escapeHtml(sn.marker)}</span>` : ""}
              <span>${sn.html}</span>
            </div>`
          )
          .join("");

        return `
        <details class="lane-entry" ${i < 6 ? "open" : ""}>
          <summary class="lane-summary">
            <span class="lane-hw-group">
              ${
                w
                  ? `<span class="lane-form-label" lang="ar" dir="rtl" title="${escapeHtml(`${w.roman} · ${w.lat}`)}">${escapeHtml(w.ar)}</span>`
                  : ""
              }
              ${w && w.lat ? `<span class="lane-form-lat">${escapeHtml(w.lat)}</span>` : ""}
              <span class="lane-hw-ar" lang="ar" dir="rtl">${escapeHtml(e.headword_ar || e.orth_bw)}</span>
            </span>
            <span class="page-chip">
              ${e.is_supplement ? "Supp. · " : ""}${e.page ? `p. ${escapeHtml(e.page)}` : ""}
            </span>
          </summary>
          <div class="lane-senses">${senses}</div>
        </details>`;
      })
      .join("");
  }

  /**
   * Tokenize Arabic prose into clickable word spans (plus optional search highlighting)
   * so beginners/scholars can tap ANY Arabic word inside Lisān or Tāj to look up its root!
   */
  function formatClickableArabic(rawText, needle, isTaj = false) {
    let count = 0;
    const safeNeedle = needle ? needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") : "";
    const hlRe = safeNeedle ? new RegExp(safeNeedle, "g") : null;

    const renderSegment = (segText) => {
      const parts = String(segText || "").split(/([\u0621-\u065F\u0670\u0671]{2,})/g);
      return parts
        .map((tok, idx) => {
          let esc = escapeHtml(tok);
          if (hlRe) {
            esc = esc.replace(hlRe, (m) => {
              count += 1;
              return `<mark class="ar-hl">${m}</mark>`;
            });
          }
          if (idx % 2 === 1) {
            return `<span class="ar-word" data-tap-word="${escapeHtml(tok)}">${esc}</span>`;
          }
          return esc;
        })
        .join("");
    };

    if (!isTaj) {
      return { html: renderSegment(rawText), count };
    }

    // Highlight al-Qāmūs al-Muḥīṭ parenthetical matn inside Tāj al-ʿArūs
    const parenParts = String(rawText || "").split(/(\([^()]{1,240}\))/g);
    const html = parenParts
      .map((chunk, idx) => {
        const inner = renderSegment(chunk);
        return idx % 2 === 1 ? `<span class="taj-matn">${inner}</span>` : inner;
      })
      .join("");
    return { html, count };
  }

  function renderArabicPane(payload, highlightTerm) {
    const hasLisan = (payload.lisan_entries || []).length > 0;
    const hasTaj = (payload.taj_entries || []).length > 0;

    tabArLisan.disabled = !hasLisan;
    tabArTaj.disabled = !hasTaj;
    tabArLisan.classList.toggle("active", activeArSource === "lisan");
    tabArTaj.classList.toggle("active", activeArSource === "taj");

    const isTaj = activeArSource === "taj";
    const entries = isTaj ? payload.taj_entries || [] : payload.lisan_entries || [];
    const pdfInfo = isTaj ? (payload.pdf_links || {}).taj : (payload.pdf_links || {}).lisan;
    const editionLabel = isTaj ? "Dar al-Hidaya (40 vols)" : "Dar Sadir (15 vols)";

    if (!entries.length) {
      arProvenance.textContent = "";
      arPdfLink.classList.add("hidden");
      arBody.innerHTML = `<div class="empty-state" dir="ltr">No separate root section in <em>${isTaj ? "Tāj al-ʿArūs" : "Lisān al-ʿArab"}</em>.</div>`;
      return;
    }

    const first = entries[0];
    arProvenance.textContent = `${editionLabel} · ${first.page_start}`;
    if (pdfInfo && pdfInfo.pdf_url) {
      arPdfLink.href = pdfInfo.pdf_url;
      arPdfLink.classList.remove("hidden");
    } else {
      arPdfLink.classList.add("hidden");
    }

    let hits = 0;
    const needle = (highlightTerm || "").trim();

    arBody.innerHTML = entries
      .map((blk) =>
        (blk.paragraphs || [])
          .map((p) => {
            if (p.type === "verse") {
              const s1 = formatClickableArabic(p.sadr, needle, isTaj);
              const s2 = formatClickableArabic(p.ajuz, needle, isTaj);
              hits += s1.count + s2.count;
              return `<div class="lisan-verse"><span>${s1.html}</span><span>${s2.html}</span></div>`;
            }
            const pr = formatClickableArabic(p.text, needle, isTaj);
            hits += pr.count;
            return `<p class="lisan-para">${pr.html}</p>`;
          })
          .join("")
      )
      .join("<hr/>");

    if (needle) {
      arHighlightCount.textContent = `${hits} matches`;
      arHighlightCount.classList.remove("hidden");
    } else {
      arHighlightCount.classList.add("hidden");
    }
  }

  // Tap-any-Arabic-word instant root lookup inside entries!
  async function lookupTappedArabicWord(rawWord) {
    const clean = String(rawWord || "").trim().split(/\s+/)[0];
    if (!clean || clean.length < 2) return;

    let data;
    if (useStaticClient && window.MujamStaticClient) {
      data = window.MujamStaticClient.search(clean, 4);
    } else {
      const resp = await fetch(`/api/search?q=${encodeURIComponent(clean)}&limit=4`);
      if (!resp.ok) return;
      data = await resp.json();
    }
    const candidates = (data.detected_roots && data.detected_roots.length ? data.detected_roots : data.results || []).slice(0, 4);

    if (!candidates.length) return;
    wordLookupBar.classList.remove("hidden");

    const chips = candidates
      .map(
        (c, idx) => `
        <button type="button" class="disambig-chip ${idx === 0 ? "primary" : ""}" data-open-root="${escapeHtml(c.root_ar)}">
          <span class="ar-radicals" lang="ar" dir="rtl">${escapeHtml(formatRadicals(c.root_ar))}</span>
          <span>${escapeHtml(c.lemma_latin || "")}</span>
          ${c.primary_gloss ? `<span>— ${escapeHtml(cleanGlossText(c.primary_gloss).slice(0, 42))}</span>` : ""}
        </button>`
      )
      .join("");

    wordLookupBar.innerHTML = `
      <div class="wl-chips">
        <span>Tapped <strong lang="ar" dir="rtl">«${escapeHtml(clean)}»</strong> → Jump to root:</span>
        ${chips}
      </div>
      <button type="button" id="close-wl-bar" class="text-action" aria-label="Dismiss">✕</button>
    `;
  }

  // Event delegation
  document.addEventListener("click", (ev) => {
    const kpBtn = ev.target.closest("[data-kp-char]");
    if (kpBtn) {
      ev.preventDefault();
      const ar = kpBtn.dataset.kpChar;
      kpTypeInput.value += ar;
      kpLastChar = ar;
      kpLastWasG = false;
      flashKeypadChar(ar);
      runModalSearch(kpTypeInput.value);
      return;
    }

    const sampleBtn = ev.target.closest("[data-sample]");
    if (sampleBtn) {
      const q = sampleBtn.dataset.sample;
      searchInput.value = q;
      searchInput.focus();
      runSearch(q);
      return;
    }

    const openEl = ev.target.closest("[data-open-root]");
    if (openEl) {
      openRoot(openEl.dataset.openRoot, true);
      return;
    }

    const arSrcBtn = ev.target.closest("[data-ar-source]");
    if (arSrcBtn && currentRootPayload && !arSrcBtn.disabled) {
      activeArSource = arSrcBtn.dataset.arSource;
      if (activeLayout === "lisan" || activeLayout === "taj") {
        activeLayout = activeArSource;
        document.querySelectorAll(".seg-btn").forEach((b) => {
          b.classList.toggle("active", b.dataset.layout === activeLayout);
        });
      }
      renderArabicPane(currentRootPayload, arHighlightInput.value);
      return;
    }

    const formBtn = ev.target.closest("[data-form-key]");
    if (formBtn && currentRootPayload) {
      activeFormFilter = formBtn.dataset.formKey;
      renderLanePane(currentRootPayload);
      return;
    }

    const segBtn = ev.target.closest("[data-layout]");
    if (segBtn) {
      applyLayoutMode(segBtn.dataset.layout);
      return;
    }

    const tappedWord = ev.target.closest("[data-tap-word]");
    if (tappedWord) {
      lookupTappedArabicWord(tappedWord.dataset.tapWord);
      return;
    }

    const inlineAr = ev.target.closest(".ar-inline");
    if (inlineAr && !ev.target.closest("summary")) {
      lookupTappedArabicWord(inlineAr.textContent);
      return;
    }

    if (ev.target.id === "close-wl-bar") {
      wordLookupBar.classList.add("hidden");
      return;
    }

    const abbrEl = ev.target.closest(".lex-abbr");
    if (abbrEl) {
      abbrToast.classList.remove("hidden");
      abbrToast.innerHTML = `<strong>${escapeHtml(abbrEl.textContent)}</strong> — ${escapeHtml(abbrEl.getAttribute("title") || "")}`;
    }
  });

  searchInput.addEventListener("input", () => {
    runSearch(searchInput.value);
  });

  searchInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (keypadOpen) {
        setKeypadOpen(false);
      } else if (!searchInput.value) {
        setPageState("home");
      }
      return;
    }
    if (!currentResults.length) return;
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      selectedIdx = Math.min(currentResults.length - 1, selectedIdx + 1);
      syncSelectedRow();
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      selectedIdx = Math.max(0, selectedIdx - 1);
      syncSelectedRow();
    } else if (ev.key === "Enter" && selectedIdx >= 0) {
      ev.preventDefault();
      openRoot(currentResults[selectedIdx].root_ar, true);
    }
  });

  function syncSelectedRow() {
    resultsList.querySelectorAll(".result-row").forEach((el, idx) => {
      el.classList.toggle("selected", idx === selectedIdx);
    });
  }

  arHighlightInput.addEventListener("input", () => {
    if (currentRootPayload) {
      renderArabicPane(currentRootPayload, arHighlightInput.value);
    }
  });

  function returnFromAboutOrReader() {
    const baseHome = useStaticClient ? window.location.pathname : "/";
    history.pushState({}, "", baseHome);
    if (searchInput.value.trim()) {
      runSearch(searchInput.value);
    } else {
      setPageState("home");
      searchInput.focus();
    }
  }

  backBtn.addEventListener("click", returnFromAboutOrReader);
  if (aboutBackBtn) aboutBackBtn.addEventListener("click", returnFromAboutOrReader);

  if (aboutToggle) {
    aboutToggle.addEventListener("click", () => {
      if (bodyEl.classList.contains("state-about")) {
        returnFromAboutOrReader();
      } else {
        openAbout(true);
      }
    });
  }

  if (homeOpenAbout) {
    homeOpenAbout.addEventListener("click", () => openAbout(true));
  }

  brandLink.addEventListener("click", (ev) => {
    ev.preventDefault();
    searchInput.value = "";
    setKeypadOpen(false);
    const baseHome = useStaticClient ? window.location.pathname : "/";
    history.pushState({}, "", baseHome);
    setPageState("home");
    searchInput.focus();
  });

  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      setKeypadOpen(!keypadOpen);
    } else if (ev.key === "Escape" && keypadOpen) {
      ev.preventDefault();
      setKeypadOpen(false);
    } else if (
      ev.key === "/" &&
      !keypadOpen &&
      document.activeElement !== searchInput &&
      document.activeElement !== arHighlightInput &&
      document.activeElement !== kpTypeInput
    ) {
      ev.preventDefault();
      searchInput.focus();
    }
  });

  function resolveRoute() {
    const hm = window.location.hash.match(/^#\/root\/(.+)$/);
    if (hm) return { mode: "root", root: decodeURIComponent(hm[1]) };
    if (window.location.hash === "#/about") return { mode: "about" };
    const pm = window.location.pathname.match(/\/root\/(.+)$/);
    if (pm) return { mode: "root", root: decodeURIComponent(pm[1]) };
    if (/\/about\/?$/.test(window.location.pathname)) return { mode: "about" };
    return { mode: "home" };
  }

  function applyRoute(route) {
    if (route.mode === "root") {
      openRoot(route.root, false);
    } else if (route.mode === "about") {
      openAbout(false);
    } else if (searchInput.value.trim()) {
      runSearch(searchInput.value);
    } else {
      setPageState("home");
    }
  }

  window.addEventListener("popstate", () => {
    applyRoute(resolveRoute());
  });
  window.addEventListener("hashchange", () => {
    applyRoute(resolveRoute());
  });

  // Boot route
  applyRoute(resolveRoute());
})();
