# Working in this repository

video-creator-studio turns a script into a finished talking video for Jonathan (This Dot Labs): recorder with teleprompter,
automatic cut with animated graphics, sound and colour finishing. Read `README.md` first for the workflow.

## Layout and rules

- The product is the **web app**: `studiolib/server.py` (local server, standard library) plus `app/` (React + TypeScript,
  built by Vite into `app/dist`, which the server serves). Jonathan wants to work in the app, not on the command line; the
  `studio` commands stay as the layer the app runs underneath. A feature is not done until it is reachable in the app.
- The interface talks to the machine only through the server. Every endpoint is listed at the top of `server.py` and has
  a typed wrapper in `app/src/api.ts`; change both together. The server binds 127.0.0.1 and checks Host and Origin.
- Long work runs as a job: `POST /api/p/<name>/jobs {step}` starts `studio <step>` as a subprocess, the page polls the log.
  One job per project at a time. New steps go in `commands()` in `server.py` and in the step list in `app/src/Steps.tsx`.
- The recorder is still one self-contained page. Served by the app (`/recorder/<name>`) it gets `window.STUDIO_API` and
  saves takes through the server; opened as a file it asks for a folder as before. Keep both working.
- `studiolib/` is standard library only. The app and the project commands must keep working on a bare Python 3.8+.
- A **project** is any folder with `studio.project.json`. Tools never hard-code paths: they call
  `studiolib.project.current()` and use `P.takes`, `P.edit`, `P.out`, `P.path('work', ...)`. The command line sets
  `STUDIO_PROJECT`, `STUDIO_HOME` and `STUDIO_EDIT` for the scripts it runs. `STUDIO_TAKES`, `STUDIO_OUT` and
  `STUDIO_WORK` override a project's folders for one run.
- The list of known projects is `.studio/projects.json` (not committed; `STUDIO_REGISTRY` moves it).
- Media and rebuildable files are never committed: takes, `work/`, `out/`, `recorder.html`, and inside `edit/` the
  `wav/`, `parts*/`, `clips/`, `anim/` folders and `.mov`/`.mp4` files. `edit/plan.json`, `cues.json`, `analysis.json`
  and `align.json` are small and are committed: they are the edit decisions.
- Line ids are `b<beat>-p<n>` and take files `<line>-t<n>.webm`. The cutter, the plan and the recorder all rely on that.
- The recorder is one self-contained HTML file built by `recorder/build.py` from `recorder.template.html` plus `lib.js`
  (pasted in at the `/*LIB*/` marker). `lib.js` holds everything that does not touch the page so Node can test it.
- Code style in this repo is compact: several short statements on a line, comments that say why. Match the file you edit.

## Commands

```
./studio help                         all commands
./studio app                          the app at http://localhost:4780 (--port, --no-open)
make app                              rebuild the interface after changing app/src (tsc --noEmit, then vite build)
make test                             unit tests + recorder + the whole app in headless Chromium (simulated camera and mic)
python3 -m unittest discover -s tests unit tests only
```

## Check after a change

Do not report a change as working until the matching check has run.

| You changed | Run |
|---|---|
| `studiolib/`, the command line | `make test-py` |
| `studiolib/server.py`, anything in `app/` | `make test-app`; look at the screenshots it writes |
| the recorder template, `lib.js`, `recorder/build.py` | `make test-recorder`; look at the screenshots it writes |
| take measurement in `lib.js` (`analyze`) | also `recorder/tests/readout_truth.py` + `readout_check.js` against a project with takes, and compare with the figures in README |
| `edit/analyze.py`, `align.py`, `plan.py` | rerun them on `code-mode`; `edit/*.json` must come out unchanged unless the change was meant to alter them (`git diff`) |
| `edit/cut.py` | re-cut a few lines into a scratch parts folder (`--parts partsX --only b01`) and compare decoded video MD5 with the existing parts: `ffmpeg -v error -i part.mov -map 0:v -f md5 -` |
| `polish/` | `studio sound` must reproduce `work/polish/voice_B.wav` bit for bit unless the change was meant to alter it |

Claude cannot listen to audio or judge a colour grade by eye with certainty. Tune by measurement, say so, and give
Jonathan a short before/after sample to approve before processing a whole video.

