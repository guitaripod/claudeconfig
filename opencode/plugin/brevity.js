import { appendFileSync, readFileSync } from "node:fs"
import { homedir } from "node:os"
import { join } from "node:path"

/// When a prompt asks for depth, and the contract for either answer, read from the one file the Claude Code hook reads too.
const RULES = JSON.parse(readFileSync(join(homedir(), "claudeconfig", "hooks", "brevity.json"), "utf8"))
const ELABORATION_RE = new RegExp(RULES.elaboration, "i")
const NOT_MINE_RE = new RegExp(RULES.notMine, "g")

const STATE = Symbol.for("opencode.brevity")

/// The depth mode per session, shared by every setup in this server: opencode sets a plugin up again for each request.
function modes() {
  globalThis[STATE] ??= new Map()
  return globalThis[STATE]
}

function debug(line) {
  if (!process.env.OPENCODE_BREVITY_DEBUG) return
  try {
    appendFileSync("/tmp/opencode-brevity.log", `${new Date().toISOString()} ${line}\n`)
  } catch {}
}

/// Records whether the prompt asked for depth, leaving out text the app or a paste wrapped around it, and returns the mode it chose.
function remember(sessionID, text) {
  const next = ELABORATION_RE.test(text.replace(NOT_MINE_RE, "")) ? "soft" : "hard"
  if (sessionID) modes().set(sessionID, next)
  return next
}

/// The contract text for the session's last recorded prompt.
function contract(sessionID) {
  const current = sessionID ? (modes().get(sessionID) ?? "hard") : "hard"
  return { current, text: RULES[current] }
}

export default {
  id: "brevity",
  setup: async (ctx) => {
    await ctx.session.hook("prompt", (event) => {
      const next = remember(event.sessionID, event.prompt?.text ?? "")
      debug(`prompt session=${event.sessionID} mode=${next}`)
    })
    await ctx.session.hook("context", (event) => {
      const { current, text } = contract(event.sessionID)
      event.system.push({ type: "text", text })
      debug(`context session=${event.sessionID} mode=${current}`)
    })
  },
}
