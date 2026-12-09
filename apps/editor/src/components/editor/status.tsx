import { cn } from "cn"

/** The one status vocabulary, used by the script, the timeline, takes and jobs.
 *  Always a shape plus a word (never colour alone): ready = filled, attention = ring in warning, missing = dashed hollow. */
export type Status = "ok" | "pace" | "missing"
export const statusLabel: Record<Status, string> = { ok: "Recorded", pace: "Off pace", missing: "Not recorded" }

export function StatusDot({ status, className }: { status: Status; className?: string }) {
  return (
    <span aria-label={statusLabel[status]} title={statusLabel[status]}
      className={cn("inline-block size-2 shrink-0 rounded-full",
        status === "ok" && "bg-muted-foreground/60",
        status === "pace" && "border-2 border-warning",
        status === "missing" && "border border-dashed border-muted-foreground",
        className)} />
  )
}
