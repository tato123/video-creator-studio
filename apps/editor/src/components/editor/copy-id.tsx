import { Copy } from "lucide-react"
import { toast } from "sonner"
import { cn } from "cn"

/** People read "Beat 1 · Paragraph 2 · Take 3"; tools and files use b01-p2-t3. The id stays one click away. */
export function CopyId({ id, className, iconOnly }: { id: string; className?: string; iconOnly?: boolean }) {
  const copy = async (e: React.MouseEvent) => {
    e.stopPropagation()
    try { await navigator.clipboard.writeText(id); toast(`Copied ${id}`) } catch { toast.error("Could not copy " + id) }
  }
  return (
    <button type="button" onClick={copy} title={`Copy ${id}`} aria-label={`Copy id ${id}`}
      className={cn("inline-flex shrink-0 items-center gap-1 rounded px-1 py-0.5 font-mono text-[11px] text-muted-foreground hover:bg-accent hover:text-foreground", className)}>
      {!iconOnly && id}<Copy className="size-3" />
    </button>
  )
}
