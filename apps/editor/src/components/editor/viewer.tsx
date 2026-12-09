import * as React from "react"
import { ChevronLeft, ChevronRight, Frame, Maximize2, Pause, Play, Volume2, VolumeX, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { Kbd } from "@/components/ui/kbd"
import { type Clip, tc } from "@/lib/project"
import { cn } from "cn"
import type { Player } from "./player"

/** Something played on its own in the viewer instead of the timeline: one take, or a finished video from out/. */
export type Preview = { src: string; label: string; from?: number; to?: number }

/** The viewer is the picture and the transport, nothing else: what line this is lives in the inspector, and recording
 *  starts from the one Record button in the top bar (or R). A take or export previewed here plays over the timeline. */
export function Viewer({ clip, total, player, onStep, preview, onClosePreview }: {
  clip: Clip; total: number; player: Player; onStep: (d: number) => void; preview: Preview | null; onClosePreview: () => void
}) {
  const frame = React.useRef<HTMLDivElement>(null)
  const [muted, setMuted] = React.useState(false)
  React.useEffect(() => { if (player.video.current) player.video.current.muted = muted }, [muted, player.video])
  const [safe, setSafe] = useSafeAreas()

  return (
    <section className="flex h-full flex-col" aria-label="Viewer">
      <div className="flex min-h-0 flex-1 items-center justify-center bg-stage p-4">
        <div ref={frame} className="relative aspect-video max-h-full w-full max-w-full overflow-hidden rounded-sm bg-black ring-1 ring-border">
          {/* the timeline video stays mounted so playback survives a preview */}
          <video ref={player.video} playsInline preload="auto" className={cn("absolute inset-0 size-full object-contain", (preview || !clip.take) && "invisible")} />
          {!preview && !clip.take && <Missing clip={clip} />}
          {safe && <SafeAreas />}
          {preview && (
            <>
              <video key={preview.src} src={preview.src + (preview.from != null ? `#t=${preview.from},${preview.to}` : "")} controls autoPlay className="absolute inset-0 size-full bg-black object-contain" />
              <div className="absolute top-2 right-2 left-2 flex items-center gap-2">
                <span className="truncate rounded bg-black/60 px-2 py-1 text-xs text-white/85">{preview.label}</span>
                <Button size="icon-sm" variant="secondary" onClick={onClosePreview} aria-label="Back to the timeline" className="ml-auto"><X /></Button>
              </div>
            </>
          )}
        </div>
      </div>
      <footer className="flex h-12 shrink-0 items-center gap-1 border-t bg-panel px-3">
        <span className="w-24 font-mono text-sm tabular">{tc(player.time)}</span>
        <div className="flex flex-1 items-center justify-center gap-1">
          <IconBtn label="Previous paragraph" k="↑" onClick={() => onStep(-1)}><ChevronLeft /></IconBtn>
          <IconBtn label={player.playing ? "Pause" : "Play"} k="Space" onClick={() => { onClosePreview(); player.toggle() }} primary>{player.playing ? <Pause /> : <Play />}</IconBtn>
          <IconBtn label="Next paragraph" k="↓" onClick={() => onStep(1)}><ChevronRight /></IconBtn>
        </div>
        <span className="w-24 text-right font-mono text-xs text-muted-foreground tabular">{tc(total)}</span>
        <IconBtn label={safe ? "Hide safe areas" : "Show safe areas"} k="G" onClick={() => setSafe(!safe)} active={safe}><Frame /></IconBtn>
        <IconBtn label={muted ? "Sound on" : "Mute"} onClick={() => setMuted((m) => !m)}>{muted ? <VolumeX /> : <Volume2 />}</IconBtn>
        <IconBtn label="Full screen" onClick={() => frame.current?.requestFullscreen()}><Maximize2 /></IconBtn>
      </footer>
    </section>
  )
}

/** Broadcast safe areas for 16:9 HD (SMPTE ST 2046-1): action safe 93 %, title safe 90 %, plus thirds and a center cross
 *  for placing the camera. Drawn over the picture only; never rendered into the cut. On or off is remembered; G toggles. */
const SAFE_KEY = "studio.safeAreas"
export function useSafeAreas() {
  const [on, setOn] = React.useState(() => { try { return localStorage.getItem(SAFE_KEY) === "1" } catch { return false } })
  const set = React.useCallback((v: boolean) => { setOn(v); try { localStorage.setItem(SAFE_KEY, v ? "1" : "0") } catch { /* private mode */ } }, [])
  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "g" || e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input,textarea,[contenteditable=true]")) return
      setOn((v) => { try { localStorage.setItem(SAFE_KEY, v ? "0" : "1") } catch { /* private mode */ } return !v })
    }
    window.addEventListener("keydown", onKey); return () => window.removeEventListener("keydown", onKey)
  }, [])
  return [on, set] as const
}

function SafeAreas() {
  const line = "absolute border-white/45"
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <div className={cn(line, "inset-[3.5%] border border-dashed")} title="Action safe" />
      <div className={cn(line, "inset-[5%] border")} />
      <span className="absolute top-[5%] left-[5%] px-1 text-[10px] text-white/55">Title safe</span>
      <span className="absolute top-[3.5%] right-[3.5%] px-1 text-[10px] text-white/45">Action safe</span>
      {[33.333, 66.667].map((p) => <React.Fragment key={p}>
        <div className="absolute inset-y-0 border-l border-white/15" style={{ left: p + "%" }} />
        <div className="absolute inset-x-0 border-t border-white/15" style={{ top: p + "%" }} />
      </React.Fragment>)}
      <div className="absolute top-1/2 left-1/2 h-6 w-px -translate-1/2 bg-white/50" />
      <div className="absolute top-1/2 left-1/2 h-px w-6 -translate-1/2 bg-white/50" />
    </div>
  )
}

function IconBtn({ label, k, onClick, primary, active, children }: { label: string; k?: string; onClick?: () => void; primary?: boolean; active?: boolean; children: React.ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant={primary ? "secondary" : "ghost"} size={primary ? "icon" : "icon-sm"} aria-label={label} aria-pressed={active} onClick={onClick} className={cn(primary && "rounded-full", active && "bg-accent text-primary")}>{children}</Button>
      </TooltipTrigger>
      <TooltipContent>{label} {k && <Kbd>{k}</Kbd>}</TooltipContent>
    </Tooltip>
  )
}

function Missing({ clip }: { clip: Clip }) {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-[repeating-linear-gradient(135deg,transparent_0_10px,oklch(1_0_0/3%)_10px_20px)] px-[12%] text-center">
      <p className="text-[clamp(12px,1.6vw,18px)] leading-snug text-white/80">{clip.text}</p>
      <span className="flex items-center gap-1.5 text-xs text-white/55">Not recorded yet. Press <Kbd>R</Kbd> to record it.</span>
    </div>
  )
}
