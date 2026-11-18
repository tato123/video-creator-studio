// A scripted stand-in for the Anthropic Messages API, for filming without a model key.
// Loaded with NODE_OPTIONS="--import <this file>": requests to api.anthropic.com never leave the machine and are answered
// with the same server-sent events the real API sends. First request: the model asks for the GetWeather tool. Second
// request (it now carries the tool's result): the model answers in a sentence. The code being filmed is not changed.
const real = globalThis.fetch, enc = new TextEncoder(), sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sse = (events, gap) => new Response(new ReadableStream({ async start(c) { for (const e of events) { c.enqueue(enc.encode('event: ' + e.type + '\ndata: ' + JSON.stringify(e) + '\n\n')); await sleep(gap); } c.close(); } }),
  { status: 200, headers: { 'content-type': 'text/event-stream', 'request-id': 'req_standin' } });
const start = (model, n) => ({ type: 'message_start', message: { id: 'msg_standin_' + n, type: 'message', role: 'assistant', model, content: [], stop_reason: null, stop_sequence: null,
  usage: { input_tokens: n === 1 ? 418 : 462, output_tokens: 1, cache_creation_input_tokens: 0, cache_read_input_tokens: 0 } } });
const end = (reason, out) => [{ type: 'message_delta', delta: { stop_reason: reason, stop_sequence: null }, usage: { output_tokens: out } }, { type: 'message_stop' }];
globalThis.fetch = async (input, init) => {
  const url = typeof input === 'string' ? input : input.url ?? String(input);
  if (!url.startsWith('https://api.anthropic.com/')) return real(input, init);
  const raw = init?.body ?? (typeof input === 'object' && input.body ? await new Response(input.body).text() : '{}');
  const body = JSON.parse(typeof raw === 'string' ? raw : new TextDecoder().decode(raw)), text = JSON.stringify(body.messages ?? []);
  if (process.env.STANDIN_LOG) console.error('[stand-in] request', url, Object.keys(body).join(','), text.slice(0, 300));
  if (!text.includes('tool_result')) {
    const city = (text.match(/weather in ([A-Z][a-z]+)/) || [, 'Lisbon'])[1], args = JSON.stringify({ city }), cut = Math.ceil(args.length / 2);
    return sse([start(body.model, 1),
      { type: 'content_block_start', index: 0, content_block: { type: 'tool_use', id: 'toolu_01StandIn', name: 'GetWeather', input: {} } },
      { type: 'content_block_delta', index: 0, delta: { type: 'input_json_delta', partial_json: args.slice(0, cut) } },
      { type: 'content_block_delta', index: 0, delta: { type: 'input_json_delta', partial_json: args.slice(cut) } },
      { type: 'content_block_stop', index: 0 }, ...end('tool_use', 38)], 140);
  }
  const city = (text.match(/"city\\?":\s*\\?"([A-Za-z ]+)/) || [, 'Lisbon'])[1], words = ['It is ', '21°C ', 'in ' + city + '.'];
  return sse([start(body.model, 2), { type: 'content_block_start', index: 0, content_block: { type: 'text', text: '' } },
    ...words.map((w) => ({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: w } })),
    { type: 'content_block_stop', index: 0 }, ...end('end_turn', 12)], 220);
};
