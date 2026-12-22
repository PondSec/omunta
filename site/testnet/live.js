(() => {
  const de = document.documentElement.lang === 'de';
  const notice = document.getElementById('sample');
  const reading = document.getElementById('reading');
  const metrics = document.querySelectorAll('[data-metric]');
  const fields = ['sampled','step','rounds','guardians','services','queue','election','nextElection','observed','finalized','pending','skipped'];
  const format = new Intl.NumberFormat(de ? 'de-DE' : 'en-GB');
  const clock = new Intl.DateTimeFormat(de ? 'de-DE' : 'en-GB', {dateStyle:'short',timeStyle:'medium'});
  function reveal() {
    const target = document.getElementById(location.hash.slice(1));
    if (target instanceof HTMLDetailsElement) {
      target.open = true;
      target.scrollIntoView({block: 'start'});
    }
  }
  window.addEventListener('hashchange', reveal);
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (link && link.hash === location.hash) reveal();
  });
  reveal();
  let busy = false;
  async function refresh() {
    if (busy) return;
    busy = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch('/testnet/stats.json', {cache:'no-store', credentials:'omit',signal:controller.signal});
      if (!response.ok) throw Error();
      const d = await response.json();
      if (typeof d.current !== 'boolean' || fields.some(k => !Number.isSafeInteger(d[k]) || d[k]<0)) throw Error();
      const age = Date.now()/1000-d.sampled;
      const fresh = age >= -90 && age < 180;
      const label = !fresh ? (de?'Veraltet':'Out of date') : d.current ?
        (de?'Aktuell':'Current') : (de?'Synchronisation prüfen':'Check sync');
      notice.textContent = label+' · '+clock.format(new Date(d.sampled*1000));
      notice.dataset.live = String(fresh && d.current);
      for (const el of metrics) {
        const k=el.dataset.metric;
        el.textContent = k==='finalized' ? d.finalized+' / '+d.observed : format.format(d[k]);
      }
    } catch {
      notice.dataset.live = 'false';
      notice.textContent = de?'Messwerte derzeit nicht verfügbar':'Measurements unavailable';
      for (const el of metrics) el.textContent='—';
    } finally {
      reading.textContent = notice.textContent;
      reading.dataset.live = notice.dataset.live;
      clearTimeout(timeout);
      busy=false;
    }
  }
  refresh();
  setInterval(refresh, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  for (const button of document.querySelectorAll('[data-copy]')) {
    button.hidden=false;
    const text=button.textContent;
    button.addEventListener('click', async () => {
      const code=document.getElementById(button.dataset.copy);
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent=de?'Kopiert':'Copied';
      } catch {
        const range=document.createRange();
        range.selectNodeContents(code);
        getSelection().removeAllRanges();
        getSelection().addRange(range);
        button.textContent=de?'Markiert – bitte kopieren':'Selected – copy manually';
      }
      setTimeout(()=> {button.textContent=text;},3000);
    });
  }
})();
