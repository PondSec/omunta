// Omunta Explorer – read-only, hash-routed block explorer. Renders with textContent only.
// Every label is given in English and German via tr(en, de); the language switch re-renders the page.
"use strict";

const ATOMS = 100000000n;
const $ = (s) => document.querySelector(s);
const main = () => $("#main");
let LANG = localStorage.getItem("omunta-lang") || ((navigator.language || "en").startsWith("de") ? "de" : "en");
const tr = (en, de) => (LANG === "de" ? de : en);

async function localRewards(data) {
  const de = LANG === "de";
  const unknown = de ? "unbekannt" : "unknown";
  const op = data.local_operator;
  const title = de ? "Lokale Full Node" : "Local Full Node";
  if (!op) return card(title, el("p", {}, de
    ? "Kein lokales Dienstkonto für dieses Profil." : "No local service account for this profile."));
  const [account, diagnosis] = await Promise.all([
    get("guardian/" + op).catch(() => null),
    get("rewards/diagnosis").catch(() => null),
  ]);
  const last = diagnosis?.operator === op ? diagnosis.rounds[0] : null;
  const next = data.assignment?.operators.includes(op) ? data.assignment.slot : null;
  const amount = (atoms) => atoms == null ? unknown : fmt(atoms);
  return card(title, kv([
    [de ? "Betreiber" : "Operator", op],
    ["Status", account?.status ?? unknown],
    [de ? "Letzte beobachtete Aufgabe (Slot)" : "Last observed task (slot)", last?.slot ?? unknown],
    [de ? "Nächster Einsatz (Slot)" : "Next assignment (slot)", next ?? unknown],
    [de ? "Bestätigte Arbeit" : "Confirmed deliveries", account?.service ?? unknown],
    [de ? "Abrufbar" : "Claimable", amount(account?.available)],
    [de ? "Gesperrte Reserve" : "Locked reserve", amount(account?.locked)],
    [de ? "Ergebnis / Ablehnungsgrund" : "Outcome / rejection reason", last?.[LANG] ?? unknown],
  ]), el("p", { class: "muted" }, de
    ? "Aufgabe und Ergebnis beruhen auf lokalen Beobachtungen seit dem letzten Knotenstart. Der nächste Einsatz hängt vom aktuellen Registerstand ab."
    : "Task and outcome reflect local observations since node startup. The next assignment depends on the current registry state."));
}

async function get(path) {
  const r = await fetch("/v1/" + path);
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || "HTTP " + r.status);
  return d;
}
const fmt = (atoms) => OUI.amount(atoms, LANG);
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
const short = (h) => (typeof h === "string" && h.length > 20 ? h.slice(0, 10) + "…" + h.slice(-6) : String(h ?? ""));
const link = (href, text, mono = true) => el("a", { href, class: mono ? "mono" : "" }, text);
const badge = (t, k) => el("span", { class: "badge " + k }, t);
const card = (title, ...kids) => el("div", { class: "card" }, title ? el("h2", {}, title) : "", ...kids);
const empty = (text) => el("p", { class: "empty" }, text);
function kv(rows) {
  const dl = el("dl", { class: "kv" });
  for (const [k, v] of rows) dl.append(el("dt", {}, k), el("dd", {}, v instanceof Node ? v : String(v)));
  return dl;
}
function table(head, rows, numeric = []) {
  return el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, head.map((h, i) => el("th", { scope: "col", class: numeric.includes(i) ? "num" : "" }, h)))),
    el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el("td", { class: numeric.includes(i) ? "num" : "" }, c)))))));
}
function stat(label, value, sub) {
  return el("div", { class: "card stat" }, el("div", { class: "stat-label" }, label), el("div", { class: "stat-value" }, value), sub ? el("div", { class: "stat-sub" }, sub) : "");
}
const HOME = () => ["#/", tr("Overview", "Übersicht")];
function page(title, crumbs, lead, ...kids) {
  const m = main();
  m.replaceChildren(el("div", { class: "page" },
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, title), lead ? el("p", { class: "lead" }, lead) : "")), ...kids));
  const c = $("#crumbs");
  c.replaceChildren(...[...(crumbs || []), [null, title]].flatMap(([h, t], i) => [
    el("span", { class: "sep" }, "/"), h ? el("a", { href: h }, t) : el("span", { class: "here" }, t)]));
  document.title = title + " – Omunta Explorer";
  m.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
const json = (o) => el("details", { class: "box" }, el("summary", {}, tr("Technical details (raw data)", "Technische Details (Rohdaten)")), el("pre", { class: "json" }, JSON.stringify(o, null, 2)));
const NODE_NOTE = () => el("p", { class: "callout neutral" }, OUI.icon("info"), el("span", {}, tr(
  "These figures come from the connected node. For independent proof, run your own node or use the wallet, which checks confirmations itself.",
  "Diese Zahlen stammen vom verbundenen Knoten. Für einen unabhängigen Nachweis betreibe einen eigenen Knoten oder nutze die Wallet, die Bestätigungen selbst prüft.")));
const STATUS = { active: "ok", probation: "warn", candidate: "info", retired: "neutral", banned: "bad", evicted: "bad", exiting: "warn" };
const STATUS_T = { active: ["active", "aktiv"], probation: ["on probation", "auf Probe"], candidate: ["candidate", "Kandidat"], retired: ["retired", "ausgeschieden"],
  banned: ["excluded", "ausgeschlossen"], evicted: ["removed", "entfernt"], exiting: ["leaving", "tritt aus"] };
const gstatus = (s) => badge(STATUS_T[s] ? tr(...STATUS_T[s]) : s, STATUS[s] || "neutral");
const TXS = { finalized: "ok", pending: "warn", "partially-committed": "warn", failed: "bad", "failed-refunded": "bad" };
const TXS_T = { finalized: ["Confirmed", "Bestätigt"], pending: ["Pending", "Ausstehend"], "partially-committed": ["Partly confirmed", "Teilweise bestätigt"],
  failed: ["Failed", "Fehlgeschlagen"], "failed-refunded": ["Failed, refunded", "Fehlgeschlagen, erstattet"] };
const txstatus = (s) => badge(TXS_T[s] ? tr(...TXS_T[s]) : s, TXS[s] || "neutral");
const COIN_T = { unspent: ["unspent", "nicht ausgegeben"], spent: ["spent", "ausgegeben"], "in-flight": ["being spent", "wird ausgegeben"], locked: ["locked", "gebunden"] };
const coinstatus = (s) => badge(COIN_T[s] ? tr(...COIN_T[s]) : s, s === "unspent" ? "ok" : s === "spent" ? "neutral" : "warn");
const ORIGIN_T = { claim: ["payout", "Auszahlung"], tx: ["payment", "Zahlung"], refund: ["refund", "Erstattung"], genesis: ["genesis", "Genesis"] };
const searchBox = () => {
  const input = el("input", { type: "search", placeholder: tr("Block number, transaction, address (omt…), coin or operator", "Blocknummer, Transaktion, Adresse (omt…), Coin oder Betreiber"), "aria-label": tr("Search", "Suchen"), spellcheck: "false", autocomplete: "off" });
  return el("form", { class: "hero-search", role: "search", onsubmit: (ev) => { ev.preventDefault(); search(input.value); } },
    OUI.icon("search"), input, el("button", { class: "btn primary", type: "submit" }, tr("Search", "Suchen")));
};

