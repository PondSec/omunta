// Omunta Explorer – read-only, hash-routed SPA. Renders with textContent only.
"use strict";

const ATOMS = 100000000n;
const $ = (s) => document.querySelector(s);
const main = () => $("#main");

async function get(path) {
  const r = await fetch("/v1/" + path);
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || "HTTP " + r.status);
  return d;
}
function fmt(atoms) {
  const v = BigInt(atoms);
  const whole = (v / ATOMS).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return whole + "." + (v % ATOMS).toString().padStart(8, "0") + " OMT";
}
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const k of kids.flat()) e.append(k instanceof Node ? k : document.createTextNode(String(k ?? "")));
  return e;
}
const short = (h) => (typeof h === "string" && h.length > 20 ? h.slice(0, 10) + "…" + h.slice(-6) : String(h ?? ""));
const link = (href, text, mono = true) => el("a", { href, class: mono ? "mono" : "" }, text);
const badge = (t, k) => el("span", { class: "badge " + k }, t);
const card = (title, ...kids) => el("div", { class: "card" }, title ? el("h2", {}, title) : "", ...kids);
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
function page(title, crumbs, ...kids) {
  const m = main();
  m.replaceChildren(
    crumbs ? el("div", { class: "crumbs" }, crumbs.flatMap(([h, t], i) => [i ? " / " : "", link(h, t, false)])) : "",
    el("h1", {}, title), ...kids);
  document.title = title + " – Omunta Explorer";
  m.focus({ preventScroll: true });
}
const json = (o) => el("details", {}, el("summary", {}, "Raw JSON"), el("pre", { class: "json" }, JSON.stringify(o, null, 2)));
const NODE_NOTE = "Shown as verified by the connected node. Run your own node or use the wallet's local verification for independent assurance.";
const STATUS = { active: "ok", probation: "warn", candidate: "info", retired: "info", banned: "bad", evicted: "bad", exiting: "warn" };
const TXS = { finalized: "ok", pending: "warn", "partially-committed": "warn", failed: "bad", "failed-refunded": "bad" };

