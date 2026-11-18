import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, ago, Brief, Folder, State } from './api';

const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

/** The top page: every project this machine knows, and the two ways to get another one. */
export function Projects() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState('');
  const [dialog, setDialog] = useState<'new' | 'add' | null>(null);
  const nav = useNavigate();
  const load = useCallback(() => api.state().then(setState, (e) => setError(e.message)), []);
  useEffect(() => { document.title = 'Video Creator Studio'; load(); }, [load]);

  const forget = async (p: Brief) => {
    if (!window.confirm('Take "' + (p.title || p.name) + '" off this list?\n\nIts folder and files are not touched. You can add it again later.')) return;
    await api.forget(p.name).catch((e) => setError(e.message)); load();
  };

  return (
    <div className="page">
      <header className="top">
        <div className="brand">Video Creator Studio</div>
        <div className="spacer" />
        <button className="btn" onClick={() => nav('/voice')}>Guide voice</button>
        <button className="btn" onClick={() => setDialog('add')}>Add existing folder</button>
        <button className="btn primary" onClick={() => setDialog('new')}>New project</button>
      </header>
      <main className="wrap">
        <h1>Projects</h1>
        {error && <div className="alert">{error}</div>}
        {state && state.projects.length === 0 && (
          <div className="empty">
            <h2>No projects yet</h2>
            <p>A project is a folder for one video: its script, takes, edit and finished cuts. It can live anywhere on this computer.</p>
            <button className="btn primary" onClick={() => setDialog('new')}>New project</button>
          </div>
        )}
        <div className="grid">
          {state?.projects.map((p) => (
            <article key={p.name} className={'card' + (p.ok ? ' link' : ' off')} onClick={() => p.ok && nav('/p/' + encodeURIComponent(p.name))} data-project={p.name}>
              <div className="cardHead">
                <h3>{p.title || p.name}</h3>
                <button className="ghost" title="Take off the list" onClick={(e) => { e.stopPropagation(); forget(p); }}>Remove</button>
              </div>
              <div className="path" title={p.root}>{p.root.replace(state.home, '~')}</div>
              {p.ok ? (
                <>
                  <div className="bar"><i style={{ width: (p.lines ? (100 * (p.recorded || 0)) / p.lines : 0) + '%' }} /></div>
                  <div className="chips">
                    <span className={'chip' + (p.lines && p.recorded === p.lines ? ' good' : '')}>{p.recorded} of {p.lines} lines recorded</span>
                    {p.planned && <span className="chip good">edit plan ready</span>}
                    {!!p.cuts && <span className="chip good">{p.cuts} {p.cuts === 1 ? 'video' : 'videos'}</span>}
                    {!!p.problems && <span className="chip bad">{p.problems} script {p.problems === 1 ? 'problem' : 'problems'}</span>}
                  </div>
                  <div className="meta">{p.words} words{p.changed ? ' · changed ' + ago(p.changed) : ''}</div>
                </>
              ) : (
                <div className="alert small">{p.error || 'The folder or its project file is missing.'}</div>
              )}
            </article>
          ))}
        </div>
      </main>
      {dialog && state && <FolderDialog mode={dialog} home={state.home} onClose={() => setDialog(null)} onDone={(name) => nav('/p/' + encodeURIComponent(name))} />}
    </div>
  );
}

/** Choosing where a project lives. The browser cannot see folders, so the server lists them. */
function FolderDialog({ mode, home, onClose, onDone }: { mode: 'new' | 'add'; home: string; onClose: () => void; onDone: (name: string) => void }) {
  const [folder, setFolder] = useState<Folder | null>(null);
  const [typed, setTyped] = useState('');
  const [title, setTitle] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const typedNow = useRef(''); typedNow.current = typed;
  // the first listing may arrive after someone has started typing a path: then their text is left alone
  const go = useCallback((path: string) => { const was = typedNow.current; return api.folder(path).then((f) => { setFolder(f); if (typedNow.current === was) setTyped(f.path); setError(''); }, (e) => setError(e.message)); }, []);
  useEffect(() => { go(home); }, [go, home]);

  const folderName = name || slug(title);
  const target = folder ? (mode === 'new' ? folder.path.replace(/\/$/, '') + '/' + folderName : folder.path) : '';
  const ready = !!folder && (mode === 'add' || (!!title.trim() && !!folderName));
  const submit = async () => {
    setBusy(true); setError('');
    try { onDone((await api.create(mode, target, title.trim())).name); } catch (e) { setError((e as Error).message); setBusy(false); }
  };

  return (
    <div className="veil" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog" role="dialog" aria-label={mode === 'new' ? 'New project' : 'Add existing folder'}>
        <h2>{mode === 'new' ? 'New project' : 'Add existing folder'}</h2>
        <p className="dim">{mode === 'new' ? 'Creates a folder with a starter script. Choose where it should go.' : 'Choose a folder to work in. If it is not a project yet it becomes one; the files already in it are left alone.'}</p>
        {mode === 'new' && (
          <div className="row2">
            <label>Title<input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} placeholder="My next video" /></label>
            <label>Folder name<input value={folderName} onChange={(e) => setName(slug(e.target.value) || e.target.value)} placeholder="my-next-video" /></label>
          </div>
        )}
        {mode === 'add' && <label>Title (optional)<input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Shown on the projects page" /></label>}
        <label>{mode === 'new' ? 'Inside' : 'Folder'}
          <form className="pathRow" onSubmit={(e) => { e.preventDefault(); go(typed); }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} spellCheck={false} />
            <button className="btn" type="submit">Go</button>
          </form>
        </label>
        <div className="browser">
          {folder?.parent && <button className="dir up" onClick={() => go(folder.parent!)}>.. up one level</button>}
          {folder?.dirs.map((d) => <button key={d} className="dir" onClick={() => go(folder.path.replace(/\/$/, '') + '/' + d)}>{d}</button>)}
          {folder && folder.dirs.length === 0 && <div className="dim pad">No folders in here.</div>}
        </div>
        {mode === 'add' && folder?.is_project && <div className="note">This folder is already a project. Adding it puts it on your list.</div>}
        {error && <div className="alert small">{error}</div>}
        <div className="dialogFoot">
          <div className="path grow" title={target}>{target.replace(home, '~')}</div>
          <button className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={!ready || busy} onClick={submit}>{mode === 'new' ? 'Create project' : 'Add this folder'}</button>
        </div>
      </div>
    </div>
  );
}
