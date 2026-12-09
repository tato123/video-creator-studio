import * as React from "react"
import { Check, Pause, Play, Sparkles } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Spinner } from "@/components/ui/spinner"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { api, type Detail, type Take, type TakesLog, type VoiceStatus } from "@/lib/api"
import { type Clip, beatColor, beatLabel, marksText, paraLabel, secs, takeLabel, takesOf } from "@/lib/project"
import { CopyId } from "./copy-id"
import { MarksView } from "./marks-view"
import { cn } from "cn"
import { StatusDot, statusLabel } from "./status"

type Props = { name: string; clip: Clip; detail: Detail; log: TakesLog; voice: VoiceStatus | null
  selectedTake: string | null; onSelectTake: (line: string, take: string) => void
  onPreviewTake: (t: Take) => void; onDetail: (d: Detail) => void; onVoiceChanged: () => void }

/** Resolve's idea: Sound and Color are inspectors on the same timeline. The Line tab follows the selection. */
export function Inspector(props: Props) {
  return (
    <Tabs defaultValue="line" className="flex h-full flex-col gap-0">
      <header className="flex h-9 shrink-0 items-center border-b px-2">
        <TabsList variant="line" className="h-9">
          <TabsTrigger value="line" className="text-sm">Paragraph</TabsTrigger>
          <TabsTrigger value="sound" className="text-sm">Sound</TabsTrigger>
          <TabsTrigger value="look" className="text-sm">Look</TabsTrigger>
        </TabsList>
      </header>
      <ScrollArea className="min-h-0 flex-1">
        <TabsContent value="line" className="m-0"><LineInspector {...props} /></TabsContent>
        <TabsContent value="sound" className="m-0"><SoundInspector {...props} /></TabsContent>
        <TabsContent value="look" className="m-0"><LookInspector {...props} /></TabsContent>
      </ScrollArea>
    </Tabs>
  )
}

/** Resolve's pattern: a section is a header row (title left, its actions right) over its content; a line only means "new section". */
function Section({ title, actions, children }: { title: string; actions?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2.5 border-b border-border/70 px-3.5 py-3">
      <div className="flex min-h-7 items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{title}</h3>
        {actions && <div className="flex items-center gap-1.5">{actions}</div>}
      </div>
      {children}
    </section>
  )
}

function LineInspector({ name, clip, detail, log, voice, selectedTake, onSelectTake, onPreviewTake, onDetail, onVoiceChanged }: Props) {
  const takes = takesOf(log, clip.id)
  const take = takes.find((t) => t.id === selectedTake) ?? takes.find((t) => t.id === clip.take?.id) ?? takes[takes.length - 1]
  return (
    <>
      <header className="flex flex-col gap-1 border-b border-border/70 px-3.5 py-3">
        <div className="flex items-center gap-2">
          <h2 className="text-base font-semibold">{paraLabel(clip.id)}</h2>
          <span className="ml-auto flex items-center gap-1.5 text-sm text-muted-foreground"><StatusDot status={clip.status} />{statusLabel[clip.status]}</span>
        </div>
        <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <span aria-hidden className="size-2 shrink-0 rounded-full" style={{ background: beatColor(clip.beat) }} />
          <span className="truncate">{beatLabel(clip.beat)} · {clip.beatTitle}</span>
          <CopyId id={clip.id} iconOnly className="ml-auto" />
        </div>
      </header>

      {takes.length === 0
        ? <Section title="Takes"><p className="text-sm text-muted-foreground">No takes yet. Press R to record this paragraph.</p></Section>
        : <TakeList name={name} clip={clip} takes={takes} selected={take} onSelect={(t) => onSelectTake(clip.id, t.id)} onPreview={onPreviewTake} onDetail={onDetail} />}

      <Script name={name} clip={clip} drafted={detail.drafted.includes(clip.id)} problems={detail.problems} onDetail={onDetail} />
      <GuideAudio name={name} clip={clip} voice={voice} onChanged={onVoiceChanged} />
    </>
  )
}

