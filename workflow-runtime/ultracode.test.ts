import { afterAll, beforeAll, describe, expect, test } from "bun:test"
import { mkdtempSync, readFileSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import path from "node:path"
import { ultracodeModeNotice, ultracodeNotice } from "./instructions"
import {
  auroraColor,
  auroraLetters,
  setUltracode,
  toggleUltracode,
  ULTRACODE_WORD,
  ultracodeChip,
  ultracodeLabel,
  ultracodeOn,
  ultracodeStatePath,
} from "./ultracode"

let root: string
let state: string

beforeAll(() => {
  root = mkdtempSync(path.join(tmpdir(), "ultracode-"))
  state = path.join(root, "nested", "ultracode.json")
})

afterAll(() => {
  rmSync(root, { recursive: true, force: true })
})

describe("the switch on disk", () => {
  test("a switch nobody has clicked reads as off", () => {
    expect(ultracodeOn(state)).toBe(false)
  })

  test("a click writes one bit and reads it back", () => {
    expect(setUltracode(true, state)).toBe(true)
    expect(ultracodeOn(state)).toBe(true)
    expect(JSON.parse(readFileSync(state, "utf8")).enabled).toBe(true)
    expect(setUltracode(false, state)).toBe(false)
    expect(ultracodeOn(state)).toBe(false)
  })

  test("the toggle flips whatever the file says, including a file another harness wrote", () => {
    setUltracode(false, state)
    expect(toggleUltracode(state)).toBe(true)
    expect(toggleUltracode(state)).toBe(false)
  })

  test("a malformed file is off rather than a fan-out nobody asked for", () => {
    const broken = path.join(root, "broken.json")
    setUltracode(true, broken)
    Bun.write(broken, "{ not json")
    expect(ultracodeOn(broken)).toBe(false)
  })

  test("ULTRACODE_STATE moves the file, so a test or a second machine never touches the real switch", () => {
    const saved = process.env.ULTRACODE_STATE
    process.env.ULTRACODE_STATE = path.join(root, "elsewhere", "ultracode.json")
    try {
      expect(ultracodeStatePath()).toBe(process.env.ULTRACODE_STATE)
    } finally {
      if (saved === undefined) delete process.env.ULTRACODE_STATE
      else process.env.ULTRACODE_STATE = saved
    }
  })
})

describe("the chip both harnesses draw", () => {
  test("one glyph and one word, the same in opencode and omp", () => {
    expect(ultracodeLabel(true)).toBe(`◉ ${ULTRACODE_WORD}`)
    expect(ultracodeLabel(false)).toBe(`○ ${ULTRACODE_WORD}`)
    expect(ultracodeChip(true)).toBe(ultracodeLabel(true))
  })

  test("the aurora runs from teal to rose across the word, one stop for each letter", () => {
    const letters = auroraLetters()
    expect(letters.map(([letter]) => letter).join("")).toBe(ULTRACODE_WORD)
    expect(letters[0][1]).toBe("#35d3c4")
    expect(letters.at(-1)?.[1]).toBe("#e2609c")
    expect(new Set(letters.map(([, color]) => color)).size).toBeGreaterThan(4)
    for (const [, color] of letters) expect(color).toMatch(/^#[0-9a-f]{6}$/)
    expect(auroraColor(0, 1)).toBe("#35d3c4")
  })
})

describe("the notice a switched-on turn carries", () => {
  test("the typed word and the switch explain themselves differently and ask for the same work", () => {
    const typed = ultracodeNotice([])
    const switched = ultracodeModeNotice([])
    expect(typed).toStartWith(`The user asked for multi-agent orchestration (the word "ultracode").`)
    expect(switched).toStartWith("The user switched ultracode on for every prompt in this harness")
    expect(switched).toContain(`calling the "workflow" tool`)
    expect(typed.slice(typed.indexOf("Do this task"))).toBe(switched.slice(switched.indexOf("Do this task")))
    expect(switched).not.toContain("Saved workflows:")
  })

  test("saved workflows are offered by name in both", () => {
    const saved = [{ name: "flyr", description: "", script: "" }] as any
    expect(ultracodeModeNotice(saved)).toContain("Saved workflows: flyr")
    expect(ultracodeNotice(saved)).toContain("Saved workflows: flyr")
  })
})
