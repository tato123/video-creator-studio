// Everything the interface asks of the studio server (studiolib/server.py).

export type Brief = {
  name: string; root: string; current: boolean; ok: boolean; error?: string;
  title?: string; lines?: number; words?: number; recorded?: number; takes?: number; problems?: number; planned?: boolean; cuts?: number; changed?: number | null;
};
export type State = { home: string; studio: string; projects: Brief[] };
export type Word = [text: string, syllables: number, stressed: number];
export type Phrase = { w: Word[]; p: 0 | 1 | 2 };
export type Piece = { id: string; text: string; kind: 'camera' | 'vo'; graphic: string; frame: string; note: string; phr: Phrase[]; free?: boolean };
export type Beat = { n: number; id: string; title: string; time: string; pieces: Piece[] };
export type TakeStats = { wpm: number; target: number; held: number; n: number; short: number; skipped: number; run: number };
export type TakeLine = { takes: number; use: string; file: string; length: number; stats: TakeStats | null };
export type Steps = {
  analyze: number | null; align: number | null; plan: number | null; frames: number | null; graphics: number | null; clips: number;
  cut: number | null; looks: number | null; sound: number | null; has_graphics: boolean; has_frames: boolean; takes_log: number | null;
};
export type Output = { name: string; size: number; time: number; video: boolean };
export type Pace = { wpm: number; short_pause: number; long_pause: number };
export type Detail = {
  name: string; title: string; root: string;
  cfg: { pace: Pace; sound: string; look: string; source: string; rev: number };
  paths: Record<string, { path: string; exists: boolean }>;
  data: { title: string; beats: Beat[] };
  problems: string[]; drafted: string[];
  totals: { lines: number; words: number; syl: number; short: number; long: number; phrases: number; stressed: number };
  syllable: number;
  takes: { count: number; lines: Record<string, TakeLine>; saved: string | null };
  steps: Steps; outputs: Output[]; job: string | null;
};
export type Job = { id: string; project: string; step: string; state: 'running' | 'done' | 'failed' | 'stopped'; code: number | null; started: number; ended: number | null; log: string[]; n: number };
export type Folder = { path: string; parent: string | null; dirs: string[]; is_project: boolean; home: string };
export type TextFile = 'script' | 'delivery' | 'lines';

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, { method, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: r.statusText }));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j as T;
}
const p = (name: string) => '/api/p/' + encodeURIComponent(name);

export const api = {
  state: () => call<State>('GET', '/api/state'),
  create: (mode: 'new' | 'add', folder: string, title: string) => call<{ name: string }>('POST', '/api/projects', { mode, folder, title }),
  forget: (name: string) => call<{ ok: boolean }>('DELETE', '/api/projects/' + encodeURIComponent(name)),
  folder: (path: string) => call<Folder>('GET', '/api/fs?path=' + encodeURIComponent(path)),
  reveal: (path: string) => call<{ ok: boolean }>('POST', '/api/reveal', { path }),
  detail: (name: string) => call<Detail>('GET', p(name)),
  text: (name: string, which: TextFile) => call<{ text: string; exists: boolean }>('GET', p(name) + '/text/' + which),
  saveText: (name: string, which: TextFile, text: string) => call<Detail>('PUT', p(name) + '/text/' + which, { text }),
  draft: (name: string) => call<Detail>('POST', p(name) + '/draft', {}),
  settings: (name: string, s: { title?: string; pace?: Partial<Pace>; sound?: string; look?: string }) => call<Detail>('PUT', p(name) + '/settings', s),
  run: (name: string, step: string, args: Record<string, unknown> = {}) => call<Job>('POST', p(name) + '/jobs', { step, args }),
  job: (id: string, from: number) => call<Job>('GET', '/api/jobs/' + id + '?from=' + from),
  stop: (id: string) => call<{ ok: boolean }>('DELETE', '/api/jobs/' + id),
  outUrl: (name: string, file: string) => p(name) + '/out/' + encodeURIComponent(file),
  recorderUrl: (name: string) => '/recorder/' + encodeURIComponent(name),
};

export const ago = (t: number | null | undefined) => {
  if (!t) return '';
  const s = Date.now() / 1000 - t;
  if (s < 90) return 'just now';
  if (s < 3600) return Math.round(s / 60) + ' min ago';
  if (s < 86400) return Math.round(s / 3600) + ' h ago';
  return new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
};
export const size = (b: number) => (b > 1e9 ? (b / 1e9).toFixed(2) + ' GB' : b > 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB');
export const clock = (s: number) => Math.floor(s / 60) + ':' + String(Math.round(s % 60)).padStart(2, '0');
