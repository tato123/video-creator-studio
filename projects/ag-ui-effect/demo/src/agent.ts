import { AnthropicClient, AnthropicLanguageModel } from "@effect/ai-anthropic"
import { NodeHttpServer, NodeRuntime } from "@effect/platform-node"
import { Config, Effect, Layer, Schema } from "effect"
import { AgUiServer, Tool, Toolkit } from "effect/ai"
import { FetchHttpClient, HttpRouter } from "effect/http"
import { createServer } from "node:http"

const GetWeather = Tool.make("GetWeather", {
  description: "Current weather for a city",
  parameters: Schema.Struct({ city: Schema.String }),
  success: Schema.Struct({ city: Schema.String, celsius: Schema.Number })
})

const Tools = Toolkit.make(GetWeather)

const ToolsLive = Tools.toLayer({
  GetWeather: ({ city }) => Effect.succeed({ city, celsius: 21 })
})

const Agent = AgUiServer.layerHttp({
  path: "/agent",
  agent: AgUiServer.agent({
    toolkit: Tools,
    system: "You are a terse weather bot.",
    maxSteps: 5
  })
})

const Claude = AnthropicLanguageModel.layer({ model: "claude-sonnet-5-5" }).pipe(
  Layer.provide(AnthropicClient.layerConfig({ apiKey: Config.Redacted("ANTHROPIC_API_KEY") })),
  Layer.provide(FetchHttpClient.layer)
)

HttpRouter.serve(Agent).pipe(
  Layer.provide([ToolsLive, Claude]),
  Layer.provide(NodeHttpServer.layer(createServer, { port: 3000 })),
  Layer.launch,
  NodeRuntime.runMain
)
