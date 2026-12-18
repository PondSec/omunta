// Render site/whitepaper/index.html to PDF with the preinstalled Chromium (Playwright).
// Usage: node tools/whitepaper/pdf.cjs <site-dir> <out.pdf>
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.resolve(process.argv[2] || 'site');
const out = path.resolve(process.argv[3] || path.join(root, 'whitepaper/omunta-whitepaper.pdf'));
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.webp': 'image/webp', '.png': 'image/png' };

const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (p.endsWith('/')) p += 'index.html';
  const file = path.join(root, p);
  if (!file.startsWith(root) || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});

server.listen(0, '127.0.0.1', async () => {
  const { port } = server.address();
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.emulateMedia({ colorScheme: 'light' });
    await page.goto(`http://127.0.0.1:${port}/whitepaper/`, { waitUntil: 'networkidle' });
    await page.pdf({
      path: out, format: 'A4', printBackground: true, preferCSSPageSize: true,
      displayHeaderFooter: true,
      headerTemplate: '<span></span>',
      footerTemplate: '<div style="width:100%;font-size:8px;color:#777;padding:0 19mm;display:flex;justify-content:space-between;font-family:Helvetica,Arial,sans-serif"><span>Omunta · Research draft 1.0 · Joshua Pond</span><span class="pageNumber"></span></div>',
    });
    console.log('wrote', out);
  } finally {
    await browser.close();
    server.close();
  }
});
