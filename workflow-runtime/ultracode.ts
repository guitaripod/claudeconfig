import { mkdirSync, readFileSync, writeFileSync } from "node:fs"
import { homedir } from "node:os"
import { dirname, join } from "node:path"

/// One bit on disk, in the home of whoever runs the agent, read fresh on every prompt: the chips in opencode and omp
/// and the Claude Code hook all flip the same file, so a click lands on the next turn with nothing to restart and the
/// two harnesses can never disagree about whether ultracode is on.
export function ultracodeStatePath(): string {
  if (process.env.ULTRACODE_STATE) return process.env.ULTRACODE_STATE
  const state = process.env.XDG_STATE_HOME || join(homedir(), ".local", "state")
  return join(state, "ultracode.json")
}

/// What the last click asked for: false for a missing, unreadable or malformed file, since a broken switch must never
/// silently cost every prompt a fan-out.
export function ultracodeOn(path: string = ultracodeStatePath()): boolean {
  try {
    return JSON.parse(readFileSync(path, "utf8")).enabled === true
  } catch {
    return false
  }
}

/// Flips or sets the switch and returns what it now says. A write that fails reports the state the file is left in
/// rather than claiming a change that never landed.
export function setUltracode(on: boolean, path: string = ultracodeStatePath()): boolean {
  try {
    mkdirSync(dirname(path), { recursive: true })
    writeFileSync(path, `${JSON.stringify({ enabled: on, at: new Date().toISOString() }, null, 2)}\n`)
    return on
  } catch {
    return ultracodeOn(path)
  }
}

export function toggleUltracode(path: string = ultracodeStatePath()): boolean {
  return setUltracode(!ultracodeOn(path), path)
}

export const ULTRACODE_WORD = "ultracode"
export const ULTRACODE_ON_GLYPH = "◉"
export const ULTRACODE_OFF_GLYPH = "○"

/// The chip's words, identical in both harnesses so the control reads the same wherever it is clicked.
export function ultracodeLabel(on: boolean): string {
  return `${on ? ULTRACODE_ON_GLYPH : ULTRACODE_OFF_GLYPH} ${ULTRACODE_WORD}`
}

/// The switched-on word's colour, the same six stops of the aurora the app draws round a running ultracode turn.
const AURORA = ["#35d3c4", "#4fbfe6", "#7189ef", "#9d70e6", "#c95fc0", "#e2609c"]

function channel(hex: string, offset: number): number {
  return Number.parseInt(hex.slice(offset, offset + 2), 16)
}

function mix(from: string, to: string, ratio: number): string {
  const value = (offset: number) => Math.round(channel(from, offset) + (channel(to, offset) - channel(from, offset)) * ratio)
  return `#${[1, 3, 5].map((offset) => value(offset).toString(16).padStart(2, "0")).join("")}`
}

/// The colour of one letter of the switched-on word, spread across the aurora so both harnesses paint it alike.
export function auroraColor(index: number, count: number): string {
  if (count <= 1) return AURORA[0]
  const position = (Math.min(index, count - 1) / (count - 1)) * (AURORA.length - 1)
  const stop = Math.min(Math.floor(position), AURORA.length - 2)
  return mix(AURORA[stop], AURORA[stop + 1], position - stop)
}

/// The word painted a letter at a time, as `[character, colour]` pairs, so a caller that only has a string of rows
/// leaves the aurora to the colour it can speak and a caller with a real renderer gets every letter's stop.
export function auroraLetters(): Array<[string, string]> {
  return [...ULTRACODE_WORD].map((letter, index) => [letter, auroraColor(index, ULTRACODE_WORD.length)])
}

/// The text a screen reader, a log or a test sees for the chip: the glyph, a space, and the word.
export function ultracodeChip(on: boolean): string {
  return ultracodeLabel(on)
}
