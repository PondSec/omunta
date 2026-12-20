'use strict'
const $ = s => document.querySelector(s)
const el = (tag, ...parts) => {
  const x = document.createElement(tag)
  x.append(...parts)
  return x
}
const box = (cls,...parts) => {
  const x = el('div',...parts)
  x.className = cls
  return x
}
const link = (path, label) => {
  const a = el('a',label)
  a.href = '#testnet/' + path
  return a
}
const row = (...args) => box('row',...args.map(x => x instanceof Node ? x : el('div',String(x))))
const short = id => id.slice(0,9)+'…'+id.slice(-7)
const money = n => (n/1e8).toLocaleString('de-DE',{maximumFractionDigits:8})+' OMT'
const state = s => ({finalized:'Bestätigt',pending:'Offen','failed-refunded':'Erstattet','partially-committed':'Teilbestätigt'})[s] || s
const hex = /^[a-f0-9]{64}$/
const num = /^(0|[1-9][0-9]{0,8})$/
async function get(path) {
  const r = await fetch(path.startsWith('/') ? path : '/testnet/api/v1/'+path,{cache:'no-store',credentials:'omit'})
  if (!r.ok) throw new Error([400,404].includes(r.status)?'Kein Eintrag gefunden.':'Abfrage fehlgeschlagen. Bitte später erneut versuchen.')
  return r.json()
}
function coinRow(c) {
  return row(link('coin/'+c.id,short(c.id)),link('address/'+c.owner,short(c.owner)),money(c.amount))
}
// Public fields of the pinned launch document. No operator endpoints.
const genesis = {
  "chain": "626d4b8364b810add815398e659ab94516892a5ffa6103d5593d10a52538635b",
  "sha256": "a047db9ae42d53d0ad63a0c7631f266bfc94c386ce5f96aeffebf020545e1eee",
  "start": 1797707382,
  "protocol": "OMUNTA/v0.19",
  "profile": "v32-adaptive-q7",
  "regions": 7,
  "seats": 28,
  "seconds": 300,
  "reward": 2000000000,
  "limit": 1681679994534540,
  "premine": 0,
  "founder": 0
}
async function details(kind,id,cursor) {
  const d = el('div',link('','← Übersicht'))
  const title = text => d.append(el('h2',text),el('code',id))
  if (kind==='genesis') {
    const start = new Date(genesis.start*1000).toISOString().replace('T',' ').replace('.000Z',' UTC')
    d.append(el('h2','Genesis'),el('p','Die Startdaten des Testnetzes wurden vor dem ersten Registerschritt festgelegt.'),
      row('Start',start),row('Fingerabdruck',el('code',genesis.chain)),
      row('Protokoll',genesis.protocol),row('Profil',genesis.profile),
      row('Regionen',genesis.regions),row('Sitze zum Start',genesis.seats),
      row('Rundendauer',genesis.seconds+' Sekunden'),row('Anfangsvergütung',money(genesis.reward)),
      row('Maximale Menge',money(genesis.limit)),row('Vorab erzeugt',money(genesis.premine)),
      row('Gründeranteil',money(genesis.founder)),row('SHA-256 der Datei',el('code',genesis.sha256)),
      box('pages',link('page/0','Erste Einträge'),link('step/0','Registerschritt #0 →')))
  } else if (kind==='step' && num.test(id)) {
    const {records:[s],total:sTotal} = await get('registry/steps?from='+id+'&limit=1')
    if (!s || s.step!==Number(id)) throw new Error('Schritt noch nicht vorhanden.')
    title('Registerschritt '+id)
    d.append(row('Prüfwert',s.value),row('Ansicht',s.view),row('Auszahlungen',s.claims),
      row('Gebühreneinträge',s.fees),row('Nachweise',s.evidence),row('Änderung',s.change || '—'),
      row('Unterzeichner',s.signers.join(', ')))
    if (s.round) d.append(row('Zeitfenster',s.round.slot),row('Vergütung',money(s.round.reward)),row('Service-Beiträge',s.round.service))
    d.append(box('pages',+id ? link('step/'+(+id-1),'← Schritt #'+(+id-1)) : link('genesis','← Genesis'),
      +id+1 < sTotal ? link('step/'+(+id+1),'Schritt #'+(+id+1)+' →') : ''))
  } else if (kind==='tx' && hex.test(id)) {
    const t = await get('tx/'+id)
    title('Zahlung')
    d.append(row('Status',state(t.status)),row('Gebühr',money(t.fee)),el('h2','Eingänge'),
      ...t.tx.inputs.map(coinRow),el('h2','Ausgänge einschließlich Wechselgeld'),...t.outputs.map(coinRow))
  } else if (kind==='coin' && hex.test(id)) {
    const c = await get('coin/'+id)
    title('Coin')
    d.append(row('Betrag',money(c.coin.amount)),row('Inhaber-ID',link('address/'+c.coin.owner,c.coin.owner)),row('Status',state(c.status)))
    const origin = Object.values(c.coin.origin)[0]
    if (origin.txid) d.append(row('Herkunft',link('tx/'+origin.txid,origin.txid)))
    if (origin.step!=null) d.append(row('Auszahlung',link('step/'+origin.step,'Schritt '+origin.step)))
    if (c.spent_by) d.append(row('Ausgegeben',link('tx/'+c.spent_by,c.spent_by)))
  } else if (kind==='address' && (hex.test(id)||/^omt[a-f0-9]{72}$/.test(id))) {
    const a=await get('address/'+id+(hex.test(cursor)?'?after='+cursor:''))
    title('Adresse · Inhaber-ID')
    d.append(row('Unverbrauchte Coins',money(a.unspent)),row('Coins insgesamt',a.count))
    for (const c of a.coins) d.append(row(link('coin/'+c.coin.id,short(c.coin.id)),
      c.spent_by?link('tx/'+c.spent_by,'Ausgegeben'):'Unverbraucht',money(c.coin.amount)))
    if (a.more) d.append(link('address/'+id+'/'+a.after,'Weitere Coins →'))
  } else throw new Error('Bitte eine Schrittnummer, eine vollständige ID oder eine OMT-Adresse eingeben.')
  return d
}

