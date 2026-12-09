import * as React from "react"
import { api } from "@/lib/api"
import { clipAt, type Clip } from "@/lib/project"

/** Plays the timeline from the takes themselves: each line is its picked take, from the segment's start for the clip's length.
 *  A line with no take holds its place in black for as long as it would take to say. */
export function usePlayer(name: string, clips: Clip[], total: number) {
  const video = React.useRef<HTMLVideoElement>(null)
  const [time, setTime] = React.useState(0)
  const [playing, setPlaying] = React.useState(false)
  const t = React.useRef(0), src = React.useRef(""), list = React.useRef(clips)
  list.current = clips

  const show = React.useCallback((s: number, play: boolean) => {
    const v = video.current, c = clipAt(list.current, s)
    if (!v || !c) return
    if (!c.take) { if (!v.paused) v.pause(); return }
    const url = api.takeUrl(name, c.take.file)
    if (src.current !== url) { v.src = url; src.current = url }
    const want = c.take.start + (s - c.start)
    if (Math.abs(v.currentTime - want) > 0.25) v.currentTime = want
    if (play && v.paused) v.play().catch(() => {})
    if (!play && !v.paused) v.pause()
  }, [name])

  const seek = React.useCallback((s: number) => {
    const n = Math.max(0, Math.min(total - 0.001, s)); t.current = n; setTime(n); show(n, playing)
  }, [total, show, playing])

  React.useEffect(() => {
    if (!playing) { show(t.current, false); return }
    let last = performance.now(), raf = 0
    const tick = (now: number) => {
      const c = clipAt(list.current, t.current), v = video.current
      let n = t.current
      if (!c) return
      if (c.take && v) { if (!v.paused && v.readyState >= 2) n = c.start + (v.currentTime - c.take.start) }
      else n += (now - last) / 1000
      last = now
      if (n >= c.start + c.dur - 0.01) n = c.start + c.dur + 0.001 // on to the next line
      if (n >= total) { t.current = 0; setTime(0); setPlaying(false); return }
      t.current = n; setTime(n); show(n, true)
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing, total, show])

  // when the picked take or the clip lengths change, show the right frame again
  React.useEffect(() => { show(t.current, playing) }, [clips])

  return { video, time, playing, setPlaying, seek, toggle: () => setPlaying((p) => !p) }
}
export type Player = ReturnType<typeof usePlayer>
