import * as React from "react"
import { Link, useNavigate } from "@tanstack/react-router"
import { AlertTriangle, FolderOpen, MoreHorizontal, Plus } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Spinner } from "@/components/ui/spinner"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { api, ago, type Brief, type State } from "@/lib/api"

/** Every project this machine knows (.studio/projects.json), newest work first. */
export function Projects() {
  const [state, setState] = React.useState<State | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [adding, setAdding] = React.useState(false)
  const load = React.useCallback(() => api.state().then((s) => { setState(s); setError(null) }, (e) => setError(e.message)), [])
  React.useEffect(() => { load(); window.addEventListener("focus", load); return () => window.removeEventListener("focus", load) }, [load])
  const rows = [...(state?.projects ?? [])].sort((a, b) => (b.changed ?? 0) - (a.changed ?? 0))

  return (
    <div className="min-h-svh bg-background">
      <header className="flex h-12 items-center gap-3 border-b bg-panel px-4">
        <div aria-hidden className="flex size-6 items-center justify-center rounded-md bg-primary text-[12px] font-bold text-primary-foreground">V</div>
        <h1 className="text-sm font-medium">Video Creator Studio</h1>
        <Button size="sm" className="ml-auto" onClick={() => setAdding(true)}><Plus /> New project</Button>
      </header>
      <main className="mx-auto max-w-6xl p-6">
        <h2 className="mb-4 text-xs font-semibold tracking-wide text-muted-foreground uppercase">Projects</h2>
        {error && <p className="text-destructive">{error}. Is the API running? <code>npm run dev</code> starts it on :4780.</p>}
        {!state && !error && <p className="flex items-center gap-2 text-muted-foreground"><Spinner /> Loading…</p>}
        {state && !rows.length && <p className="text-muted-foreground">No projects yet. Start one from a script with New project.</p>}
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {rows.map((p) => <Card key={p.name} p={p} onChanged={load} />)}
        </ul>
      </main>
      <NewProject open={adding} onOpenChange={setAdding} home={state?.home ?? "~"} />
    </div>
  )
}

function Card({ p, onChanged }: { p: Brief; onChanged: () => void }) {
  const pct = p.lines ? Math.round(((p.recorded ?? 0) / p.lines) * 100) : 0
  const forget = async () => { await api.forget(p.name); toast(`${p.title ?? p.name} removed from the list. Its files are untouched.`); onChanged() }
  return (
    <li className="group relative flex flex-col gap-3 rounded-lg border bg-panel p-4 transition-colors hover:border-ring">
      {p.ok ? <Link to="/p/$name" params={{ name: p.name }} className="absolute inset-0 rounded-lg" aria-label={"Open " + (p.title ?? p.name)} /> : null}
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-medium">{p.title ?? p.name}</h3>
          <p className="truncate font-mono text-[12px] text-muted-foreground" title={p.root}>{p.root.replace(/^\/Users\/[^/]+/, "~")}</p>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild><Button size="icon-sm" variant="ghost" className="relative z-10" aria-label="More"><MoreHorizontal /></Button></DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => api.reveal(p.root)}><FolderOpen /> Show in Finder</DropdownMenuItem>
            <DropdownMenuItem onSelect={forget}>Remove from list (keeps files)</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {p.ok ? (
        <>
          <div className="flex flex-col gap-1.5">
            <div className="flex justify-between text-xs text-muted-foreground"><span>{p.recorded} / {p.lines} lines recorded</span><span>{p.takes} takes</span></div>
            <div className="h-1 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: pct + "%" }} /></div>
          </div>
          <div className="flex gap-3 text-xs text-muted-foreground">
            <span>{p.words} words</span>
            <span>{p.planned ? "edit planned" : "not planned yet"}</span>
            <span>{p.cuts ? `${p.cuts} export${p.cuts === 1 ? "" : "s"}` : "no exports"}</span>
            <span className="ml-auto">{ago(p.changed)}</span>
          </div>
          {!!p.problems && <p className="flex items-center gap-1.5 text-xs text-warning"><AlertTriangle className="size-3" /> {p.problems} problem{p.problems === 1 ? "" : "s"} in the script or marks</p>}
        </>
      ) : <p className="text-xs text-destructive">{p.error ?? "The folder is missing or is not a project any more."}</p>}
    </li>
  )
}

function NewProject({ open, onOpenChange, home }: { open: boolean; onOpenChange: (o: boolean) => void; home: string }) {
  const [mode, setMode] = React.useState<"new" | "add">("new")
  const [folder, setFolder] = React.useState("")
  const [title, setTitle] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const navigate = useNavigate()
  const go = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true)
    try { const r = await api.create(mode, folder, title); onOpenChange(false); navigate({ to: "/p/$name", params: { name: r.name } }) }
    catch (err) { toast.error((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form onSubmit={go} className="flex flex-col gap-4">
          <DialogHeader>
            <DialogTitle>Project</DialogTitle>
            <DialogDescription>A project is any folder with studio.project.json. Its script goes in script.md.</DialogDescription>
          </DialogHeader>
          <ToggleGroup type="single" variant="outline" size="sm" value={mode} onValueChange={(v) => v && setMode(v as "new" | "add")} className="w-full">
            <ToggleGroupItem value="new" className="flex-1">Start a new one</ToggleGroupItem>
            <ToggleGroupItem value="add" className="flex-1">Add an existing folder</ToggleGroupItem>
          </ToggleGroup>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="folder">Folder</Label>
            <Input id="folder" value={folder} onChange={(e) => setFolder(e.target.value)} placeholder={home + "/Movies/my-video"} className="font-mono text-xs" autoFocus />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="title">Title <span className="text-muted-foreground">(optional)</span></Label>
            <Input id="title" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <DialogFooter>
            <Button type="submit" disabled={busy || !folder.trim()}>{busy && <Spinner />} {mode === "new" ? "Create" : "Add"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
