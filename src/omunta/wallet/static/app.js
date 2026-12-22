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
const VIEW_TITLE = { overview: "Overview", send: "Send", receive: "Receive", activity: "Activity", explorer: "Explorer", guardian: "Operator earnings",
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
let preview = null, session = 0, checking = false;
async function enterApp() {
  const id = ++session;
  checking = false;
  OV = preview = null;
  renderBalances(false);
  setSync("not-synchronized");
  $("#balance-label").textContent = L("Checking balance…");
  $("#gate").hidden = true;
  $("#app").hidden = false;
  clearInterval(timer);
  try {
    const data = await api("balance-preview");
    if (id !== session) return;
    preview = data.preview;
    receiveAddresses = data.addresses || [];
    renderReceive();
    displayActivity(data.activity || [], true);
    renderBalances(false);
  } catch (e) {
    if (id !== session) return;
  }
  refresh();
  route();
  timer = setInterval(() => { if (!document.hidden && !checking) refresh(); }, 5000);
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

  if (v === "network") loadNetwork();
  if (v === "settings") loadAbout();
  const tx = location.hash.match(/^#activity\/([0-9a-f]{64})$/);
  if (tx) showTx(tx[1]); else $("#tx-detail").hidden = true;
  if (v === "explorer") { const [, sub, arg] = location.hash.slice(1).split("/"); showChain(sub, arg); }
  OUI.closeNav();
}
window.addEventListener("hashchange", route);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && timer && !$("#app").hidden && !checking) refresh();
});
$("#lock").addEventListener("click", async () => { await api("lock", {}); location.reload(); });

async function refresh() {
  if (checking) return;
  const id = session;
  checking = true;
  try { await readOverview(id); } finally { if (id === session) checking = false; }
}
async function readOverview(id) {
  try {
    const result = await api("dashboard");
    if (id !== session) return;
    if (result.checking) {
      if (!OV) {
        const progress = result.progress;
        historyState(L("Checking balance…") + (progress ? " " + progress.join(" / ") : ""));
        setTimeout(() => { if (id === session && !document.hidden) refresh(); }, 900);
      }
      return;
    }
    if (id !== session) return;
    OV = result;
    if (OV.sync.sync === "conflict") preview = null;
    else if (OV.preview || OV.sync.sync === "synchronized") preview = OV.preview;
  } catch (e) {
    if (id !== session) return;
    if (/locked/.test(e.message)) { clearInterval(timer); return location.reload(); }
    // one slow answer is normal while the wallet verifies new certificates; report a lost connection only after two
    historyState(L("History may be incomplete."));
    renderBalances(false);
    setSync(++failures > 1 ? "unreachable" : "not-synchronized", e.message);
    return;
  }
  failures = 0;
  setSync(OV.sync.sync, OV.sync.error);
  $("#conflict").hidden = OV.sync.sync !== "conflict";
  renderOverview();
  receiveAddresses = OV.addresses;
  renderReceive();
  renderGuardian();
  if (OV.sync.sync === "conflict") displayActivity([], false);
  else if (OV.sync.sync === "synchronized" || OV.sync.sync === "verified-but-possibly-stale")
    displayActivity(OV.activity, OV.sync.sync !== "synchronized");
  else historyState(L("No connection") + " · " + L("History may be incomplete."));
}
function setSync(state, err) {
  const [label, kind] = SYNC[state] || [state, "warn"];
  const s = $("#sync");
  s.className = "sync " + kind;
  s.querySelector(".label").textContent = L(label);
  const step = OV && OV.sync && OV.sync.verified_step !== undefined ? L("Checked up to step ") + OV.sync.verified_step : "";
  s.title = [step, err].filter(Boolean).join(" · ");
}

