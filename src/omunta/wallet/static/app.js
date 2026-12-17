// Omunta Wallet UI. Talks only to the local wallet process (same origin).
// All data is rendered with textContent (never innerHTML) to rule out XSS.
"use strict";

const ATOMS = 100000000n;
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));

// ---------------------------------------------------------------- token
(function takeToken() {
  const m = location.hash.match(/token=([A-Za-z0-9_\-]+)/);
  if (m) {
    sessionStorage.setItem("omunta-token", m[1]);
    history.replaceState(null, "", location.pathname + "#overview");
  }
})();
const token = () => sessionStorage.getItem("omunta-token") || "";

async function api(path, body) {
  const opt = { headers: { "X-Omunta-Token": token() } };
  if (body !== undefined) {
    opt.method = "POST";
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body);
  }
  const r = await fetch("/api/" + path, opt);
  if ((r.headers.get("content-type") || "").startsWith("application/json") && path !== "backup") {
    const data = await r.json();
    if (!r.ok) throw new Error(data.error || "HTTP " + r.status);
    return data;
  }
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r;
}

// ---------------------------------------------------------------- helpers
function fmt(atoms) {
  const a = BigInt(atoms);
  const neg = a < 0n;
  const v = neg ? -a : a;
  const whole = (v / ATOMS).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  const frac = (v % ATOMS).toString().padStart(8, "0");
  return (neg ? "−" : "") + whole + "." + frac + " OMT";
}
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const k of kids) e.append(k instanceof Node ? k : document.createTextNode(String(k ?? "")));
  return e;
}
const short = (h) => (h && h.length > 20 ? h.slice(0, 10) + "…" + h.slice(-8) : h || "");
function badge(text, kind) { return el("span", { class: "badge " + kind }, labelFor(text)); }
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => t.classList.remove("show"), 2600);
}
function kv(dl, rows) {
  dl.replaceChildren();
  for (const [k, v] of rows) dl.append(el("dt", {}, labelFor(k)), el("dd", {}, v instanceof Node ? v : String(v)));
}
const STATE_BADGE = {
  "unspent-per-node": ["unspent (per node)", "ok"], "spending-in-flight": ["spending…", "warn"],
  "spent-final": ["spent", "info"], "refunded": ["refunded", "info"], "spent-unverified": ["spent (unverified)", "warn"],
  "stale-node-data": ["stale view · veralteter Stand", "warn"],
  "conflicting-data": ["inconsistent data · widersprüchliche Daten", "bad"],
  "state-unknown": ["unknown · unbekannt", "warn"],
};
const ORIGIN_BADGE = { verified: ["verified", "ok"], "unverified-origin": ["not verified", "warn"] };
const TX_BADGE = {
  finalized: ["final", "ok"], pending: ["pending", "warn"], "failed-refunded": ["failed · refunded", "bad"],
  unverified: ["unverified", "warn"],
};
const SYNC = {
  synchronized: ["Synchronized · verified", "ok"],
  "verified-but-possibly-stale": ["Verified, possibly stale", "warn"],
  unreachable: ["Node unreachable", "bad"],
  conflict: ["CONFLICT – safety halt", "bad"],
  "not-synchronized": ["Not synchronized", "warn"],
};

// ---------------------------------------------------------------- theme
function applyTheme(t) { if (t) document.documentElement.dataset.theme = t; }
applyTheme(localStorage.getItem("omunta-theme"));
function toggleTheme() {
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const cur = document.documentElement.dataset.theme || (dark ? "dark" : "light");
  const next = cur === "dark" ? "light" : "dark";
  localStorage.setItem("omunta-theme", next);
  applyTheme(next);
}

// ---------------------------------------------------------------- gate
let STATE = null;
async function boot() {
  try {
    STATE = await api("state");
  } catch (e) {
    $("#gate").hidden = false;
    $("#gate-error").textContent = token() ? labelFor("Cannot reach the wallet: ") + e.message
      : labelFor("Open the wallet using the token in wallet-ui.token.");
    return;
  }
  $("#gate-net").textContent = labelFor("Network ") + short(STATE.network_fingerprint) + labelFor(" · node ") + STATE.node;
  if (STATE.unlocked) return enterApp();
  $("#gate").hidden = false;
  $("#app").hidden = true;
  $("#form-unlock").hidden = !STATE.exists;
  $("#onboard").hidden = STATE.exists;
  $("#gate-title").textContent = STATE.exists ? labelFor("Unlock wallet") : labelFor("Set up wallet");
  (STATE.exists ? $("#unlock-pass") : $("#create-pass")).focus();
}
function gateError(e) { $("#gate-error").textContent = e.message || String(e); }