// ---------------------------------------------------------------- views
const views = {
  async ""() {
    const [s, sup, steps, txs] = await Promise.all([get("status"), get("supply"), get("registry/steps?limit=8"), get("txs?limit=6").catch(() => null)]);
    const pct = Number((BigInt(sup.issued) * 10000n) / BigInt(sup.max_supply)) / 100;
    page(tr("Omunta Explorer", "Omunta Explorer"), null, tr("Look up blocks, payments and addresses of the Omunta test network.", "Blöcke, Zahlungen und Adressen des Omunta-Testnetzes nachschlagen."),
      searchBox(),
      el("div", { class: "grid" },
        stat(tr("Latest block", "Neuester Block"), s.step, s.registry.rounds + tr(" rounds confirmed", " Runden bestätigt")),
        stat(tr("Coins issued", "Ausgegebene Coins"), fmt(sup.issued), pct.toFixed(2) + tr(" % of the maximum", " % des Maximums")),
        stat(tr("Reward per round", "Vergütung je Runde"), fmt(sup.current_reward), tr("halves at slot ", "halbiert sich bei Slot ") + sup.next_halving_slot),
        stat(tr("Active guardians", "Aktive Guardians"), s.registry.active, s.registry.candidates + tr(" candidates · ", " Kandidaten · ") + s.registry.banned.length + tr(" excluded", " ausgeschlossen"))),
      el("div", { class: "grid two" },
        el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", {}, tr("Latest blocks", "Neueste Blöcke")), link("#/steps", tr("All blocks", "Alle Blöcke"), false)),
          blockList(steps.records.slice().reverse())),
        el("div", { class: "card" }, el("div", { class: "card-head" }, el("h2", {}, tr("Latest payments", "Neueste Zahlungen")), link("#/txs", tr("All payments", "Alle Zahlungen"), false)),
          txs && txs.recent.length ? txList(txs.recent.slice(0, 6)) : empty(tr("No payments yet.", "Noch keine Zahlungen.")))),
      card(tr("Money supply check", "Prüfung der Geldmenge"),
        el("p", { class: "muted" }, tr("Every coin ever issued must be accounted for. Nothing is burned and nothing is created outside the schedule.",
          "Jeder ausgegebene Coin muss nachweisbar sein. Nichts wird vernichtet, nichts außerhalb des Plans erzeugt.")),
        kv([[tr("Balance check", "Mengenprüfung"), sup.conserved ? badge(tr("balanced", "ausgeglichen"), "ok") : badge(tr("VIOLATED", "VERLETZT"), "bad")],
          [tr("Not yet paid out to operators", "Noch nicht an Betreiber ausgezahlt"), fmt(sup.available_credits)], [tr("Locked operator reserves", "Gesperrte Betreiberreserven"), fmt(sup.locked_reserves)],
          [tr("Recycling pool", "Recycling-Pool"), fmt(sup.recycling_pool)], [tr("Unspent coins", "Nicht ausgegebene Coins"), fmt(sup.unspent_coins)], [tr("Payments in progress", "Laufende Zahlungen"), fmt(sup.in_flight)],
          [tr("Confiscated (to the pool, never burned)", "Eingezogen (in den Pool, nie vernichtet)"), fmt(sup.confiscated)], [tr("Burned", "Vernichtet"), fmt(sup.burned)],
          [tr("Not issued (nobody eligible)", "Nicht ausgegeben (niemand berechtigt)"), fmt(sup.unissued)]])),
      NODE_NOTE());
  },

  async steps(q) {
    const from = q.get("from");
    const d = await get("registry/steps?limit=25" + (from ? "&from=" + from : ""));
    const first = d.records.length ? d.records[0].step : 0;
    page(tr("Blocks", "Blöcke"), [HOME()],
      tr("Each block is confirmed by the guardians and records new coins, fees, payouts and membership changes. Payments themselves are confirmed coin by coin.",
        "Jeder Block wird von den Guardians bestätigt und hält neue Coins, Gebühren, Auszahlungen und Mitgliedsänderungen fest. Zahlungen selbst werden Coin für Coin bestätigt."),
      el("div", { class: "card" }, blockTable(d.records.slice().reverse()),
        el("div", { class: "pager" },
          first + 25 < d.total ? link("#/steps?from=" + (first + 25), tr("← Newer", "← Neuer"), false) : el("span"),
          first > 0 ? link("#/steps?from=" + Math.max(0, first - 25), tr("Older →", "Älter →"), false) : el("span"))));
  },

  async step(q, k) {
    const d = await get("registry/step/" + k);
    const b = d.record.body, qc = d.record.qc;
    page(tr("Block ", "Block ") + k, [HOME(), ["#/steps", tr("Blocks", "Blöcke")]], null,
      el("div", { class: "grid" },
        stat(tr("New coins", "Neue Coins"), b.round ? fmt(d.summary.round.reward) : "–", b.round ? "slot " + b.round.slot : tr("no round in this block", "keine Runde in diesem Block")),
        stat(tr("Confirmed by", "Bestätigt von"), qc.sigs.length, tr("guardian signatures", "Guardian-Signaturen")),
        stat(tr("Fees · payouts", "Gebühren · Auszahlungen"), b.fees.length + " · " + b.claims.length),
        stat(tr("Fraud proofs", "Betrugsbeweise"), b.evidence.length)),
      card(tr("Block details", "Blockdetails"), kv([
        [tr("Block hash", "Block-Hash"), el("span", { class: "mono wrap" }, qc.value)], [tr("Previous block", "Vorheriger Block"), Number(k) > 0 ? link("#/step/" + (Number(k) - 1), short(b.parent)) : el("span", { class: "mono" }, short(b.parent))],
        [tr("Configuration version", "Konfigurationsversion"), b.version], [tr("Voting view", "Abstimmungsrunde"), qc.view],
        [tr("Round", "Runde"), b.round ? "slot " + b.round.slot + " · " + b.round.issued_at : tr("none (change only)", "keine (nur Änderung)")],
        [tr("Membership change", "Mitgliedsänderung"), b.change ? b.change.kind || Object.keys(b.change)[0] : tr("none", "keine")],
        [tr("Signed by", "Signiert von"), el("span", {}, qc.sigs.map((s) => s[0]).join(", "))]])),
      el("div", { class: "pager" },
        Number(k) > 0 ? link("#/step/" + (Number(k) - 1), tr("← Previous block", "← Vorheriger Block"), false) : el("span"),
        link("#/step/" + (Number(k) + 1), tr("Next block →", "Nächster Block →"), false)),
      json(d.record));
  },

  async txs() {
    const d = await get("txs?limit=50");
    page(tr("Payments", "Zahlungen"), [HOME()],
      tr("A payment is confirmed when every coin it spends is confirmed. If one cannot be confirmed, all of them are refunded.",
        "Eine Zahlung ist bestätigt, wenn jeder verwendete Coin bestätigt ist. Klappt das bei einem nicht, werden alle erstattet."),
      card(tr("Waiting at this node", "Wartend bei diesem Knoten"), d.pending.length ? table([tr("Transaction", "Transaktion"), tr("Status", "Status")], d.pending.map((t) => [link("#/tx/" + t.txid, short(t.txid)), txstatus("pending")])) : empty(tr("Nothing waiting.", "Nichts wartet."))),
      card(tr("Recent payments", "Letzte Zahlungen"), d.recent.length ? table([tr("Transaction", "Transaktion"), tr("Coins in", "Coins ein"), tr("Coins out", "Coins aus"), tr("Amount", "Betrag"), tr("Fee", "Gebühr"), tr("Status", "Status")],
        d.recent.map((t) => [link("#/tx/" + t.txid, short(t.txid)), t.inputs, t.outputs, fmt(t.amount), fmt(t.fee), txstatus(t.status)]), [3, 4]) : empty(tr("No payments yet.", "Noch keine Zahlungen."))));
  },

  async tx(q, id) {
    const d = await get("tx/" + id);
    const ins = d.tx.inputs.map((c) => {
      const cert = d.certificates[c.id];
      const st = !cert ? badge(tr("not confirmed yet", "noch nicht bestätigt"), "warn") : cert.value === id ? badge(tr("confirmed for this payment", "für diese Zahlung bestätigt"), "ok") : badge(tr("used elsewhere", "anderweitig verwendet"), "bad");
      return [link("#/coin/" + c.id, short(c.id)), link("#/address/" + c.owner, short(c.owner)), fmt(c.amount), st];
    });
    const outs = (d.outputs || []).map((o) => [link("#/coin/" + o.id, short(o.id)), link("#/address/" + o.owner, short(o.owner)), fmt(o.amount), o.memo ? tr("private message", "private Nachricht") : ""]);
    const total = (d.outputs || []).reduce((s, o) => s + BigInt(o.amount), 0n);
    page(tr("Payment", "Zahlung"), [HOME(), ["#/txs", tr("Payments", "Zahlungen")]], null,
      el("div", { class: "grid" }, stat(tr("Status", "Status"), txstatus(d.status)), stat(tr("Amount moved", "Bewegter Betrag"), d.outputs && d.outputs.length ? fmt(total) : "–"),
        stat(tr("Fee", "Gebühr"), fmt(d.fee), d.fee_absorbed ? tr("collected in a block", "in einem Block verbucht") : "")),
      card(tr("Transaction ID", "Transaktions-ID"), el("div", { class: "copy-field" }, el("code", {}, id))),
      card(tr("From (coins spent)", "Von (verwendete Coins)"), table([tr("Coin", "Coin"), tr("Owner", "Besitzer"), tr("Amount", "Betrag"), tr("Confirmation", "Bestätigung")], ins, [2])),
      card(tr("To (new coins)", "An (neue Coins)"), outs.length ? table([tr("Coin", "Coin"), tr("Owner", "Besitzer"), tr("Amount", "Betrag"), ""], outs, [2]) : el("p", { class: "muted" }, tr("New coins appear once every spent coin is confirmed.", "Neue Coins erscheinen, sobald jeder verwendete Coin bestätigt ist."))),
      json(d));
  },

  async coin(q, id) {
    const d = await get("coin/" + id);
    const o = Object.keys(d.coin.origin)[0];
    page(tr("Coin", "Coin"), [HOME()], tr("A coin is a single amount owned by one address.", "Ein Coin ist ein einzelner Betrag, der einer Adresse gehört."),
      el("div", { class: "grid" }, stat(tr("Amount", "Betrag"), fmt(d.coin.amount)), stat(tr("Status", "Status"), coinstatus(d.status)), stat(tr("Origin", "Herkunft"), ORIGIN_T[o] ? tr(...ORIGIN_T[o]) : o)),
      card(null, kv([[tr("Coin ID", "Coin-ID"), el("span", { class: "mono wrap" }, id)], [tr("Owner", "Besitzer"), link("#/address/" + d.coin.owner, d.coin.owner)],
        [tr("Spent in", "Ausgegeben in"), d.spent_by ? link("#/tx/" + d.spent_by, d.spent_by) : "–"]])), json(d));
  },

  async address(q, a) {
    const d = await get("address/" + a);
    page(tr("Address", "Adresse"), [HOME()], null,
      card(null, el("div", { class: "copy-field" }, el("code", {}, a))),
      el("div", { class: "grid" }, stat(tr("Balance (unspent)", "Guthaben (nicht ausgegeben)"), fmt(d.unspent), tr("as reported by the node", "laut Knoten")), stat(tr("Coins", "Coins"), d.coins.length)),
      card(tr("Coins of this address", "Coins dieser Adresse"), d.coins.length ? table([tr("Coin", "Coin"), tr("Amount", "Betrag"), tr("Status", "Status"), tr("Spent in", "Ausgegeben in")], d.coins.map((c) => [
        link("#/coin/" + c.coin.id, short(c.coin.id)), fmt(c.coin.amount), coinstatus(c.status), c.spent_by ? link("#/tx/" + c.spent_by, short(c.spent_by)) : "–"]), [1])
        : empty(tr("No coins.", "Keine Coins."))),
      card(null, kv([[tr("Owner key ID", "Schlüssel-ID des Besitzers"), el("span", { class: "mono wrap" }, d.owner)]])));
  },

  async emissions() {
    const d = await get("emissions?limit=50");
    page(tr("New coins", "Neue Coins"), [HOME()],
      tr("New coins follow a fixed schedule: 20 OMT per round, halving every 420 420 slots. Each round pays the guardians that proved their service; 54 % can be paid out, 46 % goes into a locked reserve.",
        "Neue Coins folgen einem festen Plan: 20 OMT je Runde, Halbierung alle 420 420 Slots. Jede Runde bezahlt die Guardians, die ihren Dienst nachgewiesen haben; 54 % sind auszahlbar, 46 % gehen in eine gesperrte Reserve."),
      card(null, table([tr("Block", "Block"), "Slot", tr("Issued at", "Ausgegeben um"), tr("Reward", "Vergütung"), tr("Paid guardians", "Bezahlte Guardians"), tr("On probation", "Auf Probe")], d.rounds.slice(0, 60).map((r) => [
        link("#/step/" + r.step, r.step, false), r.slot, r.issued_at, fmt(r.reward), r.service.length, r.probation.length]), [3])));
  },

  async rewards() {
    const data = await get("rewards");
    const policy = data.policy;
    const last = policy?.last;
    page(tr("Rewards", "Vergütung"), [HOME()], tr("How each round's reward is split between guardians and full nodes.", "Wie die Vergütung jeder Runde zwischen Guardians und Full Nodes aufgeteilt wird."),
      await localRewards(data),
      card(tr("Rule fixed at network start", "Beim Netzstart festgelegte Regel"), kv([[tr("Profile", "Profil"), data.profile],
        [tr("Model", "Modell"), policy?.model ?? tr("legacy registry", "bisheriges Register")],
        [tr("Weights (guardian : full node)", "Gewichte (Guardian : Full Node)"), policy ? `${policy.guardian_weight} : ${policy.full_node_weight}` : "–"],
        [tr("Guardian minimum share", "Mindestanteil Guardians"), ["weighted", "weighted-cursor"].includes(policy?.model) ? `${policy.guardian_floor_percent} %` : "–"],
        [tr("Approved full node operators", "Freigegebene Full-Node-Betreiber"), policy?.registered_full_operators ?? 0],
        [tr("Audit credit ready to pay out", "Auszahlbare Prüfgutschrift"), fmt(data.audit_payable_atoms)]])),
      ...(data.assignment?.tasks ? [card(tr("Next data fragments", "Nächste Datenfragmente"),
        table([tr("Operator", "Betreiber"), tr("Range", "Bereich"), tr("Task", "Auftrag")], Object.entries(data.assignment.tasks).map(([op, task]) =>
          [link("#/guardian/" + op, op.slice(0, 14)), task.index, task.id.slice(0, 16)])))] : []),
      ...(last ? [card(tr("Last confirmed slot", "Zuletzt bestätigter Slot"), kv([["Slot", last.slot],
        [tr("Guardian budget", "Guardian-Budget"), fmt(last.guardian_budget)], [tr("Full node budget", "Full-Node-Budget"), fmt(last.full_budget)],
        [tr("Paid to guardians", "An Guardians gezahlt"), fmt(last.guardian_paid)], [tr("Paid to full nodes", "An Full Nodes gezahlt"), fmt(last.full_paid)],
        [tr("Verified deliveries", "Geprüfte Lieferungen"), `${last.full_delivered} / ${last.full_assigned}`]]))] : []));
  },

  async guardians() {
    const d = await get("guardians");
    page(tr("Guardians", "Guardians"), [HOME()],
      tr("Guardians confirm the blocks of the network. Declared regions and labels are self-reported and do not prove independent operators.",
        "Guardians bestätigen die Blöcke des Netzes. Angegebene Regionen und Namen sind Selbstauskünfte und belegen keine unabhängigen Betreiber."),
      card(null, table([tr("Seat", "Sitz"), tr("Name", "Name"), tr("Status", "Status"), tr("Region", "Region"), tr("Ready to pay out", "Auszahlbar"), tr("Locked reserve", "Gesperrte Reserve"), tr("Last service", "Letzter Dienst")], d.guardians.map((g) => [
        g.seat || "–", link("#/guardian/" + g.op, g.label || short(g.op), false), gstatus(g.status),
        g.region, fmt(g.available), fmt(g.locked), g.last_service_round]), [4, 5])));
  },

  async guardian(q, op) {
    const g = await get("guardian/" + op);
    page(g.label || "Guardian", [HOME(), ["#/guardians", tr("Guardians", "Guardians")]], null,
      el("div", { class: "grid" }, stat(tr("Status", "Status"), gstatus(g.status)), stat(tr("Ready to pay out", "Auszahlbar"), fmt(g.available)), stat(tr("Locked reserve", "Gesperrte Reserve"), fmt(g.locked))),
      card(tr("Identity", "Identität"), kv([[tr("Operator", "Betreiber"), el("span", { class: "mono wrap" }, g.op)], [tr("Seat", "Sitz"), g.seat || "–"], [tr("Region", "Region"), g.region],
        [tr("Current signing key", "Aktueller Signaturschlüssel"), el("span", { class: "mono wrap" }, g.current_key_id)],
        [tr("Network key", "Netzwerkschlüssel"), el("span", { class: "mono wrap" }, g.p2p_key_id)], [tr("Admitted in round", "Aufgenommen in Runde"), g.admitted_round],
        [tr("Conviction", "Verurteilung"), g.conviction ? JSON.stringify(g.conviction) : tr("none", "keine")]])),
      card(tr("Earnings and reserve", "Einnahmen und Reserve"), kv([[tr("From new coins", "Aus neuen Coins"), fmt(g.minted)], [tr("From fees", "Aus Gebühren"), fmt(g.fees)], [tr("From recycling", "Aus Recycling"), fmt(g.recycled)],
        [tr("Already paid out", "Bereits ausgezahlt"), fmt(g.claimed)], [tr("Confiscated", "Eingezogen"), fmt(g.penalty)]])),
      card(tr("Key history", "Schlüsselverlauf"), table([tr("Key ID", "Schlüssel-ID"), tr("From version", "Ab Version"), tr("To version", "Bis Version")], g.keys.map((k) => [el("span", { class: "mono" }, short(k.key_id)), k.from_version ?? "genesis", k.to_version ?? tr("current", "aktuell")]))),
      card(tr("Upcoming reserve releases", "Nächste Reservefreigaben"), g.upcoming_releases.length ? table([tr("Round", "Runde"), tr("Amount", "Betrag")], g.upcoming_releases.slice(0, 20).map(([r, a]) => [r, fmt(a)]), [1]) : empty(tr("None", "Keine"))));
  },

  async evidence() {
    const d = await get("evidence");
    page(tr("Fraud proofs", "Betrugsbeweise"), [HOME()],
      tr("Only cryptographic proof counts: two conflicting signatures from the same key. A confirmed conviction excludes the identity and moves its locked reserve into the recycling pool. Accusations without proof have no effect.",
        "Es zählt nur ein kryptografischer Beweis: zwei widersprüchliche Signaturen desselben Schlüssels. Eine bestätigte Verurteilung schließt die Identität aus und verschiebt ihre gesperrte Reserve in den Recycling-Pool. Vorwürfe ohne Beweis bleiben wirkungslos."),
      card(tr("Certified convictions", "Bestätigte Verurteilungen (Certified convictions)"), d.convictions.length ? table([tr("Operator", "Betreiber"), tr("Seat", "Sitz"), tr("Moved to pool", "In den Pool verschoben"), tr("Proof", "Beweis")], d.convictions.map((c) => [
        link("#/guardian/" + c.op, short(c.op)), c.seat || "–", fmt(c.confiscated), el("span", { class: "mono" }, short(c.evidence))]), [2]) : empty(tr("None", "Keine"))),
      card(tr("Checked locally, not yet in a block", "Lokal geprüft, noch in keinem Block"), d.pending_local.length ? json(d.pending_local) : empty(tr("None", "Keine"))));
  },

  async quorum() {
    const d = await get("quorum");
    page(tr("Voting thresholds", "Abstimmungsschwellen"), [HOME()], d.interpretation,
      card(tr("Thresholds of the current configuration", "Schwellen der aktuellen Konfiguration"), kv([[tr("Configuration version", "Konfigurationsversion"), d.version], [tr("Seats", "Sitze"), d.seats], [tr("Regions", "Regionen"), d.regions + " (" + d.region_sizes.join(", ") + ")"],
        ...(d.quorum_rule === "q7" ? [[tr("Quorum rule", "Quorumsregel"), "Q7 (v28-q7): " + d.rule], [tr("Minimum signers", "Mindestzahl Signaturen"), d.flat_threshold + tr(" of ", " von ") + d.seats],
          [tr("Regional / local thresholds", "Regionale / lokale Schwellen"), tr("not used by Q7", "bei Q7 nicht verwendet")]] :
        [[tr("Flat threshold", "Einfache Schwelle"), d.flat_threshold + tr(" of ", " von ") + d.seats], [tr("Regional threshold", "Regionale Schwelle"), d.regional_threshold + tr(" of ", " von ") + d.regions + tr(" regions", " Regionen")],
        [tr("Local thresholds", "Lokale Schwellen"), d.local_thresholds.join(", ")]]),
        [tr("Keys needed for two conflicting confirmations", "Schlüssel für zwei widersprüchliche Bestätigungen"), d.combined_min_conflict_keys + tr(" (exact minimum)", " (exaktes Minimum)")],
        [tr("Keys that can stop progress", "Schlüssel, die den Fortschritt stoppen können"), d.min_blocking_keys], [tr("Eligible seats", "Berechtigte Sitze"), d.eligible_seats.join(", ")]])),
      card(tr("Declared shared dependencies", "Angegebene gemeinsame Abhängigkeiten"), kv([[tr("Basis", "Grundlage"), d.dependency_exposure.declared_only ? tr("self-declared tags only (not verified)", "nur Selbstauskünfte (nicht geprüft)") : tr("measured", "gemessen")],
        [tr("Smallest shared dependency that could break safety", "Kleinste gemeinsame Abhängigkeit, die die Sicherheit brechen könnte"), d.dependency_exposure.safety_break ? JSON.stringify(d.dependency_exposure.safety_break) : tr("none declared", "keine angegeben")],
        [tr("…that could stop progress", "…die den Fortschritt stoppen könnte"), d.dependency_exposure.liveness_break ? JSON.stringify(d.dependency_exposure.liveness_break) : tr("none declared", "keine angegeben")]])));
  },

  async network() {
    const [s, p, g] = await Promise.all([get("status"), get("peers"), get("genesis")]);
    page(tr("Node & connections", "Knoten & Verbindungen"), [HOME()], null,
      card(tr("Connected node", "Verbundener Knoten"), kv([[tr("Name", "Name"), s.name], [tr("Role", "Rolle"), s.role], [tr("Network", "Netz"), s.network], [tr("Profile", "Profil"), s.profile],
        [tr("Network fingerprint", "Netz-Fingerabdruck"), el("span", { class: "mono wrap" }, s.genesis_fingerprint)], [tr("Signature", "Signatur"), s.crypto.signature + " (" + s.crypto.backend + ", " + s.crypto.openssl + ")"],
        [tr("Classical fallback", "Klassischer Ersatz"), s.crypto.classical_fallback ? tr("YES", "JA") : tr("none", "keiner")], [tr("Safety stop", "Sicherheitsstopp"), Object.keys(s.halted).length ? badge(tr("STOPPED", "GESTOPPT"), "bad") : tr("no", "nein")],
        [tr("Global coin coverage", "Globale Coin-Abdeckung"), s.coin_sync?.global_completeness ?? tr("unknown", "unbekannt")]])),
      card(tr("Connections of this node", "Verbindungen dieses Knotens"), el("p", { class: "hint" }, p.note),
        table([tr("Address", "Adresse"), tr("Role", "Rolle"), tr("Network key", "Netzwerkschlüssel"), tr("Direction", "Richtung")], p.connected.map((x) => [x.addr, x.role, el("span", { class: "mono" }, short(x.key_id)), x.outbound ? tr("outgoing", "ausgehend") : tr("incoming", "eingehend")]))),
      card(tr("Network start (genesis)", "Netzstart (Genesis)"), kv([[tr("Network", "Netz"), g.genesis.network], [tr("Protocol", "Protokoll"), g.genesis.protocol],
        [tr("Start", "Start"), new Date(g.genesis.start_unix * 1000).toLocaleString(LANG === "de" ? "de-DE" : "en-GB")], [tr("Founding operators", "Gründungsbetreiber"), g.genesis.operators.length],
        [tr("Premine", "Vorab-Ausgabe"), fmt(g.genesis.premine)], [tr("Founder allocation", "Gründeranteil"), fmt(g.genesis.founder_allocation)]])), json(g.genesis));
  },
};

