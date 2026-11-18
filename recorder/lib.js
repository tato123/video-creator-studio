/* Shared by the recorder window, the teleprompter window and the tests: pace arithmetic and the measurement of a take.
   Nothing in here touches the page. build.py pastes this file into recorder.html in place of the LIB marker. */
const LIB = (() => {
  // totals over the script: words, syllables and marked pauses (the last phrase of a line never carries a pause)
  function totals(lines) {
    const t = { lines: lines.length, words: 0, syl: 0, short: 0, long: 0 };
    lines.forEach((p) => p.phr.forEach((ph, i) => {
      if (i < p.phr.length - 1) { t.short += ph.p === 1; t.long += ph.p === 2; }
      ph.w.forEach((w) => { t.words++; t.syl += Math.max(1, w[1]); });
    }));
    return t;
  }

  // seconds per syllable so that the whole script, read with its marked pauses, averages pace.wpm
  function sylDur(tot, pace) {
    const held = pace.marks ? tot.short * pace.short + tot.long * pace.long : 0;
    return Math.max(0.11, Math.min(0.5, (60 * tot.words / pace.wpm - held) / Math.max(1, tot.syl)));
  }

  // when each word and each pause of one line falls, in seconds from its first word, at d seconds a syllable
  function schedule(phr, d, pace) {
    const words = [], pauses = []; let t = 0, syl = 0;
    phr.forEach((ph, pi) => {
      ph.w.forEach((w) => { const n = Math.max(1, w[1]); words.push({ t0: t, t1: t + n * d, ph: pi, syl0: syl, syl1: syl + n }); t += n * d; syl += n; });
      if (ph.p && pi < phr.length - 1) {
        const len = pace.marks ? (ph.p === 2 ? pace.long : pace.short) : 0;
        pauses.push({ t0: t, t1: t + len, ph: pi, kind: ph.p, after: words.length - 1, syl }); t += len;
      }
    });
    return { words, pauses, dur: t, syl, wpm: t > 0 ? words.length / t * 60 : 0 };
  }

  // a guide voice's word and pause times (made by the studio app), in the shape schedule() gives, so the teleprompter can
  // follow either. A word stays lit until the next one begins, unless a marked pause sits between them.
  function guideSchedule(phr, g) {
    const words = [], pauses = []; let k = 0, z = 0;
    phr.forEach((ph, pi) => {
      ph.w.forEach(() => { const t = g.words[k++] || [g.duration, g.duration]; words.push({ t0: t[0], t1: t[1], ph: pi }); });
      if (ph.p && pi < phr.length - 1) { const q = g.pauses[z++], end = words[words.length - 1].t1; pauses.push({ t0: q ? q[0] : end, t1: q ? q[1] : end, ph: pi, kind: ph.p, after: words.length - 1, held: !!q }); }
    });
    const held = new Set(pauses.filter((q) => q.held).map((q) => q.after));
    for (let i = 0; i < words.length - 1; i++) if (!held.has(i)) words[i].t1 = words[i + 1].t0;
    return { words, pauses, dur: g.duration, wpm: g.duration > 0 ? words.length / g.duration * 60 : 0 };
  }

  /* Measures a take from its sound alone: pace, which of the marked pauses were held, and the longest stretch without one.
       x    mono samples          sr   sample rate
       seg  {start, end} seconds  from "go" to the key press that saved the take
       phr  the line's phrases    pace {short, long} pause lengths in seconds     d  the pacer's seconds per syllable
     There is no speech recognition here. Pauses are found as dips in level, then paired with the marks by where they fall
     in the line (counted in syllables, with the pauses themselves taken out), so a line read as written is assumed.
     tune.drop   how far under the speech level counts as quiet (dB)
     tune.tail   seconds added back to every pause, for rooms whose ring hides the start of a pause (0 = none)
     The defaults were set against a word-by-word alignment of 33 real takes: see recorder/tests/readout_check.js.        */
  function analyze(x, sr, seg, phr, pace, d, tune) {
    const T = Object.assign({ drop: 22, tail: 0, minPause: 0.12 }, tune || {});
    const hop = Math.round(sr * 0.01), win = Math.round(sr * 0.02), sec = (i) => i * 0.01;
    const a = Math.max(0, Math.floor((seg.start - 0.15) * sr)), b = Math.min(x.length, Math.floor((seg.end - 0.03) * sr));
    const n = Math.floor((b - a - win) / hop); if (!(n > 40)) return null;
    const db = new Float32Array(n);
    for (let i = 0; i < n; i++) { let s = 0; const o = a + i * hop; for (let j = 0; j < win; j++) { const v = x[o + j]; s += v * v; } db[i] = 10 * Math.log10(s / win + 1e-12); }
    const sorted = Float32Array.from(db).sort(), q = (p) => sorted[Math.min(n - 1, Math.floor(p * n))];
    const speech = q(0.9), floor = q(0.05);
    if (speech - floor < 12) return null;                                        // voice and room cannot be told apart
    const thr = Math.max(speech - T.drop, floor + 6);
    const runs = []; let s0 = -1;
    for (let i = 0; i <= n; i++) { const on = i < n && db[i] >= thr; if (on && s0 < 0) s0 = i; else if (!on && s0 >= 0) { runs.push([s0, i]); s0 = -1; } }
    // bridge dips under 60 ms, then drop short blips at either end (the key press, lip noise)
    const m = []; runs.forEach((r) => { if (m.length && sec(r[0] - m[m.length - 1][1]) < 0.06) m[m.length - 1][1] = r[1]; else m.push(r.slice()); });
    while (m.length > 1 && sec(m[0][1] - m[0][0]) < 0.12 && sec(m[1][0] - m[0][1]) > 0.25) m.shift();
    while (m.length > 1 && sec(m[m.length - 1][1] - m[m.length - 1][0]) < 0.12 && sec(m[m.length - 1][0] - m[m.length - 2][1]) > 0.25) m.pop();
    if (!m.length) return null;
    const t0 = sec(m[0][0]), t1 = sec(m[m.length - 1][1]) - T.tail, dur = t1 - t0; if (dur < 0.4) return null;
    const gaps = [];
    for (let i = 1; i < m.length; i++) { const g0 = sec(m[i - 1][1]) - T.tail, g1 = sec(m[i][0]); if (g1 - g0 >= T.minPause) gaps.push({ t: g0 - t0, len: g1 - g0 }); }

    const sch = schedule(phr, 1, { marks: false }), W = sch.words, M = sch.pauses, nSyl = sch.syl;   // positions in syllables
    const quiet = gaps.reduce((s, g) => s + g.len, 0), per = Math.max(0.2, dur - quiet) / nSyl;
    let acc = 0; gaps.forEach((g) => { g.u = (g.t - acc) / per; acc += g.len; });                    // where the gap falls, in syllables spoken so far
    // pair gaps with marks in order; either may stay unpaired
    const pairUp = (pos, tol) => {
      const K = M.length, G = gaps.length, INF = 1e9, C = [], B = [];
      for (let i = 0; i <= K; i++) { C.push(new Float64Array(G + 1).fill(INF)); B.push(new Int8Array(G + 1)); }
      C[0][0] = 0;
      for (let i = 0; i <= K; i++) for (let j = 0; j <= G; j++) {
        const c = C[i][j]; if (c >= INF) continue;
        if (i < K && c + 3 < C[i + 1][j]) { C[i + 1][j] = c + 3; B[i + 1][j] = 1; }                                   // mark with no pause
        if (j < G && c + 2 + 8 * gaps[j].len < C[i][j + 1]) { C[i][j + 1] = c + 2 + 8 * gaps[j].len; B[i][j + 1] = 2; }  // pause at no mark
        if (i < K && j < G) { const dist = Math.abs(pos[j] - M[i].syl); if (dist <= tol && c + dist < C[i + 1][j + 1]) { C[i + 1][j + 1] = c + dist; B[i + 1][j + 1] = 3; } }
      }
      const pair = new Array(K).fill(-1); let i = K, j = G;
      while (i > 0 || j > 0) { const bk = B[i][j]; if (bk === 3) { pair[i - 1] = j - 1; i--; j--; } else if (bk === 1) i--; else j--; }
      return pair;
    };
    const tol = Math.max(3, nSyl * 0.14);
    let pair = pairUp(gaps.map((g) => g.u), tol);
    // second pass: the pairs found are fixed points; positions between them are stretched to fit, which absorbs an uneven pace
    const anchors = [[0, 0]]; pair.forEach((j, k) => { if (j >= 0) anchors.push([gaps[j].u, M[k].syl]); }); anchors.push([Math.max(nSyl, gaps.length ? gaps[gaps.length - 1].u + 0.01 : nSyl), nSyl]);
    anchors.sort((p, r) => p[0] - r[0]);
    const warp = (u) => { for (let k = 1; k < anchors.length; k++) if (u <= anchors[k][0] || k === anchors.length - 1) { const [u0, s0b] = anchors[k - 1], [u1, s1] = anchors[k]; return u1 > u0 ? s0b + (u - u0) / (u1 - u0) * (s1 - s0b) : s1; } return u; };
    const pos = gaps.map((g) => warp(g.u));
    pair = pairUp(pos, Math.max(2.5, nSyl * 0.08));

    const r2 = (v) => Math.round(v * 100) / 100, used = new Set(pair.filter((j) => j >= 0));
    const marks = M.map((mk, k) => {
      const g = pair[k] >= 0 ? gaps[pair[k]] : null, len = g ? g.len : 0, want = mk.kind === 2 ? pace.long : pace.short;
      return { after: mk.after, kind: mk.kind, len: r2(len), want, status: len >= want * 0.72 ? 'held' : len >= T.minPause ? 'short' : 'skipped' };
    });
    // longest run of words with no pause of 0.15 s or more: paired pauses sit at their mark, the rest at the nearest word end
    const cuts = [];
    pair.forEach((j, k) => { if (j >= 0 && gaps[j].len >= 0.15) cuts.push(M[k].after); });
    gaps.forEach((g, j) => { if (!used.has(j) && g.len >= 0.15) { let best = 0; W.forEach((w, i) => { if (Math.abs(w.syl1 - pos[j]) < Math.abs(W[best].syl1 - pos[j])) best = i; }); if (best < W.length - 1) cuts.push(best); } });
    cuts.sort((p, r) => p - r);
    let from = 0, run = { words: 0, from: 0, to: 0 };
    cuts.concat([W.length - 1]).forEach((c) => { if (c - from + 1 > run.words) run = { words: c - from + 1, from, to: c }; from = c + 1; });
    const count = (s) => marks.filter((k) => k.status === s).length;
    return { v: 1, wpm: Math.round(W.length / dur * 60), dur: r2(dur), target: Math.round(schedule(phr, d, Object.assign({ marks: true }, pace)).wpm),
      pacer: r2(schedule(phr, d, Object.assign({ marks: true }, pace)).dur), n: marks.length, held: count('held'), short: count('short'), skipped: count('skipped'),
      extra: gaps.filter((g, j) => !used.has(j) && g.len >= 0.3).length, marks, run, level: { speech: Math.round(speech), floor: Math.round(floor) } };
  }

  return { totals, sylDur, schedule, guideSchedule, analyze };
})();
if (typeof module !== 'undefined') module.exports = LIB;
