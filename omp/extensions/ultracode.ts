import type { ExtensionAPI, ExtensionContext } from "@oh-my-pi/pi-coding-agent";
import {
	auroraColor,
	auroraLetters,
	setUltracode,
	ULTRACODE_OFF_GLYPH,
	ULTRACODE_ON_GLYPH,
	ULTRACODE_WORD,
	ultracodeOn,
} from "../../workflow-runtime/ultracode.ts";

const WIDGET_KEY = "ultracode";
const QUIET = "#8b93a1";
const POLL_MS = 4000;
const MOUSE_REPORT = /^\u001b\[<(\d+);(\d+);(\d+)([Mm])$/;
const ANSI = /\u001b\[[0-9;]*m/g;

let current = false;
let rows: readonly string[] = [];

function ansi(color: string): string {
	const channel = (offset: number): number => Number.parseInt(color.slice(offset, offset + 2), 16);
	return `\u001b[38;2;${channel(1)};${channel(3)};${channel(5)}m`;
}

/// The chip exactly as the opencode one draws it: one glyph and the word, the word in the same aurora when it is on
/// and the same faint grey when it is off.
export function chipRow(on: boolean): string {
	if (!on) return ` ${ansi(QUIET)}${ULTRACODE_OFF_GLYPH} ${ULTRACODE_WORD}\u001b[0m`;
	const letters = auroraLetters()
		.map(([letter, stop]) => `${ansi(stop)}${letter}`)
		.join("");
	return ` ${ansi(auroraColor(0, 1))}${ULTRACODE_ON_GLYPH} ${letters}\u001b[0m`;
}

/// The painted row under a left click, or undefined when the report names a row this agent never drew.
function rowUnder(report: string, top: number, painted: readonly string[]): string | undefined {
	const match = MOUSE_REPORT.exec(report);
	if (!match || match[4] !== "M") return undefined;
	const button = Number(match[1]);
	if ((button & 3) !== 0 || (button & 32) !== 0 || (button & 64) !== 0) return undefined;
	const row = painted[Number(match[3]) - 1 - top];
	return row === undefined ? undefined : row.replace(ANSI, "").trim();
}

export function onChip(report: string, top: number, painted: readonly string[] = rows): boolean {
	const text = rowUnder(report, top, painted);
	if (text === undefined) return false;
	return text.startsWith(`${ULTRACODE_ON_GLYPH} ${ULTRACODE_WORD}`) || text.startsWith(`${ULTRACODE_OFF_GLYPH} ${ULTRACODE_WORD}`);
}

function set(on: boolean): boolean {
	current = setUltracode(on);
	return current;
}

export default function ultracodeExtension(pi: ExtensionAPI): void {
	let tui: any;
	let timer: ReturnType<typeof setInterval> | undefined;

	const repaint = (): void => tui?.requestRender();

	const follow = (): void => {
		const now = ultracodeOn();
		if (now === current) return;
		current = now;
		repaint();
	};

	/// The chip owns click capture itself: omp's own inline mouse mode eats every report before an extension sees it,
	/// so the switch turns tracking on through the provider and pays the same price that mode does — text selection and
	/// wheel scrolling take the terminal's shift key while the chip is on screen.
	const mount = (ctx: ExtensionContext): void => {
		if (tui || !ctx.hasUI) return;
		current = ultracodeOn();
		ctx.ui.setWidget(
			WIDGET_KEY,
			(instance: any) => {
				tui = instance;
				rows = [];
				tui.addPaintListener?.((frame: { viewport?: readonly string[] }) => {
					rows = frame.viewport ?? [];
				});
				tui.setInlineMouseTrackingProvider?.(() => true);
				return {
					render: () => [chipRow(current)],
					invalidate: () => {},
					dispose: () => tui?.setInlineMouseTrackingProvider?.(undefined),
				};
			},
			{ placement: "aboveEditor" },
		);
		ctx.ui.onTerminalInput(report => {
			if (!report.startsWith("\u001b[<")) return undefined;
			if (onChip(report, tui?.getMutableViewport?.().top ?? 0)) {
				set(!current);
				repaint();
			}
			return { consume: true };
		});
		timer = setInterval(follow, POLL_MS);
	};

	pi.registerCommand("ultracode", {
		description: "Switch ultracode on or off for every prompt: /ultracode, /ultracode on, /ultracode off",
		handler: async (args, ctx) => {
			mount(ctx);
			const word = (args ?? "").trim().toLowerCase();
			const now = word === "on" ? set(true) : word === "off" ? set(false) : set(!current);
			repaint();
			ctx.ui.notify(now ? "ultracode on: every prompt fans out" : "ultracode off", "info");
			return undefined;
		},
	});

	pi.on("session_start", async (_event, ctx) => {
		mount(ctx);
		follow();
	});

	pi.on("before_agent_start", async (_event, ctx) => {
		mount(ctx);
		follow();
	});

	pi.on("session_shutdown", async () => {
		if (timer) clearInterval(timer);
		timer = undefined;
	});
}
