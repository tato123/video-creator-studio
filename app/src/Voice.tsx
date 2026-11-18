import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, count, Detail, Guide, VoiceModel, VoiceOption, VoiceSettings, VoiceStatus, VoiceUsage } from './api';
import { JobPanel, useJob } from './Steps';

const KIND: Record<string, string> = { professional: 'professional clone', cloned: 'instant clone', generated: 'designed voice' };
// shown when the key may not list models: the ones ElevenLabs offers for text to speech at the time of writing
const KNOWN: VoiceModel[] = [['eleven_v4', 'Eleven v4'], ['eleven_multilingual_v2', 'Eleven Multilingual v2'], ['eleven_v3', 'Eleven v3'], ['eleven_turbo_v2_5', 'Eleven Turbo v2.5'], ['eleven_flash_v2_5', 'Eleven Flash v2.5']].map(([model_id, name]) => ({ model_id, name, cost: 1 }));
const PREFER = ['eleven_v4', 'eleven_multilingual_v2', 'eleven_v3', 'eleven_turbo_v2_5', 'eleven_flash_v2_5'];

/** Guide voice settings: the ElevenLabs key (kept on this computer), and which voice and model read the guides. */
export function VoicePage() {
  const [s, setS] = useState<VoiceSettings | null>(null);
  const [voices, setVoices] = useState<VoiceOption[]>([]);
  const [models, setModels] = useState<VoiceModel[]>(KNOWN);
  const [usage, setUsage] = useState<VoiceUsage | null>(null);
  const [key, setKey] = useState('');
  const [notes, setNotes] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [kept, setKept] = useState(false);

  // a key can be limited to some permissions, so each question is asked on its own and the page works with what it gets
  const ask = useCallback(async () => {
    setBusy(true); const said: string[] = [];
    await Promise.all([
      api.voices().then(setVoices, (e) => { setVoices([]); said.push('Your voices could not be listed (' + e.message + '). You can still paste a voice ID below.'); }),
      api.models().then((m) => setModels(m.length ? m : KNOWN), () => setModels(KNOWN)),
      api.usage().then(setUsage, () => setUsage(null)),
    ]);
    setNotes(said); setBusy(false);
  }, []);
  useEffect(() => { document.title = 'Guide voice · Video Creator Studio'; api.voice().then((x) => { setS(x); if (x.has_key) ask(); }, (e) => setError(e.message)); }, [ask]);

  // what was last asked for, ahead of the server's answer: a choice made right after another must see the first one
  const want = useRef<Partial<VoiceSettings>>({});
  const save = async (patch: Parameters<typeof api.saveVoice>[0]) => { setError(''); Object.assign(want.current, patch); try { const x = await api.saveVoice(patch); setS(x); if (!('api_key' in patch) && !patch.forget_key) setKept(true); return x; } catch (e) { setError((e as Error).message); return null; } };
  const saveKey = async () => { const x = await save({ api_key: key }); setKey(''); if (x?.has_key) ask(); };
  const pickVoice = (id: string) => {
    const v = voices.find((x) => x.voice_id === id), patch: Parameters<typeof api.saveVoice>[0] = { voice_id: id, voice_name: v?.name || id };
    // a professional clone sounds like you only on the models it was fine-tuned for: move to one of those
    if (v && v.tuned.length && s && !v.tuned.includes(want.current.model_id ?? s.model_id)) patch.model_id = PREFER.find((m) => v.tuned.includes(m)) || v.tuned[0];
    save(patch);
  };
  if (!s) return <div className="page"><header className="top"><Link className="back" to="/">&larr; Projects</Link></header><main className="wrap">{error ? <div className="alert">{error}</div> : <span className="dim">Loading…</span>}</main></div>;

  const voice = voices.find((v) => v.voice_id === s.voice_id), mine = voices.filter((v) => KIND[v.category]), stock = voices.filter((v) => !KIND[v.category]);
  const model = models.find((m) => m.model_id === s.model_id), listed = models.some((m) => m.model_id === s.model_id);
  const untuned = voice && voice.category === 'professional' && !voice.tuned.includes(s.model_id);
  return (
    <div className="page">
      <header className="top"><Link className="back" to="/">&larr; Projects</Link><div className="brand">Guide voice</div></header>
      <main className="wrap narrow">
        <p className="dim lead">A guide is a line of your script read aloud the way its delivery marks ask: the marked pauses held, the bold words leaned on, at the pacer's pace. Listen before you record. The voice comes from ElevenLabs, so it can be your own voice clone.</p>
        {error && <div className="alert">{error}</div>}

        <div className="panel" data-panel="key">
          <div className="bar2"><h3 className="grow">ElevenLabs API key</h3>
            <span className={'chip ' + (s.has_key ? 'good' : 'warn')}>{s.key_from_env ? 'from ELEVENLABS_API_KEY' : s.has_key ? 'saved on this computer' : 'none yet'}</span></div>
          <div className="fields">
            <label className="grow">{s.has_key ? 'Replace the key' : 'Paste your key'}
              <input type="password" autoComplete="off" spellCheck={false} value={key} placeholder="sk_…" onChange={(e) => setKey(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && key.trim()) saveKey(); }} /></label>
            <button className="btn primary" disabled={!key.trim()} onClick={saveKey}>Save key</button>
            {s.has_key && !s.key_from_env && <button className="btn" onClick={async () => { await save({ forget_key: true }); setVoices([]); setUsage(null); setNotes([]); }}>Forget key</button>}
          </div>
          <p className="dim small">Make one at elevenlabs.io under Developers, API keys. Text to Speech access is what guides need; read access to Voices and User lets this page list your voices and show your credits. The key is kept in <span className="path inline">{s.file}</span>, readable only by your account on this computer. It is sent to ElevenLabs and nowhere else, and this page never shows it again.</p>
        </div>

        <div className="panel" data-panel="voice">
          <div className="bar2"><h3 className="grow">Voice and model</h3>{kept && <span className="chip good">saved</span>}{s.has_key && <button className="btn" disabled={busy} onClick={ask}>{busy ? 'Asking…' : 'Refresh'}</button>}</div>
          {notes.map((n) => <div key={n} className="note">{n}</div>)}
          <div className="fields">
            <label className="grow">Voice
              <select value={voice ? s.voice_id : ''} onChange={(e) => pickVoice(e.target.value)} disabled={!voices.length}>
                <option value="" disabled>{voices.length ? (s.voice_id ? s.voice_name || s.voice_id : 'Choose a voice') : s.has_key ? 'No voices listed' : 'Add a key first'}</option>
                {mine.length > 0 && <optgroup label="Your voices">{mine.map((v) => <option key={v.voice_id} value={v.voice_id}>{v.name} · {KIND[v.category]}</option>)}</optgroup>}
                {stock.length > 0 && <optgroup label="ElevenLabs voices">{stock.map((v) => <option key={v.voice_id} value={v.voice_id}>{v.name}</option>)}</optgroup>}
              </select></label>
            <label className="grow">Model
              <select value={s.model_id} onChange={(e) => save({ model_id: e.target.value })}>
                {!listed && <option value={s.model_id}>{s.model_id}</option>}
                {models.map((m) => <option key={m.model_id} value={m.model_id}>{m.name}{voice?.tuned.includes(m.model_id) ? ' · fine-tuned for this voice' : ''}{m.cost !== 1 ? ' · ' + m.cost + ' credits a character' : ''}</option>)}
              </select></label>
          </div>
          {untuned && <div className="note">{voice!.name} is not fine-tuned for {model?.name || s.model_id}{voice!.tuned.length ? '. It is for: ' + voice!.tuned.join(', ') : ' (ElevenLabs lists no finished fine-tune for it yet)'}. On other models it may sound less like you.</div>}
          <p className="dim small keptNote">There is no save button here: each choice is kept the moment you make it, for every project on this computer.</p>
          <details className="adv"><summary>Use a voice by its ID</summary>
            <VoiceId s={s} save={save} /></details>
          <div className="checks">
            <label className="check"><input type="checkbox" checked={s.caps} onChange={(e) => save({ caps: e.target.checked })} />Lean on the bold words <span className="dim">(they are sent in capitals; turn this off if a word gets spelled out or shouted)</span></label>
            <label className="check"><input type="checkbox" checked={s.match_pace} onChange={(e) => save({ match_pace: e.target.checked })} />Match the pacer's pace <span className="dim">(sped up or slowed down by at most a quarter; the pitch stays)</span></label>
          </div>
        </div>

        <div className="panel" data-panel="cost">
          <h3>What it costs</h3>
          {usage && usage.limit ? <p className="usage"><b>{count(usage.used || 0)}</b> of {count(usage.limit)} characters used this period{usage.tier ? ' · ' + usage.tier + ' plan' : ''} · <b>{count(Math.max(0, usage.limit - (usage.used || 0)))}</b> left</p> : s.has_key ? <p className="dim">This key cannot read the account's usage, so the count is not shown here.</p> : null}
          <p className="dim small">Each line is sent once and its answer is kept in the project, so listening again is free, and so is changing a pause length or the pace: those are applied on this computer. A line is sent again only when its words, the voice or the model change, or when different words are made bold while "lean on the bold words" is on. The Delivery tab shows how many characters a line or the whole script would use before anything is sent.</p>
        </div>
      </main>
    </div>
  );
}

