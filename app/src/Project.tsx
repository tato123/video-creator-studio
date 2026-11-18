import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ago, Detail } from './api';
import { DeliveryTab, ScriptTab } from './Writing';
import { RecordTab, ResultsTab, StepsTab } from './Steps';

const TABS = [['overview', 'Overview'], ['script', 'Script'], ['delivery', 'Delivery'], ['record', 'Record'], ['edit', 'Edit'], ['finish', 'Finish'], ['results', 'Results']] as const;
export type TabProps = { d: Detail; reload: () => Promise<void>; set: (d: Detail) => void };

/** One project: a header, the steps of the workflow as tabs, and the tab's page. */
export function Project() {
  const { name = '', tab = 'overview' } = useParams();
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState('');
  const nav = useNavigate();
  const reload = useCallback(() => api.detail(name).then((x) => { setD(x); setError(''); }, (e) => setError(e.message)), [name]);
  useEffect(() => { reload(); }, [reload, tab]);          // every tab opens on what is on disk now
  useEffect(() => { if (d) document.title = d.title + ' · Video Creator Studio'; }, [d]);
  // takes arrive from the recorder in another tab: look again when this page comes back into view
  useEffect(() => { const f = () => { if (!document.hidden) reload(); }; document.addEventListener('visibilitychange', f); window.addEventListener('focus', f); return () => { document.removeEventListener('visibilitychange', f); window.removeEventListener('focus', f); }; }, [reload]);

  if (error && !d) return <div className="page"><header className="top"><Link className="back" to="/">&larr; Projects</Link></header><main className="wrap"><div className="alert">{error}</div></main></div>;
  if (!d) return <div className="page"><main className="wrap dim">Loading…</main></div>;
  const props: TabProps = { d, reload, set: setD };
  const recorded = Object.keys(d.takes.lines).length;

  return (
    <div className="page">
      <header className="top">
        <Link className="back" to="/">&larr; Projects</Link>
        <div className="brand">{d.title}</div>
        <button className="path asBtn" title="Show in Finder" onClick={() => api.reveal(d.root).catch((e) => setError(e.message))}>{d.root}</button>
        <div className="spacer" />
        {d.job && <span className="chip run">running…</span>}
      </header>
      <nav className="tabs">
        {TABS.map(([id, label]) => (
          <button key={id} className={tab === id ? 'on' : ''} onClick={() => nav('/p/' + encodeURIComponent(name) + (id === 'overview' ? '' : '/' + id))}>
            {label}
            {id === 'script' && d.problems.length > 0 && <i className="dot bad" />}
            {id === 'delivery' && d.drafted.length > 0 && <i className="dot warn" />}
            {id === 'record' && <small>{recorded}/{d.totals.lines}</small>}
            {id === 'results' && d.outputs.some((o) => o.video) && <small>{d.outputs.filter((o) => o.video).length}</small>}
          </button>
        ))}
      </nav>
      <main className="wrap">
        {error && <div className="alert">{error}</div>}
        {tab === 'overview' && <Overview {...props} />}
        {tab === 'script' && <ScriptTab {...props} />}
        {tab === 'delivery' && <DeliveryTab {...props} />}
        {tab === 'record' && <RecordTab {...props} />}
        {tab === 'edit' && <StepsTab {...props} mode="edit" />}
        {tab === 'finish' && <StepsTab {...props} mode="finish" />}
        {tab === 'results' && <ResultsTab {...props} />}
      </main>
    </div>
  );
}

function Overview({ d }: TabProps) {
  const nav = useNavigate();
  const go = (t: string) => nav('/p/' + encodeURIComponent(d.name) + '/' + t);
  const recorded = Object.keys(d.takes.lines).length, all = d.totals.lines, marked = all - d.drafted.length, videos = d.outputs.filter((o) => o.video);
  const rows: [string, 'done' | 'part' | 'todo' | 'bad', string, string, string][] = [
    ['Script', d.problems.length ? 'bad' : d.totals.words > 0 ? 'done' : 'todo', d.problems.length ? d.problems.length + ' problems to fix' : d.data.beats.length + ' beats, ' + all + ' lines, ' + d.totals.words + ' words', 'script', 'Edit script'],
    ['Delivery marks', marked === all ? 'done' : marked ? 'part' : 'todo', marked + ' of ' + all + ' lines marked · ' + (d.totals.short + d.totals.long) + ' pauses, ' + d.totals.stressed + ' stressed words', 'delivery', 'Edit marks'],
    ['Recording', recorded === all ? 'done' : recorded ? 'part' : 'todo', recorded + ' of ' + all + ' lines recorded · ' + d.takes.count + ' takes · pacer at ' + d.cfg.pace.wpm + ' wpm', 'record', 'Record'],
    ['Edit', d.steps.cut ? 'done' : d.steps.plan ? 'part' : 'todo', d.steps.cut ? 'cut ' + ago(d.steps.cut) : d.steps.plan ? 'edit plan ready, not cut yet' : 'not started', 'edit', 'Edit'],
    ['Finish', d.steps.sound && d.steps.looks ? 'part' : 'todo', (d.steps.sound ? 'sound cleaned (' + d.cfg.sound + ')' : 'sound not cleaned') + ' · ' + (d.steps.looks ? 'colour look ' + d.cfg.look + ' ready' : 'no colour look yet'), 'finish', 'Finish'],
    ['Results', videos.length ? 'done' : 'todo', videos.length ? videos.length + (videos.length === 1 ? ' video' : ' videos') + ', newest ' + ago(videos[0].time) : 'no finished video yet', 'results', 'Watch'],
  ];
  return (
    <>
      <div className="steps">
        {rows.map(([label, state, text, tab, action]) => (
          <div key={label} className="stepRow">
            <i className={'mark ' + state} />
            <div className="grow"><b>{label}</b><div className="dim">{text}</div></div>
            <button className="btn" onClick={() => go(tab)}>{action}</button>
          </div>
        ))}
      </div>
      {d.problems.length > 0 && <div className="alert"><b>The script and its marks do not line up</b><ul>{d.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
      <h2>Where this project keeps things</h2>
      <table className="plain">
        <tbody>
          {Object.entries(d.paths).map(([k, v]) => (
            <tr key={k}><td className="dim">{k}</td><td className="path">{v.path}</td><td className="dim">{v.exists ? '' : 'not there yet'}</td></tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
