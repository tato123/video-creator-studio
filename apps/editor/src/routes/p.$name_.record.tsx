import { createFileRoute, redirect } from "@tanstack/react-router"

// The recorder's "← Project" link points here (it is the classic app's Record tab); in the editor that is the project itself.
export const Route = createFileRoute("/p/$name_/record")({
  validateSearch: (s: Record<string, unknown>): { line?: string } => (typeof s.line === "string" ? { line: s.line } : {}),
  beforeLoad: ({ params, search }) => { throw redirect({ to: "/p/$name", params: { name: params.name }, search, replace: true }) },
})
