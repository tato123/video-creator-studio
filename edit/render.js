// Renders the animated graphics: one clip per voice-over line, or (with --stills) each line's finished frame.
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const here = process.env.STUDIO_EDIT || process.cwd();      // the project's edit folder: cues.json, plan.json, anim/, clips/ (set by "studio graphics")
const { cues, pages } = JSON.parse(fs.readFileSync(path.join(here, 'cues.json')));
const plan = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(here, 'plan.json'))).map((q) => [q.id, q]));
const stills = process.argv.includes('--stills');
const only = process.argv.slice(2).filter((a) => !a.startsWith('--'));

(async () => {
  const out = path.join(here, stills ? 'stills' : 'clips'); fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('pageerror', (e) => console.log('PAGE ERROR', e.message));
  for (const [name, lines] of Object.entries(pages)) {
    await page.goto('file://' + path.join(here, 'anim', name + '.html'));
    await page.evaluate(() => document.fonts.ready);
    const missing = await page.evaluate(([c, l]) => window.setup(c, l), [cues, lines]);
    if (missing.length) console.log('NO CUE FOR', name, missing.join(' '));
    for (const line of lines) {
      if (only.length && !only.includes(line) && !only.includes(name)) continue;
      const dur = plan[line].frames / 30;
      const active = Math.min(dur, (await page.evaluate((l) => window.activeEnd(l), line)) + 0.25);
      if (stills) {
        await page.evaluate(([l, t]) => window.seek(l, t), [line, dur]);
        await page.screenshot({ path: path.join(out, line + '.jpg'), type: 'jpeg', quality: 80 });
        console.log(name, line, 'line %ss, animation done by %ss'.replace('%s', dur.toFixed(2)).replace('%s', active.toFixed(2)));
        continue;
      }
      const n = Math.max(2, Math.ceil(active * 30));
      const tmp = path.join(out, line + '.tmp.mp4'), fin = path.join(out, line + '.mp4');
      const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', '30', tmp]);
      let err = ''; ff.stderr.on('data', (d) => { err += d; });
      const done = new Promise((res) => ff.on('close', res));
      for (let f = 0; f < n; f++) {
        await page.evaluate(([l, t]) => window.seek(l, t), [line, f / 30]);
        const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
        if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
      }
      ff.stdin.end();
      const code = await done;
      if (code !== 0) { console.log('FFMPEG FAILED', line, err.slice(-300)); continue; }
      fs.renameSync(tmp, fin);
      console.log(name, line, n + ' frames', '(line ' + dur.toFixed(2) + 's)');
    }
  }
  await browser.close();
})();
