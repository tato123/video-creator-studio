import { createFileRoute } from "@tanstack/react-router"
import { Projects } from "@/components/projects"

export const Route = createFileRoute("/")({ ssr: false, component: Projects })
