import * as React from "react"
import { api, type Detail, type Phrase, type Take, type TakesLog, type VoiceStatus } from "./api"

export const FPS = 30
export type Status = "ok" | "pace" | "missing"
/** One script line as a clip on the timeline. A recorded line lasts as long as its picked take; a missing one holds its
 *  place for as long as it would take to say at the project's pace. */
export type Clip = {
  id: string; beat: number; beatTitle: string; text: string; kind: "camera" | "vo"; graphic: string; frame: string; phr: Phrase[]
  start: number; dur: number; status: Status; wpm: number | null; target: number
  take: { id: string; file: string; start: number; count: number } | null
}

/** A beat's colour (cycles through eight) and its label. Beats are shown as words, never as "B1". */
export const beatColor = (n: number) => `var(--beat-${((n - 1) % 8 + 8) % 8 + 1})`
export const tint = (n: number, pct: number, over = "transparent") => `color-mix(in oklab, ${beatColor(n)} ${pct}%, ${over})` // oklab, not oklch: mixing hues in oklch drags every beat toward the panel's blue
export const beatLabel = (n: number) => "Beat " + n

/** Ids are b01-p2-t3; the interface says "Beat 1 · Paragraph 2 · Take 3" and keeps the id for copying. */
const ID = /^b(\d+)-p(\d+)/
export const paraLabel = (id: string) => { const m = ID.exec(id); return m ? "Paragraph " + Number(m[2]) : id }
export const lineLabel = (id: string) => { const m = ID.exec(id); return m ? `Beat ${Number(m[1])} · Paragraph ${Number(m[2])}` : id }
export const takeLabel = (id: string) => { const m = /-t(\d+)$/.exec(id); return m ? "Take " + Number(m[1]) : id }

export function buildClips(d: Detail): { clips: Clip[]; total: number } {
  const target = d.cfg.pace.wpm, out: Clip[] = []
  let t = 0
  for (const b of d.data.beats) for (const pc of b.pieces) {
    const tk = d.takes.lines[pc.id], words = pc.text.split(/\s+/).filter(Boolean).length
    const pauses = pc.phr.reduce((s, ph) => s + (ph.p === 2 ? d.cfg.pace.long_pause : ph.p === 1 ? d.cfg.pace.short_pause : 0), 0)
    const dur = tk ? tk.length : words / target * 60 + pauses
    const wpm = tk?.stats?.wpm ?? null
    const status: Status = !tk ? "missing" : wpm && Math.abs(wpm - target) / target > 0.08 ? "pace" : "ok"
    out.push({ id: pc.id, beat: b.n, beatTitle: b.title, text: pc.text, kind: pc.kind, graphic: pc.graphic, frame: pc.frame, phr: pc.phr,
      start: t, dur, status, wpm, target, take: tk ? { id: tk.use, file: tk.file, start: tk.start, count: tk.takes } : null })
    t += dur
  }
  return { clips: out, total: t }
}

/** Everything the editor shows for one project, read again when the window comes back into focus (takes arrive from the recorder tab). */
export function useProject(name: string) {
  const [detail, setDetail] = React.useState<Detail | null>(null)
  const [log, setLog] = React.useState<TakesLog>({ takes: [] })
  const [voice, setVoice] = React.useState<VoiceStatus | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const reload = React.useCallback(async () => {
    try {
      const [d, l] = await Promise.all([api.detail(name), api.takesLog(name)])
      setDetail(d); setLog(l); setError(null)
      api.voiceStatus(name).then(setVoice, () => setVoice(null))
    } catch (e) { setError((e as Error).message) }
  }, [name])
  React.useEffect(() => { reload() }, [reload])
  React.useEffect(() => {
    const on = () => { if (document.visibilityState === "visible") reload() }
    window.addEventListener("focus", on); document.addEventListener("visibilitychange", on)
    return () => { window.removeEventListener("focus", on); document.removeEventListener("visibilitychange", on) }
  }, [reload])
  const built = React.useMemo(() => (detail ? buildClips(detail) : { clips: [], total: 0 }), [detail])
  return { detail, setDetail, log, voice, error, reload, ...built }
}

export const takesOf = (log: TakesLog, line: string): Take[] =>
  log.takes.filter((t) => t.status !== "reject" && t.segments?.some((s) => s.piece === line)).sort((a, b) => a.created - b.created)

export function tc(s: number) {
  const m = Math.floor(s / 60), sec = Math.floor(s % 60), f = Math.floor((s % 1) * FPS)
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}:${String(f).padStart(2, "0")}`
}
export const secs = (s: number) => s.toFixed(1) + " s"
export const clipAt = (clips: Clip[], s: number) => clips.find((c) => s >= c.start && s < c.start + c.dur) ?? clips[clips.length - 1]

/** A line's phrases as delivery.md rows: **stress**, " /" short pause, " //" long pause. */
export function marksText(phr: Phrase[]) {
  return phr.map((ph) => {
    const parts: string[] = []
    let run: string[] = []
    const flush = () => { if (run.length) { parts.push("**" + run.join(" ") + "**"); run = [] } }
    for (const [w, , s] of ph.w) { if (s) run.push(w); else { flush(); parts.push(w) } }
    flush()
    return parts.join(" ") + (ph.p === 2 ? " //" : ph.p === 1 ? " /" : "")
  }).join("\n")
}
