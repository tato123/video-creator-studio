import * as React from "react"
import { Link, useNavigate } from "@tanstack/react-router"
import { Check, ChevronDown, Circle, Command as CommandIcon, ExternalLink, LayoutGrid, Scissors, Square, Upload } from "lucide-react"
import { Button } from "@/components/ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog"
import { Kbd } from "@/components/ui/kbd"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { Spinner } from "@/components/ui/spinner"
import { api, type Brief, type Detail } from "@/lib/api"
import { STEP_NAMES, type Jobs } from "./jobs"

export type Confirm = "edit_all" | "finish_all" | null
export const CONFIRM: Record<"edit_all" | "finish_all", { title: string; body: (d: Detail) => string; go: string }> = {
  edit_all: { title: "Build a draft video?", go: "Build draft",
    body: (d) => `Joins the takes in the cut into one video, out/cut-1.mp4, with the graphics${d.steps.browser_lines ? " and web pages" : ""} timed to what you said. The timing of the graphics (the edit plan) is worked out again from your takes, replacing the current one. Color and sound are not touched yet: Export does that.` },
  finish_all: { title: "Export the finished video?", go: "Export",
    body: (d) => `Takes the draft, applies color look ${d.cfg.look} and cleans the sound (strength ${d.cfg.sound}), and saves out/cut-2.mp4. Build a draft first if you changed takes since the last one. Nothing is sent anywhere.` },
}

/** Premiere/CapCut header: which project, Record, what is rendering, and Export. */
export function TopBar({ name, detail, jobs, confirm, onConfirm, onRecord, onCommand }: {
  name: string; detail: Detail; jobs: Jobs; confirm: Confirm; onConfirm: (c: Confirm) => void; onRecord: () => void; onCommand: () => void
}) {
  const [projects, setProjects] = React.useState<Brief[]>([])
  const navigate = useNavigate()
  const j = jobs.job
  return (
    <header className="flex h-11 shrink-0 items-center gap-2 border-b bg-panel px-2">
      <Button asChild variant="ghost" size="icon-sm" aria-label="All projects"><Link to="/"><LayoutGrid /></Link></Button>
      <DropdownMenu onOpenChange={(o) => o && api.state().then((s) => setProjects(s.projects), () => {})}>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="sm" className="font-medium">{detail.title} <ChevronDown className="text-muted-foreground" /></Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-72">
          <DropdownMenuLabel>Switch project</DropdownMenuLabel>
          {projects.filter((p) => p.ok).map((p) => (
            <DropdownMenuItem key={p.name} inset={p.name !== name} onSelect={() => navigate({ to: "/p/$name", params: { name: p.name } })}>
              {p.name === name && <Check />} <span className="truncate">{p.title ?? p.name}</span>
            </DropdownMenuItem>
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem inset onSelect={() => navigate({ to: "/" })}>All projects…</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <div className="flex flex-1 justify-center">
        <Button variant="outline" size="sm" onClick={onCommand} className="w-72 justify-start text-muted-foreground">
          <CommandIcon /> Jump to a line or run anything… <Kbd className="ml-auto">⌘K</Kbd>
        </Button>
      </div>

      <Tip text="Record the selected paragraph in the recorder window" k="R">
        <Button variant="outline" onClick={onRecord}><Circle className="fill-rec text-rec" /> Record <ExternalLink className="opacity-60" /></Button>
      </Tip>
      {j ? (
        <div className="flex items-center gap-2 rounded-md border px-2 py-1" role="status">
          <Spinner className="size-3.5 text-primary" />
          <span className="max-w-56 truncate text-xs">{STEP_NAMES[j.step] ?? j.step} · {jobs.log[jobs.log.length - 1] || "starting"}</span>
          <Button size="icon-xs" variant="ghost" aria-label="Stop" onClick={jobs.stop}><Square /></Button>
        </div>
      ) : (
        <Tip text="Join the takes in the cut into a draft video with the graphics timed to them (out/cut-1.mp4)">
          <Button variant="outline" onClick={() => onConfirm("edit_all")}><Scissors /> Build draft</Button>
        </Tip>
      )}
      <Tip text="The finished video: the draft with color and sound cleanup (out/cut-2.mp4)">
        <Button onClick={() => onConfirm("finish_all")} disabled={!!j}><Upload /> Export</Button>
      </Tip>

      <AlertDialog open={!!confirm} onOpenChange={(o) => !o && onConfirm(null)}>
        {confirm && (
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{CONFIRM[confirm].title}</AlertDialogTitle>
              <AlertDialogDescription>{CONFIRM[confirm].body(detail)} It runs in the background; follow it in the Log tab.</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Cancel</AlertDialogCancel>
              <AlertDialogAction onClick={() => { jobs.run(confirm); onConfirm(null) }}>{CONFIRM[confirm].go}</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        )}
      </AlertDialog>
    </header>
  )
}

function Tip({ text, k, children }: { text: string; k?: string; children: React.ReactElement }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent className="max-w-64">{text} {k && <Kbd>{k}</Kbd>}</TooltipContent>
    </Tooltip>
  )
}
