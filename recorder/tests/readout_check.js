// Compares the recorder's in-browser take measurement (lib.js, from the raw take sound) with the reference from readout_truth.py.
//   node recorder/tests/readout_check.js <script.json from "studio recorder --data"> <truth.json> [drop tail]
const fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');
const LIB = require(path.join(__dirname, '..', 'lib.js'));
const data = JSON.parse(fs.readFileSync(process.argv[2])), truth = JSON.parse(fs.readFileSync(process.argv[3]));
const lines = {}; data.beats.forEach((b) => b.pieces.forEach((p) => { lines[p.id] = p; }));
const all = Object.values(lines), pace = Object.assign({ on: true, marks: true }, data.pace), d = LIB.sylDur(LIB.totals(all), pace);
const status = (len, kind) => { const want = kind === 2 ? pace.long : pace.short; return len >= want * 0.72 ? 'held' : len >= 0.12 ? 'short' : 'skipped'; };
const cache = {};
const audio = (f) => cache[f] || (cache[f] = new Float32Array(spawnSync('ffmpeg', ['-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'], { maxBuffer: 1 << 30 }).stdout.buffer.slice(0)));
function run(tune, verbose) {
  let n = 0, same = 0, binSame = 0, errSum = 0, wpmErr = 0, lines_ = 0, nulls = 0; const conf = {};
  for (const t of truth) {
    const x = audio(t.file), r = LIB.analyze(x, 48000, t.seg, lines[t.id].phr, pace, d, tune);
    if (!r) { nulls++; continue; }
    lines_++; const wpmT = t.words / (t.last - t.first) * 60; wpmErr += Math.abs(r.wpm - wpmT) / wpmT;
    t.marks.forEach((m, k) => {
      const a = status(m.len, m.kind), b = r.marks[k].status; n++; same += a === b; binSame += (a === 'skipped') === (b === 'skipped'); errSum += Math.abs(m.len - r.marks[k].len);
      conf[a + '>' + b] = (conf[a + '>' + b] || 0) + 1;
    });
    if (verbose) console.log(t.id, 'wpm', r.wpm, 'vs', Math.round(wpmT), '| marks', r.marks.map((m, k) => m.len.toFixed(2) + '/' + t.marks[k].len.toFixed(2)).join(' '));
  }
  return { lines: lines_, nulls, marks: n, agree: (same / n * 100).toFixed(1), pauseOrNot: (binSame / n * 100).toFixed(1), meanAbsErr: (errSum / n).toFixed(3), wpmErrPct: (wpmErr / lines_ * 100).toFixed(1), conf };
}
if (process.argv[4]) { console.log(JSON.stringify(run({ drop: +process.argv[4], tail: +process.argv[5] }, true), null, 1)); }
else for (const drop of (process.env.DROPS || '18,20,22,24,26,28').split(',').map(Number)) for (const tail of (process.env.TAILS || '0').split(',').map(Number)) { const r = run(Object.assign({ drop, tail }, JSON.parse(process.env.TUNE || '{}'))); console.log('drop', drop, 'tail', tail.toFixed(2), '| same status', r.agree + '%', '| pause-or-not', r.pauseOrNot + '%', '| mean abs error', r.meanAbsErr, 's | pace error', r.wpmErrPct + '%', r.nulls ? '| no result: ' + r.nulls : '', process.env.CONF ? JSON.stringify(r.conf) : ''); }
