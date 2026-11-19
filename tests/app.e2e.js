// End to end: starts the studio server with an empty project list and drives the built interface in headless Chromium.
//   node tests/app.e2e.js            (after `make app`; `make test-app` does both)
// Covers: projects page (create, add, remove), script and delivery editors, pace, recording through the app with a simulated
// camera and microphone, the guide voice against a stand-in for ElevenLabs (tests/fake_elevenlabs.py), running a tool with a
// live log, and playing a result.
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const path = require('path'), fs = require('fs'), os = require('os');
const ROOT = path.join(__dirname, '..'), PORT = 4700 + Math.floor(Math.random() * 200), URL = 'http://localhost:' + PORT, FAKE = 'http://127.0.0.1:' + (PORT + 300);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = [];
const check = (name, ok, extra) => { console.log((ok ? 'PASS ' : 'FAIL ') + name + (extra ? '  ' + extra : '')); if (!ok) fail.push(name); };

(async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'studio-app-')), shots = path.join(tmp, 'shots'); fs.mkdirSync(shots);
  const env = Object.assign({}, process.env, { STUDIO_REGISTRY: path.join(tmp, 'projects.json'), ELEVENLABS_BASE_URL: FAKE }); ['STUDIO_PROJECT', 'STUDIO_TAKES', 'STUDIO_OUT', 'STUDIO_WORK', 'ELEVENLABS_API_KEY'].forEach((k) => delete env[k]);
  const eleven = spawn(process.env.PYTHON || 'python3', [path.join(ROOT, 'tests', 'fake_elevenlabs.py'), String(PORT + 300)], { stdio: 'pipe' });
  const server = spawn(process.env.PYTHON || 'python3', [path.join(ROOT, 'studio'), 'app', '--port', String(PORT), '--no-open'], { env, stdio: 'pipe' });
  let serverLog = ''; server.stdout.on('data', (b) => { serverLog += b; }); server.stderr.on('data', (b) => { serverLog += b; });
  for (let i = 0; i < 50 && !serverLog.includes('running at'); i++) await sleep(100);
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'] });
  const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } }), page = await ctx.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  page.on('dialog', (dlg) => dlg.accept());
  page.on('response', async (r) => { if (r.status() >= 400 && r.url().includes('/api/')) console.log('     (the server answered ' + r.status() + ' to ' + r.request().method() + ' ' + r.url().replace(URL, '') + ': ' + (await r.text().catch(() => '')).slice(0, 200) + ')'); });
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

    // ---- guide voice: the key, the voice, a line's guide, the teleprompter following it, the whole script
    const sent = async () => (await fetch(FAKE + '/_count')).json(), guideOf = (id) => JSON.parse(fs.readFileSync(path.join(proj, 'work', 'voice', id + '.json'), 'utf8'));
    await page.click('.tabs >> text=Delivery'); await page.waitForSelector('[data-panel=guide]');
    check('without a voice the Delivery tab offers to set one up, and lines have no Listen button', (await page.textContent('[data-panel=guide]')).includes('Set up a guide voice') && (await page.locator('.listen').count()) === 0);
    await page.click('a:has-text("Set up a guide voice")'); await page.waitForSelector('[data-panel=key]');
    check('with no key the page says so and lists no voices', (await page.textContent('[data-panel=key] .chip')) === 'none yet' && await page.locator('[data-panel=voice] select >> nth=0').isDisabled());
    await page.fill('[data-panel=key] input', 'test-key'); await page.click('text=Save key');
    await page.waitForFunction(() => document.querySelectorAll('[data-panel=voice] optgroup option').length >= 2);
    const keyFile = path.join(tmp, 'settings.json');
    check('the key is kept on disk for its owner only and never comes back to the page', JSON.parse(fs.readFileSync(keyFile, 'utf8')).voice.api_key === 'test-key' && (fs.statSync(keyFile).mode & 0o777) === 0o600
      && !JSON.stringify(await get('/api/voice')).includes('test-key') && !(await page.content()).includes('test-key') && await page.inputValue('[data-panel=key] input') === '', (await page.textContent('[data-panel=key] .chip')));
    await page.selectOption('[data-panel=voice] select >> nth=1', 'eleven_flash_v2_5'); await page.waitForFunction(async () => (await (await fetch('/api/voice')).json()).model_id === 'eleven_flash_v2_5');
    await page.selectOption('[data-panel=voice] select >> nth=0', 'pvc123'); await page.waitForFunction(async () => (await (await fetch('/api/voice')).json()).voice_id === 'pvc123');
    const vs = await get('/api/voice'); await page.waitForSelector('[data-panel=voice] .chip.good');
    check('the page says choices are kept as they are made', (await page.textContent('[data-panel=voice] .chip.good')) === 'saved' && (await page.textContent('[data-panel=voice]')).includes('There is no save button'));
    check('choosing a professional voice moves to a model it is fine-tuned for', vs.voice_name === 'My Own Voice' && vs.model_id === 'eleven_multilingual_v2' && (await page.locator('[data-panel=voice] select >> nth=1 >> option:checked').textContent()).includes('fine-tuned for this voice'), vs.model_id);
    check('the account\'s characters used and left are shown', (await page.textContent('[data-panel=cost] .usage')).includes('of 100,000') && (await sent()).tts === 0, await page.textContent('[data-panel=cost] .usage')); await shot('voice');
    await page.goto(URL + '/p/my-test-video/delivery'); await page.waitForSelector('[data-line=b01-p1] .listen button');
    const asSent = 'If you watch it WORK, there is a RHYTHM to it. It runs a command, then stops.';
    check('each line says what its guide would use before anything is sent', (await page.textContent('[data-line=b01-p1] .listen button')) === 'Make guide · ' + asSent.length + ' characters' && (await page.textContent('[data-panel=guide]')).includes('Make 3 missing guides') && (await sent()).tts === 0, await page.textContent('[data-line=b01-p1] .listen button'));
    const firstBox = page.locator('[data-line=b01-p1] textarea'), savedMarks = await firstBox.inputValue();
    await firstBox.fill(savedMarks.replace('**work**', 'work'));
    check('a line with unsaved marks cannot be sent: the guide is made from what is saved', await page.locator('[data-line=b01-p1] .listen button').isDisabled() && (await page.getAttribute('[data-line=b01-p1] .listen button', 'title')).includes('Save the marks first'));
    await firstBox.fill(savedMarks);
    await page.click('[data-line=b01-p1] .listen button'); await page.waitForSelector('[data-line=b01-p1] .prompt.live .now', { timeout: 15000 });
    const g1 = guideOf('b01-p1'), s1 = await sent();
    check('one click sends the line once, with the bold words in capitals, and plays it', s1.tts === 1 && s1.texts[0] === asSent && s1.keys.join() === 'test-key' && g1.words.length === 17 && fs.existsSync(path.join(proj, 'work', 'voice', 'b01-p1.wav')), JSON.stringify(s1.texts));
    check('the marked pauses are exactly as long as the project says', JSON.stringify(g1.pauses.map((z) => [Math.round((z[1] - z[0]) * 100) / 100, z[2]])) === '[[0.25,1],[0.6,2],[0.25,1]]', JSON.stringify(g1.pauses));
    await page.waitForSelector('[data-line=b01-p1] .prompt.live .pz.now', { timeout: 15000 });
    check('the preview follows the voice: said words light up and the pause being held fills', (await page.locator('[data-line=b01-p1] .prompt .said').count()) >= 4 && (await page.textContent('[data-line=b01-p1] .listen button')) === 'Stop'); await shot('delivery-listening');
    await page.click('[data-line=b01-p1] .listen button'); await page.waitForFunction(() => !document.querySelector('.prompt.live'));
    await page.click('[data-line=b01-p1] .listen button'); await page.waitForSelector('[data-line=b01-p1] .prompt.live .now', { timeout: 15000 }); await page.click('[data-line=b01-p1] .listen button');
    check('listening again costs nothing', (await sent()).tts === 1 && (await page.textContent('[data-line=b01-p1] .listen button')) === 'Listen');

    const rec2 = await ctx.newPage(); rec2.on('pageerror', (e) => errors.push('recorder: ' + e.message));
    await rec2.goto(URL + '/recorder/my-test-video'); await rec2.waitForFunction(() => window.__rec && window.__rec.takesDir);
    const [tp] = await Promise.all([ctx.waitForEvent('page'), rec2.click('#btnPrompter')]); tp.on('pageerror', (e) => errors.push('teleprompter: ' + e.message));
    await tp.waitForFunction(() => document.querySelectorAll('#pText .w').length === 17); await rec2.bringToFront();
    await rec2.keyboard.press('ArrowDown'); await rec2.keyboard.press('l'); await rec2.waitForFunction(() => !document.querySelector('#guideNote').hidden);
    await tp.waitForFunction(() => document.querySelector('#pNext').textContent.includes('no guide for this line'));
    check('in the recorder, L never spends: a line without a guide says so, with what it would use and a link to where it is made, and the note stays', (await rec2.textContent('#guideNote')).includes('(31 characters)') && (await rec2.getAttribute('#guideNote a', 'href')) === '/p/my-test-video/delivery' && (await sent()).tts === 1 && (await sleep(3600), await rec2.isVisible('#guideNote')), await rec2.textContent('#guideNote'));
    await rec2.keyboard.press('ArrowUp'); check('the note goes when the line changes', await rec2.isHidden('#guideNote'));
    await rec2.keyboard.press('l'); await rec2.waitForFunction(() => window.__rec.guide, null, { timeout: 15000 });
    await tp.waitForFunction(() => document.querySelector('#pText .w.now') && document.querySelector('#pPace').textContent.includes('guide voice'), null, { timeout: 15000 });
    await tp.waitForFunction(() => document.querySelectorAll('#pText .w.said').length >= 5, null, { timeout: 15000 });
    check('L plays the guide and the teleprompter follows it word by word', await rec2.evaluate(() => window.__rec.guide.sch.words.length) === 17 && (await rec2.textContent('#btnListen')).includes('Stop the guide') && (await sent()).tts === 1, await tp.textContent('#pPace')); await tp.screenshot({ path: path.join(shots, 'teleprompter-guide.png') });
    await rec2.keyboard.press('Space'); await sleep(200);
    check('starting a take stops the guide, so it cannot end up in the recording', await rec2.evaluate(() => window.__rec.guide === null) && (await rec2.textContent('#btnListen')).includes('Hear this line'));
    await tp.close(); await rec2.close(); await page.bringToFront();

    await page.click('[data-panel=guide] >> text=Make 2 missing guides'); await page.waitForSelector('[data-panel=guide] .job .chip.good', { timeout: 60000 });
    await page.waitForSelector('[data-panel=guide] .track audio', { timeout: 10000 });
    const s3 = await sent(), track = path.join(proj, 'out', 'talk-track.wav');
    check('the missing guides are made in one go, without sending the first line again', s3.tts === 3 && !s3.texts.slice(1).includes(asSent) && (await page.textContent('[data-panel=guide]')).includes('3 of 3 lines have a guide') && (await page.textContent('[data-panel=guide] .log')).includes('characters sent to ElevenLabs this run'), (await page.textContent('[data-panel=guide] .log')).split('\n').slice(-2).join(' | '));
    check('the whole script is joined into one talk track', fs.existsSync(track) && fs.statSync(track).size > 400000 && !(await page.textContent('[data-panel=guide] .log')).includes('test-key'), fs.existsSync(track) ? Math.round(fs.statSync(track).size / 88200) + ' s' : 'no file'); await shot('delivery-guides');
    await fetch(URL + '/api/p/my-test-video/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pace: { long_pause: 0.9 } }) });
    await page.reload(); await page.waitForSelector('[data-line=b01-p1] .listen button');
    await page.click('[data-line=b01-p1] .listen button'); await page.waitForSelector('[data-line=b01-p1] .prompt.live .now', { timeout: 15000 }); await page.click('[data-line=b01-p1] .listen button');
    check('a longer pause is applied on this computer, with nothing sent again', Math.abs(guideOf('b01-p1').pauses[1][1] - guideOf('b01-p1').pauses[1][0] - 0.9) < 0.011 && (await sent()).tts === 3, JSON.stringify(guideOf('b01-p1').pauses[1]));

    // ---- run a tool and follow its log
    await page.click('.tabs >> text=Edit'); await page.waitForSelector('[data-step=analyze]');
    await page.click('[data-step=analyze] button'); await page.waitForSelector('.job .chip.good', { timeout: 60000 }); await page.waitForSelector('[data-step=analyze] .mark.done', { timeout: 10000 }).catch(() => {});
    check('running a step shows its log and marks it done', fs.existsSync(path.join(proj, 'edit', 'analysis.json')) && (await page.textContent('.log')).includes('$ studio analyze') && (await page.locator('[data-step=analyze] .mark.done').count()) === 1, (await page.textContent('.log')).split('\n').slice(-1)[0]); await shot('edit');
    await page.click('[data-step=cut] button'); await page.waitForSelector('.job .chip.bad', { timeout: 60000 });
    check('a step that cannot run yet fails in the open, with the tool\'s own message', (await page.textContent('.log')).length > 20, (await page.textContent('.log')).split('\n').slice(-1)[0].slice(0, 90));

    // ---- the words actually said: nothing sent until the button, which names the length; sent once
    spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=4', '-c:a', 'aac', path.join(proj, 'out', 'demo-voice.m4a')]);
    await page.reload(); await page.waitForFunction(() => /Send 0:04 of audio/.test(document.querySelector('[data-panel=words] .bar2 .btn')?.textContent || ''), null, { timeout: 10000 }).catch(() => {});
    check('the Edit tab says which file speech-to-text would hear and how long it is, before anything is sent', (await page.textContent('[data-panel=words] .bar2 .btn')) === 'Send 0:04 of audio' && (await page.textContent('[data-panel=words] .fields')).includes('out/demo-voice.m4a') && (await sent()).stt.length === 0, await page.textContent('[data-panel=words] .bar2 .btn'));
    await page.click('[data-panel=words] .bar2 .btn'); await page.waitForSelector('[data-panel=words] .said', { timeout: 30000 }).catch(() => {});
    const heard = await sent(), wj = path.join(proj, 'edit', 'words.json'), said = fs.existsSync(wj) ? JSON.parse(fs.readFileSync(wj, 'utf8')) : { words: [] };
    check('one click sends the audio once and the words come back with their times', heard.stt.length === 1 && heard.stt[0].magic === 'fLaC' && said.words.length === 8 && said.words[1][0] === 'TypeScript' && said.words[1][1] === 0.75 && (await page.textContent('[data-panel=words] .said')).includes('TypeScript 7.1 is here'), JSON.stringify(said.words.slice(0, 2)));
    check('the log shows the transcript and never the key', (await page.textContent('.job .log')).includes('audio sent to ElevenLabs this run: 0:04') && !(await page.textContent('.job .log')).includes('test-key') && (await page.textContent('[data-panel=words] .bar2 .btn')) === 'Read it again', (await page.textContent('.job .log')).split('\n').slice(-1)[0]); await shot('edit-words');
    await page.click('[data-panel=words] .bar2 .btn'); await page.waitForFunction(() => /none \(already paid for\)/.test(document.querySelector('.job .log')?.textContent || ''), null, { timeout: 30000 }).catch(() => {});
    check('reading it again costs nothing', (await sent()).stt.length === 1);

    // ---- web pages: a voice-over line that points at a page gets a filmed clip; words that are not on the page are reported, not skipped
    const site = require('http').createServer((q, r) => { r.setHeader('content-type', 'text/html'); r.end('<title>Stand-in page</title><div style="position:fixed;bottom:0;background:#222;color:#fff;padding:30px">We use cookies</div><p style="margin:1800px 400px">My rule: when in <b>doubt</b>, break it and see what goes red.</p>'); }).listen(PORT + 400, '127.0.0.1');
    const pageUrl = 'http://127.0.0.1:' + (PORT + 400) + '/post', web = (hl) => fs.writeFileSync(path.join(proj, 'lines.json'), JSON.stringify({ beats: { 1: { title: 'B1', time: '', lines: [{ kind: 'camera', src: [0] }, { kind: 'vo', graphic: 'Browser', frame: 'browser:rule', url: pageUrl, highlight: 'When in doubt, break it', src: [1] }] }, 2: { title: 'B2', time: '', lines: [{ kind: 'vo', graphic: 'Browser', frame: 'browser:gone', url: pageUrl, highlight: hl, src: [0] }] } } }));
    web('words that are not there'); await page.reload(); await page.waitForSelector('[data-step=browser]');
    check('a project with browser lines gets a step to film them, which says how many there are', (await page.textContent('[data-step=browser]')).includes('0 of 2 lines filmed') && (await page.textContent('[data-step=browser]')).includes('Open the pages to sign in'), (await page.textContent('[data-step=browser] .dim')).slice(-60));
    await page.click('[data-step=browser] button >> nth=1'); await page.waitForSelector('.job .chip.bad', { timeout: 90000 }).catch(() => {}); await page.waitForFunction(() => /1 of 2 lines filmed/.test(document.querySelector('[data-step=browser]')?.textContent || ''), null, { timeout: 10000 }).catch(() => {});
    const clipOf = (id) => path.join(proj, 'edit', 'clips', id + '.mp4'), probe = (f) => spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=width,height,nb_read_packets', '-of', 'csv=p=0', f], { encoding: 'utf8' }).stdout.trim();
    const rep1 = JSON.parse(fs.readFileSync(path.join(proj, 'edit', 'browser.json'), 'utf8')).lines;
    check('the page is filmed at 16:9 with the words found whatever their case or markup, and the cookie bar hidden', probe(clipOf('b01-p2')) === '1920,1080,99' && rep1['b01-p2'].said === 'when in doubt, break it' && rep1['b01-p2'].hidden === 1 && rep1['b01-p2'].view[2] > 1200 && rep1['b01-p2'].view[2] < 1400, probe(clipOf('b01-p2')) + ' ' + JSON.stringify(rep1['b01-p2'].view));
    check('words that are not on the page fail the step and are named on it, with no clip made', !fs.existsSync(clipOf('b02-p1')) && (await page.textContent('[data-step=browser]')).includes('b02-p1: the words are not on the page') && (await page.textContent('.job .log')).includes('NOT FILMED'), (await page.textContent('.job .log')).split('\n').slice(-2)[0].slice(0, 100)); await shot('edit-browser');
    web('see what goes red'); await page.click('[data-step=browser] button >> nth=1'); await page.waitForSelector('.job .chip.good', { timeout: 90000 }).catch(() => {}); await page.waitForSelector('[data-step=browser] .mark.done', { timeout: 10000 }).catch(() => {});
    check('once every line is filmed the step is done', (await page.locator('[data-step=browser] .mark.done').count()) === 1 && (await page.textContent('[data-step=browser]')).includes('2 of 2 lines filmed') && probe(clipOf('b02-p1')) === '1920,1080,99', (await page.textContent('[data-step=browser] .dim')).slice(-60));
    fs.unlinkSync(path.join(proj, 'lines.json')); site.close(); await page.reload(); await page.waitForSelector('[data-step=analyze]');

    // ---- results
    fs.mkdirSync(path.join(proj, 'out'), { recursive: true });
    spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=2:s=640x360:r=30', '-f', 'lavfi', '-i', 'sine=d=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', path.join(proj, 'out', 'cut-1.mp4')]);
    await page.click('.tabs >> text=Results'); await page.waitForSelector('video');
    await page.waitForFunction(() => document.querySelector('video').readyState >= 1, null, { timeout: 15000 }).catch(() => {});
    check('the talk track is listed with the results and can be played there', (await page.locator('.out.sound:has-text("talk-track.wav") audio').count()) === 1);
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
  await browser.close(); server.kill(); eleven.kill();
  console.log(fail.length ? '\n' + fail.length + ' FAILED: ' + fail.join('; ') : '\nall passed'); console.log('screenshots in', shots);
  process.exit(fail.length ? 1 : 0);
})();
