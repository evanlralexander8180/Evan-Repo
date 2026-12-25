/**
 * Draws the app icons and the link preview picture from src/client/mark.ts into public/.
 * Only needed when the logo changes. Needs Playwright, which isn't a dependency of the game:
 *   npx tsx scripts/brand.ts
 */
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { MARK, WORD, WORD_BOX } from '../src/client/mark';

const { chromium } = createRequire(import.meta.url)('playwright');
const mark = (size: number) => `<svg viewBox="0 0 200 200" width="${size}" height="${size}">${MARK}</svg>`;
const page = (body: string) => `<body style="margin:0;background:#000;height:100vh;display:grid;place-items:center;overflow:hidden">${body}`;

writeFileSync('public/icon.svg', `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><rect width="200" height="200" rx="44" fill="#0b0b12"/><g transform="translate(14 14) scale(.86)">${MARK}</g></svg>\n`);

const browser = await chromium.launch();
const shoot = async (path: string, width: number, height: number, html: string) => {
  const p = await browser.newPage({ viewport: { width, height } });
  await p.setContent(page(html));
  await p.screenshot({ path: `public/${path}` });
  await p.close();
};
// Phones round the corners themselves, so these fill the square. The mark stays inside the part no phone crops.
for (const size of [180, 192, 512]) await shoot(`icon-${size}.png`, size, size, mark(size * 0.86));
await shoot('og.png', 1200, 630, `
  <div style="position:absolute;left:50%;top:-1130px;width:1700px;height:1700px;margin-left:-850px;border-radius:50%;background:radial-gradient(circle closest-side,#1a0a6b 0 58%,#4a2bff 80%,#ff2f7d 95%,#ffb52e 100%);box-shadow:0 0 120px #ff2f7d88"></div>
  <div style="position:relative;display:flex;align-items:center;gap:34px;margin-top:-110px">
    ${mark(230)}<svg viewBox="${WORD_BOX}" width="640" style="overflow:visible"><path d="${WORD}" fill="#fff"/></svg>
  </div>`);
await browser.close();