## Things learned the hard way

- ffmpeg `-frames:v` stops the encode before the last audio is written: end both filter chains on exact counts instead
  (`trim=end_frame=n`, `apad=whole_len=N,atrim=end_sample=N`).
- Do not use `.mkv` for the parts: timestamps round to milliseconds. `.mov` keeps exact 1/30 s steps.
- An RGB round trip (the colour look) drops the colour tags; `cut.py` passes `-colorspace bt709 -color_range tv` itself.
- `loudnorm` with `linear=true` silently goes dynamic when the peak ceiling is in the way. `polish/full.py` uses one
  explicit gain and a limiter, and removes the limiter's look-ahead delay (239 samples at 5 ms attack).
- WPE de-reverberation of a whole programme needs more memory than a small machine has; `full.py` runs it in
  one-minute blocks split at joins between lines and cross-fades them.
- Let `full.py` write stereo itself. A mono-to-stereo conversion in ffmpeg may lower the level.
- Voice compressors and levellers brightened the voice by 3 to 5 dB above 4 kHz in tests and were left out.
- In the recorder, a CSS class named for one thing must not be reused for another: `.pace` once styled both a settings
  row and the teleprompter text and silently turned the phrases into a flex row.
- Chrome shows a page opened as `file://` only one unnamed microphone and camera. The recorder explains this and how to
  serve it from `http://localhost` instead.
- Reading a stored folder handle back from IndexedDB crashes Chromium in Playwright's incognito-style contexts; the
  recorder does not store the handle.
- `decodeAudioData` does decode the audio of a WebM take with video in it; the take readout relies on that.
- Without a connected folder the first Space only shows a warning; tests press it twice.
- In the app, data fetched once goes stale: files change on disk, takes arrive from the recorder tab. A project page
  reloads when a tab opens, when a job ends and when the window regains focus.
- A reload or a slow response must never replace what someone is typing. It happened twice: the folder dialog, and the
  pace and delivery editors, where coming back to the window wiped unsaved edits. Local edits are reset only when the
  saved value itself changes; `tests/app.e2e.js` checks this.
- A tool must create the folders it writes into: `analyze` failed on every new project until it made `edit/wav` itself.
  The end-to-end test found it; the Code Mode project never could, because its folders already existed.
- huggingface.co was unreachable from the cloud session that built this, so alignment uses PocketSphinx, not Whisper.
  Nothing has checked the words actually spoken against the script.

## Delivery marks: how to write them

`delivery.md` has one block per line id. One phrase per row, three to nine words. ` /` = short pause (after a comma, or
where a breath helps), ` //` = long pause (end of a sentence). A row with no mark is just a line break. `**bold**` the
one or two words in a phrase that carry the new information or a contrast; not every phrase needs one. Lists get a row and
a short pause per item. Never change, add or drop a word: `./studio marks` compares against `script.md`.

## What Jonathan has decided

- Sound clean-up strength **B**, colour look **A2** (look A, cooler). These are the defaults in new projects.
- Target pace 170 words a minute to start with; he asked about 150. In his takes he read at about 195 inside lines.
- Background additions (neon sign, light bar, shelf, plants: `background/`) are **kept for future videos but must be
  offered, not applied**: his editor may not like them. The layout in `background/design.py` is measured for his room and
  camera position and needs redoing for another setup.
- He likes the pacing and graphics of cut 1; the edit plan for `code-mode` should not change without him asking.

## Known gaps and ideas

- Graphics (`projects/code-mode/graphics/`) are specific to that video. The shared look (palette, terminal window, tags) in
  `frames_build.py` could become a studio library.
- Graphics need the Inter font installed; JetBrains Mono comes from `node_modules`.
- Marks are edited as text in the app's Delivery tab, with a live preview. Clicking a word to stress it would be nicer.
- The app has no page yet for the background experiments, for choosing between takes (that is in the recorder), or for a
  project's pronunciation and syllable settings (edit `studio.project.json`).
- Steps that need all lines recorded fail with the tool's own error when some are missing; the app could say which.
- The take readout pairs pauses with marks by position, not by recognising words. A local speech recogniser would make it exact.
- `background/` is an experiment: it has no command of its own (`./studio run background/matte.py ...`) and no tests.
