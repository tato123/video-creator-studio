# Studio editor: design system

One workspace per project, laid out like a video editor (Premiere, Resolve, CapCut, Descript). Nothing is a page you
go to; everything is something you do to the selected line.

## Layout (fixed zones, all `resizable`)

| Zone | What it is | Borrowed from |
|---|---|---|
| Header | project switcher, ⌘K, render status, **Export** (the only primary button) | Premiere header, Vercel status |
| Rail | Script · Takes · Graphics · Sound · Look · Files: changes only the left panel | CapCut asset tabs |
| Left panel | the **script is the document**: beats, lines, marks drawn inline | Descript |
| Viewer | Programme ⇄ Record (the teleprompter replaces the picture) | Resolve viewer, recorder |
| Inspector | Line · Sound · Look for the selection; takes as auditions with one pick | Resolve "pages are inspectors", FCP auditions |
| Dock | Timeline · Jobs · Log | NLE timeline, Vercel log |

Selection is global: script, timeline, takes and ⌘K all select the same line; the playhead selects while playing.
The old steps (analyze, align, plan, cut, sound, looks) are **background renders**: "Build draft" re-runs them into out/cut-1.mp4; Export adds color and sound cleanup (cut-2.mp4).

## Tokens (`src/styles.css`)

Stock shadcn variables, dark only, plus five additions:

- `--panel`: panels sit one step above `--background` (the viewer surround)
- `--primary`: selection, playhead, the one main action. Nothing else is blue.
- `--warning`: "look at this" (off pace, out of date). `--destructive` only for failures.
- `--rec`: recording only.
- `--track-camera / vo / graphic / audio / guide`: one colour per kind of clip, reused in script and inspector.

## Status: three states, shape first

| State | Mark | Where |
|---|---|---|
| Recorded / done | small filled grey dot | script, takes, jobs |
| Needs attention | warning ring; warning bar on the clip | off pace, stale |
| Missing | dashed hollow dot; hatched clip | not recorded |

Running = `Spinner`. Failed = `destructive` icon + "see log".

## Type and density

Dense but readable: the root is 14 px, so `text-sm` is 12.25 px and `text-xs` 10.5 px, and spacing scales with it. 13 px was
too small and thin for Jonathan to read comfortably. Body weight is 450 with the browser's own smoothing, because light text on
a dark surround thins out at 400. Inter (drawn for small screen text; `cv11` single-storey a), 13 px script, Geist Mono with tabular numbers for ids,
timecode and logs (inspector values use Inter with tabular numbers, so one column has one typeface). Text that must be
read is at least 12 px (`text-sm`); `text-xs` is for badges only.

Contrast: mid-dark greys like Resolve, Premiere and Final Cut, never near-black chrome (it was 0.12 / 0.175 and was hard
to see). Stage behind the picture 0.205, base 0.225, panel 0.26, card 0.30, muted 0.335, accent 0.385: each step about
1.15:1. Text 0.93 (12.6:1 on panels, not pure white, which halates), secondary 0.80 (8.3:1), borders 14 % white,
inputs 24 %. Dimmed timeline items stay at 70 % so their labels still read. Shadows only on popovers and dialogs.
Beat tints mix in oklab so each beat keeps its own hue. Values and sources: research of 2026-12 (CapCut, Resolve,
Premiere, Final Cut, Figma; WCAG and APCA). Panel headers about 30 px, controls `size="sm"`.

Inspector: each section is a header row (title left, its actions right) over its content. Takes are a comparison list,
one row per take (play, name, length, pace tick on a shared scale, wpm); the take in the cut has the Voice track's
green bar and "In cut"; blue means only "selected". One action under the list, "Use Take N in the cut", with the
length change.
Explanations go in tooltips and empty states, not in permanent labels. Icon buttons always have a
tooltip, with its key (`Kbd`).

## Beats

A beat is always written out ("Beat 3 · What 7.0 was missing"), never "B3". Each beat has a colour (`--beat-1`…`--beat-8`,
cycling; `beatColor`, `tint` in `lib/project.ts`) that groups its lines everywhere: a rounded, tinted card per beat (with
its header, which stays in view while scrolling) in the script, a labelled lane plus a faint band down every track on the timeline, a stripe under each picture clip,
and a dot in the inspector. Beat colours are for grouping only; status keeps `warning`, selection keeps `primary`.

## Names, not ids

People read "Beat 1 · Paragraph 2 · Take 3"; files, tools and the command line use `b01-p2-t3`. Labels come from
`lineLabel`, `paraLabel` and `takeLabel` in `lib/project.ts` (short forms "P2" and "T3" only where a timeline clip is too
narrow). The id is never the headline: it appears in tooltips and in `CopyId`, which copies it with one click (next to
the paragraph in the inspector, and on hover on each take). Ids stay searchable in the command menu.

## Rules

- One primary button on screen (Export). One Record button, in the top bar (R): it records the selected paragraph. Nothing else
  on screen says Record; a missing paragraph says "Press R to record it".
- Focus by contrast: on the timeline everything belonging to the selected paragraph (its beat, graphic, picture, take,
  guide) is at full strength and the rest at 45 %. Hover lifts any item to full with a light ring; every item is clickable
  and selects its paragraph. Buttons look like buttons (filled or outlined, never bare text) and brighten on hover.
- Choosing is not changing. Clicking a take (a chip in the inspector or the Takes panel) shows its details: length, pace,
  pauses held, longest run, when it was recorded; "Use in cut" is a separate button. Editing the script is a separate
  mode: a paragraph's delivery.md block reads as rendered Markdown, Edit shows the text with a live preview, and
  "Update script" saves it.
- Say a thing once. The viewer shows the picture and the transport only: which paragraph it is lives in the inspector,
  the running time in the viewer footer. US English throughout (color, center).
- Paid actions (guide voice, speech-to-text) go through `AlertDialog` showing what is sent and how much.
- Keys: Space play, ↑/↓ previous/next line, R record mode, ⌘K everything.

## Components used

`resizable tabs toggle-group button badge tooltip kbd slider scroll-area dropdown-menu command dialog alert-dialog
sonner progress spinner textarea`. Timeline is custom (no shadcn equivalent).
