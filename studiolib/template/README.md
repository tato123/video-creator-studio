# Video project

This folder is a project for video-creator-studio. `studio.project.json` holds its settings.

- `script.md`: what you say. `## ` headings start a beat; each paragraph is one line to record.
- `delivery.md`: how to say each line (phrases, pauses, stressed words). Optional; `studio marks --draft` starts it.
- `lines.json`: optional. Splits beats into lines by sentence and says which lines are voice-over under a graphic.
- `takes/`: what the recorder saves. `edit/`: the edit plan and the cutter's files. `out/`: finished videos.

From the studio folder: `./studio use <this folder>`, then `./studio recorder` and open `recorder.html` in Chrome.
