// Replace pandoc's math spans with prerendered KaTeX HTML (no client-side JS).
// Usage: node tools/whitepaper/math.cjs <file.html>
const fs = require('fs');
const path = require('path');
const katex = require(path.join(__dirname, 'vendor/katex.min.js'));
const file = process.argv[2];
const decode = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
let html = fs.readFileSync(file, 'utf8');
let n = 0;
html = html.replace(/<span\s+class="math (inline|display)">([\s\S]*?)<\/span>/g, (_, kind, tex) => {
  tex = tex.replace(/^\\[(\[]|\\[)\]]$/g, '');
  n++;
  return katex.renderToString(decode(tex), { displayMode: kind === 'display', throwOnError: true, output: 'html' });
});
fs.writeFileSync(file, html);
console.log(`rendered ${n} formulas`);
