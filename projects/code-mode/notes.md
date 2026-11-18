# Code Mode in Claude Code: project notes

Explainer video for developers about Claude Code's experimental Code Mode, made from
https://code.claude.com/docs/en/code-mode. Script and motion graphic previews:
https://claude.ai/artifact/T9BwtGKXFERGdARV6wYcsT (revision 17).

## Where things are

- Takes: `~/Movies/code_mode/takes` (46 takes recorded 2026-11-17, one line per take, all 44 lines covered).
- Finished cuts and samples: `~/Movies/code_mode/takes/cut`.
  - `code-mode-video-cut-1.mp4`: first cut. 6:21.9, 11,456 frames, 1920x1080 at 30 fps, -16 LUFS.
  - `code-mode-video-cut-2.mp4`: **current**. Same edit, camera lines graded with look A2, sound cleaned with strength B.
  - `code-mode-sample-before-after.mp4`, `code-mode-sample-2-background.mp4`: the approval samples.
- This folder: `script.md`, `delivery.md`, `lines.json`, `graphics/`, and in `edit/` the decisions cut 1 and cut 2 used
  (`plan.json`, `cues.json`, `analysis.json`, `align.json`).

## How the cuts were made

```
studio analyze && studio align && studio plan && studio graphics
studio cut --out code-mode-video-cut-1.mp4
studio looks && studio sound
studio cut --out code-mode-video-cut-2.mp4 --look A2 --parts parts2 --reuse-from parts --joined joined2.mov --sound B
```

- Cut-in is the first word minus 0.12 s (0.20 s when a beat or the picture changes); cut-out the last word plus 0.20 s
  (0.42 s at a change). 45.9 s trimmed in total. Pauses at the 43 joins run 0.32 to 0.77 s, median 0.44.
- Every second on-camera line in a row is pushed in 8% so a cut between takes reads as a cut.
- 17 voice-over lines play under animated graphics; each animated element is cued 0.18 s before the word that names it.
- Cut 2 sound against cut 1: the level 80 to 250 ms after he stops speaking went from 24.6 to 30.5 dB below speech and
  the median decay from 0.52 s to 0.24 s. Nobody has confirmed by ear yet how cut 2 sounds.

## His delivery in these takes

Measured from the word timings and the cleaned track: about 195 words a minute inside lines (176 in the finished cut),
lines ranging from 150 to 261. About a quarter of a second at sentence ends; only one pause in ten longer than 0.3 s.
With the delivery marks in `delivery.md` (121 short and 46 long pauses), reading at 170 wpm means speaking at about
4.2 syllables a second, close to his present word speed: the change is mostly holding the pauses.

## Not in the cuts (optional in the script)

The requirements card over beat 7, the lower thirds in beats 5 and 8, music, titles, an end card.

## Before publishing

Re-check the docs page: the version number (2.1.323) and the model list are the likeliest to have changed. Details the
graphics made up for illustration: `src/retryPolicy.ts`, the diff's surrounding lines, "tests passed", the
`claude --version` output line.