$("#form-unlock").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await api("unlock", { passphrase: $("#unlock-pass").value }); $("#unlock-pass").value = ""; enterApp(); }
  catch (e) { gateError(e); }
});
for (const [tab, form, other, otherForm] of [["#tab-create", "#form-create", "#tab-restore", "#form-restore"],
                                             ["#tab-restore", "#form-restore", "#tab-create", "#form-create"]]) {
  $(tab).addEventListener("click", () => {
    $(tab).setAttribute("aria-selected", "true"); $(other).setAttribute("aria-selected", "false");
    $(form).hidden = false; $(otherForm).hidden = true;
  });
}
$("#form-create").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if ($("#create-pass").value !== $("#create-pass2").value) return gateError(new Error(labelFor("Passphrases differ.")));
  try {
    const r = await api("create", { passphrase: $("#create-pass").value });
    $("#create-pass").value = $("#create-pass2").value = "";
    $("#onboard").hidden = true;
    $("#recovery").hidden = false;
    $("#gate .language").disabled = true;
    $("#recovery-code").textContent = r.recovery_code;
    $("#gate-title").textContent = labelFor("Wallet created");
  } catch (e) { gateError(e); }
});
$("#recovery-ok").addEventListener("change", (e) => { $("#recovery-done").disabled = !e.target.checked; });
$("#recovery-done").addEventListener("click", () => { $("#recovery-code").textContent = ""; $("#recovery").hidden = true; $("#gate .language").disabled = false; enterApp(); });
$("#form-restore").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    await api("restore", { code: $("#restore-code").value, passphrase: $("#restore-pass").value });
    $("#restore-code").value = $("#restore-pass").value = "";
    enterApp();
  } catch (e) { gateError(e); }
});

// ---------------------------------------------------------------- app shell
let OV = null, timer = null;
function enterApp() {
  $("#gate").hidden = true;
  $("#app").hidden = false;
  route();
  refresh();
  clearInterval(timer);
  timer = setInterval(refresh, 5000);
}
function route() {
  const view = (location.hash.slice(1) || "overview").split("/")[0];
  const known = $$("[data-page]").map((s) => s.dataset.page);
  const v = known.includes(view) ? view : "overview";
  for (const s of $$("[data-page]")) s.hidden = s.dataset.page !== v;
  for (const a of $$(".side a")) {
    if (a.dataset.view === v) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  if (v === "activity") loadHistory();
  if (v === "network") loadNetwork();
  if (v === "settings") loadAbout();
  const tx = location.hash.match(/^#activity\/([0-9a-f]{64})$/);
  if (tx) showTx(tx[1]);
}
window.addEventListener("hashchange", route);
$("#theme").addEventListener("click", toggleTheme);
$("#lock").addEventListener("click", async () => { await api("lock", {}); clearInterval(timer); OV = null; boot(); });

async function refresh() {
  try {
    OV = await api("overview");
  } catch (e) {
    if (/locked/.test(e.message)) { clearInterval(timer); return boot(); }
    setSync("unreachable", e.message);
    return;
  }
  setSync(OV.sync.sync, OV.sync.error);
  $("#conflict").hidden = OV.sync.sync !== "conflict";
  renderOverview();
  renderReceive();
  renderGuardian();
}
function setSync(state, err) {
  const [label, kind] = SYNC[state] || [state, "warn"];
  const s = $("#sync");
  s.className = "sync " + kind;
  s.querySelector(".label").textContent = labelFor(label) + (OV && OV.sync && OV.sync.verified_step !== undefined
    ? labelFor(" · step ") + OV.sync.verified_step : "");
  s.title = err || "";
}

function renderOverview() {
  const b = OV.balance;
  $("#bal-spendable").textContent = fmt(b.spendable);
  $("#bal-coins").textContent = b.coins + labelFor(" coin(s) · largest ") + fmt(b.largest_coin);
  $("#bal-unverified").textContent = fmt(b.unverified_incoming);
  $("#bal-pending").textContent = fmt(b.pending_outgoing);
  const tb = $("#coins tbody");
  tb.replaceChildren();
  const rows = OV.coins.filter((r) => r.state !== "spent-final");
  for (const r of rows) {
    const [ol, ok] = ORIGIN_BADGE[r.origin] || [r.origin, "info"];
    const [sl, sk] = STATE_BADGE[r.state] || [r.state, "info"];
    tb.append(el("tr", {}, el("td", { class: "mono", title: r.coin.id }, short(r.coin.id)),
      el("td", { class: "num" }, fmt(r.coin.amount)), el("td", {}, badge(ol, ok)), el("td", {}, badge(sl, sk))));
  }
  $("#coins-empty").hidden = rows.length > 0;
}

// ---------------------------------------------------------------- receive
let selected = 0;
function renderReceive() {
  const sel = $("#addr-select");
  const addrs = OV.addresses;
  if (sel.options.length !== addrs.length) {
    sel.replaceChildren(...addrs.map((a) => el("option", { value: a.index }, (a.label || labelFor("Address ") + a.index) + " · " + short(a.address))));
    sel.value = String(selected);
  }
  const a = addrs[selected] || addrs[0];
  if (!a) return;
  if ($("#addr-full").textContent !== a.address) {
    $("#addr-full").textContent = a.address;
    $("#addr-kem").textContent = a.kem_public;
    drawQR(a.address);
  }
}
function drawQR(text) {
  const c = $("#qr"), ctx = c.getContext("2d");
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, c.width, c.height);
  if (typeof qrcode !== "function") return;
  const q = qrcode(0, "M"); q.addData(text.toUpperCase(), "Alphanumeric"); q.make();
  const n = q.getModuleCount(), cell = Math.floor((c.width - 16) / n), off = Math.floor((c.width - cell * n) / 2);
  ctx.fillStyle = "#000";
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) ctx.fillRect(off + x * cell, off + y * cell, cell, cell);
}
$("#addr-select").addEventListener("change", (e) => { selected = Number(e.target.value); renderReceive(); });
$("#addr-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#addr-full").textContent); toast(labelFor("Address copied")); }
  catch { toast(labelFor("Copy failed – select the address manually")); }
});
$("#addr-new").addEventListener("click", async () => {
  const label = labelFor("Address ") + OV.addresses.length;
  const r = await api("address", { label });
  selected = r.addresses.length - 1;
  await refresh();
  toast(labelFor("New address created"));
});

