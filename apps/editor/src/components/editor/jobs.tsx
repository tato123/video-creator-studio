import * as React from "react"
import { toast } from "sonner"
import { api, type Job } from "@/lib/api"

export const STEP_NAMES: Record<string, string> = {
  edit_all: "Build draft", finish_all: "Export", cut: "Cut", analyze: "Analyze takes", align: "Line up words", plan: "Plan the edit",
  graphics: "Render graphics", frames: "Render frames", browser: "Film web pages", looks: "Color looks", sound: "Clean sound", final: "Final cut", voice_all: "Guide audio for all lines",
}

/** Steps run on the server as `studio <step>`, one at a time per project (POST /api/p/<name>/jobs); the log is followed by polling. */
export function useJobs(name: string, running: string | null, onEnd: () => void) {
  const [job, setJob] = React.useState<Job | null>(null)
  const [history, setHistory] = React.useState<Job[]>([])
  const [log, setLog] = React.useState<string[]>([])
  const end = React.useRef(onEnd); end.current = onEnd

  const follow = React.useCallback((id: string) => {
    let from = 0, stop = false
    const tick = async () => {
      if (stop) return
      try {
        const j = await api.job(id, from)
        from = j.n; setLog((l) => [...l, ...j.log]); setJob(j)
        if (j.state !== "running") {
          setHistory((h) => [j, ...h]); setJob(null); end.current()
          const what = STEP_NAMES[j.step] ?? j.step
          if (j.state === "done") toast.success(what + " finished"); else toast.error(what + (j.state === "stopped" ? " stopped" : " failed"), { description: "See the Log tab." })
          return
        }
      } catch { /* server restarting: try again */ }
      setTimeout(tick, 700)
    }
    tick()
    return () => { stop = true }
  }, [])

  React.useEffect(() => { if (running && !job) return follow(running) }, [running]) // a job started before this page opened

  const run = React.useCallback(async (step: string, args: Record<string, unknown> = {}) => {
    try { const j = await api.run(name, step, args); setLog((l) => [...l, ""]); setJob(j); follow(j.id) }
    catch (e) { toast.error((e as Error).message) }
  }, [name, follow])
  const stop = React.useCallback(() => { if (job) api.stop(job.id) }, [job])
  return { job, history, log, run, stop }
}
export type Jobs = ReturnType<typeof useJobs>
