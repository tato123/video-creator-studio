import { Circle, Scissors, Upload } from "lucide-react"
import { Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator, CommandShortcut } from "@/components/ui/command"
import { type Clip, lineLabel } from "@/lib/project"

/** Linear/Raycast-style: every action and every line is one keystroke away. */
export function CommandMenu({ open, onOpenChange, clips, onSelect, actions }: {
  open: boolean; onOpenChange: (o: boolean) => void; clips: Clip[]; onSelect: (id: string) => void
  actions: { record: () => void; updateCut: () => void; export: () => void }
}) {
  const go = (f: () => void) => () => { onOpenChange(false); f() }
  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <Command>
        <CommandInput placeholder="Type a line id, words from the script, or an action…" />
        <CommandList>
          <CommandEmpty>Nothing matches.</CommandEmpty>
          <CommandGroup heading="Actions">
            <CommandItem onSelect={go(actions.record)}><Circle className="fill-rec text-rec" /> Record the selected paragraph<CommandShortcut>R</CommandShortcut></CommandItem>
            <CommandItem onSelect={go(actions.updateCut)}><Scissors /> Build a draft video</CommandItem>
            <CommandItem onSelect={go(actions.export)}><Upload /> Export the finished video</CommandItem>
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Lines">
            {clips.map((c) => (
              <CommandItem key={c.id} value={c.id + " " + lineLabel(c.id) + " " + c.text} onSelect={go(() => onSelect(c.id))}>
                <span className="w-36 shrink-0 text-xs text-muted-foreground">{lineLabel(c.id)}</span>
                <span className="truncate">{c.text}</span>
              </CommandItem>
            ))}
          </CommandGroup>
        </CommandList>
      </Command>
    </CommandDialog>
  )
}
