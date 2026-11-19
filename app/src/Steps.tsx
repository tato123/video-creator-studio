import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, ago, clock, Detail, Job, size, WordsStatus } from './api';
import type { TabProps } from './Project';

/** Follows one running tool: polls its log until it ends, then tells the page to look at the project again. */
export function useJob(project: string, known: string | null, onEnd: () => void) {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState('');
  const seen = useRef(0);
  const follow = useCallback((id: string) => {
    let stop = false;
    const tick = async () => {
      if (stop) return;
      try {
        const j = await api.job(id, seen.current); seen.current = j.n;
        setJob((old) => ({ ...j, log: old && old.id === j.id ? [...old.log, ...j.log] : j.log }));
        if (j.state === 'running') setTimeout(tick, 700); else onEnd();
      } catch (e) { setError((e as Error).message); }
    };
    tick();
    return () => { stop = true; };
  }, [onEnd]);
  useEffect(() => { if (known && (!job || job.id !== known)) { seen.current = 0; return follow(known); } }, [known]); // eslint-disable-line react-hooks/exhaustive-deps
  const run = async (step: string, args: Record<string, unknown> = {}) => {
    setError('');
    try { const j = await api.run(project, step, args); seen.current = j.n; setJob(j); follow(j.id); } catch (e) { setError((e as Error).message); }
  };
  return { job, error, run, busy: job?.state === 'running', stop: () => job && api.stop(job.id) };
}

export function JobPanel({ job, error, stop }: { job: Job | null; error: string; stop: () => void }) {
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, [job?.log.length]);
  if (!job && !error) return null;
  return (
    <div className="job">
      {error && <div className="alert small">{error}</div>}
      {job && (
        <>
          <div className="jobHead">
            <span className={'chip ' + (job.state === 'running' ? 'run' : job.state === 'done' ? 'good' : 'bad')}>{job.state === 'running' ? 'running' : job.state === 'done' ? 'finished' : job.state === 'stopped' ? 'stopped' : 'failed'}</span>
            <span className="dim">{clock((job.ended || Date.now() / 1000) - job.started)}</span>
            <div className="spacer" />
            {job.state === 'running' && <button className="btn" onClick={stop}>Stop</button>}
          </div>
          <pre ref={box} className="log">{job.log.join('\n') || 'Starting…'}</pre>
        </>
      )}
    </div>
  );
}