let serial=0
async function render(refresh=false) {
  const key=++serial
  const [net,kind,id,cursor]=location.hash.slice(1).split('/')
  const test=net==='testnet'
  document.body.classList.toggle('live',test)
  $('#network').setAttribute('aria-checked', String(test))
  $('#mainnet').hidden=test
  $('#testnet').hidden=!test
  if (!test) return
  const detail=kind && !['page','payments'].includes(kind)
  if (!refresh) {
    $('#detail').replaceChildren()
    $('#data').replaceChildren()
    $('#status').textContent='Daten werden geladen …'
  }
  try {
    const view=el('div')
    if (detail) {
      view.append(await details(kind,id,cursor))
    } else {
      const page=kind==='page' && num.test(id)
      const [steps,t,s,m] = await Promise.all([get('registry/steps'+(page?'?from='+id+'&limit=12':'')),get('txs'),get('supply'),get('/testnet/stats.json')])
      const metric=(label,n)=>box('counter',el('span',label),el('b',String(n)))
      const fresh = Date.now()/1000-m.sampled < 180 && m.current
      view.append(box('metrics',metric('Registerstand',steps.total),metric('Runden',s.rounds),
        metric('Aktive Guardians',fresh?m.guardians:'—'),metric('Ausgegeben',money(s.issued))))
      const left = box('panel',box('registerTitle',el('h2','Registerschritte'),link('genesis','Genesis ↗')),row('Schritt','Ereignis','Signaturen'))
      const right = box('panel',el('h2','Zahlungen'),row('Transaktion','Status','Ausgänge¹'))
      const items=steps.records.slice(-12).reverse()
      for (const r of items) left.append(row(link('step/'+r.step,'#'+r.step),
        r.round?'Zeitfenster '+r.round.slot:r.change|| (r.claims?'Auszahlung':'Register'),r.signers.length))
      const first=items.at(-1)?.step
      if (first===0) left.append(row(link('genesis','Genesis'),'Netzstart','—'))
      left.append(box('pages',first ? link('page/'+Math.max(0,first-12),'← Ältere') : '',
        first ? link('page/0','Zum Anfang') : '',
        page ? link(first+24<steps.total?'page/'+(first+12):'',first+24<steps.total?'Neuere →':'Neueste →') : ''))
      const payments=[...t.pending,...t.recent]
      const offset=kind==='payments' && num.test(id)?Number(id):0
      for (const r of payments.slice(offset,offset+12)) right.append(row(link('tx/'+r.txid,short(r.txid)),
        box('badge '+(r.status==='finalized'?'ok':''),state(r.status)),r.amount==null?'—':money(r.amount)))
      right.append(box('pages',offset+12<payments.length?link('payments/'+(offset+12),'← Ältere'):'',offset?link('','Neueste →'):''))
      view.append(box('columns',left,right),el('p','¹ Summe der Ausgänge einschließlich Wechselgeld. Die Liste zeigt die letzten 50 Einträge und offene Zahlungen eines Full Nodes.'))
      if (!fresh) view.append(el('p','Guardian-Zahl derzeit nicht bestätigt.'))
    }
    if (key!==serial) return
    $(detail?'#detail':'#data').replaceChildren(view)
    $('#status').textContent=kind==='genesis'?'Genesis · Test-OMT ohne Geldwert':'Ein Full Node · Abfrage '+new Date().toLocaleTimeString('de-DE')+' · Test-OMT ohne Geldwert'
  } catch(e) {
    if (key===serial) $('#status').textContent=refresh?'Aktualisierung fehlgeschlagen · Anzeige eventuell veraltet':e.message
    if (!refresh && key===serial) $('#detail').replaceChildren(link('','← Übersicht'))
  }
}
$('form').onsubmit=async e=>{
  e.preventDefault()
  const id=$('input').value.trim().toLowerCase()
  if (['genesis',genesis.chain,genesis.sha256].includes(id)) {
    location.hash='testnet/genesis'
    return
  }
  let kind=num.test(id)?'step':/^omt[a-f0-9]{72}$/.test(id)?'address':null
  if (hex.test(id)) {
    const key=serial
    try { await get('tx/'+id); kind='tx' }
    catch { kind='coin' }
    if (key!==serial) return
  }
  if (!kind) { $('#status').textContent='Schrittnummer, 64-stellige ID oder OMT-Adresse eingeben.'; return }
  location.hash='testnet/'+kind+'/'+id
}
$('#network').onclick=()=>{location.hash=$('#testnet').hidden?'testnet':'mainnet'}
window.onhashchange=()=>{window.scrollTo(0,0);render()}
setInterval(()=>{if(!document.hidden)render(true)},60000)
render()
