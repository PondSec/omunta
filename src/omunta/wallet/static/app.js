// Omunta Wallet UI. Talks only to the local wallet process (same origin).
// All data is rendered with textContent (never innerHTML) to rule out XSS.
// Every visible label goes through labelFor() (language.js), so German and English stay complete.
"use strict";

const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const L = (k) => labelFor(k);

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
const fmt = (atoms, opts) => OUI.amount(atoms, language, opts);
const fmtFull = (atoms) => OUI.amount(atoms, language, { full: true });
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined && k !== false) e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
}
const icon = (n, c) => OUI.icon(n, c);
const short = (h) => (h && h.length > 20 ? h.slice(0, 10) + "…" + h.slice(-8) : h || "");
const normAmount = (s) => s.trim().replace(/\s/g, "").replace(",", ".");
function badge(text, kind) { return el("span", { class: "badge " + kind }, L(text)); }
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => t.classList.remove("show"), 2600);
}
function kv(dl, rows) {
  dl.replaceChildren();
  for (const [k, v, cls] of rows) dl.append(el("dt", {}, L(k)), el("dd", cls ? { class: cls } : {}, v instanceof Node ? v : String(v)));
}
const STATE_BADGE = {
  "unspent-per-node": ["available", "ok"], "spending-in-flight": ["being spent", "warn"],
  "spent-final": ["spent", "neutral"], "refunded": ["returned", "info"], "spent-unverified": ["spent, not yet checked", "warn"],
  "stale-node-data": ["possibly outdated", "warn"],
  "conflicting-data": ["contradicting data", "bad"],
  "state-unknown": ["unknown", "warn"],
};
const ORIGIN_BADGE = { verified: ["checked", "ok"], "unverified-origin": ["not checked", "warn"] };
const TX_BADGE = {
  finalized: ["Completed", "ok"], pending: ["In progress", "warn"], "failed-refunded": ["Failed, money returned", "bad"],
  unverified: ["Not yet checked", "warn"],
};
const SYNC = {
  synchronized: ["Up to date", "ok"],
  "verified-but-possibly-stale": ["Possibly outdated", "warn"],
  unreachable: ["No connection", "bad"],
  conflict: ["Safety stop", "bad"],
  "not-synchronized": ["Connecting…", "warn"],
};
const VIEW_TITLE = { overview: "Overview", send: "Send", receive: "Receive", activity: "Activity", guardian: "Operator earnings",
  vault: "Vault", network: "Network", settings: "Backup & settings" };

// ---------------------------------------------------------------- gate
let STATE = null;
async function boot() {
  try {
    STATE = await api("state");
  } catch (e) {
    $("#gate").hidden = false;
    $("#gate-title").textContent = L("Wallet not reachable");
    $("#gate-lead").textContent = token() ? L("The wallet program on this computer does not answer. Is it running?")
      : L("Open the wallet with the link from the start command. It contains a one-time access key (wallet-ui.token).");
    $("#gate-error").textContent = token() ? e.message : "";
    return;
  }
  $("#gate-net").textContent = L("Test network ") + short(STATE.network_fingerprint);
  if (STATE.unlocked) return enterApp();
  $("#gate").hidden = false;
  $("#app").hidden = true;
  $("#form-unlock").hidden = !STATE.exists;
  $("#onboard").hidden = STATE.exists;
  $("#gate-title").textContent = STATE.exists ? L("Unlock wallet") : L("Welcome to Omunta");
  $("#gate-lead").textContent = STATE.exists ? L("Enter your password to open your wallet.")
    : L("Create a new wallet or restore one you already have.");
  (STATE.exists ? $("#unlock-pass") : $("#create-pass")).focus();
}
function gateError(e) { $("#gate-error").textContent = e.message || String(e); }