function renderBalances(current) {
  const b = current ? OV.balance : null;
  const saved = !current && preview;
  $("#balance-label").textContent = saved ? L("Last observed balance") + " · " +
    L("Observed at step ") + saved.step + " · " + new Date(saved.observed * 1000).toLocaleString()
    : current ? L("Available balance") : L("Balance unavailable until synchronization completes.");
  $("#bal-spendable").replaceChildren(...(current
    ? [fmt(b.spendable, { unit: false }), el("span", { class: "unit" }, "OMT")]
    : ["–"]));
  $("#side-balance").textContent = current ? fmt(b.spendable) : "–";
  if (saved) {
    $("#bal-spendable").replaceChildren(fmt(saved.amount, { unit: false }), el("span", { class: "unit" }, "OMT"));
    $("#side-balance").textContent = "≈ " + fmt(saved.amount);
  }
  $("#send-available").textContent = current ? fmt(b.spendable) : "–";
  $("#bal-coins").textContent = !current
    ? L("Balance unavailable until synchronization completes.")
    : L("Right now there are ") + b.coins + L(" coin(s); the largest is ") + fmt(b.largest_coin) + ".";
  $("#bal-unverified").textContent = current ? fmt(b.unverified_incoming) : "–";
  $("#bal-pending").textContent = current ? fmt(b.pending_outgoing) : "–";
}