// ---------------------------------------------------------------- send
let pendingSend = null;
$("#send-qr").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const error = $("#send-error");
  error.textContent = "";
  let bitmap;
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error("Use a QR image under 2 MiB. · QR-Bild unter 2 MiB wählen.");
    bitmap = await createImageBitmap(file);
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 1200 / Math.max(bitmap.width, bitmap.height));
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const data = jsQR(pixels.data, canvas.width, canvas.height)?.data.trim().toLowerCase();
    if (!data || !/^omunta[0-9a-f]{72}$/.test(data)) {
      throw new Error("Enter a OMT address manually. · OMUNTA-Adresse manuell eingeben.");
    }
    $("#send-to").value = data;
  } catch (e) {
    error.textContent = e.message;
  } finally {
    bitmap?.close();
    event.target.value = "";
  }
});
$("#send-fee").placeholder = "0.0001";
$("#form-send").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("#send-error").textContent = "";
  const to = $("#send-to").value.trim(), amount = $("#send-amount").value.trim();
  const fee = $("#send-fee").value.trim() || "0.0001";
  if (!/^omunta[0-9a-f]{72}$/.test(to)) { $("#send-error").textContent = labelFor("This is not a valid OMT address."); return; }
  try {
    const p = await api("plan", { amount, fee });
    pendingSend = { to, amount, fee, memo: $("#send-memo").value, memo_key: $("#send-memokey").value.trim() };
    kv($("#send-summary"), [["To", el("span", { class: "mono" }, to)], ["Amount", amount + " OMT"], ["Fee", fmt(p.fee)],
      ["Inputs", p.inputs + labelFor(" coin(s)")], ["Change back to you", fmt(p.change)],
      ["Memo", pendingSend.memo ? labelFor("encrypted (ML-KEM-768)") : labelFor("none")]]);
    $("#form-send").hidden = true; $("#send-review").hidden = false; $("#send-confirm").focus();
  } catch (e) { $("#send-error").textContent = e.message; }
});
$("#send-back").addEventListener("click", () => { $("#send-review").hidden = true; $("#form-send").hidden = false; });
$("#send-confirm").addEventListener("click", async () => {
  $("#send-confirm").disabled = true;
  try {
    const r = await api("send", { ...pendingSend, confirm: true });
    $("#send-review").hidden = true;
    const box = $("#send-result");
    box.replaceChildren(el("h2", {}, labelFor("Payment submitted")),
      el("p", {}, "Status: ", badge("pending", "warn"), " " + labelFor("The wallet marks it final only after it has verified the COMMIT certificates of every input.")),
      el("p", {}, el("a", { href: "#activity/" + r.txid }, labelFor("Track transaction") + " " + short(r.txid))),
      el("button", { class: "btn", onclick: () => { box.hidden = true; $("#form-send").reset(); $("#form-send").hidden = false; } }, labelFor("New payment")));
    box.hidden = false;
    refresh();
  } catch (e) {
    $("#send-review").hidden = true; $("#form-send").hidden = false; $("#send-error").textContent = e.message;
  } finally { $("#send-confirm").disabled = false; }
});