/** Pace settings, the recorder, and what each line's chosen take measured. */
export function RecordTab({ d, set, reload }: TabProps) {
  const [pace, setPace] = useState(d.cfg.pace);
  const [msg, setMsg] = useState('');
  const savedPace = JSON.stringify(d.cfg.pace);
  useEffect(() => setPace(JSON.parse(savedPace)), [savedPace]);          // only when the saved pace changes, not on every reload of the page's data
  const dirty = JSON.stringify(pace) !== savedPace;
  const save = async () => { try { set(await api.settings(d.name, { pace })); setMsg('Saved.'); } catch (e) { setMsg((e as Error).message); } };
  const num = (k: keyof typeof pace, step: number) => <input type="number" step={step} value={pace[k]} onChange={(e) => setPace({ ...pace, [k]: +e.target.value })} />;
  const lines = d.data.beats.flatMap((b) => b.pieces), recorded = Object.keys(d.takes.lines).length;
  return (
    <>
      <div className="hero">
        <div className="grow">
          <h2>{recorded} of {lines.length} lines recorded</h2>
          <p className="dim">The recorder opens in its own tab, with a teleprompter window you can put under the camera. Takes are saved straight into <span className="path">{d.paths.takes.path}</span>.</p>
        </div>
        <a className="btn primary big" href={api.recorderUrl(d.name)} target="_blank" rel="noreferrer">Open the recorder</a>
      </div>
      <div className="panel">
        <h3>Pace</h3>
        <div className="fields">
          <label>Words a minute{num('wpm', 5)}</label>
          <label>Short pause, seconds{num('short_pause', 0.05)}</label>
          <label>Long pause, seconds{num('long_pause', 0.05)}</label>
          <div className="grow dim">The pacer reads a line at this pace with its marked pauses held: {(1 / d.syllable).toFixed(1)} syllables a second for this script. The recorder is rebuilt with these numbers each time it opens.</div>
          {msg && <span className="dim">{msg}</span>}
          <button className="btn" disabled={!dirty} onClick={save}>Save pace</button>
        </div>
      </div>
      <div className="bar2"><h3 className="grow">Lines</h3><button className="btn" onClick={() => reload()}>Refresh</button></div>
      <table className="plain lines">
        <thead><tr><th>Line</th><th>Text</th><th>Takes</th><th>Length</th><th>Pace</th><th>Pauses held</th><th>Longest run</th></tr></thead>
        <tbody>
          {lines.map((p) => {
            const t = d.takes.lines[p.id], st = t?.stats, off = st ? (st.wpm - st.target) / st.target : 0;
            return (
              <tr key={p.id} className={t ? '' : 'todo'}>
                <td className="mono">{p.id}</td><td className="clip">{p.text}</td>
                <td>{t ? t.takes : <span className="dim">not recorded</span>}</td><td>{t ? t.length.toFixed(1) + ' s' : ''}</td>
                <td>{st ? <><b className={Math.abs(off) <= 0.08 ? 'c-good' : Math.abs(off) <= 0.2 ? 'c-warn' : 'c-bad'}>{st.wpm}</b> <span className="dim">/ {st.target} wpm</span></> : ''}</td>
                <td>{st && st.n ? st.held + ' of ' + st.n : ''}</td><td>{st ? st.run + ' words' : ''}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="dim">Pace, pauses and runs appear for takes recorded with this version of the recorder; older takes show only their length.</p>
    </>
  );
}

/** The words actually said, with their times, from ElevenLabs speech-to-text. Nothing is sent until the button is pressed, and the button says how much. */
export function WordsPanel({ d, run, busy }: { d: Detail; run: (step: string, args?: Record<string, unknown>) => unknown; busy: boolean }) {
  const [from, setFrom] = useState('');
  const [st, setSt] = useState<WordsStatus | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api.words(d.name, from).then((x) => { setSt(x); setError(''); }, (e) => setError((e as Error).message)); }, [d, from]);
  const files = d.outputs.filter((o) => (o.audio || o.video) && o.name !== 'talk-track.wav');
  const len = st?.seconds != null ? clock(st.seconds) : '';
  const send = () => {
    if (!st?.paid && !window.confirm('Send ' + len + ' of audio to ElevenLabs speech-to-text?\n\n' + st?.source + '\n\nElevenLabs bills this by length of audio. The answer is kept, so the same file is never sent twice.')) return;
    run('words', from ? { from } : {});
  };
  return (
    <div className="panel" data-panel="words">
      <div className="bar2">
        <div className="grow"><h3>The words you actually said</h3>
          <div className="dim">Every word with the moment it is said, heard by ElevenLabs speech-to-text. Captions and graphics that land on a word are timed from this, and it is the record of what you said where you left the script.</div></div>
        {st && !st.has_key ? <Link className="btn" to="/voice">Add an ElevenLabs key</Link>
          : <button className="btn" disabled={busy || !st?.source} onClick={send}>{st?.ready ? 'Read it again' : st?.paid ? 'Use the answer already paid for' : 'Send ' + len + ' of audio'}</button>}
      </div>
      <div className="fields">
        <label>Listen to<select value={from} onChange={(e) => setFrom(e.target.value)}><option value="">the cut, or the newest voice track</option>{files.map((o) => <option key={o.name} value={o.name}>{o.name}</option>)}</select></label>
        <div className="grow dim">{st?.source ? <><span className="path inline">{st.source}</span> · {len}{st.paid && !st.ready ? ' · already paid for' : ''}{st.ready ? ' · ' + st.words + ' words · ' + st.model + ' · ' + ago(st.made) : ''}</> : st?.why}</div>
      </div>
      {error && <div className="alert small">{error}</div>}
      {st?.ready && <pre className="log said">{st.text}</pre>}
    </div>
  );
}

type StepDef = { id: string; title: string; text: string; done: number | null; skip?: boolean; note?: string; free?: boolean; extra?: { id: string; label: string; title: string }; problems?: { id: string; problem: string }[] };

/** The tools that turn takes into a video (edit) and a video into the finished one (finish), with a live log. */
export function StepsTab({ d, reload, set, mode }: TabProps & { mode: 'edit' | 'finish' }) {
  const { job, error, run, busy, stop } = useJob(d.name, d.job, reload);
  const [out, setOut] = useState(mode === 'edit' ? 'cut-1.mp4' : 'cut-2.mp4');
  const [noPunch, setNoPunch] = useState(false);
  const s = d.steps, recorded = Object.keys(d.takes.lines).length;
  const stale = (t: number | null, than: number | null) => (t && than && than > t + 1 ? 'older than what it was made from; run it again' : undefined);
  const steps: StepDef[] = mode === 'edit' ? [
    { id: 'analyze', title: 'Find the speech', text: 'Where each chosen take starts and stops speaking, and how loud it is.', done: s.analyze, note: stale(s.analyze, s.takes_log) },
    { id: 'align', title: 'Line up the words', text: 'Matches every word of the script to the moment it is said.', done: s.align, note: stale(s.align, s.analyze) },
    { id: 'plan', title: 'Write the edit plan', text: 'Where to cut into and out of each take, so pauses between lines come out even.', done: s.plan, note: stale(s.plan, s.align) },
    { id: 'frames', title: 'Render the still frames', text: 'The graphics as stills: thumbnails for the recorder.', done: s.frames, skip: !s.has_frames },
    { id: 'graphics', title: 'Film the animated graphics', text: 'Builds each graphic so its parts appear on the words that name them, then films it.' + (s.clips ? ' ' + s.clips + ' clips so far.' : ''), done: s.graphics, skip: !s.has_graphics, note: stale(s.graphics, s.plan) },
    { id: 'browser', title: 'Film the web pages', text: 'Opens each page a voice-over line points at, finds the highlighted words, and films a 16:9 clip that pushes in on them. ' + s.browser_filmed + ' of ' + s.browser_lines + ' lines filmed. Needs the internet, not your takes.',
      done: s.browser, skip: !s.browser_lines, free: true, problems: s.browser_problems, extra: { id: 'browser_open', label: 'Open the pages to sign in', title: 'Opens the pages in the filming browser so you can sign in to a site (X, for example). Close the window when done; filming then uses the same sign-in.' } },
    { id: 'cut', title: 'Cut the video', text: 'Trims every take, lays the graphics under the voice-over lines and joins it all.', done: s.cut, note: stale(s.cut, s.plan) },
  ] : [
    { id: 'looks', title: 'Colour look', text: 'Writes the colour looks. Look ' + d.cfg.look + ' is applied to the camera lines.', done: s.looks },
    { id: 'sound', title: 'Clean the voice', text: 'Takes the room echo down (strength ' + d.cfg.sound + ') and sets the loudness to -16 LUFS.', done: s.sound, note: stale(s.sound, s.cut) },
    { id: 'final', title: 'Finished cut', text: 'Cuts again with the colour look on the camera lines and the cleaned voice. Graphics are reused as they are.', done: d.outputs.find((o) => o.name === out)?.time ?? null },
  ];
  const args = { out, no_punch: noPunch };
  const blocked = mode === 'edit' ? (recorded === 0 ? 'Record some lines first.' : '') : (!s.cut ? 'Cut the video in the Edit tab first.' : '');
  return (
    <>
      <div className="hero">
        <div className="grow">
          <h2>{mode === 'edit' ? 'From takes to a first cut' : 'Sound and colour'}</h2>
          <p className="dim">{mode === 'edit' ? recorded + ' of ' + d.totals.lines + ' lines recorded. The steps run in order; each can also be run on its own.' : 'Run after the first cut. Nothing here changes the edit itself.'}</p>
          <div className="fields">
            <label>Save as<input value={out} onChange={(e) => setOut(e.target.value)} spellCheck={false} /></label>
            <label className="check"><input type="checkbox" checked={noPunch} onChange={(e) => setNoPunch(e.target.checked)} />No push-ins between takes</label>
            {mode === 'finish' && (
              <>
                <label>Colour look<select value={d.cfg.look} onChange={async (e) => set(await api.settings(d.name, { look: e.target.value }))}>{['A', 'A2', 'A3', 'B'].map((x) => <option key={x}>{x}</option>)}</select></label>
                <label>Echo clean-up<select value={d.cfg.sound} onChange={async (e) => set(await api.settings(d.name, { sound: e.target.value }))}><option value="A">A · lighter</option><option value="B">B · stronger</option></select></label>
              </>
            )}
          </div>
        </div>
        <button className="btn primary big" disabled={busy || !!blocked} title={blocked} onClick={() => run(mode === 'edit' ? 'edit_all' : 'finish_all', args)}>{mode === 'edit' ? 'Run the whole edit' : 'Finish the video'}</button>
      </div>
      {blocked && <div className="note">{blocked}</div>}
      <div className="steps">
        {steps.filter((x) => !x.skip).map((x, i) => (
          <div key={x.id} className="stepRow" data-step={x.id}>
            <i className={'mark ' + (x.note ? 'part' : x.done ? 'done' : 'todo')}>{i + 1}</i>
            <div className="grow"><b>{x.title}</b><div className="dim">{x.text}</div>{x.note && <div className="c-warn">Done {ago(x.done)}, but {x.note}.</div>}{(x.problems || []).map((q) => <div key={q.id} className="c-warn">{q.id}: {q.problem}</div>)}</div>
            <span className="dim when">{x.done && !x.note ? 'done ' + ago(x.done) : ''}</span>
            {x.extra && <button className="btn" disabled={busy} title={x.extra.title} onClick={() => run(x.extra!.id, args)}>{x.extra.label}</button>}
            <button className="btn" disabled={busy || (!x.free && !!blocked)} onClick={() => run(x.id, args)}>{x.done ? 'Run again' : 'Run'}</button>
          </div>
        ))}
      </div>
      {mode === 'edit' && <WordsPanel d={d} run={run} busy={busy} />}
      <JobPanel job={job} error={error} stop={stop} />
    </>
  );
}

/** Finished videos in the project's out folder, playable here. */
export function ResultsTab({ d, reload }: TabProps) {
  const videos = d.outputs.filter((o) => o.video), sounds = d.outputs.filter((o) => o.audio), others = d.outputs.filter((o) => !o.video && !o.audio);
  const [pick, setPick] = useState(videos[0]?.name || '');
  useEffect(() => { if (!videos.some((v) => v.name === pick)) setPick(videos[0]?.name || ''); }, [videos, pick]);
  if (!d.outputs.length) return <div className="empty"><h2>No finished video yet</h2><p>Videos cut in the Edit and Finish tabs appear here, saved in <span className="path">{d.paths.out.path}</span>.</p></div>;
  return (
    <>
      <div className="bar2"><div className="grow path">{d.paths.out.path}</div><button className="btn" onClick={() => api.reveal(d.paths.out.path)}>Show in Finder</button><button className="btn" onClick={() => reload()}>Refresh</button></div>
      <div className="results">
        <div className="player">{pick ? <video key={pick} src={api.outUrl(d.name, pick)} controls preload="metadata" /> : <div className="empty">No finished video yet.</div>}</div>
        <div className="outList">
          {videos.map((o) => (
            <button key={o.name} className={'out' + (o.name === pick ? ' on' : '')} onClick={() => setPick(o.name)}><b>{o.name}</b><span className="dim">{size(o.size)} · {ago(o.time)}</span></button>
          ))}
          {sounds.map((o) => <div key={o.name} className="out sound"><b>{o.name}</b><span className="dim">{size(o.size)} · {ago(o.time)}</span><audio src={api.outUrl(d.name, o.name) + '?t=' + Math.round(o.time)} controls preload="none" /></div>)}
          {others.map((o) => <a key={o.name} className="out" href={api.outUrl(d.name, o.name)} target="_blank" rel="noreferrer"><b>{o.name}</b><span className="dim">{size(o.size)} · image</span></a>)}
        </div>
      </div>
    </>
  );
}
