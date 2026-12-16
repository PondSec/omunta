"use strict";
const $=id=>document.getElementById(id);
const tr=(de,en)=>$("lang").value==="de"?de:en;
const params=new URLSearchParams(location.hash.slice(1));
if(params.has("token"))sessionStorage.setItem("operator",params.get("token"));
history.replaceState(null,"",location.pathname);
let current;
async function api(path,body){
  const res=await fetch("/api/"+path,{method:body===undefined?"GET":"POST",
    headers:{"X-Omunta-Token":sessionStorage.getItem("operator")||"","Content-Type":"application/json"},
    body:JSON.stringify(body)});
  const obj=await res.json();
  if(!res.ok)throw Error(obj.error);
  return obj;
}
function error(e){$("notice").textContent=tr("Fehler · ","Error · ")+e.message}
function metric(label,value){
  const item=document.createElement("article");
  const title=document.createElement("small"),data=document.createElement("b");
  title.textContent=label;data.textContent=value??"–";item.append(title,data);$("metrics").append(item);
}
function form(s){
  const f=$("settings");f.replaceChildren();
  const names={participate:tr("Fragmente liefern","Deliver fragments"),opt_in:tr("Guardian-Interesse vormerken (lokal)","Record Guardian interest (local)"),
    auto_claim:tr("Automatische Auszahlung","Automatic claims"),claim_on_maturity:tr("Bei Fälligkeit","On maturity"),
    minimum_payout:tr("Mindestbetrag","Minimum payout"),payout_interval_hours:tr("Intervall in Stunden","Interval in hours"),
    payout_address:tr("Zieladresse","Destination")};
  for(const [id,title] of Object.entries(names)){
    const label=document.createElement("label"),input=document.createElement("input");
    input.name=id;
    if(typeof s[id]==="boolean"){input.type="checkbox";input.checked=s[id];label.append(input,title)}
    else{input.type=typeof s[id]==="number"?"number":"text";input.value=s[id];label.append(title,input)}
    f.append(label);
  }
  const save=document.createElement("button");save.textContent=tr("Änderungen prüfen","Review settings");f.append(save);
}
async function refresh(reset=false){
  const s=await api("state");current=s;
  const n=s.node,r=n.registry,b=s.balance||{},q=s.qualification;
  $("title").textContent=tr("Knotenverwaltung","Node management");
  $("network").textContent=n.name+" · "+n.role+" · "+n.fingerprint+" / "+(s.operator||"–");
  $("metrics").replaceChildren();
  metric(tr("Zertifizierte Schritte","Certified steps"),n.step);metric("Peers",n.peers);
  metric(tr("Offene Coin-Abhängigkeiten","Pending coin dependencies"),n.coin_sync.pending_dependencies);
  metric(tr("Globale Vollständigkeit","Global coverage"),tr("Unbekannt","Unknown"));
  metric(tr("Sicherheitsstopp","Safety halt"),Object.keys(n.halted).length);
  metric(tr("Aktive Guardians","Active Guardians"),r.active);
  if(r.ocgp && s.governance){
    const g=r.ocgp, local=s.governance;
    const phase=g.sealed?tr("Versiegelt","Sealed"):
      g.frozen?tr("Eingefroren","Frozen"):g.plan?tr("Geplant","Planned"):tr("Ausstehend","Pending");
    metric(tr("Wahlperiode","Election epoch"),g.election);
    metric(tr("Stichtag · nächste Wahl","Cutoff · next election"),g.next_cutoff+" / "+g.next_election_round);
    metric(tr("Mitglieder im Pool · Bewerbungen","Pool members · applications"),g.pool+" / "+g.applications);
    metric(tr("Übergabe","Handover"),phase);
    metric(tr("Amtsbeginn · zertifizierte Runde","Term start · certified round"),local.mandate_since);
    metric(tr("Überfällige Wahlperioden","Overdue elections"),local.overdue);
    metric(tr("Fehlende Coin-Abhängigkeiten","Missing Coin dependencies"),local.pending_coin_dependencies);
    if(g.halt)metric(tr("Wahl blockiert","Election blocked"),g.halt.reason);
    if(n.ocgp_transport_blocker)metric(tr("Übergabe blockiert","Handover blocked"),n.ocgp_transport_blocker);
    for(const decision of local.recent_decisions){
      const ref=(decision.cred||decision.app||"").slice(0,12);
      const reasons=(decision.reasons||[]).join(", ");
      metric(tr("Entscheidung · Runde ","Decision · round ")+decision.round,
        [ref,decision.outcome,reasons].filter(Boolean).join(" · "));
    }
  }
  const policy=r.reward_policy;
  if(policy){
    metric(tr("Vergütungsmodell","Reward model"),policy.model);
    if(policy.model!=="fixed-70-30"){
      metric(tr("Gewicht Guardian / Full Node","Guardian / Full Node weight"),policy.guardian_weight+" / "+policy.full_node_weight);
      metric(tr("Guardian-Mindestbudget","Guardian floor"),policy.guardian_floor_percent+" %");
    }
    const last=policy.last;
    if(last){
      metric(tr("Letzte Runde · Lieferungen","Last round · deliveries"),last.full_delivered+" / "+last.full_assigned);
      metric(tr("Full Nodes · gezahlte Atome","Full Nodes · atoms paid"),last.full_paid);
      metric(tr("Guardians · gezahlte Atome","Guardians · atoms paid"),last.guardian_paid);
    }
  }
  metric(tr("Verdient · Test-OMT","Earned · test OMT"),b.earned);
  metric(tr("Abrufbar · kein Walletsaldo","Claimable · outside wallet"),b.available);
  metric(tr("Gesperrte Reserve","Locked reserve"),b.locked);
  metric(tr("Runden bis Freigabe","Rounds to maturity"),b.next_release);
  metric(tr("Lokale Beweise","Local proofs"),s.pending_proofs);metric(tr("Verurteilungen","Convictions"),s.sanctions);
  metric(tr("Recycling · Atome","Recycling · atoms"),r.pool);
  metric(tr("Offene Lieferbelege im Netzspeicher","Receipts in local pool"),s.pending_receipts);
  if(q){
    metric(tr("Geliefert / zugewiesen","Delivered / assigned"),q.delivered+" / "+q.assigned);
    metric(tr("Beobachtete Runden","Observed rounds"),q.rounds+" / "+q.target_rounds);
    const labels={independent_availability:tr("Verfügbarkeit","Availability"),sync_certificate:tr("Synchronisationsnachweis","Sync proof"),
      operator_opt_in:tr("Zustimmung","Opt-in"),age:tr("Dauer","Age"),coverage:tr("Stichprobe","Coverage"),performance:tr("Erfolgsquote","Success rate"),
      reserve:tr("Reserve","Reserve"),conviction:tr("Verurteilung","Conviction")};
    metric(tr("Fehlt · keine Aktivierung","Missing · no activation"),q.missing.map(k=>labels[k]).join(", "));
  }
  $("manage").textContent=tr("Teilnahme und Zeitplan","Participation and schedule");
  $("pay").textContent=tr("Auszahlung","Payout");$("claim").textContent=tr("Jetzt abrufen","Claim now");
  $("hint").textContent=tr("Signierte Zielrichtlinie als JSON laden. Keine privaten Schlüssel hochladen.","Load signed destination policy JSON. Never upload private keys.");
  metric(tr("Auftrag im aktuellen Slot","Current slot assignment"),s.duty?.id);
  if(s.duty)metric("Slot "+s.duty.slot,s.duty.receipt?tr("Beleg vorhanden","Receipt present"):tr("Ausstehend","Outstanding"));
  metric(tr("Prozess · CPU-Sekunden","Process · CPU seconds"),s.resources.cpu_seconds);
  metric(tr("Spitzen-RSS · MiB","Peak RSS · MiB"),s.resources.peak_kib==null?null:(s.resources.peak_kib/1024).toFixed(1));
  metric(tr("Datenbanken · MiB","Databases · MiB"),(s.resources.database_bytes/1048576).toFixed(1));
  metric(tr("Auszahlungszähler","Claim nonce"), b.nonce);
  $("claim").hidden=s.payout.offline;
  if(s.payout.offline)$("hint").textContent=tr("Offline signierte Einzelauszahlung laden. Keine privaten Schlüssel hochladen.","Load a single offline signed claim. Never upload private keys.");
  $("history").replaceChildren();
  for(const h of s.payout.history){
    const row=document.createElement("li");row.textContent="#"+h.nonce+" · "+tr(({pending:"offen",confirmed:"bestätigt",superseded:"ersetzt"})[h.status],h.status)+" · "+(h.registry_step??"–");$("history").append(row);
  }
  if(reset)form(s.settings);
}
async function submit(path,body,review){
  if(!confirm(review))return;
  try{await api(path,body);$("notice").textContent=tr("Angenommen. Abschluss im Verlauf prüfen.","Accepted. Check history for finality.");await refresh(true)}catch(e){error(e)}
}
$("settings").onsubmit=e=>{
  e.preventDefault();const obj={};
  for(const el of e.target.elements)if(el.name)obj[el.name]=el.type==="checkbox"?el.checked:el.type==="number"?el.valueAsNumber:el.value;
  submit("settings",obj,JSON.stringify(obj,null,2));
};
$("policy").onchange=async e=>{
  try{const file=e.target.files[0];if(!file||file.size>16384)throw Error("JSON ≤ 16 KiB");
    const p=JSON.parse(await file.text());
    if(!p.sig||!p.operator||!p.address||p.seed)throw Error(tr("Nur signierte Richtlinien","Signed policies only"));
    if(current.payout.offline){
      if(Object.keys(p).sort().join()!=="address,amount,chain,nonce,operator,sig"||typeof p.amount!=="string"||
          !Number.isSafeInteger(p.nonce)||p.address!==current.settings.payout_address||
          p.operator!==current.operator||p.chain!==current.node.fingerprint)throw Error(tr("Einzelauszahlung prüfen","Check offline claim"));
      await submit("offline",p,p.amount+" Test-OMT\n"+p.chain+"\n"+p.operator+"\n"+p.address+" #"+p.nonce);
      return;
    }
    await submit("policy",p,p.chain+"\n"+p.operator+"\n"+p.address+" #"+p.nonce);
  }catch(err){error(err)}finally{e.target.value=""}
};
$("claim").onclick=()=>submit("claim",current.settings.payout_address,tr("Gesamtes verfügbares Guthaben an ","All available credit to ")+current.settings.payout_address+"?");
$("lang").onchange=()=>refresh(true).catch(error);
refresh(true).catch(error);setInterval(()=>refresh().catch(error),10000);
