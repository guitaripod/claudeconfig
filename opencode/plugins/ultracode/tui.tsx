import { Plugin, usePlugin } from "@opencode/plugin/tui"
import { createSignal } from "solid-js"
import { auroraLetters, setUltracode, ultracodeOn } from "../../../workflow-runtime/ultracode.ts"

const GLOW = "#35d3c4"
const QUIET = "#8b93a1"
const POLL_MS = 4000

const [on, setOn] = createSignal(false)

/// The chip's switched-off colour, preferring the theme's own faint text so it recedes as the theme intends.
function quietColor(theme: any): string {
  return theme?.text?.dim ?? theme?.text?.muted ?? theme?.text?.weak ?? theme?.text?.base ?? QUIET
}

function toast(context: any, now: boolean): void {
  context.ui.toast.show({
    message: now ? "ultracode on: every prompt fans out" : "ultracode off",
    variant: now ? "success" : "info",
    duration: 2500,
  })
}

/// Writes the switch both harnesses read and echoes the answer the file actually kept.
function flip(context: any): void {
  const now = setUltracode(!on())
  setOn(now)
  toast(context, now)
}

function Chip() {
  const context = usePlugin()
  return (
    <box
      flexDirection="row"
      selectable={false}
      onMouseDown={(event: any) => {
        if (event.button !== 0) return
        event.stopPropagation()
        flip(context)
      }}
      onMouseOver={() => context.renderer.setMousePointer("pointer")}
      onMouseOut={() => context.renderer.setMousePointer("default")}
    >
      <text fg={on() ? GLOW : quietColor(context.theme)} selectable={false}>
        {on() ? "◉ " : "○ "}
      </text>
      {on() ? (
        auroraLetters().map(([letter, color]) => (
          <text fg={color} selectable={false}>
            {letter}
          </text>
        ))
      ) : (
        <text fg={quietColor(context.theme)} selectable={false}>
          ultracode
        </text>
      )}
    </box>
  )
}

export default Plugin.define({
  id: "ultracode",
  setup(context) {
    setOn(ultracodeOn())
    const poll = setInterval(() => setOn(ultracodeOn()), POLL_MS)
    const unregisterSlot = context.ui.slot({ append: "prompt.footer.status", render: () => <Chip /> })
    return () => {
      clearInterval(poll)
      unregisterSlot()
    }
  },
})
