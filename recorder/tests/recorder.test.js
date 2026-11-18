// Drives a built recorder in headless Chromium with a simulated camera and microphone.
//   node recorder/tests/recorder.test.js <recorder.html> <script data .json>
// (make test builds both from a scratch project first)
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs'), os = require('os');
const LIB = require(path.join(__dirname, '..', 'lib.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = [];
const check = (name, ok, extra) => { console.log((ok ? 'PASS ' : 'FAIL ') + name + (extra ? '  ' + extra : '')); if (!ok) fail.push(name); };

(async () => {
  const html = path.resolve(process.argv[2]), data = JSON.parse(fs.readFileSync(process.argv[3]));
  const lines = []; data.beats.forEach((b) => b.pieces.forEach((p) => lines.push(p)));
  const pace = Object.assign({ on: true, marks: true }, data.pace), d = LIB.sylDur(LIB.totals(lines), pace), L1 = lines[0];
  const dl = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-test-'));
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const ctx = await browser.newContext({ viewport: { width: 1500, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push('main: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('main console: ' + m.text()); });
  const pending = []; page.on('download', (dn) => pending.push(dn.saveAs(path.join(dl, dn.suggestedFilename()))));
  const S = (expr) => page.evaluate('(() => { const S = window.__rec; return ' + expr + '; })()');
  const phase = (p) => page.waitForFunction((x) => window.__rec.phase === x, p, { timeout: 12000 });

  await page.goto('file://' + html);
  check('title comes from the project', (await page.title()).startsWith(data.title), await page.title());
  check('pace defaults: pacer on, ' + data.pace.wpm + ' wpm, marks on', await S('S.pace.on && S.pace.marks && S.pace.wpm') === data.pace.wpm);
  check('pace line says what the setting means', /This line: [\d.]+ s at \d+ wpm\. Whole script: about \d+:\d\d/.test(await page.textContent('#paceInfo')), await page.textContent('#paceInfo'));
  await page.click('#btnCam');
  await page.waitForFunction(() => window.__rec.stream && document.querySelector('#noCam').hidden, null, { timeout: 10000 });
  const [pop] = await Promise.all([ctx.waitForEvent('page'), page.click('#btnPrompter')]);
  pop.on('pageerror', (e) => errors.push('prompter: ' + e.message));
  await pop.setViewportSize({ width: 1100, height: 620 });
  await pop.waitForFunction(() => document.querySelectorAll('#pText .w').length > 0, null, { timeout: 8000 });

  // ---- delivery marks
  const nWords = L1.phr.reduce((s, ph) => s + ph.w.length, 0), nPz = L1.phr.filter((ph, i) => ph.p && i < L1.phr.length - 1).length, nSt = L1.phr.reduce((s, ph) => s + ph.w.filter((w) => w[2]).length, 0);
  const shape = () => pop.evaluate(() => ({ ph: document.querySelectorAll('#pText .ph').length, w: document.querySelectorAll('#pText .w').length, st: document.querySelectorAll('#pText .w.st').length,
    pz: document.querySelectorAll('#pText .pz').length, long: [...document.querySelectorAll('#pText .pz')].filter((z) => z.children.length === 2).length, bold: +getComputedStyle(document.querySelector('#pText .w.st') || document.body).fontWeight,
    plain: +getComputedStyle(document.querySelector('#pText .w:not(.st)')).fontWeight, text: document.querySelector('#pText').textContent.replace(/\s+/g, ' ').trim(), fits: document.querySelector('#pText').scrollHeight <= document.querySelector('#pBox').clientHeight + 1 }));
  let sh = await shape();
  check('line 1 is laid out phrase by phrase', sh.ph === L1.phr.length && sh.w === nWords, JSON.stringify({ ph: sh.ph, w: sh.w }));
  check('pause bars: one per marked pause, two bars for a long one', sh.pz === nPz && sh.long === L1.phr.filter((ph, i) => ph.p === 2 && i < L1.phr.length - 1).length, sh.pz + ' pauses, ' + sh.long + ' long');
  check('stressed words are bold', nSt === 0 ? sh.st === 0 : sh.st === nSt && sh.bold >= 700 && sh.plain <= 600, sh.st + ' stressed, weight ' + sh.bold + ' vs ' + sh.plain);
  check('the words are the script text, in order', sh.text.replace(/ /g, '') === L1.text.replace(/\s+/g, ''));
  check('the line fits the window', sh.fits);
  await pop.keyboard.press('k'); await sleep(250); sh = await shape();
  check('K turns the marks off (plain paragraph)', sh.ph === 0 && sh.pz === 0 && sh.w === nWords && await S('S.pace.marks') === false);
  await pop.keyboard.press('k'); await sleep(250);
  check('K turns them back on', (await shape()).ph === L1.phr.length);
  await pop.keyboard.press(']'); await sleep(200);
  check('] raises the pace by 5 wpm and the chip shows it', await S('S.pace.wpm') === data.pace.wpm + 5 && (await pop.textContent('#pPace')).includes((data.pace.wpm + 5) + ' wpm'), await pop.textContent('#pPace'));
  await pop.keyboard.press('['); await sleep(200);
  check('[ lowers it again', await S('S.pace.wpm') === data.pace.wpm);
  check('the setting is remembered for this project', (await page.evaluate((n) => localStorage.getItem('vcs-' + n + '-pace'), data.name) || '').includes('"wpm":' + data.pace.wpm));

  // ---- record line 1 and watch the pacer
  await pop.keyboard.press('Space'); await sleep(300);
  if (await S('S.phase') === 'idle') { check('without a folder the first Space only warns', /No project folder/.test(await page.textContent('#banner'))); await pop.keyboard.press('Space'); }
  await phase('recording');
  const sch = LIB.schedule(L1.phr, d, pace);
  const said = () => pop.evaluate(() => ({ said: document.querySelectorAll('#pText .w.said').length, now: document.querySelectorAll('#pText .w.now').length, cur: [...document.querySelectorAll('#pText .ph')].findIndex((e) => e.classList.contains('cur')),
    t: (Date.now() - window.__goAt) / 1000 })).catch(() => null);
  await pop.evaluate(() => { window.__goAt = 0; window.addEventListener('message', (e) => { if (e.data && e.data.goAt) window.__goAt = e.data.goAt; }); });
  await page.evaluate(() => window.__rec && window.dispatchEvent(new Event('focus')));
  const goAt = await S('S.goAt'); await pop.evaluate((g) => { window.__goAt = g; }, goAt);
  await sleep(2600);
  const a1 = await said(), exp1 = sch.words.filter((w) => w.t1 <= a1.t - 0.35).length;
  check('pacer: words said after ' + a1.t.toFixed(1) + ' s match the schedule', Math.abs(a1.said - exp1) <= 1, a1.said + ' said, schedule says ' + exp1);
  check('pacer: the phrase being read is highlighted', a1.cur === (sch.words.find((w) => w.t1 > a1.t - 0.35) || {}).ph || a1.cur >= 0, 'phrase ' + a1.cur);
  await sleep(1800);
  const a2 = await said(), exp2 = sch.words.filter((w) => w.t1 <= a2.t - 0.35).length;
  check('pacer keeps time (' + a2.t.toFixed(1) + ' s)', Math.abs(a2.said - exp2) <= 1 && a2.said > a1.said, a2.said + ' said, schedule says ' + exp2);
  await sleep(1200);
  await pop.keyboard.press('Space'); await phase('idle');
  check('take saved and the recorder moved to line 2', await S('S.takes.length') === 1 && await S('S.li') === 1);
  await page.waitForFunction(() => window.__rec.takes[0].stats || window.__noStats, null, { timeout: 15000 }).catch(() => {});
  const st = await S('S.takes[0].stats || null');
  check('the take was measured from its sound', !!st && st.wpm > 0 && st.dur > 0.4 && st.n === nPz && st.marks.length === nPz && st.held + st.short + st.skipped === nPz, st ? JSON.stringify({ wpm: st.wpm, target: st.target, dur: st.dur, held: st.held, n: st.n, run: st.run.words, level: st.level }) : 'no stats');
  if (st) {
    check('its target is the pacer\'s pace for that line', Math.abs(st.target - Math.round(sch.wpm)) <= 1, st.target + ' vs ' + Math.round(sch.wpm));
    await page.click('.beat'); await sleep(200);
    await page.evaluate(() => { window.__rec.li = 0; }); await page.keyboard.press('ArrowDown'); await page.keyboard.press('ArrowUp'); await sleep(200);
    const ro = await page.evaluate(() => ({ tiles: document.querySelectorAll('.piece.cur .roT > div').length, chips: document.querySelectorAll('.piece.cur .roM span').length, text: (document.querySelector('.piece.cur .ro') || {}).textContent || '' }));
    check('readout under the line: three figures and one chip per marked pause', ro.tiles === 3 && ro.chips === nPz && /Pace/.test(ro.text) && /Pauses held/.test(ro.text) && /Longest run/.test(ro.text), ro.tiles + ' tiles, ' + ro.chips + ' chips');
    const lt = await pop.textContent('#pNext');
    check('the teleprompter shows the last take\'s figures', /Last take: \d+ wpm \(pacer \d+\)/.test(lt), lt.slice(0, 90));
    await page.screenshot({ path: path.join(dl, 'readout.png') });
  }
  await Promise.all(pending);
  const log = JSON.parse(await page.evaluate((n) => localStorage.getItem('vcs-' + n + '-takes'), data.name) || 'null');
  check('the takes log is version 3, carries the project name and the measurement', !!log && log.version === 3 && log.project === data.name && !!(log.takes[0] || {}).stats === !!st);
  check('line ids and file names are unchanged (b01-p1-t1.webm)', log && log.takes[0].id === lines[0].id + '-t1' && /^b\d\d-p\d+-t1\.(webm|mp4)$/.test(log.takes[0].file));
  await pop.screenshot({ path: path.join(dl, 'prompter.png') });
  check('no page errors', errors.length === 0, errors.join(' | '));
  await browser.close();
  console.log(fail.length ? '\n' + fail.length + ' FAILED: ' + fail.join('; ') : '\nall passed'); console.log('screenshots in', dl);
  process.exit(fail.length ? 1 : 0);
})();
