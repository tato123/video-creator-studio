# video-creator-studio

Tools for making a talking video from a script: a per-line recorder with a teleprompter, a cutter that trims every take and
lays animated graphics under the voice-over lines, and a finishing pass for sound and colour. One project folder per video.

## Set up

```
make setup      # Python packages, Node packages, the Chromium that Playwright drives
make test       # unit tests, then the recorder driven in a headless browser
```

You also need `ffmpeg` on the path. Project commands (`new`, `add`, `list`, `use`, `info`, `marks`, `recorder`) work with
plain Python 3.8+ and nothing else installed.

## Projects

A project is any folder with a `studio.project.json` in it. It can live anywhere. The studio keeps a list of the projects
it has seen and remembers the current one, like the recent-projects list of an editing application.

```
./studio new ~/Videos/my-next-video --title "My next video"    # create a project folder with a starter script
./studio add ~/Movies/some-folder                              # or turn an existing folder into a project (its files are left alone)
./studio list                                                  # known projects, current one starred
./studio use my-next-video                                     # switch
./studio info                                                  # where this project keeps things and how far along it is
```

Every command works on the current project. `-p <name or folder>` picks another one for a single command, and a command
run from inside a project folder uses that project.

| In the project folder | What it is |
|---|---|
| `studio.project.json` | Settings: title, pace, where the takes are, how unusual words are said |
| `script.md` | What you say. `## ` headings start a beat; each paragraph is a line to record |
| `delivery.md` | How to say each line: phrases, pauses, stressed words (optional) |
| `lines.json` | Splits beats into lines by sentence and marks voice-over lines (optional) |
| `graphics/` | This video's graphics sources |
| `takes/` | What the recorder saves. Can point somewhere else with the `takes` setting |
| `edit/` | The edit plan and the cutter's working files |
| `out/` | Finished videos |

`projects/code-mode/` is the first project, kept in this repository as the worked example. Its takes and finished cuts
live outside the repository, in `~/Movies/code_mode/takes`.

## From script to video

1. **Script.** Write `script.md`. Check it with `./studio marks`.
2. **Delivery marks.** `./studio marks --draft` writes a starting `delivery.md` from punctuation. Then edit it: one phrase
   per row, ` /` at the end for a short pause, ` //` for a long one, `**bold**` on the word to lean on. The words must stay
   exactly as in the script; `./studio marks` checks that.
3. **Recorder.** `./studio recorder` writes `recorder.html` into the project. Open it in Chrome, choose the project folder,
   open the teleprompter, and record one line at a time (Space starts, Space saves and moves on).
4. **Edit.** `./studio analyze`, `./studio align`, `./studio plan` find the speech in each take, line the words up with the
   sound and write `edit/plan.json`. `./studio graphics` builds and films the animated graphics. `./studio cut --out cut-1.mp4`
   cuts the video.
5. **Finish.** `./studio looks` and `./studio sound` prepare the colour look and the cleaned voice track, then
   `./studio cut --out cut-2.mp4 --look A2 --parts parts2 --reuse-from parts --joined joined2.mov --sound B`.

## The recorder

- **Teleprompter.** Each line is shown phrase by phrase. Bold is the word to lean on. One amber bar is a short pause, two
  bars a long one. `K` switches the marks off and on.
- **Pacer.** A highlight moves through the words at the pace you set in words per minute and waits at each bar. Long words
  take longer than short ones. `P` switches it on and off, `[` and `]` change the pace. The pace is the average for a line
  read with its marked pauses; the recorder window also shows what that comes to in the finished video.
- **Readout.** After each take the recorder shows its pace, how many marked pauses were held, and the longest run of
  words without a pause. It is measured from the sound of the take alone. Checked against a word-by-word alignment of 33
  real takes, the pace was within 1.2% and pause lengths within 0.06 s on average; whether a given mark was held, cut
  short or skipped matched in about three cases out of four, so read single pauses as a close guess.

## What is where

```
studio            the command line                 studiolib/     projects, script parsing, delivery marks (standard library only)
recorder/         recorder template, lib.js (pace and take measurement), tests
edit/             analyze, align, plan, render (films graphics), cut
polish/           voice clean-up (lab, voice, full) and colour looks (grade)
background/       experiments: cut the speaker out and add things behind him (matte, design, layers, comp)
projects/         projects that live in this repository
tests/            unit tests
```

`CLAUDE.md` has the working rules, the checks to run after a change, and the things learned the hard way.