/** Where a take's pace sits against the target: one shared scale (±50 %), so ticks in a list line up and compare at a glance. */
export function PaceTick({ wpm, target, className }: { wpm: number; target: number; className?: string }) {
  const off = (wpm - target) / target
  return (
    <span className={cn("relative inline-block h-1.5 w-16 shrink-0 rounded-full bg-foreground/10", className)} title={`${wpm} wpm against a target of ${target}. The band is on pace (±8%).`}>
      <span className="absolute inset-y-0 rounded-full bg-foreground/20" style={{ left: "42%", width: "16%" }} />
      <span className={cn("absolute top-1/2 h-3 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full", Math.abs(off) > 0.08 ? "bg-warning" : "bg-foreground")}
        style={{ left: `${Math.min(97, Math.max(3, 50 + off * 100))}%` }} />
    </span>
  )
}

/** Choosing between takes, like Final Cut's auditions or Pro Tools' playlists: one row per take with what it measured,
 *  the take in the cut marked in the Voice track's green, and one action. Selecting a row only shows it. */
function TakeList({ name, clip, takes, selected, onSelect, onPreview, onDetail }: {
  name: string; clip: Clip; takes: Take[]; selected?: Take; onSelect: (t: Take) => void; onPreview: (t: Take) => void; onDetail: (d: Detail) => void
}) {
  const [busy, setBusy] = React.useState(false)
  const len = (t: Take) => { const g = t.segments.find((s) => s.piece === clip.id) ?? t.segments[0]; return g ? g.end - g.start : t.length }
  const inCut = takes.find((t) => t.id === clip.take?.id)
  const use = async (t: Take) => {
    setBusy(true)
    try { onDetail(await api.pick(name, clip.id, t.id)); toast.success(`${takeLabel(t.id)} is now in the cut`) } catch (e) { toast.error((e as Error).message) } finally { setBusy(false) }
  }
  const delta = selected && inCut && selected.id !== inCut.id ? len(selected) - len(inCut) : 0
  return (
    <Section title="Takes" actions={<span className="text-sm text-muted-foreground">{takes.length}</span>}>
      <div role="listbox" aria-label="Takes" className="-mx-1.5 flex flex-col gap-0.5">
        <div className="grid grid-cols-[1.75rem_1fr_3.25rem_6.5rem] items-center gap-x-2 px-1.5 pb-1 text-sm text-muted-foreground">
          <span /><span>Take</span><span className="text-right">Length</span><span>Pace · {clip.target}</span>
        </div>
        {takes.map((t) => {
          const on = selected?.id === t.id, cut = clip.take?.id === t.id, st = t.stats
          return (
            <div key={t.id} role="option" aria-selected={on} tabIndex={0} onClick={() => onSelect(t)} onKeyDown={(e) => e.key === "Enter" && onSelect(t)}
              className={cn("relative cursor-pointer rounded-md px-1.5 py-1 transition-colors hover:bg-muted/70", on && "bg-muted ring-1 ring-primary ring-inset")}>
              {cut && <span aria-hidden className="absolute inset-y-1.5 left-0 w-[3px] rounded-full bg-track-audio" />}
              <div className="grid min-h-8 grid-cols-[1.75rem_1fr_3.25rem_6.5rem] items-center gap-x-2">
                <Button size="icon-xs" variant="ghost" aria-label={"Play " + takeLabel(t.id)} title="Play in the viewer" onClick={(e) => { e.stopPropagation(); onPreview(t) }}><Play /></Button>
                <span className="flex items-center gap-1.5 text-[13px] font-medium">
                  {takeLabel(t.id)}
                  {cut && <span className="rounded bg-track-audio/20 px-1.5 text-[12px] font-medium text-track-audio">In cut</span>}
                </span>
                <span className="text-right text-[13px] tabular-nums">{secs(len(t))}</span>
                <span className="flex items-center gap-2 text-[13px] tabular-nums">{st ? <><PaceTick wpm={st.wpm} target={clip.target} />{st.wpm}</> : <span className="text-muted-foreground">–</span>}</span>
              </div>
              {on && (
                <p className="pt-0.5 pb-1 pl-[2.25rem] text-sm text-muted-foreground">
                  {st && st.n > 0 && <>Pauses {st.held} of {st.n} held{st.short ? `, ${st.short} cut short` : ""}{st.skipped ? `, ${st.skipped} skipped` : ""} · </>}
                  {st?.run?.words ? <>Longest run {st.run.words} words · </> : null}
                  {new Date(t.created).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
                  <CopyId id={t.id} iconOnly className="ml-1 align-middle" />
                </p>
              )}
            </div>
          )
        })}
      </div>
      {selected && (clip.take?.id === selected.id
        ? <p className="text-sm text-muted-foreground">{takeLabel(selected.id)} is in the cut.</p>
        : <Button variant="secondary" className="h-9 w-full font-semibold" disabled={busy} onClick={() => use(selected)}>
            {busy && <Spinner />} Use {takeLabel(selected.id)} in the cut
            {delta !== 0 && <span className="ml-auto text-sm font-normal text-muted-foreground tabular-nums">{delta > 0 ? "+" : "−"}{Math.abs(delta).toFixed(1)} s</span>}
          </Button>)}
    </Section>
  )
}

/** Takes of one paragraph as compact chips (the left Takes panel). The take in the cut carries the Voice track's green
 *  check; the chip being looked at is outlined in blue. */
export function TakeChips({ takes, inCut, selected, onSelect }: { takes: Take[]; inCut?: string; selected?: string; onSelect: (t: Take) => void }) {
  return (
    <div role="listbox" aria-label="Takes" className="flex flex-wrap gap-1">
      {takes.map((t) => (
        <button key={t.id} type="button" role="option" aria-selected={selected === t.id} onClick={(e) => { e.stopPropagation(); onSelect(t) }}
          title={(inCut === t.id ? "In the cut · " : "") + t.id}
          className={cn("flex h-7 items-center gap-1.5 rounded-md border px-2 text-[13px] font-medium transition-colors hover:border-white/30 hover:bg-accent",
            selected === t.id ? "border-primary bg-primary/15" : "border-border bg-secondary/60")}>
          {inCut === t.id && <Check aria-label="in the cut" className="size-3.5 text-track-audio" />}
          {takeLabel(t.id)}
        </button>
      ))}
    </div>
  )
}

/** The paragraph's script as Markdown (its block of delivery.md): read it drawn, edit it as text with a live preview.
 *  Local edits survive reloads; they reset only when the saved text itself changes. */
function Script({ name, clip, drafted, problems, onDetail }: { name: string; clip: Clip; drafted: boolean; problems: string[]; onDetail: (d: Detail) => void }) {
  const saved = marksText(clip.phr)
  const [text, setText] = React.useState(saved)
  const [editing, setEditing] = React.useState(false)
  const [busy, setBusy] = React.useState(false)
  React.useEffect(() => setText(saved), [saved, clip.id])
  React.useEffect(() => setEditing(false), [clip.id])
  const mine = problems.filter((p) => p.includes(clip.id))
  const save = async () => {
    setBusy(true)
    try { onDetail(await api.marks(name, clip.id, text)); setEditing(false); toast.success("Script updated for " + paraLabel(clip.id)) } catch (e) { toast.error((e as Error).message) } finally { setBusy(false) }
  }
  const actions = editing
    ? <><Button size="sm" variant="outline" onClick={() => { setText(saved); setEditing(false) }}>Cancel</Button>
        <Button size="sm" variant="secondary" disabled={busy || (text === saved && !drafted)} onClick={save}>{busy && <Spinner />} Update script</Button></>
    : <Button size="sm" variant="outline" onClick={() => setEditing(true)}>Edit</Button>
  return (
    <Section title="Script" actions={actions}>
      {editing && <Textarea value={text} onChange={(e) => setText(e.target.value)} className="min-h-32 font-mono text-[13px] leading-relaxed" spellCheck={false} autoFocus
        title="One phrase per row. **word** = stress, / = short pause, // = long pause. The words must match script.md." />}
      <MarksView text={text} className={cn("text-[15px] leading-7 text-foreground/90", editing && "rounded-md border border-dashed p-2.5")} />
      {mine.map((p, i) => <p key={i} className="text-sm text-destructive">{p}</p>)}
    </Section>
  )
}

/** Paid: shows the character count and asks before anything is sent. A guide already made plays for free. */
function GuideAudio({ name, clip, voice, onChanged }: { name: string; clip: Clip; voice: VoiceStatus | null; onChanged: () => void }) {
  const line = voice?.lines[clip.id]
  const [busy, setBusy] = React.useState(false)
  const [playing, setPlaying] = React.useState(false)
  const audio = React.useRef<HTMLAudioElement | null>(null)
  React.useEffect(() => () => { audio.current?.pause() }, [clip.id])
  const play = () => {
    if (playing) { audio.current?.pause(); return }
    const a = new Audio(api.guideUrl(name, clip.id, String(Date.now()))); audio.current = a
    a.onended = a.onpause = () => setPlaying(false); a.play().then(() => setPlaying(true), () => toast.error("Could not play the guide."))
  }
  const make = async () => {
    setBusy(true)
    try { const g = await api.guide(name, clip.id); toast.success(g.cached ? "Guide was already made: nothing sent." : `Guide made: ${g.spent} characters sent.`); onChanged() }
    catch (e) { toast.error((e as Error).message) } finally { setBusy(false) }
  }
  if (!voice) return <Section title="Guide audio"><p className="text-sm text-muted-foreground">Loading…</p></Section>
  const chars = line?.chars ?? clip.text.length
  const action = line?.ready
    ? <Button size="sm" variant="outline" onClick={play}>{playing ? <Pause /> : <Play />} {playing ? "Stop" : "Hear"}{line.duration ? <span className="text-muted-foreground tabular-nums">{secs(line.duration)}</span> : null}</Button>
    : !voice.settings.has_key ? null : (
      <AlertDialog>
        <AlertDialogTrigger asChild>
          <Button size="sm" variant="outline" disabled={busy}>{busy ? <Spinner /> : <Sparkles />} Make<span className="text-muted-foreground tabular-nums">{chars} characters</span></Button>
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Send {chars} characters to ElevenLabs?</AlertDialogTitle>
            <AlertDialogDescription>This spends credits on your account ({voice.settings.voice_name}, {voice.settings.model_id}). The answer is kept in work/voice/raw, so asking again for the same text is free.</AlertDialogDescription>
          </AlertDialogHeader>
          <p className="rounded-md bg-muted p-3 text-sm leading-relaxed">{clip.text}</p>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={make}>Send and make guide</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    )
  return (
    <Section title="Guide audio" actions={action}>
      {!line?.ready && !voice.settings.has_key && <p className="text-sm text-muted-foreground">Add an ElevenLabs key in <a className="underline" href="http://localhost:4780/voice" target="_blank" rel="noreferrer">guide voice settings</a> to hear how a paragraph could sound.</p>}
    </Section>
  )
}

function SoundInspector({ name, detail, onDetail }: Props) {
  const set = async (sound: string) => { try { onDetail(await api.settings(name, { sound })) } catch (e) { toast.error((e as Error).message) } }
  return (
    <Section title="Clean-up strength" actions={<span className="text-sm text-muted-foreground">whole video</span>}>
      <ToggleGroup type="single" variant="outline" size="sm" value={detail.cfg.sound} onValueChange={(v) => v && set(v)} className="w-full">
        {["A", "B"].map((v) => <ToggleGroupItem key={v} value={v} className="flex-1">{v}</ToggleGroupItem>)}
      </ToggleGroup>
      <p className="text-sm text-muted-foreground">Used by Export (studio sound). B is your saved choice for new projects.</p>
    </Section>
  )
}

function LookInspector({ name, detail, onDetail }: Props) {
  const looks = [["A", "oklch(0.55 0.05 60)"], ["A2", "oklch(0.55 0.05 230)"], ["A3", "oklch(0.55 0.04 150)"], ["B", "oklch(0.55 0.08 30)"]]
  const set = async (look: string) => { try { onDetail(await api.settings(name, { look })) } catch (e) { toast.error((e as Error).message) } }
  return (
    <>
      <Section title="Color look" actions={<span className="text-sm text-muted-foreground">whole video</span>}>
        <ToggleGroup type="single" variant="outline" value={detail.cfg.look} onValueChange={(v) => v && set(v)} className="grid w-full grid-cols-4 gap-2" spacing={2}>
          {looks.map(([v, c]) => (
            <ToggleGroupItem key={v} value={v} className="flex h-auto flex-col gap-1 p-1.5 data-[state=on]:border-primary">
              <span className="aspect-video w-full rounded-sm" style={{ background: c }} />
              <span className="text-[12px]">{v}</span>
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <p className="text-sm text-muted-foreground">Applied by Export. A2 is look A, cooler. The swatches only stand for the looks.</p>
      </Section>
      <Section title="Background additions" actions={<span className="text-sm text-muted-foreground">offered, not applied</span>}>
        <p className="text-sm text-muted-foreground">Neon sign, light bar, shelf, plants: still an experiment run from the command line.</p>
      </Section>
    </>
  )
}
