import * as React from "react"
import { CheckCircle2, Minus, Plus, Square, XCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Slider } from "@/components/ui/slider"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Spinner } from "@/components/ui/spinner"
import type { VoiceStatus } from "@/lib/api"
import { type Clip, beatColor, beatLabel, lineLabel, paraLabel, takeLabel, tc, tint } from "@/lib/project"
import { cn } from "cn"
import { STEP_NAMES, type Jobs } from "./jobs"

type Props = { clips: Clip[]; total: number; jobs: Jobs; time: number; selected: string; voice: VoiceStatus | null; onSeek: (t: number) => void; onSelect: (id: string) => void }

/** The bottom dock: the timeline, plus the jobs and their log that used to be separate pages. */
export function Dock(props: Props) {
  const { jobs } = props
  const [tab, setTab] = React.useState("timeline")
  const [zoom, setZoom] = React.useState(8) // px per second
  React.useEffect(() => { if (jobs.job) setTab((t) => (t === "timeline" ? t : "log")) }, [jobs.job?.id])
  return (
    <Tabs value={tab} onValueChange={setTab} className="flex h-full flex-col gap-0">
      <header className="flex h-9 shrink-0 items-center gap-2 border-b px-2">
        <TabsList variant="line" className="h-9">
          <TabsTrigger value="timeline" className="text-xs">Timeline</TabsTrigger>
          <TabsTrigger value="jobs" className="text-xs">Jobs {jobs.job && <Spinner className="size-3 text-primary" />}</TabsTrigger>
          <TabsTrigger value="log" className="text-xs">Log</TabsTrigger>
        </TabsList>
        {tab === "timeline" && (
          <div className="ml-auto flex w-40 items-center gap-2">
            <Minus className="size-3 text-muted-foreground" aria-hidden />
            <Slider aria-label="Zoom" value={[zoom]} min={2} max={40} step={1} onValueChange={(v) => setZoom(v[0])} />
            <Plus className="size-3 text-muted-foreground" aria-hidden />
          </div>
        )}
      </header>
      <TabsContent value="timeline" className="m-0 min-h-0 flex-1"><Timeline {...props} zoom={zoom} /></TabsContent>
      <TabsContent value="jobs" className="m-0 min-h-0 flex-1 overflow-auto"><JobsList jobs={jobs} /></TabsContent>
      <TabsContent value="log" className="m-0 min-h-0 flex-1 overflow-auto"><Log jobs={jobs} /></TabsContent>
    </Tabs>
  )
}

const TRACKS = [
  { id: "V2", label: "Graphics", h: "h-8" },
  { id: "V1", label: "Picture", h: "h-12" },
  { id: "A1", label: "Voice", h: "h-8" },
  { id: "A2", label: "Guide", h: "h-6" },
] as const

