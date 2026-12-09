// What the editor asks of the studio server (studiolib/server.py). Same endpoints as apps/classic/src/api.ts.

export type Brief = {
  name: string; root: string; current: boolean; ok: boolean; error?: string
  title?: string; lines?: number; words?: number; recorded?: number; takes?: number; problems?: number; planned?: boolean; cuts?: number; changed?: number | null
}
export type State = { home: string; studio: string; projects: Brief[] }
export type Word = [text: string, syllables: number, stressed: number]
export type Phrase = { w: Word[]; p: 0 | 1 | 2 }
export type Piece = { id: string; text: string; kind: "camera" | "vo"; graphic: string; frame: string; note: string; phr: Phrase[] }
export type Beat = { n: number; id: string; title: string; time: string; pieces: Piece[] }
export type TakeStats = { wpm: number; target: number; held: number; n: number; short: number; skipped: number; run: number }
export type TakeLine = { takes: number; use: string; file: string; start: number; length: number; stats: TakeStats | null }
export type Output = { name: string; size: number; time: number; video: boolean; audio: boolean }
export type Pace = { wpm: number; short_pause: number; long_pause: number }
export type Detail = {
  name: string; title: string; root: string
  cfg: { pace: Pace; sound: string; look: string; source: string; rev: number }
  paths: Record<string, { path: string; exists: boolean }>
  data: { title: string; beats: Beat[] }
  problems: string[]; drafted: string[]
  totals: { lines: number; words: number }
  takes: { count: number; lines: Record<string, TakeLine>; saved: string | null }
  steps: { plan: number | null; cut: number | null; has_graphics: boolean; browser_lines: number }
  outputs: Output[]; job: string | null
}
/** One entry of takes/takes.json, as the recorder writes it. */
export type Take = {
  id: string; line: string; file: string; created: number; status?: string; length: number
  segments: { piece: string; start: number; end: number }[]
  stats?: { wpm: number; target: number; dur: number; short: number; skipped: number; held: number; n: number; run?: { words: number } }
}
export type TakesLog = { picks?: Record<string, string>; takes: Take[] }
export type Job = { id: string; project: string; step: string; state: "running" | "done" | "failed" | "stopped"; code: number | null; started: number; ended: number | null; log: string[]; n: number }
export type Folder = { path: string; parent: string | null; dirs: string[]; is_project: boolean; home: string }
export type VoiceLine = { chars: number; ready: boolean; paid: boolean; duration: number | null }
export type VoiceStatus = { settings: { voice_name: string; model_id: string; has_key: boolean }; lines: Record<string, VoiceLine>; missing_chars: number; total_chars: number }
export type Guide = { line: string; chars: number; duration: number; cached: boolean; spent: number; key: string }

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, { method, headers: body === undefined ? undefined : { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) })
  const j = await r.json().catch(() => ({ error: r.statusText }))
  if (!r.ok) throw new Error(j.error || r.statusText)
  return j as T
}
const p = (name: string) => "/api/p/" + encodeURIComponent(name)

export const api = {
  state: () => call<State>("GET", "/api/state"),
  create: (mode: "new" | "add", folder: string, title: string) => call<{ name: string }>("POST", "/api/projects", { mode, folder, title }),
  forget: (name: string) => call<{ ok: boolean }>("DELETE", "/api/projects/" + encodeURIComponent(name)),
  folder: (path: string) => call<Folder>("GET", "/api/fs?path=" + encodeURIComponent(path)),
  reveal: (path: string) => call<{ ok: boolean }>("POST", "/api/reveal", { path }),
  detail: (name: string) => call<Detail>("GET", p(name)),
  takesLog: async (name: string): Promise<TakesLog> => {
    const r = await fetch(p(name) + "/takes/takes.json")
    return r.ok ? r.json() : { takes: [] } // no takes recorded yet
  },
  pick: (name: string, line: string, take: string) => call<Detail>("POST", p(name) + "/pick", { line, take }),
  marks: (name: string, line: string, text: string) => call<Detail>("PUT", p(name) + "/marks/" + encodeURIComponent(line), { text }),
  settings: (name: string, s: { sound?: string; look?: string }) => call<Detail>("PUT", p(name) + "/settings", s),
  run: (name: string, step: string, args: Record<string, unknown> = {}) => call<Job>("POST", p(name) + "/jobs", { step, args }),
  job: (id: string, from: number) => call<Job>("GET", "/api/jobs/" + id + "?from=" + from),
  stop: (id: string) => call<{ ok: boolean }>("DELETE", "/api/jobs/" + id),
  voiceStatus: (name: string) => call<VoiceStatus>("GET", p(name) + "/voice"),
  guide: (name: string, line: string) => call<Guide>("POST", p(name) + "/voice/" + encodeURIComponent(line), {}),
  guideUrl: (name: string, line: string, v = "") => p(name) + "/voice/" + encodeURIComponent(line) + ".wav?v=" + v,
  takeUrl: (name: string, file: string) => p(name) + "/takes/" + encodeURIComponent(file),
  outUrl: (name: string, file: string) => p(name) + "/out/" + encodeURIComponent(file),
  recorderUrl: (name: string, line?: string) => "/recorder/" + encodeURIComponent(name) + (line ? "?line=" + encodeURIComponent(line) : ""),
}

export const ago = (t: number | null | undefined) => {
  if (!t) return ""
  const s = Date.now() / 1000 - t
  if (s < 90) return "just now"
  if (s < 3600) return Math.round(s / 60) + " min ago"
  if (s < 86400) return Math.round(s / 3600) + " h ago"
  return new Date(t * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })
}
export const size = (b: number) => (b > 1e9 ? (b / 1e9).toFixed(2) + " GB" : b > 1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1e3)) + " KB")
