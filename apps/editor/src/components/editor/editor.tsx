import * as React from "react"
import { Link } from "@tanstack/react-router"
import { toast } from "sonner"
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable"
import { Button } from "@/components/ui/button"
import { Spinner } from "@/components/ui/spinner"
import { api, type Take } from "@/lib/api"
import { clipAt, lineLabel, takeLabel, useProject } from "@/lib/project"
import { TopBar, type Confirm } from "./top-bar"
import { Rail, RAIL, type RailId } from "./rail"
import { LeftPanel } from "./left-panel"
import { Viewer, type Preview } from "./viewer"
import { Inspector } from "./inspector"
import { Dock } from "./dock"
import { CommandMenu } from "./command-menu"
import { useJobs } from "./jobs"
import { usePlayer } from "./player"


/** One workspace, like an NLE: library on the left, viewer in the middle, inspector on the right, timeline below. */
export function Editor({ name, line }: { name: string; line?: string }) {
  const project = useProject(name)
  const { detail, error } = project
  if (error && !detail) return (
    <div className="flex h-svh flex-col items-center justify-center gap-3 text-center">
      <p className="text-destructive">{error}</p>
      <p className="max-w-md text-muted-foreground">Is the API running? <code>npm run dev</code> starts it on :4780.</p>
      <Button asChild variant="outline"><Link to="/">All projects</Link></Button>
    </div>
  )
  if (!detail || !project.clips.length) return <div className="flex h-svh items-center justify-center gap-2 text-muted-foreground"><Spinner /> {detail ? "This project has no script lines yet." : "Opening " + name + "…"}</div>
  return <Workspace name={name} project={project} line={line} />
}

