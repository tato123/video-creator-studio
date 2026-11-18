// End to end: starts the studio server with an empty project list and drives the built interface in headless Chromium.
//   node tests/app.e2e.js            (after `make app`; `make test-app` does both)
// Covers: projects page (create, add, remove), script and delivery editors, pace, recording through the app with a simulated
// camera and microphone, running a tool with a live log, and playing a result.
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const path = require('path'), fs = require('fs'), os = require('os');
const ROOT = path.join(__dirname, '..'), PORT = 4700 + Math.floor(Math.random() * 200), URL = 'http://localhost:' + PORT;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = [];
const check = (name, ok, extra) => { console.log((ok ? 'PASS ' : 'FAIL ') + name + (extra ? '  ' + extra : '')); if (!ok) fail.push(name); };

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'studio-app-')), shots = path.join(tmp, 'shots'); fs.mkdirSync(shots);
  const env = Object.assign({}, process.env, { STUDIO_REGISTRY: path.join(tmp, 'projects.json') }); ['STUDIO_PROJECT', 'STUDIO_TAKES', 'STUDIO_OUT', 'STUDIO_WORK'].forEach((k) => delete env[k]);
  const server = spawn(process.env.PYTHON || 'python3', [path.join(ROOT, 'studio'), 'app', '--port', String(PORT), '--no-open'], { env, stdio: 'pipe' });
  let serverLog = ''; server.stdout.on('data', (b) => { serverLog += b; }); server.stderr.on('data', (b) => { serverLog += b; });
  for (let i = 0; i < 50 && !serverLog.includes('running at'); i++) await sleep(100);
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } }), page = await ctx.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('dialog', (dlg) => dlg.accept());
  const shot = (n) => page.screenshot({ path: path.join(shots, n + '.png') });
  const get = async (u) => (await fetch(URL + u)).json();
  try {
    // ---- projects page
    await page.goto(URL + '/'); await page.waitForSelector('.empty');
    check('an empty list explains what a project is', (await page.textContent('.empty')).includes('It can live anywhere'));
    await page.click('text=New project'); await page.fill('input[placeholder="My next video"]', 'My Test Video');
    await page.fill('.pathRow input', tmp); await page.click('.pathRow button'); await page.waitForFunction((t) => document.querySelector('.dialogFoot .path').textContent.includes(t + '/my-test-video'), tmp);
    check('the dialog lists folders from this machine and shows where the project will go', (await page.textContent('.browser')).includes('shots'), await page.textContent('.dialogFoot .path'));
    await page.click('text=Create project'); await page.waitForURL('**/p/my-test-video');
    const proj = path.join(tmp, 'my-test-video');
    check('the project folder was created on disk with a starter script', fs.existsSync(path.join(proj, 'studio.project.json')) && fs.existsSync(path.join(proj, 'script.md')));
    await page.waitForSelector('.stepRow'); await shot('overview');
    check('overview lists the six steps', (await page.locator('.stepRow').count()) === 6);

    // ---- script
    await page.click('.tabs >> text=Script'); await page.waitForSelector('textarea.tall');
    const before = (await get('/api/p/my-test-video')).totals.lines;
    await page.fill('textarea.tall', '## B1 Opening\nIf you watch it work, there is a rhythm to it. It runs a command, then stops.\n\nA second line, short and plain.\n\n## B2 Close\nThat is the whole idea.\n');
    await page.click('text=Save script'); await page.waitForFunction(() => document.body.textContent.includes('Saved.'));
    const after = await get('/api/p/my-test-video');
    check('saving the script writes script.md and re-reads the lines', fs.readFileSync(path.join(proj, 'script.md'), 'utf8').includes('whole idea') && after.totals.lines === 3 && after.data.beats.length === 2, before + ' -> ' + after.totals.lines + ' lines');

    // ---- delivery marks
    await page.click('.tabs >> text=Delivery'); await page.waitForSelector('.mark2');
    const first = page.locator('.mark2').first().locator('textarea');
    check('lines without marks start from a draft made from punctuation', (await first.inputValue()).split('\n').length >= 3 && (await first.inputValue()).includes(' /'), JSON.stringify(await first.inputValue()));
    await first.fill('If you watch it **work**, /\nthere is a **rhythm** to it. //\nIt runs a command, /\nthen stops.');
    await page.evaluate(() => window.dispatchEvent(new Event('focus'))); await sleep(600);
    check('unsaved marks survive the page re-reading its data', (await first.inputValue()).includes('**rhythm**'));
    check('the preview shows bold words and pause bars like the teleprompter', (await page.locator('.mark2').first().locator('.prompt .st').count()) === 2 && (await page.locator('.mark2').first().locator('.prompt .pz').count()) === 3);
    await first.fill('If you watch it **work**, /\nthere is a rhythm to it.');
    check('changing the words is refused, with the first difference named', (await page.locator('.mark2').first().locator('.alert').textContent()).includes('Word 12') && await page.locator('.bar2 .btn.primary').isDisabled(), await page.locator('.mark2').first().locator('.alert').textContent());
    await first.fill('If you watch it **work**, /\nthere is a **rhythm** to it. //\nIt runs a command, /\nthen stops.');
    await page.click('text=Save marks'); await page.waitForFunction(() => document.body.textContent.includes('Saved.')); await shot('delivery');
    const dl = fs.readFileSync(path.join(proj, 'delivery.md'), 'utf8');
    check('saving writes delivery.md in the studio\'s format', dl.includes('## b01-p1\nIf you watch it **work**, /\nthere is a **rhythm** to it. //') && (await get('/api/p/my-test-video')).drafted.length === 0);

    // ---- pace, then record through the app
    await page.click('.tabs >> text=Record'); await page.waitForSelector('.hero');
    await page.fill('.fields input[type=number] >> nth=0', '160'); await page.evaluate(() => window.dispatchEvent(new Event('focus'))); await sleep(600);
    check('an unsaved pace survives too', await page.inputValue('.fields input[type=number] >> nth=0') === '160');
    await page.click('text=Save pace'); await page.waitForFunction(() => document.body.textContent.includes('Saved.'));
    check('the pace is saved in the project file', JSON.parse(fs.readFileSync(path.join(proj, 'studio.project.json'), 'utf8')).pace.wpm === 160);
    const rec = await ctx.newPage(); rec.on('pageerror', (e) => errors.push('recorder: ' + e.message));
    await rec.goto(URL + (await page.getAttribute('a.big', 'href')));
    await rec.waitForFunction(() => window.__rec && window.__rec.takesDir);
    check('the recorder served by the app needs no folder and uses the project\'s pace', (await rec.textContent('#folderState')).includes(path.join(proj, 'takes')) && await rec.evaluate(() => window.__rec.pace.wpm) === 160 && await rec.isHidden('#btnFolder'), await rec.textContent('#folderState'));
    await rec.click('#btnCam'); await rec.waitForFunction(() => window.__rec.stream);
    await rec.keyboard.press('Space'); await rec.waitForFunction(() => window.__rec.phase === 'recording', null, { timeout: 12000 });
    await sleep(3200); await rec.keyboard.press('Space'); await rec.waitForFunction(() => window.__rec.phase === 'idle' && window.__rec.takes.length === 1, null, { timeout: 12000 });
    await rec.waitForFunction(() => window.__rec.takes[0].stats, null, { timeout: 15000 }).catch(() => {});
    await sleep(500);
    const takeFile = path.join(proj, 'takes', 'b01-p1-t1.webm'), log = JSON.parse(fs.readFileSync(path.join(proj, 'takes', 'takes.json'), 'utf8'));
    check('the take and the takes log were saved into the project by the server', fs.existsSync(takeFile) && fs.statSync(takeFile).size > 20000 && log.takes.length === 1 && log.version === 3, fs.existsSync(takeFile) ? fs.statSync(takeFile).size + ' bytes' : 'no file');
    check('the take was measured', !!log.takes[0].stats, log.takes[0].stats ? log.takes[0].stats.wpm + ' wpm' : '');
    await rec.close(); await page.bringToFront(); await page.click('text=Refresh');
    await page.waitForFunction(() => document.querySelector('.hero h2').textContent.startsWith('1 of 3'));
    check('the Record tab shows the new take with its pace', /\d+\s*\/ \d+ wpm/.test(await page.locator('table.lines tbody tr').first().textContent()), (await page.locator('table.lines tbody tr').first().textContent()).slice(-40)); await shot('record');

    // ---- run a tool and follow its log
    await page.click('.tabs >> text=Edit'); await page.waitForSelector('[data-step=analyze]');
    await page.click('[data-step=analyze] button'); await page.waitForSelector('.job .chip.good', { timeout: 60000 }); await page.waitForSelector('[data-step=analyze] .mark.done', { timeout: 10000 }).catch(() => {});
    check('running a step shows its log and marks it done', fs.existsSync(path.join(proj, 'edit', 'analysis.json')) && (await page.textContent('.log')).includes('$ studio analyze') && (await page.locator('[data-step=analyze] .mark.done').count()) === 1, (await page.textContent('.log')).split('\n').slice(-1)[0]); await shot('edit');
    await page.click('[data-step=cut] button'); await page.waitForSelector('.job .chip.bad', { timeout: 60000 });
    check('a step that cannot run yet fails in the open, with the tool\'s own message', (await page.textContent('.log')).length > 20, (await page.textContent('.log')).split('\n').slice(-1)[0].slice(0, 90));

    // ---- results
    fs.mkdirSync(path.join(proj, 'out'), { recursive: true });
    spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=2:s=640x360:r=30', '-f', 'lavfi', '-i', 'sine=d=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', path.join(proj, 'out', 'cut-1.mp4')]);
    await page.click('.tabs >> text=Results'); await page.waitForSelector('video');
    await page.waitForFunction(() => document.querySelector('video').readyState >= 1, null, { timeout: 15000 }).catch(() => {});
    check('a finished video plays from the project\'s out folder', Math.abs(await page.evaluate(() => document.querySelector('video').duration) - 2) < 0.2, 'duration ' + await page.evaluate(() => document.querySelector('video').duration)); await shot('results');

    // ---- back on the projects page: add an existing folder, remove one
    await page.click('text=Projects'); await page.waitForSelector('.card');
    check('the card shows progress', (await page.textContent('.card')).includes('1 of 3 lines recorded') && (await page.textContent('.card')).includes('1 video'));
    await page.click('text=Add existing folder'); await page.fill('.pathRow input', path.join(ROOT, 'projects', 'code-mode')); await page.click('.pathRow button');
    await page.waitForSelector('.dialog .note'); await page.click('text=Add this folder'); await page.waitForURL('**/p/code-mode'); await page.waitForSelector('.stepRow');
    check('an existing project folder can be added and opens', (await page.textContent('.top .brand')).includes('Code Mode') && (await page.textContent('.steps')).includes('44 lines'));
    await page.click('.tabs >> text=Delivery'); await page.waitForSelector('.mark2'); await shot('delivery-code-mode');
    check('its 44 lines of marks load without a mismatch', (await page.locator('.mark2').count()) === 44 && (await page.locator('.mark2.err').count()) === 0 && await page.locator('.bar2 .btn.primary').isDisabled());
    await page.click('text=Projects'); await page.waitForSelector('.card >> nth=1'); await shot('projects');
    await page.locator('[data-project=my-test-video] >> text=Remove').click(); await page.waitForFunction(() => document.querySelectorAll('.card').length === 1);
    check('removing a project takes it off the list and leaves its folder', fs.existsSync(path.join(proj, 'script.md')) && Object.keys(JSON.parse(fs.readFileSync(env.STUDIO_REGISTRY, 'utf8')).projects).join() === 'code-mode');
    check('no page errors', errors.length === 0, errors.slice(0, 3).join(' | '));
  } catch (e) { check('ran to the end', false, e.message.split('\n')[0]); await shot('failure').catch(() => {}); console.log(serverLog.slice(-600)); }
  await browser.close(); server.kill();
  console.log(fail.length ? '\n' + fail.length + ' FAILED: ' + fail.join('; ') : '\nall passed'); console.log('screenshots in', shots);
  process.exit(fail.length ? 1 : 0);
})();
