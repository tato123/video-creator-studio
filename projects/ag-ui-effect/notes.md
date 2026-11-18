# AG-UI meets Effect: notes

Asked for by Jonathan on 2026-11-18: a sample script on AG-UI and its Effect integration, with a visual that looks like a
real coding session in VS Code, "guided like a Fireship coding video". His choices: short and all voice-over; scripted real
VS Code; the demo is an agent plus its event stream; the code calls Claude through `@effect/ai-anthropic`.

## Sources, and what was checked against them

- https://docs.ag-ui.com/introduction : name and definition, origin (CopilotKit with LangChain and CrewAI), the three
  protocols (MCP agent to tools and data, A2A agent to agent, AG-UI agent to user), clients (web, terminal, Slack and Teams).
- https://github.com/Effect-TS/effect/releases/tag/effect%404.1.3 (10 Nov 2026): PR #9842 by tim-smart, "Add experimental
  AG-UI protocol support to `effect/ai` through the new `AgUiSchema`, `AgUi`, and `AgUiServer` modules".
- The published package `effect@4.1.3` (npm), read directly: module documentation and types. From it: clients POST a
  `RunAgentInput` and read events as server-sent events; `AgUiServer.agent({ toolkit, system, maxSteps })`;
  `AgUi.toPrompt` drops client `system` and `developer` messages unless `trustClientInstructions` is set; 30 event types;
  protocol version "1.0". The modules' own doc comments say `@since 4.1.0` while the changelog entry is in 4.1.3.
- `demo/` is that agent, written against 4.1.3. `tsc --noEmit` passes, the server starts, a malformed run gets 400, and a
  run streams RUN_STARTED, STEP_STARTED, TOOL_CALL_START / ARGS / END / RESULT, TEXT_MESSAGE_START / CONTENT / END,
  STEP_FINISHED and RUN_FINISHED with token usage. `agent.ts` is 39 lines; the script says "under forty".

## Not checked

- No real model has answered: there was no model key in the session that built this. The tool result on screen comes from
  the real handler; the model's two replies come from `visuals/standin-anthropic.mjs`.
- "Any AG-UI client can read that stream": the endpoint was read with curl only. No AG-UI client (CopilotKit or other) has
  been pointed at it.
- The model name on screen, `claude-sonnet-5-5`, is taken from the type list in `@effect/ai-anthropic@4.1.3`; it has not
  been called.

## State

- `script.md`: 6 beats, 16 lines, 329 words, about 2:15 at 170 wpm. A first draft for him to rewrite in his own voice.
- `delivery.md`: pauses drafted from punctuation, no stressed words yet.
- `lines.json`: every line is voice-over. Beats 4 and 5 point at cues of the coding session; beats 1, 2, 3 and 6 name
  graphics that are not designed yet.
- `visuals/coding.session.json` + `coding.views.json`: the filmed session (38 s as filmed, 8 cues). See `visuals/README.md`
  at the repository root for how to film and assemble.
