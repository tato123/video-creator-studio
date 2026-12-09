# Working in this repository

video-creator-studio turns a script into a finished talking video for Jonathan (This Dot Labs): recorder with teleprompter,
automatic cut with animated graphics, sound and colour finishing. Read `README.md` first for the workflow.

## Layout and rules

- The repo is an npm-workspaces monorepo run by Turborepo (`turbo.json`): `apps/classic` (the current interface),
  `apps/editor` (the new NLE-style editor at :3000, TanStack Start + Tailwind 4 + shadcn, on the same API: projects, takes, playback from the takes, picks, marks, guide audio, Build draft (edit_all) and Export (finish_all); its client is `apps/editor/src/lib/api.ts`), `services/api`
  (starts and tests `studiolib/server.py`) and `recorder`. Each has its own dev/build/test; `npm run dev` starts them all.
- The product is the **web app**: `studiolib/server.py` (local server, standard library) plus `apps/classic` (React + TypeScript,
  built by Vite into `apps/classic/dist`, which the server serves). Jonathan wants to work in the app, not on the command line; the
  `studio` commands stay as the layer the app runs underneath. A feature is not done until it is reachable in the app.
- The interface talks to the machine only through the server. Every endpoint is listed at the top of `server.py` and has
  a typed wrapper in `apps/classic/src/api.ts`; change both together. The server binds 127.0.0.1 and checks Host and Origin.
- Long work runs as a job: `POST /api/p/<name>/jobs {step}` starts `studio <step>` as a subprocess, the page polls the log.
  One job per project at a time. New steps go in `commands()` in `server.py` and in the step list in `apps/classic/src/Steps.tsx`.
- The recorder is still one self-contained page. Served by the app (`/recorder/<name>`) it gets `window.STUDIO_API` and
  saves takes through the server; opened as a file it asks for a folder as before. Keep both working.
- `studiolib/` is standard library only. The app and the project commands must keep working on a bare Python 3.8+.
- A **project** is any folder with `studio.project.json`. Tools never hard-code paths: they call
  `studiolib.project.current()` and use `P.takes`, `P.edit`, `P.out`, `P.path('work', ...)`. The command line sets
  `STUDIO_PROJECT`, `STUDIO_HOME` and `STUDIO_EDIT` for the scripts it runs. `STUDIO_TAKES`, `STUDIO_OUT` and
  `STUDIO_WORK` override a project's folders for one run.
- The list of known projects is `.studio/projects.json` (not committed; `STUDIO_REGISTRY` moves it). Machine-wide
  settings, including the ElevenLabs API key, are `.studio/settings.json` beside it.
- **The ElevenLabs key is a secret.** It lives only in `.studio/settings.json` (mode 600) or `ELEVENLABS_API_KEY`. No
  endpoint returns it (`voice.public()` strips it), nothing logs it, and it never goes into a project folder, a test
  fixture or a commit. Claude does not ask for it, read that file or type it: Jonathan enters it in the app himself.
- **Guide audio spends Jonathan's ElevenLabs credits.** Never call the real API from a test or to try something out:
  tests use `tests/fake_elevenlabs.py` through `ELEVENLABS_BASE_URL`. Anything that could send text must show the
  character count first, and nothing in the recorder may send at all. Raw answers in `work/voice/raw/` are paid for:
  do not delete them or change `voice.raw_key()` without saying that every line will be sent again.
