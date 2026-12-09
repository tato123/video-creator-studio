import * as React from "react"
import type { Phrase } from "@/lib/api"
import { cn } from "cn"

/** A line's delivery marks drawn, not typed: stressed words emphasised, pauses as short and long bars. */
/** quiet: for long lists, stress is only weight and pauses are faint, so a page of script does not shout. */
export function Phrases({ phr, className, stressClass, rows, quiet }: { phr: Phrase[]; className?: string; stressClass?: string; rows?: boolean; quiet?: boolean }) {
  const pause = (p: number) => p ? <span aria-label={p === 2 ? "long pause" : "short pause"} className={cn("mx-1 inline-block h-[0.7em] rounded-full bg-current", quiet ? "opacity-15" : "opacity-30", p === 2 ? "w-[0.7em]" : "w-[0.25em]")} /> : null
  const words = (ph: Phrase) => ph.w.map(([w, , s], i) => (
    <React.Fragment key={i}>{i > 0 && " "}{s ? <strong className={stressClass ?? (quiet ? "font-semibold text-foreground" : "font-semibold text-foreground underline decoration-primary/60 decoration-2 underline-offset-3")}>{w}</strong> : w}</React.Fragment>
  ))
  if (rows) return <div className={cn("flex flex-col gap-1", className)}>{phr.map((ph, i) => <p key={i}>{words(ph)}{pause(ph.p)}</p>)}</div>
  return <p className={className}>{phr.map((ph, i) => <React.Fragment key={i}>{words(ph)}{pause(ph.p)}{" "}</React.Fragment>)}</p>
}
