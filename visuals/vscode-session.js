#!/usr/bin/env node
/* Films a scripted coding session in a real editor: the open-source build of VS Code served to a browser (code-server),
   driven by Playwright. The code is really typed into the editor, really type-checked by its TypeScript service, and the
   commands really run in its terminal.

   Capture and timing are separate. Every small change on screen (a couple of typed characters, a line of terminal output)
   is one lossless screenshot, and timeline.json says how long each is shown and which cue of the script it belongs to. So
   a session is filmed once and can be re-timed to the recorded voice afterwards (visuals/assemble.py) without typing it again.

     node visuals/vscode-session.js <session.json> --out <folder> [--server http://127.0.0.1:8451] [--scale 2]

   session.json: { "workspace": "../demo", "film_as": "agui-effect", "blank": ["src/agent.ts"], "env": {...}, "size": [1920, 1080], "steps": [ ... ] }
     workspace   the real project, relative to the session file. It is never typed into: a copy is made in the output folder
                 (named film_as, which is what the editor's side bar shows), with the files in `blank` emptied so they can
                 be typed from nothing. node_modules is linked, not copied: run `npm install` in the project first.
     modules     "copy" copies node_modules instead of linking it. Needed when the session runs `npm install` on screen:
                 npm replaces a linked node_modules and prints the full path of the copy while it does.
     env         variables for the editor's terminals; ${session} is the session file's folder. Leave out to use what the
                 editor was started with (for example a real ANTHROPIC_API_KEY set in your own shell).
   steps, in order:
     { "cue": "name" }                                  everything after belongs to this cue (a line of the script)
     { "open": "src/agent.ts" }                         open a file from the workspace
     { "type": "text\n", "cps": 45, "per": 2 }          type into the editor: cps characters a second on screen, a frame every `per` characters
     { "type": "text\n", "by": "line", "each": 0.4 }   or a whole line at a time, each shown for `each` seconds before the next
     { "hold": 1.2 }                                    show the current picture this much longer
     { "suggest": true, "hold": 1.4 }                   open IntelliSense at the cursor, hold, close it
     { "hover": "layerHttp", "hold": 1.6 }              rest the mouse on the first place this text shows in the editor
     { "terminal": "npx tsx src/agent.ts", "until": "Listening", "cps": 30, "port": 3000 }      type a command in the terminal, Enter, film until
                                                        the text appears; with "port", stop early if something already listens there
     { "split": true }                                  a second terminal beside the first (focus moves to it)
     { "keys": "Control+S" }                            any key chord
   See visuals/README.md for setting up the editor. */
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const file = process.argv[2]; if (!file) { console.error('usage: vscode-session.js <session.json> --out <folder>'); process.exit(2); }
const S = JSON.parse(fs.readFileSync(file, 'utf8')), out = path.resolve(arg('out', 'session-out')), server = arg('server', 'http://127.0.0.1:8451'), scale = +arg('scale', 2);
const [W, H] = S.size || [1920, 1080], sleep = (ms) => new Promise((r) => setTimeout(r, ms)), here = path.dirname(path.resolve(file));
function prepare() {                                   // a fresh copy of the project to film in
  const src = path.resolve(here, arg('workspace', S.workspace)), dst = path.join(out, 'workspace', S.film_as || path.basename(src));
  if (!fs.existsSync(path.join(src, 'node_modules'))) throw new Error('run "npm install" in ' + src + ' first: the editor needs the packages to type-check');
  fs.cpSync(src, dst, { recursive: true, filter: (p) => !/(^|\/)(node_modules|\.vscode|package-lock\.json)$/.test(p) }); if (S.modules === 'copy') fs.cpSync(path.join(src, 'node_modules'), path.join(dst, 'node_modules'), { recursive: true, verbatimSymlinks: true }); else fs.symlinkSync(path.join(src, 'node_modules'), path.join(dst, 'node_modules'));
  for (const f of S.blank || []) fs.writeFileSync(path.join(dst, f), '');
  if (S.env) { const env = {}; for (const k in S.env) env[k] = S.env[k].replace('${session}', here); fs.mkdirSync(path.join(dst, '.vscode')); fs.writeFileSync(path.join(dst, '.vscode', 'settings.json'), JSON.stringify({ 'terminal.integrated.env.linux': env, 'terminal.integrated.env.osx': env })); }
  return dst;
}
// hidden while filming: notification toasts and the hint line of an empty terminal or editor; nothing else is touched
const CSS = '.notifications-toasts,.notification-toast-container,.monaco-editor .ghost-text-decoration,.terminal-command-guide{display:none!important}';