// ---------------------------------------------------------------- views
const views = {
  async ""() {
    const [s, sup, steps] = await Promise.all([get("status"), get("supply"), get("registry/steps?limit=10")]);
    const pct = Number((BigInt(sup.issued) * 10000n) / BigInt(sup.max_supply)) / 100;
    page("Dashboard", null,
      el("p", { class: "note" }, NODE_NOTE),
      el("div", { class: "grid kpis" },
        el("div", { class: "card kpi" }, el("div", { class: "kpi-label" }, "Registry step"), el("div", { class: "kpi-value" }, s.step),
          el("div", { class: "kpi-sub" }, "slot " + s.registry.last_slot + " · " + s.registry.rounds + " rounds certified")),
        el("div", { class: "card kpi" }, el("div", { class: "kpi-label" }, "Issued"), el("div", { class: "kpi-value" }, fmt(sup.issued)),
          el("div", { class: "kpi-sub" }, pct.toFixed(2) + " % of the maximum " + fmt(sup.max_supply))),
        el("div", { class: "card kpi" }, el("div", { class: "kpi-label" }, "Current reward / round"), el("div", { class: "kpi-value" }, fmt(sup.current_reward)),
          el("div", { class: "kpi-sub" }, "next halving at slot " + sup.next_halving_slot)),
        el("div", { class: "card kpi" }, el("div", { class: "kpi-label" }, "Active guardians"), el("div", { class: "kpi-value" }, s.registry.active),
          el("div", { class: "kpi-sub" }, s.registry.candidates + " candidate(s) · " + s.registry.banned.length + " banned"))),
      card("Supply accounting", kv([
        ["Invariant", sup.conserved ? badge("issued = credits + reserves + pool + coins + in-flight + fees", "ok") : badge("VIOLATED", "bad")],
        ["Available credits", fmt(sup.available_credits)], ["Locked guardian reserves", fmt(sup.locked_reserves)],
        ["Recycling pool", fmt(sup.recycling_pool)], ["Unspent coins", fmt(sup.unspent_coins)], ["In flight", fmt(sup.in_flight)],
        ["Confiscated (to pool, never burned)", fmt(sup.confiscated)], ["Burned", fmt(sup.burned)],
        ["Unissued (no eligible earners)", fmt(sup.unissued)]])),
      card("Latest registry steps", stepTable(steps.records.slice().reverse()),
        el("div", { class: "pager" }, link("#/steps", "All steps →", false))));
  },

  async steps(q) {
    const from = q.get("from");
    const d = await get("registry/steps?limit=25" + (from ? "&from=" + from : ""));
    const first = d.records.length ? d.records[0].step : 0;
    page("Registry chain", [["#/", "Dashboard"]],
      el("p", { class: "muted" }, "One serial chain for emission, fees, claims, membership and convictions. Payments live in independent coin histories."),
      card(null, stepTable(d.records.slice().reverse()),
        el("div", { class: "pager" },
          first > 0 ? link("#/steps?from=" + Math.max(0, first - 25), "← Older", false) : "",
          first + 25 < d.total ? link("#/steps?from=" + (first + 25), "Newer →", false) : "")));
  },

  async step(q, k) {
    const d = await get("registry/step/" + k);
    const b = d.record.body, qc = d.record.qc;
    page("Registry step " + k, [["#/", "Dashboard"], ["#/steps", "Registry chain"]],
      card("Summary", kv([
        ["Value", el("span", { class: "mono" }, qc.value)], ["Parent", el("span", { class: "mono" }, b.parent)],
        ["Config version", b.version], ["View", qc.view],
        ["Round", b.round ? "slot " + b.round.slot + " · issued at " + b.round.issued_at + " · reward " + fmt(d.summary.round.reward) : "no round (change-only step)"],
        ["Fees absorbed", b.fees.length], ["Claims", b.claims.length], ["Fraud proofs", b.evidence.length],
        ["Membership change", b.change ? b.change.kind || Object.keys(b.change)[0] : "none"],
        ["COMMIT signers", el("span", {}, qc.sigs.map((s) => s[0]).join(", "))]])),
      el("div", { class: "pager" },
        Number(k) > 0 ? link("#/step/" + (Number(k) - 1), "← Previous", false) : "",
        link("#/step/" + (Number(k) + 1), "Next →", false)),
      card("Certificate and body", json(d.record)));
  },

  async txs() {
    const d = await get("txs?limit=50");
    const rows = (list) => list.map((t) => [link("#/tx/" + t.txid, short(t.txid)), t.inputs, t.outputs, fmt(t.amount), fmt(t.fee),
      badge(t.status, TXS[t.status] || "info")]);
    page("Payments", [["#/", "Dashboard"]],
      el("p", { class: "muted" }, "Each input coin is finalized by its own COMMIT certificate. A multi-input payment is final only when every input committed to it; otherwise the inputs are refunded."),
      card("Pending at this node (mempool, not yet committed)", d.pending.length ? table(["Transaction", "Status"], d.pending.map((t) => [link("#/tx/" + t.txid, short(t.txid)), badge("pending", "warn")])) : el("p", { class: "empty" }, "None")),
      card("Recent", d.recent.length ? table(["Transaction", "Inputs", "Outputs", "Amount", "Fee", "Status"], rows(d.recent), [3, 4]) : el("p", { class: "empty" }, "None")));
  },

  async tx(q, id) {
    const d = await get("tx/" + id);
    const ins = d.tx.inputs.map((c) => {
      const cert = d.certificates[c.id];
      const st = !cert ? badge("no certificate yet", "warn") : cert.value === id ? badge("committed to this tx", "ok") : badge("committed elsewhere", "bad");
      return [link("#/coin/" + c.id, short(c.id)), link("#/address/" + c.owner, short(c.owner)), fmt(c.amount), st];
    });
    const outs = (d.outputs || []).map((o) => [link("#/coin/" + o.id, short(o.id)), link("#/address/" + o.owner, short(o.owner)), fmt(o.amount), o.memo ? "encrypted memo" : ""]);
    page("Transaction", [["#/", "Dashboard"], ["#/txs", "Payments"]],
      card("Summary", kv([["Id", el("span", { class: "mono" }, id)], ["Status", badge(d.status, TXS[d.status] || "info")],
        ["Fee", fmt(d.fee) + (d.fee_absorbed ? " (absorbed by the registry)" : "")]])),
      card("Inputs", table(["Coin", "Owner", "Amount", "Certificate"], ins, [2])),
      card("Outputs", outs.length ? table(["Coin", "Owner", "Amount", ""], outs, [2]) : el("p", { class: "muted" }, "Outputs exist only after every input committed.")),
      card(null, json(d)));
  },

  async coin(q, id) {
    const d = await get("coin/" + id);
    page("Coin", [["#/", "Dashboard"]],
      card("Coin", kv([["Id", el("span", { class: "mono" }, id)], ["Owner", link("#/address/" + d.coin.owner, d.coin.owner)],
        ["Amount", fmt(d.coin.amount)], ["Origin", Object.keys(d.coin.origin)[0]], ["Status", d.status],
        ["Spent by", d.spent_by ? link("#/tx/" + d.spent_by, d.spent_by) : "–"]])), card(null, json(d)));
  },

  async address(q, a) {
    const d = await get("address/" + a);
    page("Address", [["#/", "Dashboard"]],
      card(null, kv([["Owner key id", el("span", { class: "mono" }, d.owner)], ["Unspent (per node)", fmt(d.unspent)], ["Coins", d.coins.length]])),
      card("Coins", d.coins.length ? table(["Coin", "Amount", "Status", "Spent by"], d.coins.map((c) => [
        link("#/coin/" + c.coin.id, short(c.coin.id)), fmt(c.coin.amount), c.status, c.spent_by ? link("#/tx/" + c.spent_by, short(c.spent_by)) : "–"]), [1])
        : el("p", { class: "empty" }, "No coins.")));
  },

  async emissions() {
    const d = await get("emissions?limit=50");
    page("Emission", [["#/", "Dashboard"]],
      el("p", { class: "muted" }, "Rewards follow the slot schedule (20 OMT, halving every 420 420 slots). Each round pays guardians whose service is proven by signatures on the previous step; 54 % becomes claimable, 46 % enters the locked reserve."),
      card(null, table(["Step", "Slot", "Issued at", "Reward", "Earners", "Probation"], d.rounds.slice(0, 60).map((r) => [
        link("#/step/" + r.step, r.step, false), r.slot, r.issued_at, fmt(r.reward), r.service.length, r.probation.length]), [3])));
  },

  async rewards() {
    const data = await get("rewards");
    const policy = data.policy;
    const last = policy?.last;
    page("Reward accounting · Vergütung", [["#/", "Dashboard"]],
      card("Genesis policy · Genesis-Regel", kv([["Profile · Profil", data.profile],
        ["Model · Modell", policy?.model ?? "legacy registry / bisheriges Register"],
        ["Weights · Gewichte", policy ? `${policy.guardian_weight} : ${policy.full_node_weight}` : "–"],
        ["Guardian floor · Mindestanteil", ["weighted", "weighted-cursor"].includes(policy?.model) ? `${policy.guardian_floor_percent} %` : "–"],
        ["Approved Full Node operators · Freigegebene Betreiber", policy?.registered_full_operators ?? 0],
        ["Payable audit credit · Auszahlbare Auditgutschrift", fmt(data.audit_payable_atoms)]])),
      ...(data.assignment?.tasks ? [card("Next fragments · Nächste Fragmente",
        table(["Operator", "Range · Bereich", "Task · Auftrag"], Object.entries(data.assignment.tasks).map(([op,task]) =>
          [link("#/guardian/" + op, op.slice(0,14)), task.index, task.id.slice(0,16)])))] : []),
      ...(last ? [card("Certified slot · Zertifizierter Slot", kv([["Slot", last.slot],
        ["Guardian budget · Budget", fmt(last.guardian_budget)], ["Full Node budget · Budget", fmt(last.full_budget)],
        ["Guardian paid · Gebucht", fmt(last.guardian_paid)], ["Full Node paid · Gebucht", fmt(last.full_paid)],
        ["Verified deliveries · Geprüfte Lieferungen", `${last.full_delivered} / ${last.full_assigned}`]]))] : []));
  },

  async guardians() {
    const d = await get("guardians");
    page("Guardians", [["#/", "Dashboard"]],
      el("p", { class: "note" }, "Seats are identities declared in genesis or admitted by certified membership changes. Declared regions and tags are not proof of independent operators."),
      card(null, table(["Seat", "Label", "Status", "Region", "Available", "Locked reserve", "Last service"], d.guardians.map((g) => [
        g.seat || "–", link("#/guardian/" + g.op, g.label || short(g.op), false), badge(g.status, STATUS[g.status] || "info"),
        g.region, fmt(g.available), fmt(g.locked), g.last_service_round]), [4, 5])));
  },

  async guardian(q, op) {
    const g = await get("guardian/" + op);
    page(g.label || "Guardian", [["#/", "Dashboard"], ["#/guardians", "Guardians"]],
      card("Identity", kv([["Operator", el("span", { class: "mono" }, g.op)], ["Seat", g.seat || "–"], ["Region", g.region],
        ["Status", badge(g.status, STATUS[g.status] || "info")], ["Current signing key", el("span", { class: "mono" }, g.current_key_id)],
        ["P2P key", el("span", { class: "mono" }, g.p2p_key_id)], ["Admitted at round", g.admitted_round],
        ["Conviction", g.conviction ? JSON.stringify(g.conviction) : "none"]])),
      card("Earnings and reserve", kv([["Emission", fmt(g.minted)], ["Fees", fmt(g.fees)], ["Recycling", fmt(g.recycled)],
        ["Available to claim", fmt(g.available)], ["Locked reserve", fmt(g.locked)], ["Claimed", fmt(g.claimed)],
        ["Confiscated", fmt(g.penalty)]])),
      card("Key history", table(["Key id", "From version", "To version"], g.keys.map((k) => [el("span", { class: "mono" }, short(k.key_id)), k.from_version ?? "genesis", k.to_version ?? "current"]))),
      card("Upcoming reserve releases", g.upcoming_releases.length ? table(["Round", "Amount"], g.upcoming_releases.slice(0, 20).map(([r, a]) => [r, fmt(a)]), [1]) : el("p", { class: "empty" }, "None")));
  },

  async evidence() {
    const d = await get("evidence");
    page("Fraud proofs", [["#/", "Dashboard"]],
      el("p", { class: "muted" }, "Only cryptographic proofs count: two conflicting signatures by the same key. A certified conviction bans the identity and all its keys and moves its locked reserve into the recycling pool. Accusations without proof have no effect."),
      card("Certified convictions", d.convictions.length ? table(["Operator", "Seat", "Confiscated to pool", "Proof"], d.convictions.map((c) => [
        link("#/guardian/" + c.op, short(c.op)), c.seat || "–", fmt(c.confiscated), el("span", { class: "mono" }, short(c.evidence))]), [2]) : el("p", { class: "empty" }, "None")),
      card("Verified locally · Lokal geprüft", d.pending_local.length ? json(d.pending_local) : el("p", { class: "empty" }, "None")));
  },

  async quorum() {
    const d = await get("quorum");
    page("Quorum geometry", [["#/", "Dashboard"]],
      el("p", { class: "note" }, d.interpretation),
      card("Thresholds of the current configuration", kv([["Config version", d.version], ["Seats", d.seats], ["Regions", d.regions + " (" + d.region_sizes.join(", ") + ")"],
        ...(d.quorum_rule === "q7" ? [["Quorum rule", "Q7 (v28-q7): " + d.rule], ["Minimum signers", d.flat_threshold + " of " + d.seats],
          ["Regional / local thresholds", "not applicable to Q7 · nicht unterstützt"]] :
        [["Flat threshold", d.flat_threshold + " of " + d.seats], ["Regional threshold", d.regional_threshold + " of " + d.regions + " regions"],
        ["Local thresholds", d.local_thresholds.join(", ")]]),
        ["Keys needed for two conflicting certificates", d.combined_min_conflict_keys + " (exact minimum)"],
        ["Keys that can block progress", d.min_blocking_keys], ["Eligible seats", d.eligible_seats.join(", ")]])),
      card("Declared dependency exposure", kv([["Basis", d.dependency_exposure.declared_only ? "self-declared tags only (not verified)" : "measured"],
        ["Smallest shared dependency that could break safety", d.dependency_exposure.safety_break ? JSON.stringify(d.dependency_exposure.safety_break) : "none declared"],
        ["…that could stop liveness", d.dependency_exposure.liveness_break ? JSON.stringify(d.dependency_exposure.liveness_break) : "none declared"]])));
  },

  async network() {
    const [s, p, g] = await Promise.all([get("status"), get("peers"), get("genesis")]);
    page("Node & peers", [["#/", "Dashboard"]],
      card("Connected node", kv([["Name", s.name], ["Role", s.role], ["Network", s.network], ["Profile", s.profile],
        ["Genesis fingerprint", el("span", { class: "mono" }, s.genesis_fingerprint)], ["Signature", s.crypto.signature + " (" + s.crypto.backend + ", " + s.crypto.openssl + ")"],
        ["Classical fallback", s.crypto.classical_fallback ? "YES" : "none"], ["Safety halt", Object.keys(s.halted).length ? badge("HALTED", "bad") : "no"],
        ["Global coin coverage · Globale Coin-Abdeckung", s.coin_sync?.global_completeness ?? "unknown"]])),
      card("Peers of this node", el("p", { class: "muted small" }, p.note),
        table(["Address", "Role", "P2P key", "Direction"], p.connected.map((x) => [x.addr, x.role, el("span", { class: "mono" }, short(x.key_id)), x.outbound ? "outbound" : "inbound"]))),
      card("Genesis", kv([["Network", g.genesis.network], ["Protocol", g.genesis.protocol],
        ["Start", new Date(g.genesis.start_unix * 1000).toISOString()], ["Genesis operators", g.genesis.operators.length],
        ["Premine", fmt(g.genesis.premine)], ["Founder allocation", fmt(g.genesis.founder_allocation)]]), json(g.genesis)));
  },
};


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
let LANG = localStorage.getItem("omunta-lang") || ((navigator.language || "en").startsWith("de") ? "de" : "en");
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
    add("polyline", { points: pts, fill: "none", stroke: `var(${s.color})`, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" });
  }
  const cross = add("line", { y1: Tp, y2: H - B, stroke: "var(--muted)", "stroke-width": 1, visibility: "hidden" });
  const wrap = el("div", { class: "chart" });
  const tip = el("div", { class: "tip", hidden: "" });
  const hit = add("rect", { x: L, y: Tp, width: W - L - R, height: H - Tp - B, fill: "transparent" });
  hit.addEventListener("mousemove", (ev) => {
    const box = svg.getBoundingClientRect();
    const x = (ev.clientX - box.left) / box.width * W;
    let best = rows[0];
    for (const r of rows) if (Math.abs(X(r.rounds) - x) < Math.abs(X(best.rounds) - x)) best = r;
    cross.setAttribute("x1", X(best.rounds)); cross.setAttribute("x2", X(best.rounds)); cross.setAttribute("visibility", "visible");
    tip.replaceChildren(el("div", {}, T("round") + " " + best.rounds), ...series.map((s) => el("div", {}, el("i", { style: `display:inline-block;width:10px;height:3px;background:var(${s.color});margin-right:4px;vertical-align:middle` }), s.label + ": " + maybe(best[s.key]))));
    tip.hidden = false;
    tip.style.left = Math.min(box.width - 220, (X(best.rounds) / W) * box.width + 12) + "px"; tip.style.top = "8px";
  });
  hit.addEventListener("mouseleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
  wrap.append(svg, tip);
  return el("div", {},
    el("div", { class: "legend" }, series.map((s) => el("span", {}, el("i", { style: `background:var(${s.color})` }), s.label))),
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
  page(T("title"), [["#/", "Dashboard"]],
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
      { key: "locked", label: T("locked"), color: "--series-1" }, { key: "bound", label: T("boundS"), color: "--series-2" },
      { key: "pool", label: T("poolS"), color: "--series-3" }]) : el("p", { class: "empty" }, T("noHistory"))),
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
  page(DT("title"), [["#/", "Dashboard"]], ...sections);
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
    card(CT("recon"), kv([[CT("ladder"), lv(r.ladder, (l) => l.join(" → "))], [CT("next"), lv(r.next, (x) => CT("nextf")(x))],
      [CT("blocked"), lv(r.blocked_reason)], [CT("policy"), lv(r.policy)]])),
    card(CT("model"), kv([[CT("frac"), lv(d.modelled_adversary_fraction, (f) => f || CT("none"))]])),
    card(CT("meas"), kv([[CT("meas"), lv(d.measured, (m) => m.source)]])),
    card(CT("assum"), el("ul", {}, (d.assumptions[LANG] || d.assumptions.en).map((t) => el("li", {}, t)))),
    card(CT("open"), el("ul", {}, (d.open_problems[LANG] || d.open_problems.en).map((t) => el("li", {}, t)))),
    json(d),
  ];
  page(CT("title"), [["#/", "Dashboard"]], ...sections);
};

