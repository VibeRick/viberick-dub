// node deck-html/export.mjs  ->  VibeRick-Dub-deck.pdf + png/sNN.png (headless Chrome, never the mouse)
// Needs playwright: run from a folder with it installed, or `npx -y -p playwright node deck-html/export.mjs`.
import { chromium } from 'playwright';
import { fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';
const here = path.dirname(fileURLToPath(import.meta.url));
const url = 'file://' + path.join(here, 'index.html');
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await p.goto(url, { waitUntil: 'networkidle' });
await p.evaluate(() => document.fonts.ready);
await p.waitForTimeout(800);
fs.mkdirSync(path.join(here, 'png'), { recursive: true });
const n = await p.evaluate(() => document.querySelectorAll('.slide').length);
await p.evaluate(() => { window.removeEventListener('resize', () => {}); document.documentElement.style.setProperty('--k', '1'); });
for (let i = 1; i <= n; i++) {
  await p.evaluate(i => { location.hash = '#s' + i; document.querySelectorAll('.slide').forEach((x, j) => x.classList.toggle('on', j === i - 1)); }, i);
  await p.waitForTimeout(120);
  await p.screenshot({ path: path.join(here, 'png', `s${String(i).padStart(2, '0')}.png`) });
}
await p.emulateMedia({ media: 'print' });
await p.pdf({ path: path.join(here, 'VibeRick-Dub-deck.pdf'), width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });
await b.close();
console.log('exported', n, 'slides');
