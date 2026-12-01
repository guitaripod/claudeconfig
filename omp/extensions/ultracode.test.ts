import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import ultracodeExtension, { chipRow, onChip } from "./ultracode.ts";

const ANSI = /\u001b\[[0-9;]*m/g;

let root: string;
let state: string;
let cwd: string;
let saved: string | undefined;

beforeAll(() => {
	root = mkdtempSync(path.join(tmpdir(), "omp-ultracode-"));
	state = path.join(root, "ultracode.json");
	cwd = mkdtempSync(path.join(root, "repo-"));
	saved = process.env.ULTRACODE_STATE;
	process.env.ULTRACODE_STATE = state;
});

afterAll(() => {
	if (saved === undefined) delete process.env.ULTRACODE_STATE;
	else process.env.ULTRACODE_STATE = saved;
	rmSync(root, { recursive: true, force: true });
});

function switched(on: boolean): void {
	writeFileSync(state, JSON.stringify({ enabled: on }));
}

/// A pi whose hooks are captured, so the extension can be driven without a terminal.
function fakePi(): { pi: any; hooks: Map<string, any> } {
	const hooks = new Map<string, any>();
	const noop = () => {};
	const pi: any = {
		on: (name: string, handler: any) => hooks.set(name, handler),
		registerCommand: noop,
		registerTool: noop,
		registerShortcut: noop,
		sendMessage: noop,
	};
	return { pi, hooks };
}

function mainContext(): any {
	return {
		hasUI: false,
		cwd,
		agent: { kind: "main" },
		sessionManager: { getSessionId: () => "session-1" },
		ui: {},
	};
}

describe("the omp chip", () => {
	test("reads as the same one-glyph, one-word control the opencode chip draws", () => {
		expect(chipRow(true).replace(ANSI, "").trim()).toBe("◉ ultracode");
		expect(chipRow(false).replace(ANSI, "").trim()).toBe("○ ultracode");
	});

	test("is painted in the aurora when on and in one quiet grey when off", () => {
		expect(new Set(chipRow(true).match(/\u001b\[38;2;\d+;\d+;\d+m/g)).size).toBeGreaterThan(4);
		expect(new Set(chipRow(false).match(/\u001b\[38;2;\d+;\d+;\d+m/g)).size).toBe(1);
	});
});

describe("clicking the omp chip", () => {
	const painted = ["π > a prompt", "", chipRow(false), ""];

	test("a left click on the chip's own painted row is the switch", () => {
		expect(onChip("\u001b[<0;6;3M", 0, painted)).toBe(true);
		expect(onChip("\u001b[<0;1;3M", 0, painted)).toBe(true);
	});

	test("a click elsewhere, a wheel turn, a release or a stale row is not", () => {
		expect(onChip("\u001b[<0;6;1M", 0, painted)).toBe(false);
		expect(onChip("\u001b[<64;6;3M", 0, painted)).toBe(false);
		expect(onChip("\u001b[<0;6;3m", 0, painted)).toBe(false);
		expect(onChip("\u001b[<0;6;3M", 1, painted)).toBe(false);
		expect(onChip("plain text", 0, painted)).toBe(false);
	});
});

describe("the omp extension", () => {
	test("mounts nothing in a headless run", () => {
		const { pi } = fakePi();
		expect(() => ultracodeExtension(pi)).not.toThrow();
	});
});
