# video-creator-studio

A local web app for making a talking video from a script: a projects page, script and delivery editors, a per-line
recorder with a teleprompter, a cutter that trims every take and lays animated graphics under the voice-over lines, and a
finishing pass for sound and colour. One project folder per video. Everything runs on your own machine.

## The app

Double-click **Video Creator Studio.command**, or run `./studio app`. It starts a small server on this machine and opens
http://localhost:4780.

- **Projects.** Every project this machine knows, with how far along it is. *New project* creates a folder anywhere you
  choose; *Add existing folder* turns a folder into a project without touching what is in it; *Remove* only takes it off the list.
- **Script** and **Delivery.** Edit what you say and how you say it. The delivery editor shows each line the way the
  teleprompter will, and refuses a change that alters the words.
- **Guide voice.** Hear how a line should sound before you record it: *Listen* on any line in the Delivery tab, or `L` in
  the recorder. See below.
- **Record.** Set the pace and open the recorder. Takes are saved straight into the project; no folder to pick, and because
  the page is served from localhost Chrome lists all your microphones and cameras.
- **Edit** and **Finish.** Run each step, or all of them, and watch the log while it works.
- **Results.** Play the finished videos and show them in Finder.

The server is the only thing that touches your disk, ffmpeg and the tools; it listens on 127.0.0.1 and answers only its own
pages. The same steps are available as `./studio` commands (below) for scripting.

## Set up

```
make setup      # Python packages, Node packages, the Chromium that Playwright drives, and the built interface
make test       # unit tests, the recorder and the whole app driven in a headless browser
```

You also need `ffmpeg` on the path. The app itself and the project commands (`new`, `add`, `list`, `use`, `info`, `marks`,
`recorder`) need only Python 3.8+; the edit, sound and graphics steps need the packages `make setup` installs.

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
| `lines.json` | Splits beats into lines by sentence and marks voice-over lines (optional); a voice-over line may name a web page to film |
| `graphics/` | This video's graphics sources |
| `takes/` | What the recorder saves. Can point somewhere else with the `takes` setting |
| `edit/` | The edit plan and the cutter's working files |
| `out/` | Finished videos |

`projects/code-mode/` is the first project, kept in this repository as the worked example. `projects/ag-ui-effect/` is
the second: an all voice-over explainer whose main visual is a filmed coding session (`demo/` is the real code it types). Its takes and finished cuts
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

## Guide voice

A guide is one line of the script read aloud the way its delivery marks ask, in a voice from ElevenLabs, which can be your
own voice clone. Set it up once under **Guide voice** on the projects page: paste an ElevenLabs API key, pick the voice
and the model. Then every line in the Delivery tab has a button: *Make guide · N characters* the first time, *Listen* after.
While it plays, the preview lights up each word as it is said and fills each pause while it is held. *Make the missing
guides* does the rest of the script in one run and joins everything into `out/talk-track.wav`.

- **What is sent, what is done here.** A line goes to ElevenLabs once, as plain text, with the bold words in capitals (an
  option). The answer comes back with the time of every character and is kept in the project (`work/voice/raw/`). From
  that, on this machine: the speech is brought to the pacer's pace without changing its pitch, and every marked pause is
  set to its exact length by adding or removing silence at the quietest point between the two words.
- **Which door.** ElevenLabs has two endpoints with the same answer shape: Text to Speech (models up to v3) and Text to
  Dialogue (v3, v4 and later). Eleven v4 is asked through Text to Dialogue first; if either refuses, which costs nothing,
  the other is tried.
- **Words it misreads.** `studio.project.json` has `spoken` (how a token is said, also used to line words up with the
  sound) and `guide_spoken` (overrides for the guide voice only). If the voice runs letters together, try other spellings
  there: `"AG-UI": "A.G. U.I."`, or by sound, `"ay jee you eye"`. A changed spelling sends that line again.
- **What it costs.** A line's characters, once. Listening again, changing a pause length or changing the pace is free. A
  line is sent again only if its words, the voice or the model change, or if different words are bold while capitals are
  on. The page shows the character count before anything is sent, and the account's usage where the key allows reading it.
- **The key.** Kept in `.studio/settings.json` (not committed, readable only by you) or taken from `ELEVENLABS_API_KEY`.
  It goes from the browser to the local server once, when you save it, and from the server to ElevenLabs. It is never
  sent back to the page, written to a log or put in a project.
