import * as React from "react"
import { Film, FolderOpen, Music } from "lucide-react"
import { ScrollArea } from "@/components/ui/scroll-area"
import { api, ago, size, type Detail, type Take, type TakesLog } from "@/lib/api"
import { type Clip, beatColor, beatLabel, paraLabel, takesOf, tint } from "@/lib/project"
import { TakeChips } from "./inspector"

const groupByBeat = (clips: Clip[]) => clips.reduce<{ n: number; title: string; clips: Clip[] }[]>((out, c) => {
  const last = out[out.length - 1]
  if (last && last.n === c.beat) last.clips.push(c); else out.push({ n: c.beat, title: c.beatTitle, clips: [c] })
  return out
}, [])
import { cn } from "cn"
import { StatusDot } from "./status"
import { Phrases } from "./phrases"
import type { RailId } from "./rail"
import type { Preview } from "./viewer"

type Props = { rail: RailId; name: string; detail: Detail; clips: Clip[]; log: TakesLog; selected: string; onSelect: (id: string) => void
  selectedTake: string | null; onSelectTake: (line: string, take: string) => void
  onPreviewTake: (t: Take) => void; onPreview: (p: Preview) => void }

export function LeftPanel(p: Props) {
  if (p.rail === "takes") return <TakesPanel {...p} />
  if (p.rail === "exports") return <ExportsPanel {...p} />
  return <ScriptPanel {...p} />
}

export function PanelShell({ title, meta, children }: { title: string; meta?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="flex h-full flex-col">
      <header className="flex h-9 shrink-0 items-center gap-2 border-b px-3">
        <h2 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{title}</h2>
        <div className="ml-auto text-xs text-muted-foreground">{meta}</div>
      </header>
      <ScrollArea className="min-h-0 flex-1">{children}</ScrollArea>
    </section>
  )
}

/** Descript's idea: the script is the document, and each line is a clip. Marks are drawn, not typed as symbols. */
function ScriptPanel({ clips, selected, onSelect }: Props) {
  const ref = React.useRef<HTMLDivElement>(null)
  React.useEffect(() => { ref.current?.querySelector(`[data-id="${selected}"]`)?.scrollIntoView({ block: "nearest" }) }, [selected])
  const done = clips.filter((c) => c.take).length
  return (
    <PanelShell title="Script" meta={`${done} / ${clips.length} recorded`}>
      {/* one rounded card per beat, tinted in its colour, like the beat blocks on the timeline */}
      <div ref={ref} className="flex flex-col gap-2.5 p-2 pb-8">
        {groupByBeat(clips).map((g) => (
          <BeatCard key={g.n} n={g.n} title={g.title} meta={`${g.clips.filter((c) => c.take).length}/${g.clips.length}`}>
              {g.clips.map((c) => (
                <button key={c.id} type="button" data-id={c.id} onClick={() => onSelect(c.id)} title={c.id}
                  className={cn("group flex w-full flex-col gap-1 rounded-md px-2.5 py-2 text-left ring-inset transition-colors hover:bg-accent/60", selected === c.id && "bg-accent ring-2 ring-primary")}>
                  <span className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground"><StatusDot status={c.status} />{paraLabel(c.id)}</span>
                  <Phrases phr={c.phr} quiet className={cn("text-[13px] leading-[1.55]", c.status === "missing" ? "text-muted-foreground" : "text-foreground/90")} />
                </button>
              ))}
          </BeatCard>
        ))}
      </div>
    </PanelShell>
  )
}

/** The same beat cards as the script, with each paragraph's takes as chips. Choosing a chip shows that take's details in
 *  the inspector; the dot marks the take in the cut. */
function TakesPanel({ log, clips, selected, selectedTake, onSelectTake }: Props) {
  const count = log.takes.filter((t) => t.status !== "reject").length
  if (!count) return <PanelShell title="Takes"><p className="p-4 text-muted-foreground">No takes yet. Press R to record the selected paragraph.</p></PanelShell>
  return (
    <PanelShell title="Takes" meta={`${count} takes`}>
      <div className="flex flex-col gap-2.5 p-2 pb-8">
        {groupByBeat(clips).map((g) => (
          <BeatCard key={g.n} n={g.n} title={g.title} meta={`${g.clips.filter((c) => c.take).length}/${g.clips.length}`}>
            {g.clips.map((c) => {
              const takes = takesOf(log, c.id)
              return (
                <div key={c.id} data-id={c.id} onClick={() => takes.length && onSelectTake(c.id, (c.take ?? takes[takes.length - 1]).id)}
                  className={cn("flex flex-col gap-1.5 rounded-md px-2.5 py-2 ring-inset transition-colors", takes.length && "cursor-pointer hover:bg-accent/60", selected === c.id && "bg-accent ring-2 ring-primary")}>
                  <span className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground"><StatusDot status={c.status} />{paraLabel(c.id)}</span>
                  {takes.length
                    ? <TakeChips takes={takes} inCut={c.take?.id} selected={selected === c.id ? (selectedTake ?? c.take?.id) : undefined} onSelect={(t) => onSelectTake(c.id, t.id)} />
                    : <span className="text-xs text-muted-foreground">No takes</span>}
                </div>
              )
            })}
          </BeatCard>
        ))}
      </div>
    </PanelShell>
  )
}

/** One rounded card per beat, tinted in its colour, like the beat blocks on the timeline. Its header stays in view while scrolling. */
function BeatCard({ n, title, meta, children }: { n: number; title: string; meta?: string; children: React.ReactNode }) {
  return (
    <section aria-label={`${beatLabel(n)}: ${title}`} className="rounded-lg border" style={{ borderColor: tint(n, 45), background: tint(n, 6, "var(--panel)") }}>
      <header className="sticky top-0 z-10 flex items-center gap-2 rounded-t-lg border-b px-3 py-2" style={{ borderColor: tint(n, 30), background: tint(n, 18, "var(--panel)") }}>
        <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: beatColor(n) }} />
        <span className="shrink-0 text-xs font-semibold" style={{ color: beatColor(n) }}>{beatLabel(n)}</span>
        <span className="truncate text-xs font-semibold">{title}</span>
        {meta && <span className="ml-auto shrink-0 font-mono text-[11px] text-muted-foreground tabular">{meta}</span>}
      </header>
      <div className="flex flex-col gap-0.5 p-1">{children}</div>
    </section>
  )
}

/** The finished videos and sound in out/. They play in the viewer. */
function ExportsPanel({ name, detail, onPreview }: Props) {
  const outs = detail.outputs
  return (
    <PanelShell title="Exports" meta={<button type="button" className="inline-flex items-center gap-1 hover:text-foreground" onClick={() => api.reveal(detail.paths.out?.path ?? detail.root)}><FolderOpen className="size-3" /> Finder</button>}>
      {!outs.length && <p className="p-4 text-muted-foreground">Nothing exported yet. Build draft makes cut-1.mp4; Export makes the finished cut-2.mp4.</p>}
      <ul className="divide-y">
        {outs.map((o) => (
          <li key={o.name}>
            <button type="button" disabled={!o.video && !o.audio} onClick={() => onPreview({ src: api.outUrl(name, o.name), label: "out/" + o.name })} className="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-accent/50">
              {o.video ? <Film className="size-4 text-muted-foreground" /> : <Music className="size-4 text-muted-foreground" />}
              <span className="min-w-0 flex-1 truncate text-xs">{o.name}</span>
              <span className="text-[12px] text-muted-foreground">{size(o.size)} · {ago(o.time)}</span>
            </button>
          </li>
        ))}
      </ul>
    </PanelShell>
  )
}