$("#form-unlock").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await api("unlock", { passphrase: $("#unlock-pass").value }); $("#unlock-pass").value = ""; $("#gate-error").textContent = ""; enterApp(); }
  catch (e) { gateError(e); }
});
for (const [tab, form, other, otherForm] of [["#tab-create", "#form-create", "#tab-restore", "#form-restore"],
                                             ["#tab-restore", "#form-restore", "#tab-create", "#form-create"]]) {
  $(tab).addEventListener("click", () => {
    $(tab).setAttribute("aria-selected", "true"); $(other).setAttribute("aria-selected", "false");
    $(form).hidden = false; $(otherForm).hidden = true;
    $("#gate-error").textContent = "";
  });
}
$("#form-create").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if ($("#create-pass").value !== $("#create-pass2").value) return gateError(new Error(L("The two passwords are not the same.")));
  try {
    const r = await api("create", { passphrase: $("#create-pass").value });
    $("#create-pass").value = $("#create-pass2").value = "";
    $("#onboard").hidden = true;
    $("#recovery").hidden = false;
    $("#gate-error").textContent = "";
    $("#gate .language").disabled = true;
    $("#recovery-code").textContent = r.recovery_code;
    $("#gate-title").textContent = L("Your recovery code");
    $("#gate-lead").textContent = L("Your wallet is ready. One last important step:");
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
let OV = null, timer = null, VIEW = "overview", failures = 0;
function enterApp() {
  $("#gate").hidden = true;
  $("#app").hidden = false;
  route();
  refresh();
  clearInterval(timer);
  timer = setInterval(refresh, 5000);
  if (STATE) {
    $("#status-net").lastChild.textContent = L("Test network ") + short(STATE.network_fingerprint) + " · " + L("node ") + STATE.node;
    $("#status-lock").textContent = L("Locks itself after ") + Math.round(STATE.idle_lock_seconds / 60) + L(" min without use");
  }
}
function route() {
  const view = (location.hash.slice(1) || "overview").split("/")[0];
  const known = $$("[data-page]").map((s) => s.dataset.page);
  const v = known.includes(view) ? view : "overview";
  VIEW = v;
  for (const s of $$("[data-page]")) s.hidden = s.dataset.page !== v;
  for (const a of $$(".side a")) {
    if (a.dataset.view === v) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  $("#crumb").textContent = L(VIEW_TITLE[v]);
  document.title = L(VIEW_TITLE[v]) + " – Omunta Wallet";
  if (v === "overview" || v === "activity") loadHistory();
  if (v === "network") loadNetwork();
  if (v === "settings") loadAbout();
  const tx = location.hash.match(/^#activity\/([0-9a-f]{64})$/);
  if (tx) showTx(tx[1]); else $("#tx-detail").hidden = true;
  OUI.closeNav();
}
window.addEventListener("hashchange", route);
$("#lock").addEventListener("click", async () => { await api("lock", {}); clearInterval(timer); OV = null; boot(); });

async function refresh() {
  try {
    OV = await api("overview");
  } catch (e) {
    if (/locked/.test(e.message)) { clearInterval(timer); return boot(); }
    // one slow answer is normal while the wallet verifies new certificates; report a lost connection only after two
    setSync(++failures > 1 ? "unreachable" : "not-synchronized", e.message);
    return;
  }
  failures = 0;
  setSync(OV.sync.sync, OV.sync.error);
  $("#conflict").hidden = OV.sync.sync !== "conflict";
  renderOverview();
  renderReceive();
  renderGuardian();
  if (VIEW === "overview") loadHistory();
}
function setSync(state, err) {
  const [label, kind] = SYNC[state] || [state, "warn"];
  const s = $("#sync");
  s.className = "sync " + kind;
  s.querySelector(".label").textContent = L(label);
  const step = OV && OV.sync && OV.sync.verified_step !== undefined ? L("Checked up to step ") + OV.sync.verified_step : "";
  s.title = [step, err].filter(Boolean).join(" · ");
}

function renderOverview() {
  const b = OV.balance;
  $("#bal-spendable").replaceChildren(fmt(b.spendable, { unit: false }), el("span", { class: "unit" }, "OMT"));
  $("#side-balance").textContent = fmt(b.spendable);
  $("#send-available").textContent = fmt(b.spendable);
  $("#bal-coins").textContent = L("Right now there are ") + b.coins + L(" coin(s); the largest is ") + fmt(b.largest_coin) + ".";
  $("#bal-unverified").textContent = fmt(b.unverified_incoming);
  $("#bal-pending").textContent = fmt(b.pending_outgoing);
  const tb = $("#coins tbody");
  tb.replaceChildren();
  const rows = OV.coins.filter((r) => r.state !== "spent-final");
  for (const r of rows) {
    const [ol, ok] = ORIGIN_BADGE[r.origin] || [r.origin, "neutral"];
    const [sl, sk] = STATE_BADGE[r.state] || [r.state, "neutral"];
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
    sel.replaceChildren(...addrs.map((a) => el("option", { value: a.index }, addrLabel(a) + " · " + short(a.address))));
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
function addrLabel(a) {
  // stored labels are "Address N" from older versions; show them in the current language
  const m = /^Address (\d+)$/.exec(a.label || "");
  if (!a.label || m || a.label === "Main") return a.index === 0 ? L("Main address") : L("Address ") + (m ? m[1] : a.index);
  return a.label;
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
  try { await navigator.clipboard.writeText($("#addr-full").textContent); toast(L("Address copied")); }
  catch { toast(L("Copying did not work. Please select the address and copy it by hand.")); }
});
$("#addr-new").addEventListener("click", async () => {
  try {
    const r = await api("address", { label: "Address " + OV.addresses.length });
    selected = r.addresses.length - 1;
    await refresh();
    toast(L("New address created"));
  } catch (e) { toast(e.message); }
});

// ---------------------------------------------------------------- send
let pendingSend = null;
const ADDRESS = /^omt[0-9a-f]{72}$/;
function sendStep(n) {
  $$("#send-steps li").forEach((li, i) => { li.className = i < n ? "done" : i === n ? "on" : ""; });
}
$("#send-qr").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const error = $("#send-error");
  error.textContent = "";
  let bitmap;
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error(L("The picture is too large. Please choose a QR image under 2 MB."));
    bitmap = await createImageBitmap(file);
    const canvas = document.createElement("canvas");
    const scale = Math.min(1, 1200 / Math.max(bitmap.width, bitmap.height));
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const data = jsQR(pixels.data, canvas.width, canvas.height)?.data.trim().toLowerCase();
    if (!data || !ADDRESS.test(data)) throw new Error(L("No Omunta address found in this picture. Please type the address instead."));
    $("#send-to").value = data;
    toast(L("Address taken from the QR code"));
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
  const to = $("#send-to").value.trim().toLowerCase(), amount = normAmount($("#send-amount").value);
  const fee = normAmount($("#send-fee").value) || "0.0001";
  if (!ADDRESS.test(to)) { $("#send-error").textContent = L("This is not a valid Omunta address. It starts with “omt” and is 75 characters long."); return; }
  if (!/^[0-9]+(\.[0-9]{1,8})?$/.test(amount) || /^0+(\.0+)?$/.test(amount)) { $("#send-error").textContent = L("Please enter an amount, for example 1.5."); return; }
  if (!/^[0-9]+(\.[0-9]{1,8})?$/.test(fee)) { $("#send-error").textContent = L("Please enter a valid fee."); return; }
  try {
    const p = await api("plan", { amount, fee });
    pendingSend = { to, amount, fee, memo: $("#send-memo").value, memo_key: $("#send-memokey").value.trim() };
    const total = p.total !== undefined ? BigInt(p.total) - BigInt(p.change) : null;
    kv($("#send-summary"), [["To", el("span", { class: "mono wrap" }, to)],
      ["Amount", fmt(toAtoms(amount))], ["Network fee", fmt(p.fee)],
      ...(total !== null ? [["Total", fmt(total), "total"]] : []),
      ["Change back to you", fmt(p.change)],
      ["Message", pendingSend.memo ? L("private (encrypted)") : L("none")],
      ["Coins used", p.inputs]]);
    $("#form-send").hidden = true; $("#send-review").hidden = false; sendStep(1); $("#send-confirm").focus();
  } catch (e) { $("#send-error").textContent = friendlyError(e.message); }
});
function toAtoms(s) {
  const [w, f = ""] = s.split(".");
  return (BigInt(w) * 100000000n + BigInt((f + "00000000").slice(0, 8))).toString();
}
function friendlyError(msg) {
  if (/insufficient|not enough|exceeds/i.test(msg)) return L("Your available balance is not enough for this amount and the fee.") + " (" + msg + ")";
  return msg;
}
$("#send-back").addEventListener("click", () => { $("#send-review").hidden = true; $("#form-send").hidden = false; sendStep(0); });
$("#send-confirm").addEventListener("click", async () => {
  $("#send-confirm").disabled = true;
  try {
    const r = await api("send", { ...pendingSend, confirm: true });
    $("#send-review").hidden = true;
    sendStep(2);
    const box = $("#send-result");
    box.replaceChildren(
      el("div", { class: "result-icon" }, icon("check")),
      el("h2", {}, L("Payment is on its way")),
      el("p", { class: "muted" }, L("It is usually completed within a few seconds. The wallet marks it as completed only after it has checked the confirmations itself.")),
      el("p", {}, badge("In progress", "warn")),
      el("div", { class: "btn-row" },
        el("a", { class: "btn", href: "#activity/" + r.txid }, icon("clock"), L("Follow the payment")),
        el("button", { class: "btn primary", type: "button", onclick: () => { box.hidden = true; $("#form-send").reset(); $("#form-send").hidden = false; sendStep(0); } }, L("New payment"))));
    box.hidden = false;
    refresh();
  } catch (e) {
    $("#send-review").hidden = true; $("#form-send").hidden = false; sendStep(0); $("#send-error").textContent = friendlyError(e.message);
  } finally { $("#send-confirm").disabled = false; }
});

// ---------------------------------------------------------------- activity
function txLabel(h) {
  return h.direction === "out" ? L("Sent") : h.origin === "claim" ? L("Operator payout") : h.origin === "refund" ? L("Returned to you") : L("Received");
}
function historyRow(h) {
  const [sl, sk] = TX_BADGE[h.status] || [h.status, "neutral"];
  const out = h.direction === "out";
  const li = el("li", h.txid ? { class: "clickable", tabindex: "0", role: "link" } : {},
    el("span", { class: "ico-round " + (h.status === "failed-refunded" ? "bad" : out ? "out" : "in") }, icon(out ? "send" : "receive")),
    el("div", { class: "grow" }, el("div", { class: "title" }, txLabel(h)),
      el("div", { class: "meta" }, badge(sl, sk), el("span", { class: "mono hide-sm" }, short(h.txid || h.coin)))),
    el("div", { class: "num title" + (out ? "" : " amount-in") }, (out ? "−" : "+") + fmt(h.amount)));
  if (h.txid) {
    const go = () => { location.hash = "#activity/" + h.txid; };
    li.addEventListener("click", go);
    li.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  }
  return li;
}
const HIST = new Map();
async function loadHistory() {
  try {
    const r = await api("history");
    for (const h of r.items) if (h.txid) HIST.set(h.txid, h);
    $("#history-list").replaceChildren(...r.items.map(historyRow));
    $("#history-empty").hidden = r.items.length > 0;
    $("#recent").replaceChildren(...r.items.slice(0, 5).map(historyRow));
    $("#recent-empty").hidden = r.items.length > 0;
  } catch (e) { if (!/locked/.test(e.message)) toast(e.message); }
}
async function showTx(tid) {
  const box = $("#tx-detail");
  box.hidden = false;
  box.replaceChildren(el("p", { class: "muted" }, L("Loading…")));
  try {
    const d = await api("tx/" + tid);
    if (!HIST.has(tid)) await loadHistory();
    const h = HIST.get(tid);
    const code = Object.keys(TX_BADGE).find((k) => (d.wallet_status || "").startsWith(k)) || (h && h.status);
    const [sl, sk] = TX_BADGE[code] || [d.wallet_status || "unknown", "neutral"];
    const mine = new Set((OV ? OV.addresses : []).map((a) => a.address.slice(3, 67)));
    const out = h ? h.direction === "out" : false;
    const dl = el("dl", { class: "kv" });
    kv(dl, [["Status", badge(sl, sk)],
      ...(d.tx ? [["Network fee", fmt(d.tx.fee)]] : []),
      ...(d.tx ? d.tx.outputs.map((o) => mine.has(o.owner)
        ? (out ? ["Change back to you", fmt(o.amount)] : ["To you", fmt(o.amount)])
        : ["To", el("span", {}, fmt(o.amount) + " → ", el("span", { class: "mono" }, short(o.owner)))]) : [])]);
    const tech = el("dl", { class: "kv" });
    kv(tech, [["Transaction ID", el("span", { class: "mono wrap" }, d.txid)], ["Checked by this wallet", d.wallet_status],
      ["Status reported by the node", d.server_status || L("unknown")], ["Coins used", d.tx ? d.tx.inputs.length : "–"]]);
    box.replaceChildren(
      el("div", { class: "card-head" }, el("h2", {}, L("Payment details")), el("a", { href: "#activity", class: "btn ghost sm" }, icon("x"), L("Close"))),
      ...(h ? [el("div", { class: "tx-head" },
        el("span", { class: "ico-round " + (out ? "out" : "in") }, icon(out ? "send" : "receive")),
        el("div", { class: "stat" }, el("div", { class: "stat-label" }, txLabel(h)),
          el("div", { class: "stat-value" + (out ? "" : " amount-in") }, (out ? "−" : "+") + fmt(h.amount))))] : []),
      dl,
      el("details", { class: "disclosure" }, el("summary", {}, L("Technical details")), tech));
  } catch (e) { box.replaceChildren(el("p", { class: "error" }, e.message)); }
}

// ---------------------------------------------------------------- guardian (operator earnings)
const G_STATUS = { active: "active", probation: "on probation", candidate: "candidate", retired: "retired", banned: "excluded", evicted: "removed", exiting: "leaving" };
function renderGuardian() {
  const g = OV.guardian;
  $("#guardian-none").hidden = !!g;
  $("#guardian-info").hidden = !g;
  if (!g) return;
  $("#g-available").textContent = fmt(g.available);
  $("#g-locked").textContent = fmt(g.locked);
  $("#g-status").textContent = L(G_STATUS[g.status] || g.status);
  $("#g-seat").textContent = g.seat === null ? L("no seat") : L("seat ") + g.seat + L(" · round ") + g.current_round;
  const policy = g.reward_policy;
  kv($("#g-earn"), [["Role", g.role], ["From new coins", fmt(g.minted)],
    ["From fees", fmt(g.fees)], ["From recycling", fmt(g.recycled)],
    ["Already paid out", fmt(g.claimed)], ["Taken away (penalty)", fmt(g.penalty)],
    ["Audit credit ready to pay out", fmt(g.audit_payable_atoms)],
    ...(g.qualification ? [["Delivered / assigned tasks", g.qualification.delivered + " / " + g.qualification.assigned],
      ["Observed rounds", g.qualification.rounds + " / " + g.qualification.target_rounds],
      ["Admission", L("not possible yet")]] : []),
    ...(policy ? [["Reward model", policy.model],
      ["Guardian to Full Node weight", `${policy.guardian_weight} : 1`],
      ["Guardian minimum share", policy.model === "weighted" ? `${policy.guardian_floor_percent} %` : "–"]] : [])]);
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
    kv($("#net"), [["Network", s.network], ["Network fingerprint", el("span", { class: "mono wrap" }, s.genesis_fingerprint)],
      ["Profile", s.profile + (s.accelerated ? L(" (fast test timing)") : "")],
      ["Registry step", s.step], ["Certified rounds", s.registry.rounds], ["Current reward per round", fmt(s.registry.current_reward)],
      ["Issued so far", fmt(s.registry.issued)], ["Maximum supply", fmt(s.registry.max_supply)], ["Recycling pool", fmt(s.registry.pool)],
      ["Active guardians", s.registry.active], ["Connections of the node", s.peers_connected],
      ["Local supply check", s.supply.conserved ? L("balanced") : L("discrepancy")],
      ["Global coin coverage", s.coin_sync?.global_completeness ?? L("unknown")],
      ["Signature", s.crypto.signature + " via " + s.crypto.backend],
      ["Checked locally by this wallet", n ? L("up to step ") + OV.sync.verified_step : L("no")]]);
  } catch (e) { kv($("#net"), [["Error", e.message]]); }
}
async function loadAbout() {
  kv($("#about"), [["Version", STATE.version], ["Node", STATE.node], ["Network fingerprint", el("span", { class: "mono wrap" }, STATE.network_fingerprint)],
    ["Automatic lock", L("after ") + Math.round(STATE.idle_lock_seconds / 60) + L(" min without use")]]);
  syncThemeSeg();
}
$("#form-backup").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    const r = await api("backup", { passphrase: $("#backup-pass").value });
    const blob = await r.blob();
    const a = el("a", { href: URL.createObjectURL(blob), download: "omunta-wallet-backup.json" });
    document.body.append(a); a.click(); a.remove();
    $("#backup-pass").value = "";
    $("#backup-msg").textContent = L("Backup downloaded. Keep the file and its password in a safe place.");
  } catch (e) { $("#backup-msg").textContent = e.message; }
});
function syncThemeSeg() {
  const t = document.documentElement.dataset.theme || "system";
  for (const b of $$("[data-set-theme]")) b.setAttribute("aria-pressed", String(b.dataset.setTheme === t));
}
for (const b of $$("[data-set-theme]")) b.addEventListener("click", () => { OUI.setTheme(b.dataset.setTheme); syncThemeSeg(); });
$("#theme").addEventListener("click", () => setTimeout(syncThemeSeg));