function blockList(records) {
  return el("ul", { class: "list" }, records.map((r) => el("li", {},
    el("span", { class: "ico-round" }, OUI.icon("blocks")),
    el("div", { class: "grow" }, el("div", { class: "title" }, link("#/step/" + r.step, tr("Block ", "Block ") + r.step, false)),
      el("div", { class: "meta" }, r.signers.length + tr(" signatures", " Signaturen"), r.evidence ? badge(tr("fraud proof", "Betrugsbeweis"), "bad") : "", r.change ? badge(r.change, "info") : "")),
    el("div", { class: "num" }, r.round ? fmt(r.round.reward) : "–"))));
}
function txList(list) {
  return el("ul", { class: "list" }, list.map((t) => el("li", {},
    el("span", { class: "ico-round out" }, OUI.icon("send")),
    el("div", { class: "grow" }, el("div", { class: "title" }, link("#/tx/" + t.txid, short(t.txid))), el("div", { class: "meta" }, txstatus(t.status))),
    el("div", { class: "num" }, fmt(t.amount)))));
}
// ---------------------------------------------------------------- v0.25 economic security (DE/EN)
const I18N = {
  en: {
    title: "Economic Security", nav: "Economic Security",
    intro: "Economic deterrence of the connected network, computed from the verified reserve book. ESI = (C + R·P·V) / G. The target ESI ≥ 10 is a research requirement, not an established standard. A high ESI never replaces a consensus guarantee, and the reserve is no evidence of independent operators.",
    status: "Status", reasons: "Why", gain: "Reference gain G (OMT)", apply: "Compute", gainHint: "Maximum plausible gross gain of an attack. Without G the ESI stays UNKNOWN; the coverable gain is shown regardless.",
    reserve: "Security reserve", total: "Total security reserve (locked)", free: "Free (unallocated)", bound: "Obligation-bound", pending: "Pending release", finalized: "Finalized release (matured)", confiscated: "Confiscated", pool: "Recycling pool", earned: "Total earned", available: "Available balance",
    noBinding: "This profile has no exclusive reserve binding (v25-secure required): bound reserve and ESI inputs are UNKNOWN.",
    esi: "ESI by category", cat: "Category", p: "P", v: "V", esiv: "ESI", cover: "Max. covered gain (target)",
    MODEL: "Model value (assumption)", OBSERVED: "Observed point estimate", CONSERVATIVE: "Confidence lower bound", GUARANTEED: "Guaranteed value",
    rInfo: "R = smallest exclusive current-epoch reserve of any conflicting coalition", coalition: "Coalition size (min. conflicting seats)",
    cond: "Conditional bound (not a guarantee)", condText: "If every assumption below held, the coverable gain would be", unverified: "assumptions unverified — therefore not GUARANTEED",
    meas: "Sanction measurements", trials: "Valid trials", period: "Measurement", quality: "Data quality", scope: "Scope", rev: "Code revision", group: "Group", succ: "Successes", lower: "Lower bound",
    labScope: "isolated lab simulation (not this network)", noMeas: "No measurement report loaded.",
    history: "Development over time", locked: "Locked reserve", boundS: "Bound reserve", poolS: "Recycling pool", round: "Round", noHistory: "No samples yet.", tableView: "Table view",
    conc: "Guardian concentration (as far as provable)", overlap: "Min. quorum overlap (seats)", block: "Min. blocking seats", avail: "Required availability", nonq: "Largest non-quorum seat set", vlow: "Loss share bound V (recapture)", mand: "Credentials with a mandate", maxm: "Max. mandates of one credential", hhi: "HHI of mandates", concNote: "Seat and credential counts only; one person can hold several credentials.",
    obligations: "Open reserve obligations", op: "Operator", epoch: "Epoch", amount: "Amount", deadline: "Proof deadline", st: "Status",
    S: { UNKNOWN: "UNKNOWN", INSUFFICIENT_DATA: "INSUFFICIENT DATA", BELOW_TARGET: "BELOW TARGET", MODEL_TARGET_MET: "MODEL TARGET MET (model only)", OBSERVED_TARGET_MET: "OBSERVED TARGET MET", GUARANTEED: "GUARANTEED" },
  },
  de: {
    title: "Wirtschaftliche Sicherheit", nav: "Wirtschaftliche Sicherheit",
    intro: "Wirtschaftliche Abschreckung des verbundenen Netzes, berechnet aus dem verifizierten Reservebuch. ESI = (C + R·P·V) / G. Das Ziel ESI ≥ 10 ist eine Forschungsanforderung, kein etablierter Standard. Ein hoher ESI ersetzt keine Konsensgarantie, und die Reserve belegt keine unabhängigen Betreiber.",
    status: "Status", reasons: "Begründung", gain: "Bezugsgewinn G (OMT)", apply: "Berechnen", gainHint: "Maximal plausibler Bruttovorteil eines Angriffs. Ohne G bleibt der ESI UNKNOWN; der absicherbare Vorteil wird trotzdem angezeigt.",
    reserve: "Sicherheitsreserve", total: "Gesamte Sicherheitsreserve (gesperrt)", free: "Frei (nicht gebunden)", bound: "Verpflichtungsgebunden", pending: "Ausstehende Freigabe", finalized: "Abgeschlossene Freigabe (gereift)", confiscated: "Beschlagnahmt", pool: "Recycling-Pool", earned: "Insgesamt verdient", available: "Verfügbares Guthaben",
    noBinding: "Dieses Profil hat keine exklusive Reservebindung (v25-secure nötig): gebundene Reserve und ESI-Eingaben sind UNKNOWN.",
    esi: "ESI nach Kategorie", cat: "Kategorie", p: "P", v: "V", esiv: "ESI", cover: "Max. absicherbarer Vorteil (Ziel)",
    MODEL: "Modellwert (Annahme)", OBSERVED: "Beobachteter Punktschätzer", CONSERVATIVE: "Konfidenzuntergrenze", GUARANTEED: "Garantiewert",
    rInfo: "R = kleinste exklusive Reserve der laufenden Epoche einer beliebigen Konfliktkoalition", coalition: "Koalitionsgröße (min. Konfliktsitze)",
    cond: "Bedingte Schranke (keine Garantie)", condText: "Gälten alle Annahmen unten, wäre der absicherbare Vorteil", unverified: "Annahmen nicht verifiziert — daher nicht GUARANTEED",
    meas: "Sanktionierungsmessungen", trials: "Gültige Versuche", period: "Messung", quality: "Datenqualität", scope: "Geltungsbereich", rev: "Code-Revision", group: "Gruppe", succ: "Erfolge", lower: "Untergrenze",
    labScope: "isolierte Laborsimulation (nicht dieses Netz)", noMeas: "Kein Messbericht geladen.",
    history: "Entwicklung über die Zeit", locked: "Gesperrte Reserve", boundS: "Gebundene Reserve", poolS: "Recycling-Pool", round: "Runde", noHistory: "Noch keine Messpunkte.", tableView: "Tabellenansicht",
    conc: "Guardian-Konzentration (soweit belegbar)", overlap: "Min. Quorumsüberschneidung (Sitze)", block: "Min. blockierende Sitze", avail: "Erforderliche Verfügbarkeit", nonq: "Größte Sitzmenge ohne Quorum", vlow: "Schranke Verlustanteil V (Rückfluss)", mand: "Credentials mit Mandat", maxm: "Max. Mandate eines Credentials", hhi: "HHI der Mandate", concNote: "Nur Sitz- und Credential-Zahlen; eine Person kann mehrere Credentials halten.",
    obligations: "Offene Reserveverpflichtungen", op: "Betreiber", epoch: "Epoche", amount: "Betrag", deadline: "Beweisfrist", st: "Status",
    S: { UNKNOWN: "UNBEKANNT", INSUFFICIENT_DATA: "UNZUREICHENDE DATEN", BELOW_TARGET: "UNTER ZIEL", MODEL_TARGET_MET: "MODELLZIEL ERREICHT (nur Modell)", OBSERVED_TARGET_MET: "BEOBACHTETES ZIEL ERREICHT", GUARANTEED: "GARANTIERT" },
  },
};
const T = (k) => I18N[LANG][k] ?? I18N.en[k] ?? k;
// German renderings of fixed English sentences returned by /v1/economics; unknown text is shown unchanged.
const API_DE = {
  "measurement series incomplete": "Messreihe unvollständig",
  "measured in an isolated lab simulation, not on this network": "in einer isolierten Laborsimulation gemessen, nicht in diesem Netz",
  "no measurement series": "keine Messreihe",
  "no complete measurement for this network": "keine vollständige Messung für dieses Netz",
  "no sanction measurement report loaded": "kein Sanktionsmessbericht geladen",
  "conservative bound below target": "konservative Schranke unter dem Ziel",
  "no category has all inputs": "keine Kategorie hat alle Eingaben",
  "guarantee assumptions verified": "Garantieannahmen verifiziert",
  "guaranteed value needs verified assumptions": "Garantiewert braucht verifizierte Annahmen",
  "complete series but conservative inputs unknown": "Messreihe vollständig, konservative Eingaben aber unbekannt",
  "no reference gain G given": "kein Bezugsgewinn G angegeben",
  "MODEL = declared planning values; OBSERVED = point estimates; CONSERVATIVE = Bonferroni Clopper-Pearson lower bound and worst observed loss share; GUARANTEED = no probabilistic assumption (P = 0 unless every assumption is verified)":
    "MODEL = deklarierte Planungswerte; OBSERVED = Punktschätzer; CONSERVATIVE = Bonferroni-Clopper-Pearson-Untergrenze und schlechtester beobachteter Verlustanteil; GUARANTEED = keine Wahrscheinlichkeitsannahme (P = 0, solange nicht jede Annahme verifiziert ist)",
  "Seat and credential counts only. The reserve is not evidence of independent operators.": "Nur Sitz- und Credential-Zahlen. Die Reserve belegt keine unabhängigen Betreiber.",
  "isolated deterministic simulation (SimNet) with real node logic and signatures; one process, simulated latency/loss; not a field measurement":
    "isolierte deterministische Simulation (SimNet) mit echter Knotenlogik und Signaturen; ein Prozess, simulierte Latenz/Verluste; keine Feldmessung",
};
const TA = (s) => (LANG === "de" && API_DE[s]) || s;
// Only measured or proven attainment is green; unknown is never green.
const ESI_BADGE = { GUARANTEED: "ok", OBSERVED_TARGET_MET: "ok", MODEL_TARGET_MET: "neutral", INSUFFICIENT_DATA: "warn", UNKNOWN: "warn", BELOW_TARGET: "bad" };
const maybe = (a) => (a === null || a === undefined ? "UNKNOWN" : fmt(a));

