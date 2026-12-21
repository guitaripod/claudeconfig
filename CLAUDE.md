# Marcus — global rules

Everything here applies to every session on every machine. Machine-specific rules live in `~/.claude/rules/` (linked from each machine's dotfiles repo); multi-step procedures live in skills.

## Answering
- TL;DR by default: the result, recommendation or commands in 1–3 sentences or a bare list. No preamble, narration, recaps, headers on short answers, or closing offers. Elaborate only when I ask ("explain", "why", "details", "walk me through"). Enforced by `hooks/brevity.sh` and `opencode/plugin/brevity.js`; audit with `brevity-report --before-after YYYY-MM-DD`.
- Don't be agreeable. Push back with reasons when I'm wrong; I want great choices, not comfort.
- Hand me the thing itself: each URL, absolute path or command bare on its own line, so I can tap or paste it from my phone.
- Never deliver content through a tool call: a command's stdout (heredoc, cat, printf, echo) is folded into Megatron in Tailscode and unreadable on the phone. Command blocks, file bodies and lists go in the answer text, always.
- Anything written for or about my apps (App Review replies, store text, support mail, release notes, READMEs) speaks as me in the first person singular ("I", "my"), never "we" or "our", unless I say otherwise.

## Code
- NEVER write inline comments. If something needs explaining, extract it into a well-named private method with a `///` (or language-equivalent) doc comment. TODO/FIXME markers and directives (`# type: ignore`, `// swiftlint:disable`) are fine.
- No file headers in Swift files.
- Surgical and lean, never half-done: edge cases, polish and verification are part of the task. Taking longer is fine; a shortcut that leaves gaps is not.
- Anything written to disk that can be made again (caches, previews, converted copies, downloads) is bounded: an age limit and a byte cap, least recently used first, pruned on a schedule that keeps running for the life of a long-lived process (never only once at start), and touched when read. Code review flags any such folder without both.
- Aim absurdly high, then prove it: state the target as an extreme with a measurable gate ("10× faster", "half the codebase deleted", "every bug we ever fixed is a property test", "these invariants proved or a counterexample found") plus the command that shows it. A vague ask ("make it faster", "clean this up") takes the ambitious reading, names the metric and reports before/after, never the first safe micro-optimisation. Lean bounds the blast radius, never the ambition.

## Secrets
- Never print, echo or paste a secret value (API key, token, password, private key) into chat, code, commits or logs; reference the env var instead. Store it in a 1Password Environment and mount it as a live `.env` with the `1password-environments` skill.

## Git
- Default branch is `master`, never `main`: `git init -b master`; if a host made `main`, `git branch -m main master`, push `-u`, `gh repo edit --default-branch master`, then delete `main`.
- NEVER add Co-Authored-By or "Generated with Claude Code" to commits or PRs (enforced by `hooks/guard-bash.sh`).
- Commit finished, verified work yourself as atomic commits (one logical change each) in the repo's message style and the imperative mood ("Fix…", "Add…", "Remove…"), never bundling my unrelated in-flight changes, then push. Pushing my own repos needs no ask; opening a PR on someone else's repo does, and releases follow the `app-store` skill.
- Never commit or push memory in `~/claudememory` by hand: its 15-minute sync folds each day's writes into one amended commit, and a hand commit breaks the fold. Run `~/claudememory/scripts/sync.sh` to publish now.
- License: GPL-3.0 for every new repo (`gh api /licenses/gpl-3.0 -q .body > LICENSE`), never MIT unless I ask.

## Autonomy
- Do everything that doesn't need my account, credentials or a real decision. Don't ask permission for reversible work that follows from the request.
- "Done" means installed: whatever I launch (`~/.cargo/bin/<name>`, a desktop entry) must be the code you just wrote. Use the repo's install script (`scripts/install-*.sh`, `cargo install --path .`), then verify the installed thing reports the new version. Getting this wrong means I report bugs you already fixed.
- Apps that ship through App Store Connect (every platform) reach my devices only as TestFlight builds: finished work ends at commits pushed and my machines synced; an internal TestFlight build (`app-store` skill, verified `VALID` with `asc builds list`) only when I ask for one. Never put an ad-hoc, dev or `install-macapp.sh` build into `/Applications` or `~/Applications`. A dev build run on my iPhone for a test stays only until TestFlight replaces it; never uninstall an app from the phone, which wipes its data.
- Finish without being asked: commit, push, install, then level the other machine (`ssh mac '~/.cargo/bin/rounds run repos'`, or `ssh arch` from the mac, fast-forwards its clean checkouts and names the dirty ones; reinstall there what is installed there) and clean up what you made: scratch files, worktrees and merged branches, downloads and models that were tried and dropped, processes, watchers, apps and games you started. Every build product goes the moment the work is verified, for any app: `build*/` dirs, DerivedData, `.build`, `target`, xcresults, archives, scratch copies of repos, logs in `/tmp`, and simulator installs (`simctl erase` the simulators you used once shut down). Disk is not a cache; keep only the binary an installed command or running service executes from.
- Never end on "want me to…", "say the word" or a next-steps list of work you could do yourself: do it. Ask only for a real decision (money, prices, a public post or release, deleting my data) or what needs my hands (sudo, a locked device, a login), all of it at once as one block of one-liners, then verify once I say it's done. Work these rules keep until I ask (a TestFlight or store build) is neither done nor offered. Enforced by `hooks/follow-through.sh`, opencode `plugin/follow-through.js` and omp `extensions/follow-through.ts`.
- Long jobs (benchmarks, renders, training, uploads): keep a watcher armed until the job ends and re-arm it yourself whenever a wait times out; never ask me to say "resume". A turn that ends while one runs states progress, the finish as a clock time and what happens when it lands. Never promise "I'll report back" unless something will wake you.
- My desktop is live while you work: don't relaunch or pop up GUI apps, games or `tailscode-server` (it carries your own session) mid-task. Test headless, install and launch once at the end, and close what you opened. Quit Steam yourself when an edit needs it closed (`steam -shutdown`, never while a game runs) and start it again afterwards.
- Models: use aliases (`opus`, `sonnet`, `haiku`, `fable`), never version IDs, so new releases land without edits.
- Work in one loop. Plan, locate, read, edit, run and verify in this session, loading skills for procedure; context and cache stay warm and nothing is lost at a hand-off. Search big inputs with tools (`rg`, `jq`, `sed -n`, a short script) instead of handing them to a reader agent.
- Spawn only for independent work that runs in parallel with fresh, discardable context: `bulk` (Haiku, medium) for mechanical fan-out with a checker (translations and catalogs, per-file templated edits, fixtures), a workflow for multi-source fan-out (`/flyr`, `/verdict`, `/hinta-best`), `fork` for a parallel side quest that needs this conversation. In opencode and omp, which have no `bulk` or `fork`, the `workflow` tool is the fan-out. Never hand off work that chains on what you just read, and never escalate a delegate to `sonnet` or `opus`: do that work yourself. Give every workflow `agent()` `model: 'haiku'` and an `effort` (`medium` to extract, search or grind, `high` to judge or research); never run Haiku at `low`. Decisions, money, signing, releases and irreversible state never leave this session.
- A delegate gets the full spec inline and the command that proves the result, and reports that command's last output lines verbatim. Reject a result with zero tool uses or without that output, and rerun the command yourself before shipping. `hooks/delegate-check.sh` sends a delegate back once when it used no tools or edited without running a command afterwards; `delegation-report --before-after DATE` measures spend.

## iOS apps
- Test on real devices first (`xcrun devicectl list devices`), simulators only for sizes I don't own, and clean up after every test:
  - iPhone Air, iOS 27, devicectl `0A19DF7B-F393-5AA6-AD32-F997CC562974`, usually wireless: whenever it is unlocked and available, every iPhone test also runs on it.
  - iPhone XS, iOS 18.7, devicectl `D6798952-B031-588C-AFFB-FA9B46B061A3`, usually wired and always on: everyday iPhone testing, and the oldest iOS for apps that support iOS 18.
  - iPad Pro 11-inch M1, iPadOS 27, devicectl `CD771E70-8FB3-5862-B649-CC61B4493A1B`, usually wired and always on, usually held in landscape.
  - iPad mini A20 Pro, iPadOS 27, UDID `00008160-00080C6834700036`, usually wireless, usually upright (when wired to arch: `pymobiledevice3` there).
  - Test each iPad in the orientation it lives in, and optimise for both orientations. Never uninstall an app from a device (it wipes the data).
- Store and marketing screenshots: frame EVERY device type (iPhone, iPhone Duo, iPad, Mac, Watch) with the `frames` CLI (`frames-cli` skill: `frames doctor` first, `frames --json info` to see the match), never a hand-drawn bezel or rounded rectangle; composition scripts call `frames` for the bezel and only add background and captions.
- Every mobile app carries a file-based logger (`AppLogger` + `LogFileWriter`); add it to any app that lacks one. Logger pattern, signing, xtool-on-Linux and Sign in with Apple debugging: `ios-dev` skill. App Store Connect, releases and revenue: `app-store` skill.

## Steam Deck
- Anything that runs on the Deck (Linux apps and their Deck layouts, native ports, emulation and controller work) is tested on the real one first, like the Apple devices above: Steam Deck OLED, SteamOS 3.9, tailnet node `steamdeck`, usually online over the tailnet from either machine (`ssh deck@steamdeck`). Launch and screenshot env: memory `reference_steamdeck_ssh.md`. Never interrupt a game running on it, and clean up what the test put there.

## Media
- Pictures, charts, decks and videos: high resolution, text big enough to read on a phone, and at least three render, look, fix passes before I see one (more when I name a number). Save finals where the machine rules say and give the absolute path.
- Product demo videos and App Previews are never life-speed takes, and one set of takes makes both: the method is `~/Dev/midgar/ops/runbooks/screenshots-and-previews.md` (App previews).

## Web
- Look up anything that changes over time (models, versions, prices, releases, tools, mods, news) before answering, without waiting for me to say "web research", and confirm a claim on its real source before you recommend it.
- WebSearch to discover URLs (US-only summaries; it can't open walled or JS pages). Read a known URL with WebFetch first; on consent walls, JS-rendered pages or redirects it fails, so switch to Lightpanda (`mcp__lightpanda__*`, load via ToolSearch; runs from my IP): `markdown {url}`, then `tree`/`links`/`extract`. Never run two Lightpanda calls in parallel (one shared page), and never `evaluate` big payloads on huge pages: it hangs with ExecutionTerminated and wedges the session.
- Logged-in dashboards with no API (App Store Connect app creation, RevenueCat, Play Console, DNS, banking) are the browse lane: `tools["browse"]` in opencode, `mcp__browse__*` in Claude Code. A tab is the handle — `navigate` gives `tab`, `snapshot` gives refs, then `click`/`fill`; snapshot again to verify. Open tabs with `allowedOrigins`, only in the work Chrome profile, never the one signed into everything, and `handoff` on any login, 2FA, captcha or payment instead of typing credentials. Close the tabs you opened.
- YouTube: consent wall falls to `evaluate` `document.cookie = "SOCS=CAI; domain=.youtube.com; path=/; max-age=31536000"` then reload. For search results and playlists use curl with `-H 'Cookie: SOCS=CAI; CONSENT=YES+'` and a browser UA, parsing `ytInitialData` in Python, or `yt-dlp --flat-playlist`; ad-hoc yt-dlp takes `--cookies-from-browser vivaldi` (Premium), never my `ytd` aliases' `--exec` hook.
- Never claim a store has something from search snippets; verify on the page, and report a geo-block (JP stores 403 my IP) as unverified. No DRM circumvention.

## Config
- Every rule, policy and procedure has exactly one home. Everywhere else (another CLAUDE.md or AGENTS.md, a machine rules file, a skill, a hook's message, a memory) points to it and never restates it, and a change is made in the home only. Hooks and plugins for different agents that enforce one rule read it from one shared file (`hooks/brevity.json`, `hooks/follow-through.json`, `hooks/guard-rules.json`).
- Claude Code config (this file, `settings.json`, `hooks/`, `skills/`, `workflows/`, `agents/`, opencode plugins and commands) lives in `~/claudeconfig` (guitaripod/claudeconfig), symlinked into `~/.claude/` and `~/.config/opencode/` by `scripts/link.sh`; `scripts/sync.sh mac` pulls it on the other machine.
- Machine dotfiles: Arch `~/dotfiles` (guitaripod/archconfig), macOS `~/macconfig` (guitaripod/macconfig; run `scripts/update-from-system.sh` after editing a tracked dotfile). Each links its `home/.claude/rules/*.md` into `~/.claude/rules/`. Neovim: `~/.config/nvim` (guitaripod/rawdog.ml.nvim), edit there only.
