<!-- How to say each line. One phrase per row; " /" = short pause, " //" = long pause, **bold** = lean on this word.
     The words must stay exactly as in script.md; "studio marks" checks that. -->

## b01-p1
Your agent can call tools, /
think for ten minutes, /
and change its mind halfway through. //
Your front end gets one HTTP response
and a loading spinner.

## b01-p2
The Agent User Interaction protocol fixes that. //
And as of Effect 4.1.3, /
you can serve it from Effect in
under forty lines.

## b02-p1
It is an open, /
event-based standard for how agents talk to the apps people actually use.

## b02-p2
MCP connects an agent to its tools. //
The Agent to Agent protocol links agents
to each other. //
The Agent User Interaction protocol is the last hop: //
agent to human.

## b02-p3
Instead of one big response, /
the agent streams small typed events. //
The run started. //
Here is some text. //
I am calling a tool. //
Here is the result. //
Done.

## b03-p1
Effect 4.1.3 adds three experimental modules under effect/ai. //
One has the event types. //
One converts between Effect and the protocol. //
One serves runs over HTTP.

## b04-p1
Start with a tool. //
It gets a name, /
a schema for its parameters, /
and a schema for what it returns.

## b04-p2
Put it in a toolkit and write the handler. //
This one always says twenty-one degrees, /
because it is a demo.

## b04-p3
Now the new part. //
The agent constructor takes the toolkit, /
a system prompt, /
and a cap on model rounds. //
Then layerHttp mounts it on a route.

## b04-p4
The browser sends the whole conversation, /
but its system messages are dropped by default, /
so nobody rewrites your prompt from dev tools.

## b04-p5
Give it a model. //
Here that is Claude, /
through the Anthropic package.

## b04-p6
Then serve the router, /
provide the layers, /
and launch.

## b05-p1
Start the server.

## b05-p2
Post a run, /
and the events come back as server-sent events. //
Run started. //
A tool call, /
its arguments, /
and its result, /
straight from our handler. //
Then the answer, /
chunk by chunk, /
and run finished, /
with the token count.

## b06-p1
Any client that speaks the protocol can read
that stream, /
so the same agent can sit behind a React app, /
a terminal, /
or Slack.

## b06-p2
It is marked experimental, /
so expect changes. //
But if you already write Effect, /
your agents just learned to talk to people.
