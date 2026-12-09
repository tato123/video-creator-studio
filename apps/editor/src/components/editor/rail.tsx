import { Film, FolderOutput, ScrollText, Settings } from "lucide-react"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { Kbd } from "@/components/ui/kbd"
import { cn } from "cn"

export type RailId = "script" | "takes" | "exports"
export const RAIL: { id: RailId; label: string; icon: typeof Film; key: string }[] = [
  { id: "script", label: "Script", icon: ScrollText, key: "1" },
  { id: "takes", label: "Takes", icon: Film, key: "2" },
  { id: "exports", label: "Exports", icon: FolderOutput, key: "3" },
]

/** CapCut-style asset rail: it only changes what the left panel shows. The viewer, inspector and timeline stay put. */
export function Rail({ value, onChange }: { value: RailId; onChange: (v: RailId) => void }) {
  return (
    <nav aria-label="Library" className="flex w-14 shrink-0 flex-col items-center gap-1 border-r bg-panel py-2">
      {RAIL.map(({ id, label, icon: Icon, key }) => (
        <Tooltip key={id}>
          <TooltipTrigger asChild>
            <button type="button" onClick={() => onChange(id)} aria-pressed={value === id}
              className={cn("flex w-12 flex-col items-center gap-1 rounded-md py-2 text-[11px] text-muted-foreground transition-colors hover:bg-accent hover:text-foreground", value === id && "bg-accent text-foreground")}>
              <Icon className="size-4.5" aria-hidden />
              {label}
            </button>
          </TooltipTrigger>
          <TooltipContent side="right">{label} <Kbd>{key}</Kbd></TooltipContent>
        </Tooltip>
      ))}
      <div className="flex-1" />
      <Tooltip>
        <TooltipTrigger asChild>
          <a href="http://localhost:4780/voice" target="_blank" rel="noreferrer" aria-label="Guide voice settings" className="flex size-10 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground">
            <Settings className="size-4.5" aria-hidden />
          </a>
        </TooltipTrigger>
        <TooltipContent side="right">Guide voice and ElevenLabs key (opens the classic settings page)</TooltipContent>
      </Tooltip>
    </nav>
  )
}