function VoiceId({ s, save }: { s: VoiceSettings; save: (p: { voice_id: string; voice_name: string }) => unknown }) {
  const [id, setId] = useState(s.voice_id);
  useEffect(() => setId(s.voice_id), [s.voice_id]);
  return <div className="fields"><label className="grow">Voice ID<input className="mono" value={id} spellCheck={false} onChange={(e) => setId(e.target.value.trim())} /></label><button className="btn" disabled={!id || id === s.voice_id} onClick={() => save({ voice_id: id, voice_name: id })}>Use this voice</button></div>;
}

export type Playing = { line: string; word: number; pause: number };

/** Guide audio for a project's lines: what exists, what the rest would cost, and a player that says which word it is on. */
export function useGuides(d: Detail) {
  const [status, setStatus] = useState<VoiceStatus | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [now, setNow] = useState<Playing | null>(null);
  const [last, setLast] = useState<Guide | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const refresh = useCallback(() => api.voiceStatus(d.name).then(setStatus, () => setStatus(null)), [d.name]);
  useEffect(() => { refresh(); }, [refresh, d]);
  const stop = useCallback(() => { const a = audio.current; audio.current = null; if (a) { a.onended = a.onerror = null; a.pause(); } setNow(null); }, []);
  useEffect(() => stop, [stop]);
  const play = async (line: string) => {
    stop(); setBusy(line); setError('');
    try {
      const g = await api.guide(d.name, line); setLast(g); refresh();
      const a = new Audio(api.guideUrl(d.name, line, g.key)); audio.current = a;
      const tick = () => {
        if (audio.current !== a) return;
        const t = a.currentTime; let word = -1; for (let i = 0; i < g.words.length && t >= g.words[i][0]; i++) word = i;
        const pause = g.pauses.findIndex(([t0, t1]) => t >= t0 && t < t1);
        setNow((old) => (old && old.line === line && old.word === word && old.pause === pause ? old : { line, word, pause }));
        requestAnimationFrame(tick);
      };
      a.onended = stop; a.onerror = () => { stop(); setError('The guide audio could not be played.'); };
      await a.play(); tick();
    } catch (e) { stop(); setError((e as Error).message); } finally { setBusy(''); }
  };
  return { status, refresh, busy, error, now, last, play, stop };
}