(async () => {
  fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(path.join(out, 'frames'), { recursive: true }); const workspace = prepare();
  const browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: scale }), page = await ctx.newPage();
  const T = []; let cue = 'start', n = 0;
  const shot = async (dur) => { const f = 'frames/f' + String(++n).padStart(5, '0') + '.png'; await page.screenshot({ path: path.join(out, f) }); T.push({ file: f, dur: +dur.toFixed(4), cue }); };
  const hold = (s) => { if (T.length && s) T[T.length - 1].dur = +(T[T.length - 1].dur + s).toFixed(4); };
  const termText = () => page.evaluate(() => [...document.querySelectorAll('.terminal-wrapper.active .xterm-rows, .xterm-rows')].map((e) => e.innerText).join('\n'));

  await page.goto(server + '/?folder=' + encodeURIComponent(workspace)); await page.waitForSelector('.monaco-workbench', { timeout: 90000 }); await page.addStyleTag({ content: CSS }); await sleep(5000);
  for (const st of S.steps) {
    if (st.cue) { cue = st.cue; continue; }
    if (st.open) {
      await page.keyboard.press('Control+P'); await sleep(500); await page.keyboard.type(st.open, { delay: 15 }); await sleep(900); await page.keyboard.press('Enter');
      await page.waitForSelector('.monaco-editor .view-lines', { timeout: 30000 }); await sleep(st.settle ? st.settle * 1000 : 2500); await page.click('.monaco-editor .view-lines'); await sleep(300); await shot(0.4);
    } else if (st.type !== undefined) {
      const per = st.per || 2, cps = st.cps || 45, text = st.type;
      if (st.by === 'line') {                              // a whole line at a time, the way quick explainers show code: `each` seconds a line
        const lines = text.split('\n');
        for (let k = 0; k < lines.length; k++) { if (lines[k]) await page.keyboard.insertText(lines[k]); if (k < lines.length - 1) await page.keyboard.press('Enter'); await sleep(60); if (lines[k]) await shot(st.each || 0.4); }
        if (st.hold) hold(st.hold); continue;
      }
      for (let i = 0; i < text.length;) {
        let j = Math.min(text.length, i + per); if (text[i] === '\n') j = i + 1; else { const nl = text.indexOf('\n', i); if (nl >= 0 && nl < j) j = nl; }      // a line break is its own beat
        const chunk = text.slice(i, j);
        if (chunk === '\n') await page.keyboard.press('Enter'); else await page.keyboard.insertText(chunk);
        await sleep(25); await shot(chunk === '\n' ? 2.2 / cps : chunk.length / cps); i = j;
      }
    } else if (st.suggest) {
      await page.keyboard.press('Control+Space'); await page.waitForSelector('.suggest-widget.visible', { timeout: 15000 }).catch(() => {}); await sleep(700); await shot(st.hold || 1.4); await page.keyboard.press('Escape'); await sleep(150); await shot(0.1); continue;
    } else if (st.hover) {
      const el = page.locator('.monaco-editor .view-line span', { hasText: st.hover }).last(); await el.hover(); await page.waitForSelector('.monaco-hover:not(.hidden)', { timeout: 15000 }).catch(() => {}); await sleep(900); await shot(st.hold || 1.6);
      await page.mouse.move(W - 40, H - 200); await sleep(500); await shot(0.1); continue;
    } else if (st.terminal !== undefined) {
      if (!(await page.locator('.xterm').count())) { await page.keyboard.press('Control+`'); await page.waitForSelector('.xterm', { timeout: 30000 }); await sleep(2500); await shot(0.5); }
      const cps = st.cps || 30;
      if (st.port && await require('net').createConnection({ port: st.port, host: '127.0.0.1' }).once('error', () => {}).once('connect', function () { this.destroy(); }) && await new Promise((r) => { const c = require('net').createConnection({ port: st.port, host: '127.0.0.1' }); c.once('connect', () => { c.destroy(); r(true); }); c.once('error', () => r(false)); })) throw new Error('port ' + st.port + ' is already in use: stop whatever is listening there and film again');
      for (const ch of st.terminal) { await page.keyboard.type(ch); await sleep(30); await shot(1 / cps); }
      hold(st.before === undefined ? 0.35 : st.before); await page.keyboard.press('Enter');
      const t0 = Date.now(); let last = await termText(), at = t0;
      for (;;) {                                                     // film the output as it arrives, each picture shown for as long as it really stayed on screen
        await sleep(40); const now = await termText();
        if (now !== last) { hold((Date.now() - at) / 1000 * (st.speed ? 1 / st.speed : 1)); await shot(0.02); last = now; at = Date.now(); }
        if (st.until ? now.includes(st.until) : Date.now() - t0 > (st.wait || 1) * 1000) break;
        if (Date.now() - t0 > (st.timeout || 30) * 1000) throw new Error('the terminal never showed "' + st.until + '"');
      }
    } else if (st.split) { await page.keyboard.press('Control+Shift+5'); await sleep(2500); await shot(0.4); }
    else if (st.keys) { await page.keyboard.press(st.keys); await sleep(st.settle ? st.settle * 1000 : 400); await shot(0.2); }
    if (st.hold) hold(st.hold);
  }
  const problems = await page.locator('.statusbar-item[id="status.problems"]').innerText().catch(() => '');
  // leave nothing running: a server started in a terminal would still hold its port at the next filming
  await page.keyboard.press('F1'); await sleep(500); await page.keyboard.type('Terminal: Kill All Terminals', { delay: 10 }); await sleep(700); await page.keyboard.press('Enter'); await sleep(1500);
  fs.writeFileSync(path.join(out, 'timeline.json'), JSON.stringify({ size: [W * scale, H * scale], frames: T, problems: problems.replace(/\s+/g, ' ').trim() }, null, 0));
  const by = {}; T.forEach((f) => { by[f.cue] = (by[f.cue] || 0) + f.dur; });
  console.log(n + ' frames, ' + T.reduce((s, f) => s + f.dur, 0).toFixed(1) + ' s as filmed; editor problems at the end: "' + problems.replace(/\s+/g, ' ').trim() + '"');
  console.log(Object.entries(by).map(([k, v]) => k + ' ' + v.toFixed(1) + ' s').join(' · '));
  await browser.close();
})().catch((e) => { console.error('session failed: ' + e.message.split('\n')[0]); process.exit(1); });
