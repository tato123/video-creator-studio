import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, count, Piece } from './api';
import type { TabProps } from './Project';
import { GuidePanel, Playing, useGuides } from './Voice';
import { useJob } from './Steps';

/** The spoken script, and the optional plan of how beats are split into lines. */
export function ScriptTab({ d, set }: TabProps) {
  const [text, setText] = useState<string | null>(null);
  const [lines, setLines] = useState<string | null>(null);
  const [saved, setSaved] = useState({ text: '', lines: '' });
  const [msg, setMsg] = useState('');
  useEffect(() => { Promise.all([api.text(d.name, 'script'), api.text(d.name, 'lines')]).then(([a, b]) => { setText(a.text); setLines(b.text); setSaved({ text: a.text, lines: b.text }); }); }, [d.name]);
  if (text === null || lines === null) return <div className="dim">Loading…</div>;
  const dirty = text !== saved.text || lines !== saved.lines;
  const save = async () => {
    setMsg('');
    try {
      let out = d;
      if (lines !== saved.lines) out = await api.saveText(d.name, 'lines', lines);
      if (text !== saved.text) out = await api.saveText(d.name, 'script', text);
      setSaved({ text, lines }); set(out); setMsg('Saved.');
    } catch (e) { setMsg((e as Error).message); }
  };
  return (
    <>
      <div className="bar2">
        <div className="grow dim">{d.data.beats.length} beats · {d.totals.lines} lines · {d.totals.words} words. A line starting with <code>## </code> begins a beat; each paragraph under it is one line to record.</div>
        {msg && <span className="dim">{msg}</span>}
        <button className="btn primary" disabled={!dirty} onClick={save}>Save script</button>
      </div>
      {d.problems.length > 0 && <div className="alert"><ul>{d.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
      <textarea className="editor tall" value={text} onChange={(e) => setText(e.target.value)} spellCheck />
      <details className="adv">
        <summary>Line plan (optional): split beats by sentence, mark voice-over lines</summary>
        <p className="dim">JSON. Without it every paragraph is one on-camera line. Each entry says which paragraph and sentences a line takes (<code>"src": [paragraph, first sentence, after last]</code>) and whether it is <code>"camera"</code> or <code>"vo"</code> under a graphic.</p>
        <textarea className="editor" value={lines} onChange={(e) => setLines(e.target.value)} spellCheck={false} />
      </details>
    </>
  );
}

/** A line as the teleprompter shows it. While its guide plays, the words said so far light up and the pause being held fills. */
function Prompt({ rows, now }: { rows: Row[]; now: Playing | null }) {
  let word = 0, pause = 0;
  return (
    <div className={'prompt' + (now ? ' live' : '')}>
      {rows.map((r, i) => {
        const marked = r.pause > 0 && i < rows.length - 1, z = marked ? pause++ : -1;
        return (
          <div key={i}>
            {r.words.map((w, k) => { const n = word++; return <span key={k} className={(w.st ? 'st' : '') + (now ? (n < now.word || (n === now.word && now.pause >= 0) ? ' said' : n === now.word ? ' now' : '') : '')}>{w.t}</span>; }).flatMap((el, k) => (k ? [' ', el] : [el]))}{' '}
            {marked && <span className={'pz' + (now && now.pause === z ? ' now' : '')}><i />{r.pause === 2 && <i />}</span>}
          </div>
        );
      })}
    </div>
  );
}

/** One line's guide: play it if it exists, or say what making it would use. Guides are made from the saved marks. */
function Listen({ id, line, g, unsaved, bad, making }: { id: string; line: { chars: number; paid: boolean; ready: boolean; duration: number | null }; g: ReturnType<typeof useGuides>; unsaved: boolean; bad: boolean; making: boolean }) {
  const playing = g.now?.line === id, busy = g.busy === id, made = g.last && g.last.line === id ? g.last : null;
  const why = bad ? 'Fix the marks first.' : unsaved ? 'Save the marks first: the guide is made from what is saved.' : making && !line.paid ? 'The missing guides are being made now.' : '';
  return (
    <span className="listen">
      {made && !busy && <span className="dim small">{made.duration.toFixed(1)} s{made.shaped ? Math.abs(made.tempo - 1) >= 0.02 ? ' · the voice reads at ' + made.natural_wpm + ' wpm, played ' + Math.round(Math.abs(made.tempo - 1) * 100) + '% ' + (made.tempo > 1 ? 'faster' : 'slower') : '' : ' · no timing came back, so pauses are as the voice read them'}{made.spent ? ' · ' + count(made.spent) + ' characters used' : ''}</span>}
      <button className={'btn small' + (playing ? ' on' : '')} disabled={(!!why && !playing) || (!!g.busy && !busy)} title={why} onClick={() => (playing ? g.stop() : g.play(id))}>
        {busy ? (line.paid ? 'Preparing…' : 'Asking ElevenLabs…') : playing ? 'Stop' : line.paid ? 'Listen' : 'Make guide · ' + count(line.chars) + ' characters'}
      </button>
    </span>
  );
}

// ---- delivery marks: the same small format the studio reads (see studiolib/script.py)
const rowsOf = (p: Piece) => p.phr.map((ph, i) => {
  let out = '', bold = false;
  ph.w.forEach(([w, , st], k) => {
    const next = ph.w[k + 1]?.[2];
    out += (k ? ' ' : '') + (st && !bold ? '**' : '') + (st && !next ? splitTail(w) : w);
    bold = !!st && !!next;
  });
  return out + (i < p.phr.length - 1 ? ['', ' /', ' //'][ph.p] : '');
}).join('\n');
// "command," in bold is written **command**, : punctuation stays outside the stars
const splitTail = (w: string) => { const m = w.match(/^(.*?)([.,:;!?"')]*)$/)!; return m[1] + '**' + m[2]; };
type Row = { words: { t: string; st: boolean }[]; pause: 0 | 1 | 2 };
const parse = (text: string): Row[] => text.split('\n').map((r) => r.trim()).filter(Boolean).map((r) => {
  const pause = r.endsWith(' //') || r === '//' ? 2 : r.endsWith(' /') || r === '/' ? 1 : 0;
  const body = pause ? r.slice(0, -pause - 1).trim() : r; let bold = false;
  const words = body.split(/\s+/).filter(Boolean).map((tok) => { const n = tok.split('**').length - 1, st = bold || n > 0; if (n % 2) bold = !bold; return { t: tok.split('**').join(''), st }; });
  return { words, pause: pause as 0 | 1 | 2 };
});
const mismatch = (rows: Row[], p: Piece) => {
  const got = rows.flatMap((r) => r.words.map((w) => w.t)), want = p.text.split(/\s+/);
  for (let i = 0; i < Math.max(got.length, want.length); i++) if (got[i] !== want[i]) return 'Word ' + (i + 1) + ': the script says "' + (want[i] ?? '(nothing more)') + '", the marks say "' + (got[i] ?? '(nothing more)') + '".';
  return '';
};

/** How to say each line: phrases, pauses, stressed words, with the teleprompter's view of it beside the text. */
export function DeliveryTab({ d, set, reload }: TabProps) {
  const g = useGuides(d), vs = g.status, voiceOn = !!vs && vs.settings.has_key && !!vs.settings.voice_id, refreshGuides = g.refresh;
  const job = useJob(d.name, d.job, useCallback(() => { reload(); refreshGuides(); }, [reload, refreshGuides]));
  const pieces = useMemo(() => d.data.beats.flatMap((b) => b.pieces.map((p) => ({ p, beat: b }))), [d]);
  const initial = useMemo(() => Object.fromEntries(pieces.map(({ p }) => [p.id, rowsOf(p)])), [pieces]);
  const [text, setText] = useState<Record<string, string>>(initial);
  const [msg, setMsg] = useState('');
  // The page's data is re-read often (a tab opening, the window coming back into view). A line someone is editing keeps
  // their text; only lines they have not touched follow what is on disk.
  const onDisk = useRef(initial), initialKey = JSON.stringify(initial);
  useEffect(() => {
    setText((cur) => { const next = { ...cur }; for (const id in initial) if (cur[id] === undefined || cur[id] === onDisk.current[id]) next[id] = initial[id]; onDisk.current = initial; return next; });
  }, [initialKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const parsed = useMemo(() => Object.fromEntries(pieces.map(({ p }) => { const rows = parse(text[p.id] ?? ''); return [p.id, { rows, error: mismatch(rows, p) }]; })), [pieces, text]);
  const dirty = pieces.some(({ p }) => text[p.id] !== initial[p.id]) || d.drafted.length > 0, errors = pieces.filter(({ p }) => parsed[p.id].error).length;
  const save = async () => {
    const body = ['<!-- How to say each line. One phrase per row; " /" = short pause, " //" = long pause, **bold** = lean on this word.', '     The words must stay exactly as in script.md. -->', '',
      ...pieces.flatMap(({ p }) => ['## ' + p.id, ...(text[p.id] ?? '').split('\n').map((r) => r.trim()).filter(Boolean), ''])].join('\n');
    try { set(await api.saveText(d.name, 'delivery', body)); setMsg('Saved.'); } catch (e) { setMsg((e as Error).message); }
  };
  return (
    <>
      <div className="bar2 sticky">
        <div className="grow dim">One phrase per row. End a row with <code> /</code> for a short pause or <code> //</code> for a long one. Put <code>**stars**</code> round the word to lean on.</div>
        {d.drafted.length > 0 && <span className="chip warn">{d.drafted.length} lines only have a draft from punctuation</span>}
        {msg && <span className="dim">{msg}</span>}
        <button className="btn primary" disabled={!dirty || errors > 0} onClick={save}>{errors ? errors + ' lines do not match the script' : 'Save marks'}</button>
      </div>
      <GuidePanel d={d} g={g} job={job} />
      {d.data.beats.map((b) => (
        <section key={b.id}>
          <h2>Beat {b.n}: {b.title}</h2>
          {b.pieces.map((p) => (
            <div key={p.id} className={'mark2' + (parsed[p.id].error ? ' err' : '')} data-line={p.id}>
              <div className="markHead"><span className="chip">{p.id}</span><span className={'chip' + (p.kind === 'vo' ? ' warn' : '')}>{p.kind === 'vo' ? 'voice over · ' + p.graphic : 'on camera'}</span>{d.drafted.includes(p.id) && <span className="chip">draft</span>}<span className="spacer" />{voiceOn && vs!.lines[p.id] && <Listen id={p.id} line={vs!.lines[p.id]} g={g} unsaved={text[p.id] !== initial[p.id]} bad={!!parsed[p.id].error} making={!!job.busy} />}</div>
              <div className="markCols">
                <textarea className="editor" rows={Math.max(2, (text[p.id] ?? '').split('\n').length)} value={text[p.id] ?? ''} onChange={(e) => setText({ ...text, [p.id]: e.target.value })} spellCheck={false} />
                <Prompt rows={parsed[p.id].rows} now={g.now && g.now.line === p.id ? g.now : null} />
              </div>
              {parsed[p.id].error && <div className="alert small">{parsed[p.id].error}</div>}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}