function renderOverview() {
  renderBalances(OV.sync.sync === "synchronized");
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
let selected = 0, receiveAddresses = [];
function renderReceive() {
  const sel = $("#addr-select");
  const addrs = receiveAddresses;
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
$("#copy-key").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#addr-kem").textContent); toast(L("Message key copied")); }
  catch { toast(L("Copying did not work. Please select the address and copy it by hand.")); }
});
$("#addr-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#addr-full").textContent); toast(L("Address copied")); }
  catch { toast(L("Copying did not work. Please select the address and copy it by hand.")); }
});
$("#addr-new").addEventListener("click", async () => {
  try {
    const r = await api("address", { label: "Address " + receiveAddresses.length });
    receiveAddresses = r.addresses;
    selected = r.addresses.length - 1;
    renderReceive();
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
    if ($("#send-memo").value && !$("#send-memokey").value.trim())
      throw new Error(L("Enter the recipient’s message key."));
    const p = await api("plan", { amount, fee });
    pendingSend = { to, amount, fee, memo: $("#send-memo").value, memo_key: $("#send-memokey").value.trim() };
    const total = p.total !== undefined ? BigInt(p.total) - BigInt(p.change) : null;
    kv($("#send-summary"), [["To", el("span", { class: "mono wrap" }, to)],
      ["Amount", fmt(toAtoms(amount))], ["Network fee", fmt(p.fee)],
      ...(total !== null ? [["Total", fmt(total), "total"]] : []),
      ["Change back to you", fmt(p.change)],
      ["Message", pendingSend.memo ? el("bdi", { class: "wrap" }, pendingSend.memo) : L("none")],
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
let movements = [], filter = "all", cachedHistory = true;
const stamp = new Intl.DateTimeFormat(language, { dateStyle: "medium", timeStyle: "medium" });
function txLabel(h) {
  if (h.self_payment) return L("Between my addresses");
  return h.direction === "out" ? L("Sent") : h.origin === "claim" ? L("Operator payout") : h.origin === "refund" ? L("Returned to you") : L("Received");
}
function timeLabel(h) {
  if (!h.time) return L("Time unknown");
  return (h.direction === "out" ? L("Sent at") : L("First seen")) + " · " + stamp.format(h.time * 1000);
}
function messageText(h) {
  return h.message || (h.direction === "out" ? L("No local copy of this message.") : L("This message could not be decrypted."));
}
function movementAmount(h) {
  const sign = h.self_payment || h.status !== "finalized" ? "" : h.direction === "out" ? "−" : "+";
  return sign + fmt(h.amount);
}
function historyRow(h) {
  const [sl, sk] = TX_BADGE[h.status] || [h.status, "neutral"];
  const out = h.direction === "out";
  const peer = out ? h.recipient : h.sources?.[0];
  const target = h.coin || h.txid;
  const link = el("a", { class: "movement", href: "#activity/" + target },
    el("span", { class: "ico-round " + (out ? "out" : "in") }, icon(out ? "send" : "receive")),
    el("div", { class: "grow" },
      el("div", { class: "title" }, txLabel(h), peer && el("span", { class: "peer mono" }, short(peer))),
      el("div", { class: "meta" }, timeLabel(h))),
    el("div", { class: "movement-value" },
      el("div", { class: "num title" + (!out && h.status === "finalized" ? " amount-in" : "") }, movementAmount(h)),
      badge(sl, sk)),
    h.has_message && el("div", { class: "movement-message" }, el("strong", {}, L("Message") + "  "), el("bdi", {}, messageText(h))));
  return el("li", {}, link);
}
function historyState(text) {
  for (const id of ["#sync-progress", "#history-state"]) $(id).textContent = text;
}
function displayActivity(items, cached) {
  historyState(cached ? L("History may be incomplete.") : "");
  if (cachedHistory === cached && JSON.stringify(movements) === JSON.stringify(items) && $("#recent").children.length) return;
  movements = items;
  cachedHistory = cached;
  const focus = document.activeElement?.getAttribute("href");
  renderList();
  $("#recent").replaceChildren(...movements.slice(0, 5).map(historyRow));
  $("#recent-empty").hidden = cached || movements.length > 0;
  if (focus?.startsWith("#activity/"))
    $$(".movement").find(a => a.offsetWidth && a.getAttribute("href") === focus)?.focus({ preventScroll: true });
  const tid = location.hash.match(/^#activity\/([0-9a-f]{64})$/);
  if (tid) showTx(tid[1], false);
}
function renderList() {
  const visible = movements.filter(h => filter === "all" || h.direction === filter ||
    (filter === "message" && h.has_message) || (filter === "claim" && h.origin === "claim"));
  $("#history-list").replaceChildren(...visible.map(historyRow));
  $("#history-empty").hidden = visible.length > 0 || (cachedHistory && !movements.length);
}
for (const button of $$("[data-filter]")) button.addEventListener("click", () => {
  filter = button.dataset.filter;
  for (const b of $$("[data-filter]")) b.setAttribute("aria-pressed", String(b === button));
  renderList();
  if (location.hash !== "#activity") location.hash = "#activity";
});
function showTx(tid, focus = true) {
  const box = $("#tx-detail");
  box.hidden = false;
  const h = movements.find(m => m.coin === tid) || movements.find(m => m.txid === tid);
  const close = el("a", { href: "#activity", class: "btn ghost sm" }, icon("x"), L("Close"));
  box.replaceChildren(el("div", { class: "card-head" }, el("h2", {}, L("Payment details")), close));
  if (focus) { close.focus(); box.scrollIntoView({ block: "nearest" }); }
  if (!h) {
    box.append(el("p", { class: "muted" }, cachedHistory ? L("Loading…") : L("No matching payment.")));
    return;
  }
  const [sl, sk] = TX_BADGE[h.status] || [h.status, "neutral"];
  const dl = el("dl", { class: "kv" });
  const full = value => el("bdi", { class: "mono wrap" }, value);
  const out = h.direction === "out";
  kv(dl, [["Status", badge(sl, sk)], [txLabel(h), movementAmount(h)],
    [L("Local time"), timeLabel(h)],
    ...(h.has_message ? [["Message", el("bdi", { class: "wrap" }, messageText(h))]] : []),
    ...(h.sources || []).map(a => [L("Input address"), full(a)]),
    [out ? L("Recipient address") : L("My receiving address"), full(h.recipient)],
    ...(h.fee != null ? [[out ? L("Network fee") : L("Sender’s network fee"), fmt(h.fee)]] : []),
    ...(out && !h.self_payment ? [["Total", fmt(h.amount + h.fee)]] : []),
    ...(h.change ? [["Change back to you", fmt(h.change)], ["Change address", full(h.change_address)]] : [])]);
  const tech = el("dl", { class: "kv" });
  kv(tech, [...(h.txid ? [["Transaction ID", full(h.txid)]] : []),
    ...(h.coin ? [["Coin", full(h.coin)]] : []),
    ...(h.step != null ? [[L("Registry step"), h.step]] : [])]);
  if (h.txid) {
    const button = el("button", { class: "btn sm", type: "button" }, L("Check with node"));
    button.onclick = async () => {
      button.disabled = true;
      try {
        const d = await api("tx/" + h.txid);
        const extra = el("dl", { class: "kv" });
        kv(extra, [["Checked by this wallet", d.wallet_status],
          ["Status reported by the node", d.server_status || L("unknown")]]);
        button.replaceWith(extra);
      } catch (e) { button.disabled = false; toast(e.message); }
    };
    tech.append(el("dt", {}, L("Status")), el("dd", {}, button));
  }
  box.append(dl);
  if (!out) box.append(el("p", { class: "hint" }, L("First seen is when this wallet verified the receipt. The payment may be older.")));
  box.append(el("details", { class: "disclosure" }, el("summary", {}, L("Technical details")), tech));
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

// ---------------------------------------------------------------- block explorer (read-only node data via /api/chain/)
const chain = (path) => api("chain/" + path);
const statBox = (label, value, sub) => el("div", { class: "card stat" }, el("div", { class: "stat-label" }, label), el("div", { class: "stat-value" }, value), sub ? el("div", { class: "stat-sub" }, sub) : "");
const CHAIN_TX = { finalized: ["Confirmed", "ok"], pending: ["Pending", "warn"], "partially-committed": ["Partly confirmed", "warn"], failed: ["Failed", "bad"], "failed-refunded": ["Failed, refunded", "bad"] };
const CHAIN_COIN = { unspent: ["unspent", "ok"], spent: ["spent", "neutral"], "in-flight": ["being spent", "warn"] };
const ctx = (s) => { const [t, k] = CHAIN_TX[s] || [s, "neutral"]; return badge(t, k); };
const ccoin = (s) => { const [t, k] = CHAIN_COIN[s] || [s, "warn"]; return badge(t, k); };
const raw = (o) => el("details", { class: "box expert-only" }, el("summary", {}, L("Technical details (raw data)")), el("pre", { class: "json" }, JSON.stringify(o, null, 2)));
const back = () => el("div", { class: "chain-back" }, el("a", { href: "#explorer", class: "btn ghost sm" }, icon("arrow-left"), L("Explorer overview")));
function ctable(head, rows, numeric = []) {
  return el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, head.map((h, i) => el("th", { scope: "col", class: numeric.includes(i) ? "num" : "" }, L(h))))),
    el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el("td", { class: numeric.includes(i) ? "num" : "" }, c)))))));
}
const clink = (href, text) => el("a", { href, class: "mono" }, text);
function blockRows(records) {
  return el("ul", { class: "list" }, records.map((r) => el("li", { class: "clickable", tabindex: "0", role: "link", onclick: () => { location.hash = "#explorer/block/" + r.step; },
    onkeydown: (e) => { if (e.key === "Enter") location.hash = "#explorer/block/" + r.step; } },
    el("span", { class: "ico-round" }, icon("blocks")),
    el("div", { class: "grow" }, el("div", { class: "title" }, L("Block ") + r.step),
      el("div", { class: "meta" }, r.signers.length + L(" signatures"), r.evidence ? badge("fraud proof", "bad") : "")),
    el("div", { class: "num" }, r.round ? fmt(r.round.reward) : "–"))));
}
const CHAIN_VIEWS = {
  async home() {
    const [s, steps, txs] = await Promise.all([chain("status"), chain("registry/steps?limit=10"), chain("txs?limit=8").catch(() => null)]);
    const from = Math.max(0, s.step - 10);
    return [
      el("div", { class: "grid" }, statBox(L("Latest block"), s.step, s.registry.rounds + L(" rounds confirmed")),
        statBox(L("Coins issued"), fmt(s.registry.issued)), statBox(L("Reward per round"), fmt(s.registry.current_reward)),
        statBox(L("Active guardians"), s.registry.active)),
      el("div", { class: "grid two" },
        el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", {}, L("Latest blocks")), el("a", { href: "#explorer/blocks/" + from, class: "small" }, L("All blocks"))),
          blockRows(steps.records.slice().reverse())),
        el("div", { class: "card" }, el("h2", {}, L("Latest payments")),
          txs && txs.recent.length ? el("ul", { class: "list" }, txs.recent.map((t) => el("li", { class: "clickable", onclick: () => { location.hash = "#explorer/tx/" + t.txid; } },
            el("span", { class: "ico-round out" }, icon("send")),
            el("div", { class: "grow" }, el("div", { class: "title mono" }, short(t.txid)), el("div", { class: "meta" }, ctx(t.status))),
            el("div", { class: "num" }, fmt(t.amount))))) : el("p", { class: "empty" }, L("No payments yet.")))),
      raw(s)];
  },
  async blocks(from) {
    const d = await chain("registry/steps?limit=25&from=" + Number(from || 0));
    const first = d.records.length ? d.records[0].step : 0;
    return [back(), el("div", { class: "card" }, el("h2", {}, L("All blocks")), blockRows(d.records.slice().reverse()),
      el("div", { class: "pager" },
        first + 25 < d.total ? el("a", { href: "#explorer/blocks/" + (first + 25) }, L("← Newer")) : el("span"),
        first > 0 ? el("a", { href: "#explorer/blocks/" + Math.max(0, first - 25) }, L("Older →")) : el("span")))];
  },
  async block(k) {
    const d = await chain("registry/step/" + Number(k));
    const b = d.record.body, qc = d.record.qc;
    const dl = el("dl", { class: "kv" });
    kv(dl, [["Block hash", el("span", { class: "mono wrap" }, qc.value)], ["Previous block", el("span", { class: "mono wrap" }, b.parent)],
      ["Round", b.round ? "slot " + b.round.slot + " · " + b.round.issued_at : L("none")],
      ["Fees", b.fees.length], ["Payouts", b.claims.length], ["Fraud proofs", b.evidence.length],
      ["Membership change", b.change ? b.change.kind || Object.keys(b.change)[0] : L("none")],
      ["Signed by", qc.sigs.map((x) => x[0]).join(", ")]]);
    return [back(), el("div", { class: "grid" }, statBox(L("Block"), k), statBox(L("New coins"), b.round ? fmt(d.summary.round.reward) : "–"),
        statBox(L("Confirmed by"), qc.sigs.length, L("guardian signatures"))),
      el("div", { class: "card" }, el("h2", {}, L("Block details")), dl,
        el("div", { class: "pager" }, Number(k) > 0 ? el("a", { href: "#explorer/block/" + (Number(k) - 1) }, L("← Previous block")) : el("span"),
          el("a", { href: "#explorer/block/" + (Number(k) + 1) }, L("Next block →")))),
      raw(d.record)];
  },
  async tx(id) {
    const d = await chain("tx/" + id);
    const ins = d.tx.inputs.map((c) => [clink("#explorer/coin/" + c.id, short(c.id)), clink("#explorer/address/" + c.owner, short(c.owner)), fmt(c.amount)]);
    const outs = (d.outputs || []).map((o) => [clink("#explorer/coin/" + o.id, short(o.id)), clink("#explorer/address/" + o.owner, short(o.owner)), fmt(o.amount)]);
    return [back(), el("div", { class: "grid" }, statBox(L("Status"), ctx(d.status)), statBox(L("Network fee"), fmt(d.fee))),
      el("div", { class: "card" }, el("h2", {}, L("Transaction ID")), el("div", { class: "copy-field" }, el("code", {}, id))),
      el("div", { class: "card" }, el("h2", {}, L("From (coins spent)")), ctable(["Coin", "Owner", "Amount"], ins, [2])),
      el("div", { class: "card" }, el("h2", {}, L("To (new coins)")), outs.length ? ctable(["Coin", "Owner", "Amount"], outs, [2]) : el("p", { class: "muted" }, L("New coins appear once every spent coin is confirmed."))),
      raw(d)];
  },
  async address(a) {
    const d = await chain("address/" + a);
    return [back(), el("div", { class: "card" }, el("h2", {}, L("Address")), el("div", { class: "copy-field" }, el("code", {}, a))),
      el("div", { class: "grid" }, statBox(L("Balance (unspent)"), fmt(d.unspent), L("as reported by the node")), statBox(L("Coins"), d.coins.length)),
      el("div", { class: "card" }, el("h2", {}, L("Coins of this address")), d.coins.length ? ctable(["Coin", "Amount", "Status", "Spent in"], d.coins.map((c) => [
        clink("#explorer/coin/" + c.coin.id, short(c.coin.id)), fmt(c.coin.amount), ccoin(c.status), c.spent_by ? clink("#explorer/tx/" + c.spent_by, short(c.spent_by)) : "–"]), [1])
        : el("p", { class: "empty" }, L("No coins."))), raw(d)];
  },
  async coin(id) {
    const d = await chain("coin/" + id);
    const dl = el("dl", { class: "kv" });
    kv(dl, [["Coin ID", el("span", { class: "mono wrap" }, id)], ["Owner", clink("#explorer/address/" + d.coin.owner, d.coin.owner)],
      ["Origin", Object.keys(d.coin.origin)[0]], ["Spent in", d.spent_by ? clink("#explorer/tx/" + d.spent_by, short(d.spent_by)) : "–"]]);
    return [back(), el("div", { class: "grid" }, statBox(L("Amount"), fmt(d.coin.amount)), statBox(L("Status"), ccoin(d.status))),
      el("div", { class: "card" }, el("h2", {}, L("Coin")), dl), raw(d)];
  },
};
async function showChain(sub, arg) {
  const box = $("#chain");
  box.replaceChildren(el("p", { class: "muted" }, L("Loading…")));
  try {
    const fn = CHAIN_VIEWS[sub] || CHAIN_VIEWS.home;
    box.replaceChildren(...await fn(arg));
  } catch (e) {
    box.replaceChildren(back(), el("div", { class: "card" }, el("div", { class: "empty" }, icon("search"), L("Not found."), el("span", { class: "hint" }, e.message))));
  }
}
$("#chain-search").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const q = $("#chain-q").value.trim().toLowerCase();
  if (!q) return;
  if (/^\d+$/.test(q)) { location.hash = "#explorer/block/" + q; return; }
  if (ADDRESS.test(q)) { location.hash = "#explorer/address/" + q; return; }
  if (/^[0-9a-f]{64}$/.test(q)) {
    for (const kind of "tx coin address".split(" ")) {
      try { const d = await chain(kind + "/" + q); if (kind !== "address" || d.coins.length) { location.hash = "#explorer/" + kind + "/" + q; return; } } catch { /* try next */ }
    }
  }
  $("#chain").replaceChildren(back(), el("div", { class: "card" }, el("div", { class: "empty" }, icon("search"),
    L("Nothing found. Enter a block number, an address starting with omt, or a 64-character transaction or coin ID."))));
});

// ---------------------------------------------------------------- expert view
function applyExpert(on) { document.body.classList.toggle("expert", on); $("#expert-toggle").checked = on; }
applyExpert(localStorage.getItem("omunta-expert") === "1");
$("#expert-toggle").addEventListener("change", (e) => { localStorage.setItem("omunta-expert", e.target.checked ? "1" : "0"); applyExpert(e.target.checked); });

boot();
