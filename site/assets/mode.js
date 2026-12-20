// Light/dark mode. The choice is kept only in this browser (localStorage), passed between project sites in the URL fragment.
(function () {
  var system = matchMedia('(prefers-color-scheme: dark)');
  var chosen = null;
  try { chosen = localStorage.getItem('omunta-mode'); } catch (e) {}
  var sites = ['https://omunta.org', 'https://explorer.pondsec.com'];
  var incoming = location.hash.match(/[?]mode=(light|dark)$/);
  if (incoming && sites.includes(location.origin)) {
    chosen = incoming[1];
    try { localStorage.setItem('omunta-mode', chosen); } catch (e) {}
    var hash = location.hash.slice(0, incoming.index);
    history.replaceState(history.state, '', location.pathname + location.search + (hash === '#' ? '' : hash));
  }
  window.addEventListener('storage', function (e) {
    if (e.key === 'omunta-mode' || e.key === null) {
      chosen = e.newValue;
      apply();
    }
  });
  function apply() {
    if (sites.includes(location.origin)) {
      document.querySelectorAll('a[href^="https://"]').forEach(function (a) {
        if (!sites.includes(a.origin) || a.origin === location.origin) return;
        a.hash = a.hash.replace(/[?]mode=(light|dark)$/, '') + (chosen ? '?mode=' + chosen : '');
      });
    }
    var mode = chosen || (system.matches ? 'dark' : 'light');
    document.documentElement.dataset.mode = mode;
    var b = document.querySelector('.mode');
    if (b) b.setAttribute('aria-checked', mode === 'dark');
  }
  apply();
  if (system.addEventListener) system.addEventListener('change', apply);
  document.addEventListener('DOMContentLoaded', function () {
    apply();
    var b = document.querySelector('.mode');
    if (!b) return;
    b.addEventListener('click', function () {
      chosen = document.documentElement.dataset.mode === 'dark' ? 'light' : 'dark';
      apply();
      try { localStorage.setItem('omunta-mode', chosen); } catch (e) {}
    });
  });
})();