function Timeline({ clips, total, time, selected, voice, onSeek, onSelect, zoom }: Props & { zoom: number }) {
  const scroller = React.useRef<HTMLDivElement>(null)
  const W = total * zoom
  const seek = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
    onSeek(Math.max(0, Math.min(total - 0.01, (e.clientX - r.left) / zoom)))
  }
  // keep the playhead in view, as editors do
  React.useEffect(() => {
    const el = scroller.current; if (!el) return
    const x = time * zoom
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 40) el.scrollTo({ left: x - el.clientWidth / 3 })
  }, [selected, zoom])
  const graphics = groupGraphics(clips)
  const sel = clips.find((c) => c.id === selected)
  // everything belonging to the selected paragraph is at full strength; the rest steps back. Hover lifts any item.
  const item = (on: boolean) => cn("cursor-pointer transition-[opacity,filter,box-shadow] duration-150 hover:z-10 hover:opacity-100 hover:brightness-125 hover:ring-1 hover:ring-white/60", on ? "opacity-100" : "opacity-70")
  const beats = groupBeats(clips)

  return (
    <div className="flex h-full flex-col">
      <div className="flex min-h-0 flex-1">
        <div className="w-28 shrink-0 border-r">
          <div className="h-6 border-b" />
          <div className="flex h-6 items-center border-b px-2 text-[12px] text-muted-foreground">Beats</div>
          {TRACKS.map((t) => (
            <div key={t.id} className={cn("flex items-center gap-1.5 border-b px-2", t.h)}>
              <span className="font-mono text-[11px] text-muted-foreground">{t.id}</span><span className="truncate text-[12px]">{t.label}</span>
            </div>
          ))}
        </div>
        <div ref={scroller} className="relative min-w-0 flex-1 overflow-x-auto overflow-y-hidden">
          <div className="relative min-h-full" style={{ width: W + 80 }}>
            <div className="relative h-6 cursor-pointer border-b" onClick={seek}>
              {Array.from({ length: Math.ceil(total / 10) }, (_, i) => (
                <span key={i} className="absolute top-0 h-full border-l border-border pl-1 font-mono text-[11px] leading-6 text-muted-foreground" style={{ left: i * 10 * zoom }}>{zoom >= 4 || i % 3 === 0 ? tc(i * 10).slice(0, 5) : ""}</span>
              ))}
            </div>
            {/* each beat tints the tracks under it, so a beat reads as one block from the ruler down */}
            {beats.map((b) => <div key={"band" + b.n} aria-hidden className="pointer-events-none absolute top-6 bottom-0 border-l" style={{ left: b.start * zoom, width: b.dur * zoom, background: tint(b.n, 7), borderLeftColor: tint(b.n, 60) }} />)}
            <div className="relative h-6 border-b">
              {beats.map((b) => (
                <button key={b.n} type="button" title={`${beatLabel(b.n)} · ${b.title}`} onClick={() => onSelect(b.first)}
                  className={cn("absolute top-0.5 bottom-0.5 flex items-center gap-1.5 overflow-hidden rounded-sm px-1.5 text-left text-[12px] whitespace-nowrap", item(sel?.beat === b.n))}
                  style={{ left: b.start * zoom + 1, width: Math.max(4, b.dur * zoom - 2), background: tint(b.n, 28), boxShadow: `inset 0 2px 0 ${beatColor(b.n)}` }}>
                  <span className="font-semibold" style={{ color: beatColor(b.n) }}>{beatLabel(b.n)}</span>
                  <span className="truncate text-foreground/80">{b.title}</span>
                </button>
              ))}
            </div>
            <div className="relative h-8 border-b">
              {graphics.map((g) => (
                <button key={g.key} type="button" title={g.label} onClick={() => onSelect(g.key)} className={cn("absolute top-1 bottom-1 truncate rounded-sm border border-track-graphic/50 bg-track-graphic/25 px-1.5 text-left text-[11px] leading-6", item(g.ids.includes(selected)))} style={{ left: g.start * zoom, width: g.dur * zoom - 1 }}>{g.label}</button>
              ))}
            </div>
            <div className="relative h-12 border-b">
              {clips.map((c) => (
                <button key={c.id} type="button" onClick={() => onSelect(c.id)} title={`${lineLabel(c.id)} (${c.id})\n${c.text}`}
                  className={cn("absolute top-1 bottom-1 overflow-hidden rounded-sm border px-1.5 text-left text-[11px] leading-tight",
                    c.kind === "camera" ? "border-track-camera/60 bg-track-camera/30" : "border-track-vo/60 bg-track-vo/25",
                    c.status === "missing" && "border-dashed bg-transparent bg-[repeating-linear-gradient(135deg,transparent_0_4px,oklch(1_0_0/6%)_4px_8px)] text-muted-foreground",
                    item(selected === c.id), selected === c.id && "z-10 ring-2 ring-primary ring-offset-1 ring-offset-panel hover:ring-2 hover:ring-primary")}
                  style={{ left: c.start * zoom, width: Math.max(2, c.dur * zoom - 1) }}>
                  {c.status === "pace" && <span className="absolute inset-x-0 top-0 h-0.5 bg-warning" aria-label="Off pace" />}
                  <span aria-hidden className="absolute inset-x-0 bottom-0 h-[3px]" style={{ background: beatColor(c.beat) }} />
                  <span className="block truncate font-medium">{c.dur * zoom > 84 ? paraLabel(c.id) : paraLabel(c.id).replace("Paragraph ", "P")}</span>
                  {zoom > 12 && <span className="block truncate text-foreground/70">{c.text}</span>}
                </button>
              ))}
            </div>
            <div className="relative h-8 border-b">
              {clips.filter((c) => c.take).map((c) => (
                <button key={c.id} type="button" onClick={() => onSelect(c.id)} title={`${takeLabel(c.take!.id)} of ${lineLabel(c.id)} (${c.take!.id})`} className={cn("absolute top-1 bottom-1 truncate rounded-sm border border-track-audio/50 bg-track-audio/20 px-1 text-left text-[11px] leading-5", item(selected === c.id))} style={{ left: c.start * zoom, width: Math.max(2, c.dur * zoom - 1) }}>
                  {c.dur * zoom > 56 ? takeLabel(c.take!.id) : c.dur * zoom > 22 ? takeLabel(c.take!.id).replace("Take ", "T") : ""}
                </button>
              ))}
            </div>
            <div className="relative h-6 border-b">
              {clips.filter((c) => voice?.lines[c.id]?.ready).map((c) => (
                <button key={c.id} type="button" onClick={() => onSelect(c.id)} title={"Guide audio for " + lineLabel(c.id)} aria-label={"Guide audio for " + lineLabel(c.id)} className={cn("absolute top-1 bottom-1 rounded-sm bg-track-guide/40", item(selected === c.id))} style={{ left: c.start * zoom, width: Math.max(2, c.dur * zoom - 1) }} />
              ))}
            </div>
            <div className="pointer-events-none absolute top-0 bottom-0 w-px bg-primary" style={{ left: time * zoom }}>
              <div className="absolute -top-px -left-1.5 size-3 rotate-45 rounded-[2px] bg-primary" />
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function groupBeats(clips: Clip[]) {
  const out: { n: number; title: string; first: string; start: number; dur: number }[] = []
  for (const c of clips) {
    const last = out[out.length - 1]
    if (last && last.n === c.beat) last.dur = c.start + c.dur - last.start
    else out.push({ n: c.beat, title: c.beatTitle, first: c.id, start: c.start, dur: c.dur })
  }
  return out
}

function groupGraphics(clips: Clip[]) {
  const out: { key: string; label: string; start: number; dur: number; ids: string[] }[] = []
  for (const c of clips) {
    const label = c.graphic || c.frame
    if (!label) continue
    const last = out[out.length - 1]
    if (last && last.label === label && Math.abs(last.start + last.dur - c.start) < 0.01) { last.dur += c.dur; last.ids.push(c.id) }
    else out.push({ key: c.id, label, start: c.start, dur: c.dur, ids: [c.id] })
  }
  return out
}

const took = (j: { started: number; ended: number | null }) => { const s = Math.round((j.ended ?? Date.now() / 1000) - j.started); return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s" }

function JobsList({ jobs }: { jobs: Jobs }) {
  if (!jobs.job && !jobs.history.length) return <p className="p-4 text-muted-foreground">Nothing has run in this window yet. Build draft and Export run here in the background.</p>
  return (
    <ul className="divide-y">
      {jobs.job && (
        <li className="flex items-center gap-3 px-4 py-2.5">
          <Spinner className="size-4 text-primary" />
          <span className="w-44 font-medium">{STEP_NAMES[jobs.job.step] ?? jobs.job.step}</span>
          <span className="flex-1 truncate font-mono text-xs text-muted-foreground">{jobs.log[jobs.log.length - 1]}</span>
          <span className="text-muted-foreground">{took(jobs.job)}</span>
          <Button size="sm" variant="ghost" onClick={jobs.stop}><Square /> Stop</Button>
        </li>
      )}
      {jobs.history.map((h) => (
        <li key={h.id} className="flex items-center gap-3 px-4 py-2.5">
          {h.state === "done" ? <CheckCircle2 className="size-4 text-muted-foreground" /> : <XCircle className="size-4 text-destructive" />}
          <span className="w-44">{STEP_NAMES[h.step] ?? h.step}</span>
          <span className="flex-1 text-muted-foreground">{h.state === "done" ? "Done" : h.state === "stopped" ? "Stopped" : "Failed · see log"}</span>
          <span className="text-muted-foreground">took {took(h)}</span>
        </li>
      ))}
    </ul>
  )
}

function Log({ jobs }: { jobs: Jobs }) {
  const end = React.useRef<HTMLDivElement>(null)
  React.useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }) }, [jobs.log.length])
  if (!jobs.log.length) return <p className="p-4 text-muted-foreground">The output of every step run from this window appears here.</p>
  return (
    <ol className="py-2 font-mono text-xs leading-6">
      {jobs.log.map((l, i) => (
        <li key={i} id={`L${i + 1}`} className={cn("flex gap-4 px-4 hover:bg-accent/40", /error|Traceback|failed/i.test(l) && "bg-destructive/10 text-destructive", l.startsWith("$ ") && "text-primary")}>
          <a href={`#L${i + 1}`} className="w-8 shrink-0 text-right text-muted-foreground">{i + 1}</a>
          <span className="whitespace-pre-wrap">{l}</span>
        </li>
      ))}
      <div ref={end} />
    </ol>
  )
}