function Workspace({ name, project, line }: { name: string; project: ReturnType<typeof useProject>; line?: string }) {
  const { detail, clips, total, log, voice, reload, setDetail } = project
  const player = usePlayer(name, clips, total)
  const [selected, setSelected] = React.useState(() => clips.find((c) => c.id === line)?.id ?? clips[0].id) // ?line= from the recorder's back link
  const [rail, setRail] = React.useState<RailId>("script")
  const [takeSel, setTakeSel] = React.useState<string | null>(null) // the take whose details the inspector shows; null = the one in the cut
  const [cmd, setCmd] = React.useState(false)
  const [preview, setPreview] = React.useState<Preview | null>(null)
  const [confirm, setConfirm] = React.useState<Confirm>(null)
  const jobs = useJobs(name, detail!.job, reload)

  const clip = clips.find((c) => c.id === selected) ?? clips[0]
  const select = React.useCallback((id: string) => {
    const c = clips.find((x) => x.id === id); if (!c) return
    setSelected(id); setTakeSel(null); setPreview(null); player.seek(c.start)
  }, [clips, player.seek])
  const selectTake = React.useCallback((line: string, take: string) => { if (line !== selected) select(line); setTakeSel(take) }, [selected, select])

  // the playhead drives the selection while playing, as in any editor
  React.useEffect(() => { if (player.playing) { const c = clipAt(clips, player.time); if (c && c.id !== selected) setSelected(c.id) } }, [player.time, player.playing])

  const step = React.useCallback((d: number) => {
    const i = clips.findIndex((c) => c.id === selected)
    select(clips[Math.min(clips.length - 1, Math.max(0, i + d))].id)
  }, [clips, selected, select])

  const record = React.useCallback((line = selected) => {
    player.setPlaying(false)
    window.open(api.recorderUrl(name, line), "studio-recorder-" + name) // one recorder window per project; takes it saves show up here on focus
  }, [name, selected, player.setPlaying])
  // the recorder window talks back: each saved take reloads the timeline, and "← Project" lands on the line it was at
  const fresh = React.useRef(0), selectRef = React.useRef(select); selectRef.current = select
  React.useEffect(() => {
    const c = clips.find((x) => x.id === selected); if (c && c.start) player.seek(c.start)
    const on = (e: MessageEvent) => {
      if (e.origin !== location.origin || e.data?.studio !== name) return
      if (e.data.type === "take") { fresh.current++; reload() }
      if (e.data.type === "back") {
        reload(); if (e.data.line) selectRef.current(e.data.line)
        if (fresh.current) toast(`${fresh.current} new take${fresh.current === 1 ? "" : "s"} from the recorder ${fresh.current === 1 ? "is" : "are"} in the cut.`)
        fresh.current = 0
      }
    }
    window.addEventListener("message", on); return () => window.removeEventListener("message", on)
  }, [name, reload])
  const previewTake = React.useCallback((t: Take) => {
    const seg = t.segments.find((s) => s.piece === selected) ?? t.segments[0]
    player.setPlaying(false)
    setPreview({ src: api.takeUrl(name, t.file), label: `${takeLabel(t.id)} · ${lineLabel(seg?.piece ?? t.line)}`, from: seg?.start, to: seg?.end })
  }, [name, selected, player.setPlaying])

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement).closest("input,textarea,[contenteditable=true]")
      if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); setCmd((o) => !o); return }
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key === " ") { e.preventDefault(); setPreview(null); player.toggle() }
      else if (e.key === "ArrowDown" || e.key === "ArrowRight") { e.preventDefault(); step(1) }
      else if (e.key === "ArrowUp" || e.key === "ArrowLeft") { e.preventDefault(); step(-1) }
      else if (e.key === "r") { e.preventDefault(); record() }
      else { const r = RAIL.find((x) => x.key === e.key); if (r) setRail(r.id) }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [step, player.toggle])

  return (
    <div className="flex h-svh flex-col bg-background text-sm">
      <TopBar name={name} detail={detail!} jobs={jobs} confirm={confirm} onConfirm={setConfirm} onRecord={() => record()} onCommand={() => setCmd(true)} />
      <div className="flex min-h-0 flex-1">
        <Rail value={rail} onChange={setRail} />
        <ResizablePanelGroup orientation="vertical" className="min-w-0 flex-1">
          <ResizablePanel defaultSize="66%" minSize="35%">
            <ResizablePanelGroup orientation="horizontal">
              <ResizablePanel defaultSize="26%" minSize="18%" className="bg-panel">
                <LeftPanel rail={rail} name={name} detail={detail!} clips={clips} log={log} selected={selected} selectedTake={takeSel} onSelect={select} onSelectTake={selectTake} onPreviewTake={previewTake} onPreview={(p) => { player.setPlaying(false); setPreview(p) }} />
              </ResizablePanel>
              <ResizableHandle />
              <ResizablePanel defaultSize="50%" minSize="30%">
                <Viewer clip={clip} total={total} player={player} onStep={step} preview={preview} onClosePreview={() => setPreview(null)} />
              </ResizablePanel>
              <ResizableHandle />
              <ResizablePanel defaultSize="24%" minSize="18%" className="bg-panel">
                <Inspector name={name} clip={clip} detail={detail!} log={log} voice={voice} selectedTake={takeSel} onSelectTake={selectTake} onPreviewTake={previewTake} onDetail={(d) => { setDetail(d); reload() }} onVoiceChanged={reload} />
              </ResizablePanel>
            </ResizablePanelGroup>
          </ResizablePanel>
          <ResizableHandle />
          <ResizablePanel defaultSize="34%" minSize="20%" className="bg-panel">
            <Dock clips={clips} total={total} jobs={jobs} time={player.time} selected={selected} voice={voice}
              onSeek={(t) => { setPreview(null); player.seek(t); setSelected(clipAt(clips, t).id) }} onSelect={select} />
          </ResizablePanel>
        </ResizablePanelGroup>
      </div>
      <CommandMenu open={cmd} onOpenChange={setCmd} clips={clips} onSelect={select}
        actions={{ record: () => record(), updateCut: () => setConfirm("edit_all"), export: () => setConfirm("finish_all") }} />
    </div>
  )
}