// ---------------------------------------------------------------- activity
async function loadHistory() {
  const tb = $("#history tbody");
  try {
    const r = await api("history");
    tb.replaceChildren();
    for (const h of r.items) {
      const [sl, sk] = TX_BADGE[h.status] || [h.status, "info"];
      const label = h.direction === "out" ? labelFor("Sent") : h.origin === "claim" ? labelFor("Guardian claim") : h.origin === "refund" ? labelFor("Refund") : labelFor("Received");
      const row = el("tr", h.txid ? { class: "clickable", tabindex: "0" } : {},
        el("td", {}, label), el("td", { class: "num" }, (h.direction === "out" ? "−" : "+") + fmt(h.amount)),
        el("td", {}, badge(sl, sk)), el("td", { class: "mono" }, short(h.txid || h.coin)));
      if (h.txid) {
        const go = () => { location.hash = "#activity/" + h.txid; };
        row.addEventListener("click", go);
        row.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
      }
      tb.append(row);
    }
    $("#history-empty").hidden = r.items.length > 0;
  } catch (e) { toast(e.message); }
}
async function showTx(tid) {
  const box = $("#tx-detail");
  box.hidden = false;
  box.replaceChildren(el("p", { class: "muted" }, labelFor("Loading…")));
  try {
    const d = await api("tx/" + tid);
    const dl = el("dl", { class: "kv" });
    kv(dl, [["Transaction", d.txid], ["Wallet verification", d.wallet_status], ["Node status", d.server_status || labelFor("unknown")],
      ["Inputs", d.tx ? d.tx.inputs.length : "?"], ["Fee", d.tx ? fmt(d.tx.fee) : "?"],
      ["Outputs", d.tx ? d.tx.outputs.map((o) => fmt(o.amount) + " → " + short(o.owner)).join(", ") : "?"]]);
    box.replaceChildren(el("h2", {}, "Transaction"), dl);
  } catch (e) { box.replaceChildren(el("p", { class: "error" }, e.message)); }
}

// ---------------------------------------------------------------- guardian
function renderGuardian() {
  const g = OV.guardian;
  $("#guardian-none").hidden = !!g;
  $("#guardian-info").hidden = !g;
  if (!g) return;
  $("#g-available").textContent = fmt(g.available);
  $("#g-locked").textContent = fmt(g.locked);
  $("#g-status").textContent = g.status;
  $("#g-seat").textContent = g.seat === null ? labelFor("no seat") : labelFor("seat ") + g.seat + labelFor(" · round ") + g.current_round;
  const policy = g.reward_policy;
  kv($("#g-earn"), [["Role · Rolle", g.role], ["Emission earned · Emissionsgutschrift", fmt(g.minted)],
    ["Fees earned · Gebühren", fmt(g.fees)], ["Recycling earned · Recycling", fmt(g.recycled)],
    ["Claimed · Ausgezahlt", fmt(g.claimed)], ["Confiscated · Eingezogen", fmt(g.penalty)],
    ["Payable audit credit · Auszahlbare Auditgutschrift", fmt(g.audit_payable_atoms)],
    ...(g.qualification ? [["Delivered / assigned · Geliefert / zugewiesen", g.qualification.delivered + " / " + g.qualification.assigned],
      ["Rounds · Runden", g.qualification.rounds + " / " + g.qualification.target_rounds],
      ["Activation · Aufnahme", "Disabled · Gesperrt"]] : []),
    ...(policy ? [["Genesis model · Genesis-Modell", policy.model],
      ["Guardian to Full Node weight · Gewicht", `${policy.guardian_weight} : 1`],
      ["Guardian floor · Mindestanteil", policy.model === "weighted" ? `${policy.guardian_floor_percent} %` : "–"]] : [])]);
  const tb = $("#g-releases tbody");
  tb.replaceChildren(...g.releases.map(([r, a]) => el("tr", {}, el("td", {}, r), el("td", { class: "num" }, fmt(a)))));
}
$("#form-guardian").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await api("guardian", { operator: $("#guardian-op").value.trim() }); await refresh(); }
  catch (e) { toast(e.message); }
});