// ---------------------------------------------------------------- vault keys (v0.31 research)
const VTABS = [["#vtab-new", "#vpanel-new"], ["#vtab-split", "#form-vault-split"], ["#vtab-join", "#form-vault-join"]];
for (const [tab] of VTABS) {
  $(tab).addEventListener("click", () => {
    for (const [t, p] of VTABS) { const on = t === tab; $(t).setAttribute("aria-selected", String(on)); $(p).hidden = !on; }
  });
}
function vaultExplain() {
  const t = Number($("#vault-t").value), n = Number($("#vault-n").value);
  $("#vault-explain").textContent = t > n ? L("You cannot need more slips than you create.")
    : L("Any ") + t + L(" of the ") + n + L(" slips open the vault. With fewer, nothing can be learned about the key.");
}
$("#vault-t").addEventListener("change", vaultExplain);
$("#vault-n").addEventListener("change", vaultExplain);
vaultExplain();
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
  if (t > n) { $("#vault-split-msg").textContent = L("You cannot need more slips than you create."); return; }
  try {
    const r = await api("vault/split", { code: $("#vault-split-code").value, t, n });
    for (const s of r.shares) list.append(el("li", {}, s));
    $("#vault-split-code").value = "";
    $("#vault-split-msg").textContent = L("Slips created. Give each person one slip. A single slip is worthless.");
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
    $("#vault-join-msg").textContent = L("Vault key restored. Owner ID: ") + r.owner;
  } catch (e) { $("#vault-join-msg").textContent = e.message; }
});

boot();
