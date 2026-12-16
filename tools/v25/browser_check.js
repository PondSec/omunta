// Usage: node tools/v25/browser_check.js <explorer-url> <screenshot-dir>
// Prints a JSON object with one entry per language/theme combination.
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");
(async () => {
  const [url, shots] = process.argv.slice(2);
  fs.mkdirSync(shots, { recursive: true });
  const b = await chromium.launch();
  const out = {};
  for (const lang of ["de", "en"]) for (const theme of ["light", "dark"]) {
    const pg = await b.newPage({ viewport: { width: 1280, height: 1600 }, deviceScaleFactor: 1 });
    await pg.addInitScript(([l, t]) => { localStorage.setItem("omunta-lang", l); localStorage.setItem("omunta-theme", t); }, [lang, theme]);
    await pg.goto(url + "/#/economics?gain=10000000");
    await pg.waitForSelector(".esi-status .badge", { timeout: 20000 });
    await pg.waitForTimeout(500);
    const badge = pg.locator(".esi-status .badge").first();
    const cls = (await badge.getAttribute("class")) || "";
    out[`${lang}-${theme}`] = {
      title: await pg.locator("h1").first().innerText(),
      badge: await badge.innerText(), badge_class: cls,
      green: (" " + cls + " ").includes(" ok "),
      esi_rows: await pg.locator("table").nth(0).locator("tbody tr").count(),
      chart: await pg.locator(".chart svg").count(),
      theme_attr: await pg.evaluate(() => document.documentElement.dataset.theme),
      lang_attr: await pg.evaluate(() => document.documentElement.lang),
    };
    await pg.screenshot({ path: path.join(shots, `economics-${lang}-${theme}.png`), fullPage: true });
    await pg.close();
  }
  await b.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