- **In the recorder.** `L` plays the current line's guide and the teleprompter follows the voice instead of the pacer.
  The recorder only plays guides that exist, so it never spends anything, and starting a take stops the guide.
- `./studio voice` reports what exists; `--all` makes what is missing and the talk track; `--line ID` makes one.

Whether the result sounds right has to be judged by ear: stress from capitals in particular depends on the voice and model.

## Web pages as pictures

A voice-over line can point at a web page instead of a graphic. In `lines.json` give the line `"frame": "browser:<cue>"`,
a `"url"` and a `"highlight"`: words that are on that page. **Film the web pages** in the Edit tab opens each page in a real
browser at 1920x1080, finds the words, and writes a 16:9 clip to `edit/clips/<line>.mp4`: the whole view, a push in on the
words, then the words marked. The cutter lays it under the line and holds the last frame for as long as you speak.

- The words are matched without regard to case, kinds of quote or markup. If they are not on the page the line is not
  filmed, the step fails and names the line; fix the `highlight` (or the `url`) in the Script tab's line plan.
- Cookie banners and sign-in bars are hidden, not answered. Nothing is clicked or typed on any page. On X the side bars
  (which show the signed-in account) and link cards are hidden. `"hide": ["css selector"]` on a line hides more;
  `"focus": "css selector"` chooses the block the push-in frames.
- A PDF is drawn with pdf.js as a sheet on a grey desk, on the first page that has the words (`"page": 3` pins one).
- **Open the pages to sign in** opens the same pages in a visible window of the filming browser. Sign in there (X shows
  little to a signed-out visitor), close the window, and filming uses that sign-in. The profile is kept in
  `.studio/browser-profile`, on this machine only. It is a separate browser from Chrome and from Claude's own.
- The first run installs what it needs (`npm install`, then the browser Playwright drives, about 150 MB).
- `edit/browser.json` records what was found for every line. `./studio browser [--only b02-p1] [--show] [--open]`.

## The words you actually said

The Edit tab's last panel sends a voice track to ElevenLabs speech-to-text and keeps every word with the moment it is said
in `edit/words.json` (`[text, start, end]`, in seconds of that file). Captions and graphics that land on a word are timed
from it, and it is the only record of what was said where a line was ad-libbed.

- It listens to the cut (`edit/joined.mov`) if there is one, else the newest voice track in `out/`, else the newest video
  there; or pick a file from `out/` in the panel. The guide's `talk-track.wav` is never used: it is the script, not you.
- Nothing is sent until you press the button, and the button says how much audio it will send. ElevenLabs bills
  speech-to-text by length of audio. The answer is kept in `work/words/raw/`, keyed by the file's contents, so the same
  recording is never sent twice; a re-cut or re-recorded file is a new request.
- It uses the key saved for the guide voice, asks for `scribe_v3` and falls back to `scribe_v2` if that is refused.
- `./studio words` says what would be sent; `./studio words --send` sends it; `--from FILE` chooses the file.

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
apps/classic/     the current interface: React + TypeScript (Vite), served by the API from apps/classic/dist
apps/editor/      the new editor (TanStack Start, Tailwind 4, shadcn): one workspace like an NLE; a prototype on sample data so far
services/api/     the workspace's handle on the API (studiolib/server.py), so Turborepo can start and test it
                  `npm run dev` starts the API (:4780), the editor (:3000) and the classic interface (:5173) together
studiolib/        projects, script parsing, delivery marks, voice.py (guide audio), and server.py, the local server behind the app (standard library only)
studio            the command line; `./studio app` starts the app
recorder/         recorder template, lib.js (pace and take measurement), tests
edit/             analyze, align, plan, render (films graphics), cut
polish/           voice clean-up (lab, voice, full) and colour looks (grade)
visuals/          browser-pages.js films the web pages voice-over lines point at (the Edit tab's step); experimental: film a scripted coding session in a real editor (VS Code in a browser), re-timeable to the voice; see visuals/README.md
background/       experiments: cut the speaker out and add things behind him (matte, design, layers, comp)
projects/         projects that live in this repository
tests/            unit tests, app.e2e.js (the end-to-end test of the app) and fake_elevenlabs.py, a stand-in for the ElevenLabs API
```

`CLAUDE.md` has the working rules, the checks to run after a change, and the things learned the hard way.
