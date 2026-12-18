// Light/dark mode. The choice is kept only in this browser (localStorage), never sent anywhere.
(function () {
  var system = matchMedia('(prefers-color-scheme: dark)');
  var chosen = null;
  try { chosen = localStorage.getItem('omunta-mode'); } catch (e) {}
  function apply() {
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