function parseOmt(text) {
  const t = text.trim();
  if (!/^\d{1,9}(\.\d{1,8})?$/.test(t)) return null;
  const [w, f = ""] = t.split(".");
  return (BigInt(w) * ATOMS + BigInt((f + "00000000").slice(0, 8))).toString();
}

function lineChart(rows, series) {
  // one y-axis (OMT), shared x (round); crosshair tooltip; table view below
  const W = 720, H = 220, L = 70, R = 12, Tp = 10, B = 26;
  const xs = rows.map((r) => r.rounds);
  const vals = rows.flatMap((r) => series.map((s) => Number(BigInt(r[s.key] ?? 0) / 1000000n) / 100));
  const xmin = Math.min(...xs), xmax = Math.max(...xs, xmin + 1), ymax = Math.max(1e-8, ...vals) * 1.1;
  const X = (x) => L + (x - xmin) / (xmax - xmin) * (W - L - R), Y = (y) => Tp + (1 - y / ymax) * (H - Tp - B);
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", series.map((s) => s.label).join(", "));
  const add = (tag, attrs, text) => { const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text !== undefined) e.textContent = text; svg.append(e); return e; };
  for (let i = 0; i <= 4; i++) {
    const y = ymax * i / 4;
    add("line", { x1: L, x2: W - R, y1: Y(y), y2: Y(y), class: "gridline" });
    add("text", { x: L - 6, y: Y(y) + 4, "text-anchor": "end", class: "axis" }, y.toFixed(y < 10 ? 2 : 0));
  }
  add("text", { x: L, y: H - 6, class: "axis" }, xmin); add("text", { x: W - R, y: H - 6, "text-anchor": "end", class: "axis" }, xmax + " " + T("round"));
  for (const s of series) {
    const pts = rows.map((r) => `${X(r.rounds).toFixed(1)},${Y(Number(BigInt(r[s.key] ?? 0) / 1000000n) / 100).toFixed(1)}`).join(" ");
    add("polyline", { points: pts, fill: "none", class: "stroke-" + s.cls, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" });
  }
  const cross = add("line", { y1: Tp, y2: H - B, class: "cross", "stroke-width": 1, visibility: "hidden" });
  const wrap = el("div", { class: "chart" });
  const tip = el("div", { class: "tip", hidden: "" });
  const hit = add("rect", { x: L, y: Tp, width: W - L - R, height: H - Tp - B, fill: "transparent" });
  hit.addEventListener("mousemove", (ev) => {
    const box = svg.getBoundingClientRect();
    const x = (ev.clientX - box.left) / box.width * W;
    let best = rows[0];
    for (const r of rows) if (Math.abs(X(r.rounds) - x) < Math.abs(X(best.rounds) - x)) best = r;
    cross.setAttribute("x1", X(best.rounds)); cross.setAttribute("x2", X(best.rounds)); cross.setAttribute("visibility", "visible");
    tip.replaceChildren(el("div", {}, T("round") + " " + best.rounds), ...series.map((s) => el("div", {}, el("i", { class: "swatch " + s.cls }), s.label + ": " + maybe(best[s.key]))));
    tip.hidden = false;
    tip.style.left = Math.min(box.width - 220, (X(best.rounds) / W) * box.width + 12) + "px"; tip.style.top = "8px";
  });
  hit.addEventListener("mouseleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
  wrap.append(svg, tip);
  return el("div", {},
    el("div", { class: "legend" }, series.map((s) => el("span", {}, el("i", { class: s.cls }), s.label))),
    wrap,
    el("details", {}, el("summary", {}, T("tableView")),
      table([T("round"), ...series.map((s) => s.label)], rows.map((r) => [r.rounds, ...series.map((s) => maybe(r[s.key]))]), series.map((_, i) => i + 1))));
}

views.economics = async function (q) {
  const gain = q.get("gain");
  const d = await get("economics" + (gain ? "?gain=" + gain : ""));
  const sec = d.security, rs = d.reserve;
  const input = el("input", { id: "gain", inputmode: "decimal", placeholder: "0.1", value: gain ? fmt(gain).replace(" OMT", "").replace(/ /g, "") : "" });
  const form = el("form", { class: "gain-form", onsubmit: (ev) => {
    ev.preventDefault();
    const a = parseOmt(input.value);
    location.hash = "#/economics" + (a && a !== "0" ? "?gain=" + a : "");
  } }, el("div", { class: "stack" }, el("label", { for: "gain" }, T("gain")), input), el("button", { class: "btn primary" }, T("apply")));
  const cats = ["MODEL", "OBSERVED", "CONSERVATIVE", "GUARANTEED"];
  const esiRows = cats.map((c) => [T(c), sec.inputs.P[c] ?? "UNKNOWN", sec.inputs.V[c] ?? "UNKNOWN",
    sec.results[c].display, sec.covered_gain[c].atoms === null ? "UNKNOWN" : fmt(sec.covered_gain[c].atoms)]);
  const m = sec.measurement, st = m.statistics;
  const cond = sec.conditional_guarantee;
  const hist = d.history || [];
  const cq = d.concentration.quorum, mand = d.concentration.mandates;
  page(T("title"), [HOME()], null,
    el("p", { class: "note" }, T("intro")),
    card(T("status"), el("div", { class: "esi-status" }, badge(I18N[LANG].S[sec.status] || sec.status, ESI_BADGE[sec.status] || "warn"),
      el("div", {}, el("strong", {}, "ESI ≥ " + sec.target), el("ul", {}, sec.reasons.map((r) => el("li", {}, TA(r)))))),
      el("p", { class: "hint" }, T("gainHint")), form),
    card(T("reserve"), rs.exclusive_binding ? "" : el("p", { class: "note" }, T("noBinding")), kv([
      [T("total"), fmt(rs.locked)], [T("free"), maybe(rs.unallocated)], [T("bound"), maybe(rs.obligation_bound)],
      [T("pending"), maybe(rs.pending_release)], [T("finalized"), maybe(rs.finalized_release)],
      [T("confiscated"), fmt(rs.confiscated)], [T("pool"), fmt(rs.recycling_pool)],
      [T("earned"), fmt(rs.total_earned)], [T("available"), fmt(rs.available)]])),
    card(T("esi"), el("p", { class: "hint" }, T("rInfo") + ": " + maybe(sec.inputs.R) + " · " + T("coalition") + ": " + (sec.inputs.min_conflict ?? "–") + " · C = 0"),
      table([T("cat"), T("p"), T("v"), T("esiv"), T("cover")], esiRows, [1, 2, 3, 4]),
      el("p", { class: "hint" }, TA(sec.categories_note)),
      cond ? el("details", {}, el("summary", {}, T("cond")),
        el("p", {}, T("condText") + " " + maybe(cond.max_covered_gain_atoms) + " (P = " + cond.P + ", V = " + cond.V + ") — " + T("unverified")),
        el("ol", { class: "assumptions" }, cond.assumptions.map((a) => el("li", {}, a)))) : ""),
    card(T("meas"), st ? el("div", {}, kv([[T("trials"), st.trials + " (" + st.successes + " ✓)"], [T("scope"), m.scope === "lab-sim" ? T("labScope") : m.scope],
      [T("quality"), m.data_quality ? TA(m.data_quality) : "–"], [T("rev"), (m.git_revision || []).join(", ")], ["α", st.alpha_total + " · " + st.alpha_group + " / " + T("group")]]),
      table([T("group"), T("succ"), T("lower")], Object.entries(st.groups).map(([g, r]) => [g, r.successes + " / " + r.trials, r.lower]), [1, 2]))
      : el("p", { class: "empty" }, T("noMeas"))),
    card(T("history"), hist.length > 1 ? lineChart(hist, [
      { key: "locked", label: T("locked"), color: "--series-1", cls: "s1" }, { key: "bound", label: T("boundS"), color: "--series-2", cls: "s2" },
      { key: "pool", label: T("poolS"), color: "--series-3", cls: "s3" }]) : el("p", { class: "empty" }, T("noHistory"))),
    card(T("conc"), kv([[T("overlap"), cq.min_quorum_overlap], [T("block"), cq.min_blocking_keys], [T("avail"), cq.required_available_seats + " / " + cq.seats],
      [T("nonq"), cq.max_non_quorum], [T("vlow"), sec.recapture.v_lower ?? "–"],
      ...(mand ? [[T("mand"), mand.credentials_with_mandate + " / " + mand.credentials], [T("maxm"), mand.max_mandates_one_credential], [T("hhi"), mand.hhi_mandates]] : [])]),
      el("p", { class: "hint" }, T("concNote"))),
    card(T("obligations"), d.obligations.length ? table([T("op"), T("epoch"), T("amount"), T("deadline"), T("st")],
      d.obligations.slice(0, 40).map((o) => [link("#/guardian/" + o.op, short(o.op)), o.epoch, fmt(o.amount), o.deadline,
        badge(o.status, o.status === "open" ? "info" : o.status === "confiscated" ? "bad" : "neutral")]), [2, 3]) : el("p", { class: "empty" }, "–")));
};

// ---------------------------------------------------------------- v0.26 decentralization (DE/EN)
const DEC = {
  en: {
    nav: "Decentralization", title: "Decentralization",
    intro: "Seat, credential and admission-cohort figures of the connected network, each with its provenance. Different keys or credentials never prove different operators, so no figure here is a guarantee of decentralization and no overall security percentage is shown.",
    legend: "Status of a figure", seats: "Guardian seats", total: "Seats (geometry)", active: "Active guardians", vacant: "Vacant seats", oneSeat: "At most one seat per credential",
    rotation: "Rotation and mandates", pool: "Candidate pool", qualified: "Qualified candidates", slots: "Mandates per election", generation: "Mandate generation (handovers)", version: "Configuration version", election: "Last election", next: "Next rotation (round)", snapshot: "Next snapshot (round)", pending: "Plan pending handover", transitional: "Transitional mandates", waitMean: "Average current wait (rounds)", waitMax: "Longest current wait (rounds)", halt: "Halt reason", sModel: "Model (A = FIFO v0.25, F = v0.26)", sPop: "Candidate population", sGroup: "Max. seats of one campaign group", sWait: "Mean wait (elections)", sNever: "Share never elected", overdueN: "overdue mandates", electionN: "election",
    mandates: "Distribution of past mandates", dist: "Credentials by number of mandates", gini: "Gini (mandates)", hhi: "HHI (mandates, credentials)", never: "Qualified, never elected",
    cohorts: "Concentration by admission cohort", enforced: "Cohort cap enforced", crounds: "Cohort length (rounds)", cap: "Seat cap per cohort", rec: "Recommended cap", byCohort: "Seats by cohort", maxCohort: "Max. seats of one cohort", distinct: "Distinct cohorts", genesis: "Seats of the genesis cohort", bound: "Bound for a coherent group", toBlock: "cohorts needed to block", toConflict: "cohorts needed for conflicting certificates", spanBlock: "min. admission span to block (rounds)",
    conc: "Concentration by kind", keys: "Keys", creds: "Credentials", seatC: "Seats", org: "Declared organisations", ops: "Actual operators",
    quorum: "Quorum overlap and availability", overlap: "Min. overlap of two certificates (seats)", blocking: "Min. blocking seats", required: "Required available seats", reserve: "Availability reserve (seats)", margin: "Liveness margin", regions: "Regional distribution", region: "Region", rseats: "Seats", ractive: "Active",
    esi: "Effect on economic security", vs: "Loss share V, v0.25 bound (static attacker)", vd: "Loss share V, v0.26 bound (A1 only)", used: "Used for CONSERVATIVE",
    sim: "Research simulation (not this network)", none: "–", value: "Value", status: "Status", source: "Source",
  },
  de: {
    nav: "Dezentralisierung", title: "Dezentralisierung",
    intro: "Sitz-, Credential- und Eintrittskohorten-Kennzahlen des verbundenen Netzes, jeweils mit Herkunft. Verschiedene Schlüssel oder Credentials belegen nie verschiedene Betreiber; keine Zahl hier ist eine Garantie für Dezentralisierung, und es gibt keine Gesamt-Sicherheitsprozentzahl.",
    legend: "Status einer Kennzahl", seats: "Guardian-Sitze", total: "Sitze (Geometrie)", active: "Aktive Guardians", vacant: "Freie Sitze", oneSeat: "Höchstens ein Sitz je Credential",
    rotation: "Rotation und Mandate", pool: "Kandidatenpool", qualified: "Qualifizierte Kandidaten", slots: "Mandate je Wahl", generation: "Mandatsgeneration (Übergaben)", version: "Konfigurationsversion", election: "Letzte Wahl", next: "Nächste Rotation (Runde)", snapshot: "Nächster Stichtag (Runde)", pending: "Plan wartet auf Übergabe", transitional: "Übergangsmandate", waitMean: "Durchschnittliche aktuelle Wartezeit (Runden)", waitMax: "Längste aktuelle Wartezeit (Runden)", halt: "Haltgrund", sModel: "Modell (A = FIFO v0.25, F = v0.26)", sPop: "Kandidatenpopulation", sGroup: "Max. Sitze einer Kampagnengruppe", sWait: "Mittlere Wartezeit (Wahlen)", sNever: "Anteil nie gewählt", overdueN: "überfällige Mandate", electionN: "Wahl",
    mandates: "Verteilung bisheriger Mandate", dist: "Credentials nach Anzahl Mandate", gini: "Gini (Mandate)", hhi: "HHI (Mandate, Credentials)", never: "Qualifiziert, nie gewählt",
    cohorts: "Konzentration nach Eintrittskohorte", enforced: "Kohortenobergrenze aktiv", crounds: "Kohortenlänge (Runden)", cap: "Sitzobergrenze je Kohorte", rec: "Empfohlene Obergrenze", byCohort: "Sitze nach Kohorte", maxCohort: "Max. Sitze einer Kohorte", distinct: "Verschiedene Kohorten", genesis: "Sitze der Genesis-Kohorte", bound: "Schranke für eine zusammenhängende Gruppe", toBlock: "Kohorten nötig für eine Blockade", toConflict: "Kohorten nötig für widersprüchliche Zertifikate", spanBlock: "min. Eintrittszeitraum für eine Blockade (Runden)",
    conc: "Konzentration nach Art", keys: "Schlüssel", creds: "Credentials", seatC: "Sitze", org: "Deklarierte Organisationen", ops: "Tatsächliche Betreiber",
    quorum: "Quorumsüberschneidung und Verfügbarkeit", overlap: "Min. Überschneidung zweier Zertifikate (Sitze)", blocking: "Min. blockierende Sitze", required: "Erforderliche verfügbare Sitze", reserve: "Verfügbarkeitsreserve (Sitze)", margin: "Liveness-Marge", regions: "Regionale Verteilung", region: "Region", rseats: "Sitze", ractive: "Aktiv",
    esi: "Auswirkung auf die wirtschaftliche Sicherheit", vs: "Verlustanteil V, Schranke v0.25 (statischer Angreifer)", vd: "Verlustanteil V, Schranke v0.26 (nur A1)", used: "Verwendet für CONSERVATIVE",
    sim: "Forschungssimulation (nicht dieses Netz)", none: "–", value: "Wert", status: "Status", source: "Herkunft",
  },
};
const DT = (k) => DEC[LANG][k] ?? DEC.en[k] ?? k;
const PROV = {
  en: { VERIFIED: "VERIFIED", MEASURED: "MEASURED", SIMULATED: "SIMULATED", CONDITIONAL: "CONDITIONAL", UNKNOWN: "UNKNOWN", INSUFFICIENT_DATA: "INSUFFICIENT DATA" },
  de: { VERIFIED: "VERIFIZIERT", MEASURED: "GEMESSEN", SIMULATED: "SIMULIERT", CONDITIONAL: "BEDINGT", UNKNOWN: "UNBEKANNT", INSUFFICIENT_DATA: "UNZUREICHENDE DATEN" },
};
const PROV_TIP = {
  en: { VERIFIED: "follows from certified registry state and a protocol rule", MEASURED: "observed in this node's state", SIMULATED: "research simulation, not this network", CONDITIONAL: "bound under stated assumptions", UNKNOWN: "the protocol cannot know this", INSUFFICIENT_DATA: "too little history" },
  de: { VERIFIED: "folgt aus zertifiziertem Registry-Zustand und einer Protokollregel", MEASURED: "im Zustand dieses Knotens beobachtet", SIMULATED: "Forschungssimulation, nicht dieses Netz", CONDITIONAL: "Schranke unter genannten Annahmen", UNKNOWN: "das Protokoll kann dies nicht wissen", INSUFFICIENT_DATA: "zu wenig Historie" },
};
// No green on this page: VERIFIED states a registry fact, not decentralization.
const PROV_BADGE = { VERIFIED: "info", MEASURED: "neutral", SIMULATED: "neutral", CONDITIONAL: "warn", UNKNOWN: "warn", INSUFFICIENT_DATA: "warn" };
const pbadge = (st) => { const b = badge(PROV[LANG][st] || st, "prov " + (PROV_BADGE[st] || "warn")); b.title = PROV_TIP[LANG][st] || ""; b.dataset.status = st; return b; };
const show = (v) => (v === null || v === undefined ? "–" : typeof v === "boolean" ? (v ? "✓" : "✗") : typeof v === "object" ? JSON.stringify(v) : String(v));
function frow(label, f) { return f ? [label, show(f.value), pbadge(f.status), f.source] : [label, "–", pbadge("UNKNOWN"), ""]; }
function ftable(rows) { return el("div", { class: "dec-table" }, table([DT("value"), "", DT("status"), DT("source")], rows.map((r) => [r[0], r[1], r[2], el("span", { class: "hint" }, r[3])]))); }
// halt objects carry full credential ids; show the reason and how many mandates are overdue
function haltRow(label, f) {
  if (!f || !f.value || typeof f.value !== "object") return frow(label, f);
  const v = f.value, n = (v.overdue || []).length;
  return [label, (v.reason || "–") + (n ? " · " + n + " " + DT("overdueN") : "") + " · " + DT("electionN") + " " + v.election, pbadge(f.status), f.source];
}

views.decentralization = async function () {
  const d = await get("decentralization");
  const S = d.seats, Qr = d.quorum, R = d.rotation, M = d.mandates, C = d.cohorts, K = d.concentration, E = d.esi_impact;
  if (!S || !Qr || !K || !E) {
    page(DT("title"), [HOME()], null, card(null, el("div", { class: "empty" }, OUI.icon("info"),
      tr("The connected network does not publish these figures. They exist only in the research profiles from v0.26 on.",
        "Das verbundene Netz veröffentlicht diese Kennzahlen nicht. Es gibt sie nur in den Forschungsprofilen ab v0.26."))), json(d));
    return;
  }
  const legend = el("div", { class: "prov-legend" }, d.statuses.map((st) => el("span", {}, pbadge(st), " ", PROV_TIP[LANG][st])));
  const sections = [
    el("p", { class: "note" }, DT("intro")),
    card(DT("legend"), legend),
    card(DT("seats"), ftable([frow(DT("total"), S.total), frow(DT("active"), S.active), frow(DT("vacant"), S.vacant), frow(DT("oneSeat"), S.one_seat_per_credential)])),
  ];
  if (R) sections.push(card(DT("rotation"), ftable([frow(DT("pool"), R.candidate_pool), frow(DT("qualified"), R.qualified_candidates),
    frow(DT("slots"), R.mandates_per_election), frow(DT("generation"), R.generation), frow(DT("version"), R.config_version),
    frow(DT("election"), R.election), frow(DT("next"), R.next_election_round), frow(DT("snapshot"), R.next_snapshot_round),
    frow(DT("pending"), R.plan_pending), frow(DT("transitional"), R.transitional_mandates),
    frow(DT("waitMean"), R.current_wait_mean_rounds), frow(DT("waitMax"), R.current_wait_max_rounds), haltRow(DT("halt"), R.halt)])));
  if (M) sections.push(card(DT("mandates"), ftable([frow(DT("dist"), M.distribution), frow(DT("gini"), M.gini), frow(DT("hhi"), M.hhi), frow(DT("never"), M.never_elected_qualified)])));
  if (C) {
    const rows = [frow(DT("enforced"), C.enforced), frow(DT("crounds"), C.cohort_rounds), frow(DT("cap"), C.seat_cap), frow(DT("rec"), C.recommended_cap),
      frow(DT("byCohort"), C.seats_by_cohort), frow(DT("maxCohort"), C.max_seats_one_cohort), frow(DT("distinct"), C.distinct_cohorts), frow(DT("genesis"), C.genesis_cohort_seats)];
    if (C.group_bound) {
      const b = C.group_bound.value;
      rows.push([DT("bound"), b.formula + " · " + b.cohorts_needed_to_block + " " + DT("toBlock") + " · " + (b.cohorts_needed_for_conflict ?? "–") + " " + DT("toConflict") + " · " + DT("spanBlock") + ": " + b.min_admission_span_to_block_rounds, pbadge(C.group_bound.status), C.group_bound.source]);
    }
    sections.push(card(DT("cohorts"), ftable(rows)));
  }
  sections.push(card(DT("conc"), ftable([frow(DT("keys"), K.keys), frow(DT("creds"), K.credentials), frow(DT("seatC"), K.seats), frow(DT("org"), K.organisations_declared), frow(DT("ops"), K.operators)])));
  sections.push(card(DT("quorum"), ftable([frow(DT("overlap"), Qr.min_overlap), frow(DT("blocking"), Qr.min_blocking), frow(DT("required"), Qr.required_available),
    frow(DT("reserve"), Qr.availability_reserve), frow(DT("margin"), Qr.live_margin)]),
    el("h3", {}, DT("regions")), table([DT("region"), DT("rseats"), DT("ractive")], Qr.regions.map((r) => [r.region, r.seats, r.active]), [1, 2])));
  sections.push(card(DT("esi"), ftable([frow(DT("vs"), E.v_static), frow(DT("vd"), E.v_dynamic)]), el("p", { class: "hint" }, DT("used") + ": " + E.used_for_conservative)));
  if (d.simulated) sections.push(card(DT("sim"), el("p", {}, pbadge(d.simulated.status), " ", d.simulated.source),
    d.simulated.value ? table([DT("sModel"), DT("sPop"), DT("sGroup"), DT("sWait"), DT("sNever")], d.simulated.value.map((r) => [r.model, r.population, r.max_group_seats ?? "–", r.mean_wait ?? "–", r.never_share ?? "–"]), [1, 2, 3, 4]) : ""));
  sections.push(el("p", { class: "hint" }, d.note), json(d));
  page(DT("title"), [HOME()], null, ...sections);
};


// ---------------------------------------------------------------- v0.32 consensus & decentralization (DE/EN)
const CI18N = {
  en: { nav: "Consensus & Decentralization", title: "Consensus & Decentralization",
    lab: "Research lab profile. Not fit for a main network. Every value carries its provenance.",
    labels: { OBSERVED: "observed", COMPUTED: "computed", SIMULATED: "simulated", MODELLED: "modelled", ASSUMED: "assumed", UNKNOWN: "unknown" },
    now: "Current configuration", rule: "Quorum rule", guardians: "Guardians", geom: "Geometry (seats per region)", regions: "Per region",
    region: "Region", seats: "Seats", eligible: "Eligible", version: "Configuration version",
    guar: "Exact guarantees of the rule", minq: "Minimum quorum", tol: "Guaranteed static fault tolerance (seats)",
    block: "Minimum blocking seats", nonq: "Largest non-quorum", glob: "Global intersection (seats)", reg: "Regional intersection",
    regf: (r) => `≥ ${r.seats} common seats in ≥ ${r.regions} regions`, params: "Parameters (T, F, d, h, r)", fmet: "Target F = ⌊0.3·N⌋ met",
    cap: "Capacity", capnow: "Eligible seats can certify", qual: "Qualified PoCC capacity",
    recon: "Reconfiguration", ladder: "Ladder (guardians)", next: "Next planned step", blocked: "Why it waits", policy: "Policy (lab defaults)",
    nextf: (x) => `${x.guardians} guardians after ${x.confirmed_periods} confirmed periods with ≥ ${x.needs_qualified_per_region} qualified per region`,
    model: "Modelled security (not a guarantee)", frac: "Largest studied adversary share meeting the 1 % / 30-year risk bound",
    assum: "Security assumptions", open: "Open research problems", meas: "Measurements", yes: "yes", no: "no", none: "none" },
  de: { nav: "Konsens & Dezentralisierung", title: "Konsens & Dezentralisierung",
    lab: "Forschungs-Laborprofil. Nicht für ein Hauptnetz geeignet. Jeder Wert nennt seine Herkunft.",
    labels: { OBSERVED: "beobachtet", COMPUTED: "berechnet", SIMULATED: "simuliert", MODELLED: "modelliert", ASSUMED: "angenommen", UNKNOWN: "unbekannt" },
    now: "Aktuelle Konfiguration", rule: "Quorumsregel", guardians: "Guardians", geom: "Geometrie (Sitze je Region)", regions: "Je Region",
    region: "Region", seats: "Sitze", eligible: "Berechtigt", version: "Konfigurationsversion",
    guar: "Exakte Garantien der Regel", minq: "Mindestquorum", tol: "Garantierte statische Ausfalltoleranz (Sitze)",
    block: "Minimal blockierende Sitze", nonq: "Größte Menge ohne Quorum", glob: "Globale Schnittgarantie (Sitze)", reg: "Regionale Schnittgarantie",
    regf: (r) => `≥ ${r.seats} gemeinsame Sitze in ≥ ${r.regions} Regionen`, params: "Parameter (T, F, d, h, r)", fmet: "Ziel F = ⌊0,3·N⌋ erreicht",
    cap: "Kapazität", capnow: "Berechtigte Sitze können zertifizieren", qual: "Qualifizierte PoCC-Kapazität",
    recon: "Rekonfiguration", ladder: "Stufen (Guardians)", next: "Nächste geplante Stufe", blocked: "Warum gewartet wird", policy: "Regeln (Laborvorgaben)",
    nextf: (x) => `${x.guardians} Guardians nach ${x.confirmed_periods} bestätigten Perioden mit ≥ ${x.needs_qualified_per_region} Qualifizierten je Region`,
    model: "Modellierte Sicherheit (keine Garantie)", frac: "Größter untersuchter Angreiferanteil, der die 1-%-/30-Jahre-Risikoschranke einhält",
    assum: "Sicherheitsannahmen", open: "Offene Forschungsprobleme", meas: "Messwerte", yes: "ja", no: "nein", none: "keiner" },
};
const CT = (k) => CI18N[LANG][k] ?? CI18N.en[k] ?? k;
function lv(x, fmtf) {
  const v = x == null ? null : x.value;
  const shown = v === null || v === undefined ? "–" : fmtf ? fmtf(v) : typeof v === "boolean" ? (v ? CT("yes") : CT("no")) : typeof v === "object" ? JSON.stringify(v) : String(v);
  const lab = x && x.label ? x.label : "UNKNOWN";
  const span = el("span", {}, shown, " ", badge(CT("labels")[lab] || lab, { OBSERVED: "ok", COMPUTED: "info", SIMULATED: "warn", MODELLED: "warn", ASSUMED: "warn", UNKNOWN: "bad" }[lab] || "info"));
  if (x && x.note) span.append(el("div", { class: "hint" }, x.note));
  return span;
}
views.consensus = async function () {
  const d = await get("consensus");
  const r = d.reconfiguration;
  const sections = [
    card(null, el("p", { class: "warn-text" }, CT("lab")), el("p", {}, d.profile)),
    card(CT("now"), kv([[CT("rule"), lv(d.quorum_rule)], [CT("guardians"), lv(d.guardians)], [CT("geom"), lv(d.geometry, (g) => g.join(" · "))],
      [CT("version"), lv(d.config_version)]]),
      el("h3", {}, CT("regions")), table([CT("region"), CT("seats"), CT("eligible")], d.per_region.value.map((x) => [x.region, x.seats, x.eligible]), [1, 2])),
    card(CT("guar"), kv([[CT("minq"), lv(d.min_quorum)], [CT("tol"), lv(d.static_tolerance)], [CT("block"), lv(d.min_blocking)],
      [CT("nonq"), lv(d.max_non_quorum)], [CT("glob"), lv(d.global_overlap)], [CT("reg"), lv(d.regional_overlap, (v) => CT("regf")(v))],
      ...(d.parameters ? [[CT("params"), lv(d.parameters, (p) => `T=${p.T}, F=${p.F}, d=${p.d}, h=${p.h}, r=${p.r}`)], [CT("fmet"), lv(d.target_F_met)]] : [])])),
    card(CT("cap"), kv([[CT("capnow"), lv(d.capacity_now)], [CT("qual"), lv(d.qualified_capacity)]])),
    ...(d.profile.startsWith("v32-pocc") ? [card(LANG === "de" ? "Grenzen der Sybil-Resistenz" : "Sybil resistance limits",
      el("p", { class: "warn-text" }, LANG === "de"
        ? "Der Anteil gemeinsam kontrollierter Kapazität ist unbekannt. Ein Betreiber kann mehrere Sitze kontrollieren. Weder getrennte Schlüssel noch volle Besetzung belegen unabhängige Betreiber. Kosten und Ausfallverhalten im WAN sind nicht unabhängig bestätigt."
        : "The share of capacity under common control is unknown. One operator may control multiple seats. Separate keys and full occupancy do not establish independent ownership. WAN costs and failure behaviour lack independent verification."))] : []),
    card(CT("recon"), kv([[CT("ladder"), lv(r.ladder, (l) => l.join(" → "))], [CT("next"), lv(r.next, (x) => CT("nextf")(x))],
      ...(r.phase ? [["Phase", lv(r.phase)]] : []),
      [CT("blocked"), lv(r.blocked_reason)], [CT("policy"), lv(r.policy)]])),
    card(CT("model"), kv([[CT("frac"), lv(d.modelled_adversary_fraction, (f) => f || CT("none"))]])),
    card(CT("meas"), kv([[CT("meas"), lv(d.measured, (m) => m.source)]])),
    card(CT("assum"), el("ul", {}, (d.assumptions[LANG] || d.assumptions.en).map((t) => el("li", {}, t)))),
    card(CT("open"), el("ul", {}, (d.open_problems[LANG] || d.open_problems.en).map((t) => el("li", {}, t)))),
    json(d),
  ];
  page(CT("title"), [HOME()], null, ...sections);
};

function blockTable(records) {
  return table([tr("Block", "Block"), tr("Round", "Runde"), tr("New coins", "Neue Coins"), tr("Fees", "Gebühren"), tr("Payouts", "Auszahlungen"), tr("Proofs", "Beweise"), tr("Change", "Änderung"), tr("Signatures", "Signaturen")], records.map((r) => [
    link("#/step/" + r.step, r.step, false), r.round ? "slot " + r.round.slot : "–", r.round ? fmt(r.round.reward) : "–",
    r.fees, r.claims, r.evidence ? badge(r.evidence, "bad") : 0, r.change || "–", r.signers.length]), [2]);
}

// ---------------------------------------------------------------- language, navigation labels
const NAV = {
  "": ["Overview", "Übersicht"], steps: ["Blocks", "Blöcke"], txs: ["Payments", "Zahlungen"], emissions: ["New coins", "Neue Coins"],
  rewards: ["Rewards", "Vergütung"], guardians: ["Guardians", "Guardians"], evidence: ["Fraud proofs", "Betrugsbeweise"],
  quorum: ["Voting thresholds", "Abstimmungsschwellen"], network: ["Node & connections", "Knoten & Verbindungen"],
};
function applyLang() {
  document.documentElement.lang = LANG;
  $("#lang").value = LANG;
  for (const a of document.querySelectorAll(".side a[data-nav]")) {
    const n = NAV[a.dataset.nav];
    if (n) a.lastChild.textContent = tr(...n);
  }
  $("#nav-econ").lastChild.textContent = T("nav");
  $("#nav-dec").lastChild.textContent = DT("nav");
  $("#nav-cons").lastChild.textContent = CT("nav");
  for (const [sel, en, de] of [["#lbl-explore", "Explore", "Entdecken"], ["#lbl-network", "Network", "Netz"], ["#lbl-research", "For experts", "Für Fachleute"],
    ["#testnet-note", "Test network. Read only. Amounts are not real money.", "Testnetz. Nur lesen. Die Beträge sind kein echtes Geld."]]) $(sel).textContent = tr(en, de);
  $("#q").placeholder = tr("Search block, transaction, address…", "Block, Transaktion, Adresse suchen…");
  $("#q").setAttribute("aria-label", tr("Search", "Suchen"));
  $("#theme").setAttribute("aria-label", tr("Switch between light and dark", "Zwischen hell und dunkel wechseln"));
  $("#lang").setAttribute("aria-label", tr("Language", "Sprache"));
  document.querySelector(".skip").textContent = tr("Skip to content", "Zum Inhalt springen");
}
$("#lang").addEventListener("change", () => { LANG = $("#lang").value; localStorage.setItem("omunta-lang", LANG); applyLang(); route(); pollSync(); });
applyLang();

// ---------------------------------------------------------------- router
async function route() {
  const h = location.hash.replace(/^#\/?/, "");
  const [path, qs] = h.split("?");
  const [name, arg] = path.split("/");
  for (const a of document.querySelectorAll(".side a")) {
    const on = a.dataset.nav === (["step"].includes(name) ? "steps" : ["tx", "coin", "address"].includes(name) ? "txs" : name === "guardian" ? "guardians" : name);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  const fn = views[name || ""];
  try {
    if (!fn) throw new Error(tr("Unknown page", "Unbekannte Seite"));
    await fn(new URLSearchParams(qs || ""), arg);
  } catch (e) {
    page(tr("Not available", "Nicht verfügbar"), [HOME()], null, card(null, el("p", { class: "error" }, e.message)));
  }
}
window.addEventListener("hashchange", route);

// ---------------------------------------------------------------- search: block number, address, transaction, coin, operator
async function search(text) {
  const q = text.trim().toLowerCase();
  if (!q) return;
  if (/^\d+$/.test(q)) { location.hash = "#/step/" + q; return; }
  if (/^omt[0-9a-f]{72}$/.test(q)) { location.hash = "#/address/" + q; return; }
  if (/^[0-9a-f]{64}$/.test(q)) {
    for (const [kind, path] of [["tx", "tx/"], ["coin", "coin/"], ["guardian", "guardian/"], ["address", "address/"]]) {
      try { const d = await get(path + q); if (kind !== "address" || d.coins.length) { location.hash = "#/" + kind + "/" + q; return; } } catch { /* try next */ }
    }
    page(tr("Nothing found", "Nichts gefunden"), [HOME()], null, card(null, el("div", { class: "empty" }, OUI.icon("search"),
      tr("The node knows no transaction, coin, guardian or address with this ID.", "Der Knoten kennt keine Transaktion, keinen Coin, Guardian oder keine Adresse mit dieser ID."))));
  } else page(tr("Nothing found", "Nichts gefunden"), [HOME()], null, card(null, el("div", { class: "empty" }, OUI.icon("search"),
    tr("Enter a block number, an address starting with omt, or a 64-character ID of a transaction, coin or operator.",
      "Gib eine Blocknummer ein, eine Adresse, die mit omt beginnt, oder eine 64-stellige ID einer Transaktion, eines Coins oder Betreibers."))));
}
$("#search").addEventListener("submit", (ev) => { ev.preventDefault(); search($("#q").value); $("#q").blur(); });
$("#search-open").addEventListener("click", () => { $("#search").classList.toggle("open"); $("#q").focus(); });

async function pollSync() {
  try {
    const s = await get("status");
    const halted = Object.keys(s.halted).length > 0;
    $("#sync").className = "sync " + (halted ? "bad" : "ok");
    $("#sync .label").textContent = halted ? tr("Safety stop", "Sicherheitsstopp") : tr("Block ", "Block ") + s.step;
    $("#status-node").textContent = tr("Node ", "Knoten ") + s.name + " · " + s.profile;
  } catch { $("#sync").className = "sync bad"; $("#sync .label").textContent = tr("Node unreachable", "Knoten nicht erreichbar"); }
}
pollSync(); setInterval(pollSync, 5000);
route();