- **Speech-to-text spends them too, by length of audio** (`studiolib/words.py`, the Edit tab's last panel). The same rules:
  only the stand-in API in tests, the length shown before anything is sent, and `work/words/raw/` is paid for: do not
  delete it or change `words.content_key()` without saying that the recording will be sent again.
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
npm run dev                           API :4780, editor :3000, classic :5173 together (Turborepo)
npm run build / npm test              every workspace, through Turborepo
make app                              build the interfaces (turbo run build)
make test                             unit tests + recorder + the whole app in headless Chromium (simulated camera and mic)
python3 -m unittest discover -s tests unit tests only
```

## Check after a change

Do not report a change as working until the matching check has run.

| You changed | Run |
|---|---|
| `studiolib/`, the command line | `make test-py` |
| `studiolib/server.py`, anything in `apps/classic/` | `make test-app`; look at the screenshots it writes |
| the recorder template, `lib.js`, `recorder/build.py` | `make test-recorder`; look at the screenshots it writes |
| take measurement in `lib.js` (`analyze`) | also `recorder/tests/readout_truth.py` + `readout_check.js` against a project with takes, and compare with the figures in README |
| `studiolib/voice.py`, anything about guide audio | `make test-py` and `make test-app` (both run against the stand-in API; neither spends credits) |
| `studiolib/words.py`, anything about speech-to-text | the same two; `tests/test_words.py` and the "words actually said" checks in `tests/app.e2e.js` |
| `visuals/` | film `projects/ag-ui-effect/visuals/coding.session.json` again (needs code-server running, see `visuals/README.md`); the run must end with editor problems "0 0" and RUN_FINISHED on screen; then `assemble.py --fit` must give exactly the length asked |
| `visuals/browser-pages.js`, `studio browser` | `make test-app` (films a stand-in page through the app); then look at `work/browser/<line>/end.png` for a line of each kind (page, PDF). Real sites cannot be reached from a cloud session: say so, and have Jonathan run the step |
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
- The server speaks HTTP/1.1 with kept-alive connections, so a request body nobody reads is taken for the start of the next
  request (the page got a 501 for a plain GET). `Handler.run` now drains whatever a route left unread.
- A choice made in the page right after another one sees stale React state: picking a voice just after a model used the
  old model. Decisions that depend on the last change read it from a ref (`want` in `Voice.tsx`), not from state.
- Two requests for the same line (a second click, the app and a `voice --all` run) would each pay; `fetch_raw` takes a
  lock file per text and the second request waits for the first one's answer.
- A message that explains why nothing happened must stay on screen. "Hear this line" with no guide made yet showed a
  three-second toast and Jonathan read it as broken; it is now a note that stays until the line changes, says what the
  guide would use and links to where it is made.
- `tests/app.e2e.js` needs a Python with the edit packages (numpy...). Homebrew's `python3` on this Mac has none;
  run it with `PYTHON=/usr/bin/python3` or `pip install -r requirements.txt` into the first `python3`.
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
- For hearing how a line should sound he chose **ElevenLabs with his own fine-tuned voice** first (November 2026). His
  saved choice is his professional clone on `eleven_v4`, which ElevenLabs documents as "available via the Text to Dialogue
  API" (`voice.ask()` tries that first for v4; see docs.elevenlabs.io changelog 2026-09-28). v4 has no speed or style
  setting and no SSML; none is sent. Free
  local voices (the Mac's system voice, Kokoro, Chatterbox) were discussed as other engines and not built.
- He likes the pacing and graphics of cut 1; the edit plan for `code-mode` should not change without him asking.

## Known gaps and ideas

- **Guide audio has only been run against the stand-in API.** The first real request will show whether the timing data,
  the neighbouring-text fields and capitals for stress behave as written for his voice and model; `voice.py` falls back
  (asks again without neighbouring text; plays unshaped audio if no timing comes back) rather than waste a paid answer.
  How it sounds is his to judge. If capitals shout or spell words out, the option is in Guide voice settings.
- The guide follows the pace saved in the project (Record tab), not a pace changed with `[` `]` inside the recorder.
- `visuals/` (scripted coding sessions in a real editor) is a prototype driven from the command line. To finish it: a step
  in the app, `durations.json` computed from the takes so each cue lasts as long as its voice-over line, and the cutter
  laying the assembled clips under the lines whose `frame` is `coding:<cue>`. A stand-in for a model's reply must be
  declared wherever it is used; never present stand-in output as a real model's.
- Discussed with Jonathan, not built: a Visuals tab (his own screen recordings, scripted terminal recordings with VHS,
  Playwright-driven VS Code or browser captures, reusable graphics), and an MCP server plus a Claude Code skill so Claude
  Code can generate visuals into a project, with a "Generate with Claude" button in the app.
- Graphics (`projects/code-mode/graphics/`) are specific to that video. The shared look (palette, terminal window, tags) in
  `frames_build.py` could become a studio library.
- Graphics need the Inter font installed; JetBrains Mono comes from `node_modules`.
- Marks are edited as text in the app's Delivery tab, with a live preview. Clicking a word to stress it would be nicer.
- The app has no page yet for the background experiments, for choosing between takes (that is in the recorder), or for a
  project's pronunciation and syllable settings (edit `studio.project.json`).
- Steps that need all lines recorded fail with the tool's own error when some are missing; the app could say which.
- The take readout pairs pauses with marks by position, not by recognising words. A local speech recogniser would make it exact.
- `edit/words.json` (the words actually said) is not used by `align.py`, `plan.py` or the cutter yet; `align.py` still
  lines the script up with PocketSphinx and has no idea when a line was ad-libbed. Nothing compares the two.
- `tests/app.e2e.js`: "choosing a professional voice moves to a model it is fine-tuned for" fails about one run in three,
  with and without the speech-to-text change (seen 2026-11-18). Not yet looked into.
- **Web page lines** (`frame: "browser:<cue>"`, `visuals/browser-pages.js`, built 2026-11-19): first version. Every clip is the
  same move (wide, push in, mark); two lines on one page do not scroll from one to the next. Site rules (`SITES`, `SITE_CSS`) and the
  word finder were run on the real pages of the tests-trust video in Claude's built-in browser (2026-11-19), not yet by Playwright. A PDF shows
  only the page with the words. Clips are a fixed 3.3 s and the cutter holds the last frame; nothing times the mark to a word.
  Lines whose frame is `coding:<cue>` still have no step that makes their clip, so a plan with one cannot be cut yet.
- `background/` is an experiment: it has no command of its own (`./studio run background/matte.py ...`) and no tests.