// ---------------------------------------------------------------- network
async function loadNetwork() {
  try {
    const s = await api("network");
    const n = OV && OV.network;
    kv($("#net"), [["Network", s.network], ["Genesis fingerprint", s.genesis_fingerprint], ["Profile", s.profile + (s.accelerated ? labelFor(" (accelerated test timing)") : "")],
      ["Registry step", s.step], ["Rounds certified", s.registry.rounds], ["Current reward", fmt(s.registry.current_reward)],
      ["Issued so far", fmt(s.registry.issued)], ["Maximum supply", fmt(s.registry.max_supply)], ["Recycling pool", fmt(s.registry.pool)],
      ["Active guardians", s.registry.active], ["Peers of the node", s.peers_connected],
      ["Local supply check · Lokale Bilanz", s.supply.conserved ? labelFor("holds") : labelFor("discrepancy")],
      ["Global coin coverage · Globale Coin-Abdeckung", s.coin_sync?.global_completeness ?? labelFor("unknown")],
      ["Signature", s.crypto.signature + " via " + s.crypto.backend],
      ["Verified locally by wallet", n ? labelFor("step ") + OV.sync.verified_step : labelFor("no")]]);
  } catch (e) { kv($("#net"), [["Error", e.message]]); }
}
async function loadAbout() {
  kv($("#about"), [["Version", STATE.version], ["Node", STATE.node], ["Pinned genesis", STATE.network_fingerprint],
    ["Auto-lock", Math.round(STATE.idle_lock_seconds / 60) + labelFor(" min idle")]]);
}
$("#form-backup").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    const r = await api("backup", { passphrase: $("#backup-pass").value });
    const blob = await r.blob();
    const a = el("a", { href: URL.createObjectURL(blob), download: "omunta-wallet-backup.json" });
    document.body.append(a); a.click(); a.remove();
    $("#backup-pass").value = "";
    $("#backup-msg").textContent = labelFor("Encrypted backup downloaded.");
  } catch (e) { $("#backup-msg").textContent = e.message; }
});

// ---------------------------------------------------------------- vault keys (v0.31 research)
$("#vault-new").addEventListener("click", async () => {
  try {
    const r = await api("vault/new", {});
    $("#vault-code").textContent = r.code;
    $("#vault-owner").textContent = r.owner;
    $("#vault-new-out").hidden = false;
  } catch (e) { toast(e.message); }
});
$("#vault-print").addEventListener("click", () => window.print());
$("#form-vault-split").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const list = $("#vault-shares");
  list.replaceChildren();
  $("#vault-split-msg").textContent = "";
  const t = Number($("#vault-t").value), n = Number($("#vault-n").value);
  if (t > n) { $("#vault-split-msg").textContent = labelFor("Needed slips cannot exceed the number of slips."); return; }
  try {
    const r = await api("vault/split", { code: $("#vault-split-code").value, t, n });
    for (const s of r.shares) list.append(el("li", {}, s));
    $("#vault-split-code").value = "";
    $("#vault-split-msg").textContent = labelFor("Slips created. Each one alone is useless.");
  } catch (e) { $("#vault-split-msg").textContent = e.message; }
});
$("#form-vault-join").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("#vault-join-code").textContent = "";
  try {
    const shares = $("#vault-join-in").value.split("\n").map((x) => x.trim()).filter(Boolean);
    const r = await api("vault/join", { shares });
    $("#vault-join-code").textContent = r.code;
    $("#vault-join-in").value = "";
    $("#vault-join-msg").textContent = labelFor("Owner id ") + r.owner;
  } catch (e) { $("#vault-join-msg").textContent = e.message; }
});

boot();
