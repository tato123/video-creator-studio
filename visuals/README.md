# visuals: filming a scripted coding session in a real editor

Experimental, and not yet reachable from the app. Two tools:

- `vscode-session.js` drives the open-source build of VS Code that runs in a browser (code-server) with Playwright. Code is
  really typed into the editor, type-checked by its TypeScript service and run in its terminal. Every small change on screen
  is one lossless screenshot at twice the output size, and `timeline.json` records how long each is shown and which cue of
  the script it belongs to.
- `assemble.py` turns those frames into video. Because timing lives in the timeline, a cue can be stretched or squeezed to
  the length of its voice-over line (`--fit`) without filming again, and because the frames are 4K a cue can be punched in
  on part of the screen (`--views`) without going soft.

## Web pages (`browser-pages.js`)

Not experimental in the same way: this one is a step in the app (Edit tab, "Film the web pages") and is described in the main
README under "Web pages as pictures". It reads the project's `lines.json`, needs no editor server, and writes straight into
`edit/clips/`. The rest of this file is about coding sessions.

## Once per machine

```
brew install code-server            # macOS. On Linux: npm install code-server (see "Linux notes")
mkdir -p .studio/vscode/User && cp visuals/vscode-settings.json .studio/vscode/User/settings.json
code-server --auth none --bind-addr 127.0.0.1:8451 --user-data-dir .studio/vscode --extensions-dir .studio/vscode/ext \
            --disable-telemetry --disable-update-check --disable-workspace-trust
```

`vscode-settings.json` is the look for filming: large type, no minimap, no pop-ups while typing (IntelliSense appears only
where the session asks for it), a plain terminal prompt that shows the filmed folder's name (the session's `film_as`), a terminal that draws text as page elements so its output can be
read. The server has no password and listens only on this machine; stop it when you are done.

## Film and assemble

```
cd projects/ag-ui-effect/demo && npm install && cd -
node visuals/vscode-session.js projects/ag-ui-effect/visuals/coding.session.json --out projects/ag-ui-effect/visuals/out
python3 visuals/assemble.py projects/ag-ui-effect/visuals/out --views projects/ag-ui-effect/visuals/coding.views.json --out coding.mp4
python3 visuals/assemble.py ... --fit durations.json      # {"cue": seconds}: the length of each voice-over line
```

The step list is at the top of `vscode-session.js`. The session never types into the real project: it films in a copy.

## What is real and what is not

Real: the editor, the typing, the type-checking (the session prints the editor's problem count at the end), the commands,
the server, the tool handler and every AG-UI event on screen. Not real unless you supply a key: the model's reply. A
session may set `NODE_OPTIONS=--import <stand-in>` for the editor's terminals, which answers requests to the model's API
on this machine with a scripted reply in the API's own format. Remove `env` from the session and start code-server from a
shell that has a real `ANTHROPIC_API_KEY` to film against the real model. Say which one a published video used.

## Linux notes (what it took in the cloud session that built this)

`npm install code-server@4.112.0 --ignore-scripts` (the newest release for Node 22), then by hand what its install script
does: in `lib/vscode`, `npm install --omit=dev --ignore-scripts`, link the system `rg` to `node_modules/@vscode/ripgrep/bin/rg`
(its download from GitHub was blocked), `npm_config_nodedir=<node prefix> npm rebuild`, `ln -s node_modules node_modules.asar`,
and `npm install --omit=dev` in `lib/vscode/extensions`. Needs `libkrb5-dev libx11-dev libxkbfile-dev libsecret-1-dev`.

## Known gaps

- One filming attempt failed at "start the server" (the terminal never showed the listening line) and passed when run
  again; the cause was not found.
- No sound, no captions, no animated zoom: views are hard cuts. Nothing computes `durations.json` from recorded takes yet;
  the line plan's `frame` field (`coding:<cue>`) is there for that.
- Never run on macOS.