function applyLang() {
  document.documentElement.lang = LANG;
  $("#lang").textContent = LANG === "de" ? "EN" : "DE";
  $("#nav-econ").textContent = T("nav");
  $("#nav-dec").textContent = DT("nav");
  $("#nav-cons").textContent = CT("nav");
}
$("#lang").addEventListener("click", () => { LANG = LANG === "de" ? "en" : "de"; localStorage.setItem("omunta-lang", LANG); applyLang(); route(); });
applyLang();

function stepTable(records) {
  return table(["Step", "Round", "Reward", "Fees", "Claims", "Proofs", "Change", "Signers"], records.map((r) => [
    link("#/step/" + r.step, r.step, false), r.round ? "slot " + r.round.slot : "–", r.round ? fmt(r.round.reward) : "–",
    r.fees, r.claims, r.evidence ? badge(r.evidence, "bad") : 0, r.change || "–", r.signers.length]), [2]);
}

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
    if (!fn) throw new Error("Unknown page");
    await fn(new URLSearchParams(qs || ""), arg);
  } catch (e) {
    page("Not available", [["#/", "Dashboard"]], card(null, el("p", { class: "error" }, e.message)));
  }
}
window.addEventListener("hashchange", route);

$("#search").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const q = $("#q").value.trim().toLowerCase();
  if (/^\d+$/.test(q)) location.hash = "#/step/" + q;
  else if (/^omunta[0-9a-f]{72}$/.test(q)) location.hash = "#/address/" + q;
  else if (/^[0-9a-f]{64}$/.test(q)) {
    for (const [kind, path] of [["tx", "tx/"], ["coin", "coin/"], ["guardian", "guardian/"], ["address", "address/"]]) {
      try { const d = await get(path + q); if (kind !== "address" || d.coins.length) { location.hash = "#/" + kind + "/" + q; return; } } catch { /* try next */ }
    }
    page("Not found", null, card(null, el("p", {}, "No transaction, coin, guardian or address with this id is known to the node.")));
  } else page("Not found", null, card(null, el("p", {}, "Enter a step number, a 64-hex id or a omt… address.")));
});

const t = localStorage.getItem("omunta-theme"); if (t) document.documentElement.dataset.theme = t;
$("#theme").addEventListener("click", () => {
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const cur = document.documentElement.dataset.theme || (dark ? "dark" : "light");
  const next = cur === "dark" ? "light" : "dark";
  localStorage.setItem("omunta-theme", next); document.documentElement.dataset.theme = next;
});

async function pollSync() {
  try {
    const s = await get("status");
    const halted = Object.keys(s.halted).length > 0;
    $("#sync").className = "sync " + (halted ? "bad" : "ok");
    $("#sync .label").textContent = halted ? "SAFETY HALT" : "Node " + s.name + " · step " + s.step;
  } catch { $("#sync").className = "sync bad"; $("#sync .label").textContent = "Node unreachable"; }
}
pollSync(); setInterval(pollSync, 5000);
route();
