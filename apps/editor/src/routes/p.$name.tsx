import { createFileRoute } from "@tanstack/react-router"
import { Editor } from "@/components/editor/editor"

export const Route = createFileRoute("/p/$name")({
  ssr: false, // an editor is all client state; no server render to hydrate
  validateSearch: (s: Record<string, unknown>): { line?: string } => (typeof s.line === "string" ? { line: s.line } : {}),
  component: Page,
})

function Page() {
  const { name } = Route.useParams(), { line } = Route.useSearch()
  return <Editor key={name} name={name} line={line} />
}
