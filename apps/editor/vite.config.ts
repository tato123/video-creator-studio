import { defineConfig } from "vite"
import { devtools } from "@tanstack/devtools-vite"
import { tanstackStart } from "@tanstack/react-start/plugin/vite"
import viteReact from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"

const config = defineConfig({
  // the studio API (services/api) answers /api and serves the recorder; the server accepts any localhost origin
  server: { port: 3000, proxy: { "/api": "http://127.0.0.1:4780", "/recorder": "http://127.0.0.1:4780" } },
  resolve: { tsconfigPaths: true },
  plugins: [devtools(), tailwindcss(), tanstackStart(), viteReact()],
})

export default config
