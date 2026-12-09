import { cn } from "cn"

/** delivery.md is Markdown with two extra marks: one row per phrase, **bold** for stress, " /" a short pause and " //" a
 *  long one. This draws that text as it reads, so the saved script and an edit in progress look the same. */
export function MarksView({ text, className }: { text: string; className?: string }) {
  const rows = text.split("\n").map((r) => r.trimEnd()).filter((r) => r.trim())
  if (!rows.length) return <p className={cn("text-muted-foreground", className)}>Empty.</p>
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      {rows.map((row, i) => {
        let t = row, p = 0
        if (t.endsWith("//")) { p = 2; t = t.slice(0, -2) } else if (t.endsWith("/")) { p = 1; t = t.slice(0, -1) }
        return (
          <p key={i}>
            {t.trim().split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((s, j) =>
              s.startsWith("**") && s.endsWith("**") && s.length > 4
                ? <strong key={j} className="font-semibold text-foreground underline decoration-primary/60 decoration-2 underline-offset-3">{s.slice(2, -2)}</strong>
                : <span key={j}>{s}</span>)}
            {p > 0 && <span aria-label={p === 2 ? "long pause" : "short pause"} title={p === 2 ? "long pause" : "short pause"} className={cn("mx-1 inline-block h-[0.7em] rounded-full bg-current opacity-30", p === 2 ? "w-[0.7em]" : "w-[0.25em]")} />}
          </p>
        )
      })}
    </div>
  )
}