/** The Delivery tab's guide voice panel: which voice, how many lines have a guide, what the rest would use, the whole script as one track. */
export function GuidePanel({ d, g, job: j }: { d: Detail; g: ReturnType<typeof useGuides>; job: ReturnType<typeof useJob> }) {
  const st = g.status, { job, error, run, busy, stop } = j;
  if (!st) return null;
  const s = st.settings, lines = Object.values(st.lines), ready = lines.filter((l) => l.ready).length, unpaid = lines.filter((l) => !l.paid);
  if (!s.has_key || !s.voice_id) return (
    <div className="panel guide" data-panel="guide"><div className="bar2"><div className="grow"><h3>Hear how each line should sound</h3>
      <div className="dim">Set up a guide voice and every line gets a Listen button: the line read with its pauses held and its bold words leaned on. It can be your own ElevenLabs voice.</div></div>
      <Link className="btn" to="/voice">Set up a guide voice</Link></div></div>
  );
  const make = () => {
    if (unpaid.length && !window.confirm('Make guides for ' + unpaid.length + (unpaid.length === 1 ? ' line' : ' lines') + '?\n\nThis sends ' + count(st.missing_chars) + ' characters to ElevenLabs, read by ' + (s.voice_name || s.voice_id) + '. Lines that already have a guide are not sent again.')) return;
    g.stop(); run('voice_all');
  };
  return (
    <div className="panel guide" data-panel="guide">
      <div className="bar2">
        <div className="grow"><h3>Guide voice: {s.voice_name || s.voice_id} <span className="dim">· {s.model_id}</span></h3>
          <div className="dim">{ready} of {lines.length} lines have a guide.{unpaid.length ? ' The other ' + unpaid.length + ' would use ' + count(st.missing_chars) + ' characters.' : ' Nothing more to send: pauses and pace are applied on this computer.'}</div></div>
        <Link className="btn" to="/voice">Voice settings</Link>
        <button className="btn" disabled={busy} onClick={make}>{unpaid.length ? 'Make ' + unpaid.length + ' missing ' + (unpaid.length === 1 ? 'guide' : 'guides') + ' · ' + count(st.missing_chars) + ' characters' : st.track ? 'Rebuild the talk track' : 'Build the talk track'}</button>
      </div>
      {st.track && <div className="track"><span className="dim">The whole script, line after line:</span><audio src={api.outUrl(d.name, 'talk-track.wav') + '?t=' + (d.outputs.find((o) => o.name === 'talk-track.wav')?.time ?? 0)} controls preload="none" /></div>}
      {g.error && <div className="alert small">{g.error}</div>}
      <JobPanel job={job && job.step === 'voice_all' ? job : null} error={error} stop={stop} />
    </div>
  );
}
