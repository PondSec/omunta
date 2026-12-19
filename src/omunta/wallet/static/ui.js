// Omunta UI – shared helpers for wallet, explorer and operator console.
// Identical copies live in wallet/, explorer/ and node/static (tests/ux/test_ui_assets.py keeps them in sync).
// Icons are built with DOM APIs (no innerHTML) so the strict CSP stays intact.
"use strict";

const OUI = (() => {
  const NS = "http://www.w3.org/2000/svg";
  // 24×24 stroke icons. Each entry is a list of [tag, attributes].
  const P = (d) => ["path", { d }];
  const C = (cx, cy, r) => ["circle", { cx, cy, r }];
  const R = (x, y, width, height, rx = 2) => ["rect", { x, y, width, height, rx }];
  const L = (x1, y1, x2, y2) => ["line", { x1, y1, x2, y2 }];
  const ICONS = {
    home: [P("M3 10.5 12 3l9 7.5"), P("M5 9.5V20h5v-6h4v6h5V9.5")],
    send: [P("M7 17 17 7"), P("M8 7h9v9")],
    receive: [P("M17 7 7 17"), P("M16 17H7V8")],
    clock: [C(12, 12, 9), P("M12 7v5l3 2")],
    shield: [P("M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6l-7-3Z")],
    vault: [R(3, 4, 18, 16, 2.5), C(12, 12, 3.2), P("M12 8.8V7M12 17v-1.8M15.2 12H17M7 12h1.8")],
    globe: [C(12, 12, 9), P("M3 12h18"), P("M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18")],
    settings: [C(12, 12, 3), P("M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z")],
    sun: [C(12, 12, 4), P("M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4")],
    moon: [P("M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z")],
    search: [C(11, 11, 7), P("m20 20-3.5-3.5")],
    copy: [R(9, 9, 12, 12, 2), P("M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1")],
    plus: [P("M12 5v14M5 12h14")],
    qr: [R(3, 3, 7, 7, 1), R(14, 3, 7, 7, 1), R(3, 14, 7, 7, 1), P("M14 14h3v3h-3zM20 14v.01M14 20h.01M17 20h4v-3")],
    image: [R(3, 3, 18, 18, 2), C(9, 9, 2), P("m21 15-5-5L5 21")],
    check: [P("M20 6 9 17l-5-5")],
    "check-circle": [C(12, 12, 9), P("m8 12 3 3 5-6")],
    alert: [P("M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"), P("M12 9v4M12 17h.01")],
    info: [C(12, 12, 9), P("M12 16v-4M12 8h.01")],
    "chevron-right": [P("m9 6 6 6-6 6")],
    "chevron-left": [P("m15 6-6 6 6 6")],
    "arrow-right": [P("M5 12h14M13 6l6 6-6 6")],
    "arrow-left": [P("M19 12H5M11 6l-6 6 6 6")],
    blocks: [R(3, 3, 7, 7, 1.5), R(14, 3, 7, 7, 1.5), R(3, 14, 7, 7, 1.5), R(14, 14, 7, 7, 1.5)],
    coins: [C(9, 9, 6), P("M18.1 10.4A6 6 0 1 1 10.4 18.1"), P("M9 6.5v5M7 8h3a1 1 0 0 1 0 2H8a1 1 0 0 0 0 2h3")],
    award: [C(12, 9, 6), P("m8.5 14-1.5 7 5-3 5 3-1.5-7")],
    users: [C(9, 8, 3.5), P("M2.5 20a6.5 6.5 0 0 1 13 0"), P("M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6.5 6.5 0 0 1 3.5 6")],
    scale: [P("M12 3v18M5 21h14M3 7h18"), P("m6 7-3 7a3 3 0 0 0 6 0L6 7ZM18 7l-3 7a3 3 0 0 0 6 0l-3-7Z")],
    share: [C(18, 5, 3), C(6, 12, 3), C(18, 19, 3), P("m8.6 13.5 6.8 4M15.4 6.5l-6.8 4")],
    merge: [C(6, 6, 2.5), C(6, 18, 2.5), C(18, 12, 2.5), P("M6 8.5v7M8.5 6h3a4 4 0 0 1 4 4v-.5")],
    "file-alert": [P("M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9l-6-6Z"), P("M14 3v6h6M12 12v3M12 18h.01")],
    target: [C(12, 12, 9), C(12, 12, 5), C(12, 12, 1)],
    server: [R(3, 3, 18, 7, 2), R(3, 14, 18, 7, 2), P("M7 6.5h.01M7 17.5h.01")],
    lock: [R(4, 11, 16, 10, 2), P("M8 11V7a4 4 0 0 1 8 0v4")],
    unlock: [R(4, 11, 16, 10, 2), P("M8 11V7a4 4 0 0 1 7.8-1.2")],
    menu: [P("M4 6h16M4 12h16M4 18h16")],
    x: [P("M18 6 6 18M6 6l12 12")],
    refresh: [P("M20 11a8 8 0 0 0-14.7-4.4L3 9M4 13a8 8 0 0 0 14.7 4.4L21 15"), P("M3 4v5h5M21 20v-5h-5")],
    download: [P("M12 3v12M7 10l5 5 5-5M5 21h14")],
    upload: [P("M12 21V9M7 14l5-5 5 5M5 3h14")],
    key: [C(8, 15, 4), P("m10.8 12.2 9.2-9.2M17 6l3 3M15 8l2 2")],
    split: [P("M12 3v6M12 9l-6 6v6M12 9l6 6v6")],
    printer: [P("M6 9V3h12v6"), R(3, 9, 18, 8, 2), P("M6 14h12v7H6z")],
    wallet: [P("M20 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-2"), P("M21 8h-6a4 4 0 0 0 0 8h6Z"), P("M15 12h.01")],
    activity: [P("M3 12h4l3-8 4 16 3-8h4")],
    layers: [P("m12 3 9 5-9 5-9-5 9-5Z"), P("m3 13 9 5 9-5")],
    gauge: [P("M12 14l4-4"), P("M3.5 18a9 9 0 1 1 17 0")],
    cpu: [R(5, 5, 14, 14, 2), R(9, 9, 6, 6, 1), P("M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3")],
    vote: [P("M9 12l2 2 4-4"), P("M5 7V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v2"), R(3, 7, 18, 14, 2)],
    hand: [P("M18 11V6a2 2 0 0 0-4 0v5M14 10V4a2 2 0 0 0-4 0v6M10 10.5V6a2 2 0 0 0-4 0v8"), P("M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.9-6-2.4l-3.6-3.6a2 2 0 0 1 2.8-2.8L7 15")],
    external: [P("M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6")],
    eye: [P("M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"), C(12, 12, 3)],
    help: [C(12, 12, 9), P("M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01")],
    pulse: [C(12, 12, 3), P("M6.3 6.3a8 8 0 0 0 0 11.4M17.7 6.3a8 8 0 0 1 0 11.4")],
  };

  function icon(name, cls) {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "i" + (cls ? " " + cls : ""));
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    for (const [tag, attrs] of ICONS[name] || ICONS.info) {
      const e = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
      svg.append(e);
    }
    return svg;
  }
  function hydrate(root = document) {
    for (const s of root.querySelectorAll("[data-icon]")) {
      if (s.firstChild && s.firstChild.nodeName === "svg") continue;
      s.replaceWith(icon(s.dataset.icon, s.className || ""));
    }
  }

  // ---- theme: "light", "dark" or unset (follow the system)
  const THEME_KEY = "omunta-theme";
  function systemDark() { return matchMedia("(prefers-color-scheme: dark)").matches; }
  function currentTheme() { return document.documentElement.dataset.theme || (systemDark() ? "dark" : "light"); }
  function setTheme(t) {
    if (t === "light" || t === "dark") { document.documentElement.dataset.theme = t; localStorage.setItem(THEME_KEY, t); }
    else { delete document.documentElement.dataset.theme; localStorage.removeItem(THEME_KEY); }
    syncThemeButtons();
  }
  function toggleTheme() { setTheme(currentTheme() === "dark" ? "light" : "dark"); }
  function syncThemeButtons() {
    const dark = currentTheme() === "dark";
    for (const b of document.querySelectorAll("[data-theme-toggle]")) {
      b.replaceChildren(icon(dark ? "sun" : "moon"));
      b.setAttribute("aria-pressed", String(dark));
    }
  }
  const saved = localStorage.getItem(THEME_KEY);
  if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;

  // ---- mobile navigation drawer
  function closeNav() { document.body.classList.remove("nav-open"); for (const b of document.querySelectorAll("[data-nav-toggle]")) b.setAttribute("aria-expanded", "false"); }
  function wire() {
    hydrate();
    if (localStorage.getItem("omunta-nav-collapsed") === "1") document.body.classList.add("nav-collapsed");
    syncThemeButtons();
    for (const b of document.querySelectorAll("[data-theme-toggle]")) b.addEventListener("click", toggleTheme);
    for (const b of document.querySelectorAll("[data-nav-toggle]")) {
      b.addEventListener("click", () => {
        if (matchMedia("(max-width: 900px)").matches) {
          const open = document.body.classList.toggle("nav-open");
          b.setAttribute("aria-expanded", String(open));
        } else {
          const collapsed = document.body.classList.toggle("nav-collapsed");
          localStorage.setItem("omunta-nav-collapsed", collapsed ? "1" : "0");
          b.setAttribute("aria-expanded", String(!collapsed));
        }
      });
    }
    document.addEventListener("click", (e) => {
      if (document.body.classList.contains("nav-open") && e.target.closest(".sidebar a")) closeNav();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeNav(); });
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", syncThemeButtons);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire); else wire();

  // ---- number formatting: 1 234.5 OMT (en) / 1.234,5 OMT (de); at least two decimals, at most eight
  const ATOMS = 100000000n;
  function amount(atoms, lang, opts = {}) {
    if (atoms === null || atoms === undefined) return "–";
    const a = BigInt(atoms), neg = a < 0n, v = neg ? -a : a;
    const group = lang === "de" ? "." : ",", dec = lang === "de" ? "," : ".";
    const whole = (v / ATOMS).toString().replace(/\B(?=(\d{3})+(?!\d))/g, group);
    let frac = (v % ATOMS).toString().padStart(8, "0");
    if (!opts.full) frac = frac.replace(/0+$/, "").padEnd(2, "0");
    return (neg ? "−" : opts.sign && v > 0n ? "+" : "") + whole + dec + frac + (opts.unit === false ? "" : " OMT");
  }

  return { icon, hydrate, setTheme, toggleTheme, currentTheme, amount, closeNav };
})();
