# AG-UI meets Effect

<!-- A short, all voice-over explainer. Sources: https://docs.ag-ui.com/introduction and the effect@4.1.3 release
     (https://github.com/Effect-TS/effect/releases/tag/effect%404.1.3). Every claim is checked in notes.md. -->

## The problem

Your agent can call tools, think for ten minutes, and change its mind halfway through. Your front end gets one HTTP response and a loading spinner.

The Agent User Interaction protocol fixes that. And as of Effect 4.1.3, you can serve it from Effect in under forty lines.

## What AG-UI is

It is an open, event-based standard for how agents talk to the apps people actually use.

MCP connects an agent to its tools. The Agent to Agent protocol links agents to each other. The Agent User Interaction protocol is the last hop: agent to human.

Instead of one big response, the agent streams small typed events. The run started. Here is some text. I am calling a tool. Here is the result. Done.

## What Effect shipped

Effect 4.1.3 adds three experimental modules under effect/ai. One has the event types. One converts between Effect and the protocol. One serves runs over HTTP.

## Build it

Start with a tool. It gets a name, a schema for its parameters, and a schema for what it returns.

Put it in a toolkit and write the handler. This one always says twenty-one degrees, because it is a demo.

Now the new part. The agent constructor takes the toolkit, a system prompt, and a cap on model rounds. Then layerHttp mounts it on a route.

The browser sends the whole conversation, but its system messages are dropped by default, so nobody rewrites your prompt from dev tools.

Give it a model. Here that is Claude, through the Anthropic package.

Then serve the router, provide the layers, and launch.

## Run it

Start the server.

Post a run, and the events come back as server-sent events. Run started. A tool call, its arguments, and its result, straight from our handler. Then the answer, chunk by chunk, and run finished, with the token count.

## Why it matters

Any client that speaks the protocol can read that stream, so the same agent can sit behind a React app, a terminal, or Slack.

It is marked experimental, so expect changes. But if you already write Effect, your agents just learned to talk to people.
