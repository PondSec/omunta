// Usage: node tools/v26/browser_check.js <explorer-url> <screenshot-dir>
// Checks #/decentralization in de/en x light/dark x desktop/mobile and prints JSON.
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");
(async () => {
  const [url, shots] = process.argv.slice(2);
  fs.mkdirSync(shots, { recursive: true });
  const b = await chromium.launch();
  const out = {};
  const views = { desktop: { width: 1280, height: 1400 }, mobile: { width: 390, height: 844 } };
  for (const lang of ["de", "en"]) for (const theme of ["light", "dark"]) for (const [vn, vp] of Object.entries(views)) {
    const pg = await b.newPage({ viewport: vp, deviceScaleFactor: 1 });
    const errors = [];
    pg.on("pageerror", (e) => errors.push(String(e)));
    await pg.addInitScript(([l, t]) => { localStorage.setItem("omunta-lang", l); localStorage.setItem("omunta-theme", t); }, [lang, theme]);
    await pg.goto(url + "/#/decentralization");
    await pg.waitForSelector(".badge.prov", { timeout: 20000 });
    await pg.waitForTimeout(400);
    const statuses = await pg.$$eval(".badge.prov", (bs) => [...new Set(bs.map((b) => b.dataset.status))]);
    const text = await pg.locator("main, body").first().innerText();
    out[`${lang}-${theme}-${vn}`] = {
      title: await pg.locator("h1").first().innerText(),
      nav: await pg.locator("#nav-dec").innerText(),
      statuses,
      prov_badges: await pg.locator(".badge.prov").count(),
      green_badges: await pg.locator(".badge.prov.ok").count(),
      tables: await pg.locator("table").count(),
      horizontal_overflow: await pg.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1),
      mentions_guaranteed: /garantiert|guaranteed/i.test(text) && !/(keine|no|not|nicht|never|niemals)[^.]{0,80}(garant|guarant)/i.test(text),
      percent_signs: (text.match(/%/g) || []).length,
      theme_attr: await pg.evaluate(() => document.documentElement.dataset.theme),
      lang_attr: await pg.evaluate(() => document.documentElement.lang),
      page_errors: errors,
      _shot: await pg.screenshot({ path: path.join(shots, `decentralization-${lang}-${theme}-${vn}.png`), fullPage: true }).then(() => true),
      widest_element_px: await pg.evaluate(() => Math.max(...[...document.querySelectorAll("main *")].map((e) => e.getBoundingClientRect().right))),
    };
    // reference: the existing dashboard at the same viewport
    await pg.goto(url + "/#/");
    await pg.waitForTimeout(1500);
    out[`${lang}-${theme}-${vn}`].dashboard_horizontal_overflow = await pg.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    await pg.close();
  }
  await b.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
