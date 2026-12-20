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
let group_target=null;
function group(title,key=false){
  const sec=document.createElement("section"),h=document.createElement("h2"),g=document.createElement("div");
  sec.className="card metric-group"+(key?" key":"");h.textContent=title;g.className="grid";
  sec.append(h,g);$("metrics").append(sec);group_target=g;
}
function metric(label,value,target="metrics"){
  const item=document.createElement("article");item.className="metric";
  const title=document.createElement("small"),data=document.createElement("b");
  title.textContent=label;data.textContent=value??"–";item.append(title,data);
  if(String(value??"").length>40)item.classList.add("long");
  (target==="metrics"&&group_target?group_target:$(target)).append(item);
}
const omt=a=>a==null?null:(a/1e8).toFixed(8);
function button(text,handler,primary=false){const b=document.createElement("button");b.type="button";b.className="btn"+(primary?" primary":" sm");b.textContent=text;b.onclick=handler;return b}
function field(name,label,value=""){const l=document.createElement("label"),i=document.createElement("input");
  i.name=name;i.value=value;l.append(label,i);return l}
const LBL={OBSERVED:["beobachtet","observed"],COMPUTED:["berechnet","computed"],SIMULATED:["simuliert","simulated"],
  MODELLED:["modelliert","modelled"],ASSUMED:["angenommen","assumed"],UNKNOWN:["unbekannt","unknown"]};
function lval(x,f){if(!x)return "–";const v=x.value;const shown=v==null?"–":f?f(v):typeof v==="boolean"?tr(v?"ja":"nein",v?"yes":"no"):typeof v==="object"?JSON.stringify(v):String(v);
  const l=LBL[x.label]||[x.label,x.label];return shown+" · "+tr(l[0],l[1])}
