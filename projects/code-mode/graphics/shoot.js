// Renders every html/*.html frame to out/*.png at 1920x1080.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const dir = path.join(__dirname, 'html');
  const out = path.join(__dirname, 'out');
  fs.mkdirSync(out, { recursive: true });
  const only = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  for (const f of fs.readdirSync(dir).filter((n) => n.endsWith('.html')).sort()) {
    const name = f.replace('.html', '');
    if (only.length && !only.includes(name)) continue;
    await page.goto('file://' + path.join(dir, f));
    await page.evaluate(() => document.fonts.ready);
    // report anything that overflows the frame
    const over = await page.evaluate(() => {
      const bad = [];
      for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (r.width && (r.right > 1921 || r.bottom > 1081)) bad.push(el.className + ' ' + Math.round(r.right) + 'x' + Math.round(r.bottom));
      }
      return bad.slice(0, 5);
    });
    if (over.length) console.log('OVERFLOW', name, over);
    await page.screenshot({ path: path.join(out, name + '.png') });
    console.log('shot', name);
  }
  await browser.close();
})();