function consensusView(c){
  const box=$("cons");box.hidden=!c||c.error;if(!c||c.error)return;
  const m="consMetrics";$(m).replaceChildren();
  $("consTitle").textContent=tr("Konsens & Dezentralisierung","Consensus & Decentralization");
  $("consLab").textContent=tr("Laborprofil, nicht hauptnetzfähig. Jeder Wert nennt seine Herkunft.","Lab profile, not fit for a main network. Every value names its provenance.");
  metric(tr("Quorumsregel","Quorum rule"),lval(c.quorum_rule),m);
  metric(tr("Guardians","Guardians"),lval(c.guardians),m);
  metric(tr("Geometrie","Geometry"),lval(c.geometry,g=>g.join(" · ")),m);
  metric(tr("Mindestquorum","Minimum quorum"),lval(c.min_quorum),m);
  metric(tr("Garantierte statische Ausfalltoleranz","Guaranteed static fault tolerance"),lval(c.static_tolerance),m);
  metric(tr("Globale Schnittgarantie","Global intersection"),lval(c.global_overlap),m);
  metric(tr("Regionale Schnittgarantie","Regional intersection"),lval(c.regional_overlap,r=>r?("≥ "+r.seats+tr(" Sitze in ≥ "," seats in ≥ ")+r.regions+tr(" Regionen"," regions")):"–"),m);
  metric(tr("Qualifizierte Kapazität","Qualified capacity"),lval(c.qualified_capacity),m);
  metric(tr("Nächste Rekonfiguration","Next reconfiguration"),lval(c.reconfiguration.next,x=>x.guardians+" Guardians"),m);
  metric(tr("Blockiert, weil","Blocked because"),lval(c.reconfiguration.blocked_reason),m);
  metric(tr("Modellierter Angreiferanteil (1 %, 30 J.)","Modelled adversary share (1 %, 30 y)"),lval(c.modelled_adversary_fraction,f=>f||"–"),m);
  $("consAssumTitle").textContent=tr("Sicherheitsannahmen","Security assumptions");
  $("consOpenTitle").textContent=tr("Offene Forschungsprobleme","Open research problems");
  for(const [id,list] of [["consAssum",c.assumptions],["consOpen",c.open_problems]]){
    $(id).replaceChildren();for(const t of (list[$("lang").value]||list.en)){const li=document.createElement("li");li.textContent=t;$(id).append(li)}}
}
function openView(o){
  const box=$("open");box.hidden=!o;if(!o)return;
  const m="openMetrics";$(m).replaceChildren();$("openActions").replaceChildren();$("apps").replaceChildren();
  $("openTitle").textContent=tr("Offene Teilnahme · ","Open participation · ")+o.profile;
  $("appsTitle").textContent=tr("Guardian-Bewerbungen","Guardian applications");
  if(o.pool){
    metric(tr("Service-Pool · aktiv / max.","Service pool · active / max"),o.pool.active+" / "+o.pool.pool_max,m);
    metric(tr("Warteschlange · max.","Queue · max"),o.pool.queue+" / "+o.pool.queue_max,m);
  }
  const v=o.service;
  if(v){
    const st={"service-pending":tr("Wartet auf Aufnahme","Waiting for admission"),"full-reward":tr("Aktiv im Pool","Active in pool"),
      "service-exited":tr("Ausgetreten","Exited")}[v.status]||v.status;
    if(v.grace_active)metric(tr("Update-Schonfrist","Upgrade grace period"),
      v.grace_until_exclusive===-1?tr("Ab nächster Runde","From next round"):tr("Bis vor Slot ","Until slot (exclusive) ")+v.grace_until_exclusive,m);
    metric(tr("Service-Status","Service status"),st,m);
    metric(tr("Warteposition","Queue position"),v.queue_position,m);
    metric(tr("Geliefert / zugewiesen","Delivered / assigned"),v.delivered+" / "+v.assigned,m);
    metric(tr("Verpasste Aufgaben · Grenze","Missed tasks · limit"),(v.misses??0)+" / "+v.inactivity_limit,m);
    metric(tr("Service-Vergütung · verdient","Service reward · earned"),omt(v.balances.earned),m);
    metric(tr("Abrufbar (54 %)","Claimable (54 %)"),omt(v.balances.available),m);
    metric(tr("Gesperrte Reserve (46 %)","Locked reserve (46 %)"),omt(v.balances.locked),m);
    const q=v.qualification;
    metric(tr("Qualifikation · Aufgaben","Qualification · tasks"),q.delivered+" / "+q.min_tasks+" · ≥ "+q.min_percent+" %",m);
    metric(tr("Erfüllt Service-Nachweis","Meets service record"),q.meets_service_record?tr("Ja","Yes"):tr("Nein","No"),m);
    metric(tr("Hinweis","Note"),tr("Service-Rechte geben nie eine Guardian-Stimme.","Service rights never give a guardian vote."),m);
  }
  const t=o.term;
  if(t){
    metric(tr("Mandat · Status","Mandate · status"),t.status+(t.seat?" · "+t.seat:""),m);
    metric(tr("Amtsbeginn · Runde","Term start · round"),t.mandate_since,m);
    metric(tr("Überfällig · Grenze","Overdue · limit"),t.overdue+" / "+t.max_overdue,m);
    if(t.overdue>0)metric(tr("Übergangsmandat","Transitional mandate"),tr("Amtszeit vorbei, Nachfolger fehlt","Term over, successor missing"),m);
    if(t.cooldown_until!=null)metric(tr("Wiederwahl gesperrt bis Wahl","Re-election blocked until election"),t.cooldown_until,m);
  }
  const h=o.handover;
  const phase=h.sealed?tr("Versiegelt · wartet auf READY","Sealed · waiting for READY"):h.frozen?tr("Eingefroren · sammelt Berichte","Frozen · collecting reports"):
    h.plan?tr("Geplant","Planned"):tr("Keine Übergabe offen","No handover open");
  metric(tr("Übergabe","Handover"),phase,m);
  if(h.frozen)metric(tr("Übergabeberichte · Quorum","Freeze reports · quorum"),h.reports+" / "+h.eligible+" · "+(h.reports_satisfy_quorum?tr("erfüllt","met"):tr("fehlt","missing")),m);
  for(const [value,n] of Object.entries(h.ready))metric("READY "+value.slice(0,10),n+" / "+h.eligible,m);
  if(h.collecting)metric(tr("Recovery","Recovery"),tr("Fehlende Berichte werden bei Peers abgefragt","Missing reports are fetched from peers"),m);
  if(h.blocker)metric(tr("Übergabe blockiert","Handover blocked"),h.blocker,m);
  if(h.halt)metric(tr("Wahl angehalten","Election halted"),h.halt.reason,m);
  const a=$("openActions");
  if(o.can_rejoin_service)a.append(button(tr("Mit gleicher ID wieder teilnehmen","Rejoin with same ID"),
    ()=>submit("service/rejoin","rejoin",tr("Mit beiden bisherigen Schlüsseln wieder anmelden?","Rejoin with both original keys?"))));
  if(o.can_register_service){
    const f=document.createElement("form");f.append(field("label",tr("Pseudonym","Pseudonym"),"full-node"),
      button(tr("Für Service-Pool anmelden","Register for service pool"),()=>submit("service/register",f.elements.label.value,
        tr("Ohne Kapital beim Service-Pool anmelden?","Register for the service pool without capital?"))));a.append(f);
  }
  if(o.can_exit_service)a.append(button(tr("Service-Pool verlassen","Leave service pool"),()=>submit("service/exit","exit",
    tr("Pool verlassen? Gesperrte Reserve bleibt bis zur Fälligkeit gesperrt.","Leave the pool? Locked reserve stays locked until maturity."))));
  if(o.can_prepare){
    const f=document.createElement("form");
    f.append(field("region",tr("Region","Region"),"r0"),
      button(tr("Guardian-Kandidatur vorbereiten","Prepare Guardian application"),()=>{
        submit("candidacy",{chain:current.node.fingerprint,service:v.op,region:f.elements.region.value},
          tr("Neue Guardian- und Auszahlungsschlüssel anlegen und nach Neustart automatisch bewerben? Die Bewerbung verknüpft die Service-ID mit dem P2P-Schlüssel. Das bisherige Auszahlungsziel bleibt bestehen.",
             "Create Guardian and payout keys and automatically apply on restart? This links the service ID to the P2P key and keeps the current payout destination."));
      }));a.append(f);
  }
  if(o.can_apply){
    const f=document.createElement("form");
    f.append(field("region",tr("Region","Region"),"r0"),field("label",tr("Pseudonym","Pseudonym"),"guardian"),
      field("service_keys",tr("Ordner mit service.key (lokal, optional)","Folder with service.key (local, optional)")),
      button(tr("Als Guardian bewerben","Apply as Guardian"),()=>{const e=f.elements;
        submit("apply",{region:e.region.value,label:e.label.value,service_keys:e.service_keys.value},
          tr("Bewerbung signieren? Schlüssel verlassen diesen Rechner nicht.","Sign application? Keys never leave this machine."))}));
    a.append(f);
  }
  for(const p of o.applications){
    const li=document.createElement("li");
    li.textContent=p.label+" · "+p.region+" · "+p.cred.slice(0,12)+" · "+tr("Zustimmungen ","accepts ")+p.accepts+
      " · "+tr("läuft ab Runde ","expires round ")+p.expires+(p.service?" · service "+p.service.slice(0,8):"");
    if(o.can_endorse&&!p.mine){
      li.append(" ",button(tr("Zustimmen","Accept"),()=>submit("endorse",{target:p.id,credential:p.cred,decision:"accept",reason:"ok"},
        tr("Bewerbung zustimmen: ","Accept application: ")+p.label)),
        " ",button(tr("Ablehnen","Decline"),()=>submit("endorse",{target:p.id,credential:p.cred,decision:"reject",reason:"insufficient-service"},
        tr("Bewerbung ablehnen: ","Decline application: ")+p.label)));
    }
    $("apps").append(li);
  }
  if(!o.applications.length){const li=document.createElement("li");li.textContent=tr("Keine offenen Bewerbungen","No open applications");$("apps").append(li)}
}
function form(s){
  const f=$("settings");f.replaceChildren();
  const names={participate:tr("Fragmente liefern","Deliver fragments"),opt_in:tr("Guardian-Interesse · bei vorbereiteter Identität automatisch bewerben","Guardian interest · automatically apply with prepared identity"),
    auto_claim:tr("Automatische Auszahlung","Automatic claims"),claim_on_maturity:tr("Bei Fälligkeit","On maturity"),
    minimum_payout:tr("Mindestbetrag","Minimum payout"),payout_interval_hours:tr("Intervall in Stunden","Interval in hours"),
    payout_address:tr("Zieladresse","Destination")};
  for(const [id,title] of Object.entries(names)){
    const label=document.createElement("label"),input=document.createElement("input");
    input.name=id;
    if(typeof s[id]==="boolean"){input.type="checkbox";input.checked=s[id];label.className="check";label.append(input,title)}
    else{input.type=typeof s[id]==="number"?"number":"text";input.value=s[id];label.append(title,input);if(id==="payout_address")label.className="wide"}
    f.append(label);
  }
  const save=document.createElement("button");save.className="btn primary";save.textContent=tr("Änderungen prüfen","Review settings");f.append(save);
}
function staticLabels(s){
  const n=s.node,halted=Object.keys(n.halted).length>0;
  for(const [id,de,en] of [["navOverview","Übersicht","Overview"],["navPay","Auszahlung","Payout"],["navManage","Teilnahme","Participation"],
    ["navOpen","Wahl & Bewerbungen","Election & applications"],["navCons","Konsens","Consensus"],["brandSub","Betreiber","Operator"],
    ["policyLabel","Signierte JSON-Datei laden","Load signed JSON file"],["historyTitle","Bisherige Auszahlungen","Payout history"],
    ["labNote","Labornetz mit Testeinheiten ohne Geldwert. Nur Wegwerfschlüssel verwenden.","Lab network with test units of no monetary value. Use disposable keys only."]])$(id).textContent=tr(de,en);
  $("sideName").textContent=n.name;$("sideRole").textContent=n.role;
  $("statusText").textContent=n.name+" · "+n.role+" · "+tr("Schritt ","step ")+n.step+" · "+n.peers+" Peers";
  $("sync").className="sync "+(halted?"bad":"ok");
  $("sync").querySelector(".label").textContent=halted?tr("Sicherheitsstopp","Safety halt"):tr("Läuft · Schritt ","Running · step ")+n.step;
  $("navOpenLink").hidden=!s.open;
  document.title=tr("Omunta · Betreiber","Omunta · Operator");
}
async function refresh(reset=false){
  const s=await api("state");current=s;
  const n=s.node,r=n.registry,b=s.balance||{},q=s.qualification;
  $("title").textContent=tr("Knotenverwaltung","Node management");
  $("network").textContent=n.name+" · "+n.role+" · "+n.fingerprint+" / "+(s.operator||"–");
  $("metrics").replaceChildren();
  staticLabels(s);
  group(tr("Auf einen Blick","At a glance"),true);
  metric(tr("Zertifizierte Schritte","Certified steps"),n.step);metric("Peers",n.peers);
  metric(tr("Offene Coin-Abhängigkeiten","Pending coin dependencies"),n.coin_sync.pending_dependencies);
  metric(tr("Globale Vollständigkeit","Global coverage"),tr("Unbekannt","Unknown"));
  metric(tr("Sicherheitsstopp","Safety halt"),Object.keys(n.halted).length);
  metric(tr("Aktive Guardians","Active Guardians"),r.active);
  if(r.ocgp && s.governance){
    group(tr("Wahl und Übergabe","Election and handover"));
    const g=r.ocgp, local=s.governance;
    if(local.candidate){
      const c=local.candidate;
      metric(tr("Guardian-Bewerbung","Guardian application"),c.region+" · "+c.phase);
      metric(tr("Mitgliedschaft in Runden","Membership rounds"),(c.age??"–")+" / "+c.required);
      metric(tr("Geliefert / zugeteilt","Delivered / assigned"),c.delivered+" / "+c.assigned);
      metric(tr("Mindestlieferungen und Quote","Required deliveries and rate"),c.tasks+" · "+c.percent+" %");
    }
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
  group(tr("Guthaben und Vergütung","Balance and rewards"));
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
  if(q&&!(s.open&&s.open.open_service)){
    group(tr("Qualifikation","Qualification"));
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
  group(tr("Aufträge und Ressourcen","Tasks and resources"));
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
  openView(s.open);
  consensusView(s.consensus);
  if(reset)form(s.settings);
}
async function submit(path,body,review){
  if(!confirm(review))return;
  try{await api(path,body);$("notice").textContent=path==="candidacy"?tr("Schlüssel sichern und Node neu starten.","Back up keys and restart the node."):tr("Angenommen. Abschluss im Verlauf prüfen.","Accepted. Check history for finality.");await refresh(true)}catch(e){error(e)}
}
$("settings").onsubmit=e=>{
  e.preventDefault();const obj={};
  for(const el of e.target.elements)if(el.name)obj[el.name]=el.type==="checkbox"?el.checked:el.type==="number"?el.valueAsNumber:el.value;
  const names=[...e.target.querySelectorAll("label")].map(l=>[l.querySelector("input").name,l.textContent.trim()]);
  const yes=tr("ja","yes"),no=tr("nein","no");
  submit("settings",obj,tr("Diese Einstellungen speichern?","Save these settings?")+"\n\n"+names.map(([k,t])=>t+": "+(typeof obj[k]==="boolean"?(obj[k]?yes:no):(obj[k]===""?"–":obj[k]))).join("\n"));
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
$("lang").value=localStorage.getItem("omunta-lang")==="en"?"en":"de";
$("lang").onchange=()=>{localStorage.setItem("omunta-lang",$("lang").value);document.documentElement.lang=$("lang").value;refresh(true).catch(error)};
refresh(true).catch(error);setInterval(()=>refresh().catch(error),10000);
