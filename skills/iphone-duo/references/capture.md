# Capturing every state, and the App Store Connect slots

Contents: [Tools](#tools) · [The matrix script](#the-matrix-script) · [Lessons from five apps](#lessons-from-five-apps) · [Reading the result](#reading-the-result) · [What cannot be scripted](#what-cannot-be-scripted) · [App Store Connect](#app-store-connect) · [Simulator quirks](#simulator-quirks)

## Tools

| Tool | Does | Install |
|---|---|---|
| `duoctl` | Fold, unfold, any hinge angle, rotate either display, tap and swipe on the inner display, report state as JSON, screenshot the display that is showing | below |
| `frames` | Applies Apple's real Duo bezels to the four slot sizes (the `frames-cli` skill) | `frames setup`; needs Pillow: `pip3 install --user Pillow` |
| `scripts/capture.py` | Runs the whole matrix with `duoctl`, validates and frames | none |

`simctl` has no pose command and Device Hub is GUI-only, so `duoctl` is the route. It is a third-party tool (github.com/skarol/duoctl, built on the HID event first documented by github.com/artemnovichkov/hinge) that posts private HID events **inside the simulator only**, through `simctl spawn`. It uses undocumented simulator interfaces verified with Xcode 27.1; if a command succeeds but `duoctl state` does not change, the interface has probably changed, so report it rather than retrying. Install a commit you have read (about 700 lines; commit `efd5e3d` was reviewed):

```bash
git clone https://github.com/skarol/duoctl ~/.local/share/duoctl
git -C ~/.local/share/duoctl checkout efd5e3d
ln -sf ~/.local/share/duoctl/skills/duoctl/scripts/duoctl ~/.local/bin/duoctl
```

`duoctl state` shows `activeScreen` (`cover` or `inner`), `orientation` and `sizePoints`. `orientation` names the interface, so the inner display is `landscape` by default. Use `duoctl screenshot out.png`, not `simctl io screenshot` without a display: the latter captures the inner display even while folded (black).

## The matrix script

```bash
scripts/capture.py --udid <udid> --bundle-id <id> --out <dir> \
  --env DEMO=1 --screen items:DEMO_SCREEN=items --screen detail:DEMO_SCREEN=detail
```

- `--screen NAME[:K=V,K=V]` is one screen and the launch variables that route to it (passed as `SIMCTL_CHILD_*`). An app with a launch-argument demo mode makes every screen one flag. Without one, use `--arg` and `duoctl tap`.
- `--screen-arg NAME=ARG` (repeatable) appends launch arguments for one screen after the bundle id, split like a shell: `--screen-arg settings='-screenshotRoute settings'` suits apps that read UserDefaults arguments. `--arg` comes first, then the screen's own.
- Every duoctl call carries `-d <udid>`, so agents on separate simulators cannot drive each other's. The script exits if duoctl lacks the flag or cannot reach the udid.
- States: `outer-portrait`, `outer-landscape`, `inner-landscape`, `inner-portrait`, `book-landscape` (127°), `laptop-portrait` (127°). `--states a,b` selects, `--list-states` prints them.
- `--states fold-cycle` is the continuity test: each screen is launched once on the open inner display, the device is folded closed and opened again without relaunching, and all three moments are captured (`fold-open`, `fold-closed`, `fold-reopen`). Compare them: the same item or screen should survive the fold, and the split layout should return. Verified on a real app: an item open beside its list stayed open on the outer display and the split came back on reopening.
- `--appearance light,dark` multiplies the matrix; `--arg` passes launch arguments such as `-AppleLanguages (fi)` for locales.
- **Warm-up:** before the first state the simulator is closed on the cover display in portrait with the first screen in the foreground, so a landscape start no longer fails every cell. `--settle` is the wait after each launch (default 4 s); `--reopen-settle` (default 4 s, never below `--settle`) is the wait after the unfold of `fold-cycle`, where a chat was once captured mid-scroll.
- **Recovery:** a refused rotation wedges the cover display, so the script does one `simctl shutdown` and `boot`, restores appearance and status bar, relaunches and retries before it records `skipped`. Each attempt is in the manifest's `recoveries` (`reason`, `state`, `recovered`, `fixed`); a pose that still refuses is not recovered again, and a run recovers at most three times.
- **Status bar:** the run overrides it (9:41, charged, full bars; `--keep-status-bar` disables that) and clears it in a `finally`, also after errors. Verified on the Duo: the override reaches its vertical status column (time, battery ring with the charging bolt, Wi-Fi), so shots no longer show the live clock and battery.
- Per capture it waits, checks the app is still running (relaunching a dead one), screenshots, and rejects black or wrongly sized images (retrying with a longer wait), and fails a capture identical to another screen in the same state. A state the app refuses, such as a landscape the app does not support on the outer display, is recorded as **skipped**, never as a pass.
- `--allow-identical SCREEN[:STATE]` (repeatable) is for screens that are legitimately identical in a pose, such as an inspector that looks like the chat beside it: the capture stays `ok`, gets `"identical": "identical-ok"` and a note, and is counted in the summary. Without it the duplicate check fails the later screen.
- **Home screen check:** with no GUI scripting, `simctl terminate` shows SpringBoard, so the script photographs the home screen once per pose and appearance (`home/`, listed in the manifest as `homeReferences`; the outer portrait one at warm-up) and rejects and relaunches a capture whose mean colour difference to it is under 2. Limit: only poses the run visits have a reference, and `fold-closed` uses the outer portrait one, so a `fold-cycle` run on its own checks fold-open and fold-closed but not a pose never visited. A liveness check (`launchctl`) still runs on every capture.
- Writes `raw/`, `framed/`, `home/` and `manifest.json`; exits 1 on any failure. It restores light mode and the display and orientation the simulator started on. `outer-landscape` tries the opposite landscape when the first is refused.
- **Rotation refused for good on the outer display** is recorded as `skipped` with `rotation refused by duoctl; ask the app's own scene to rotate (UIWindowScene.requestGeometryUpdate behind a DEBUG launch argument)`. HID rotation cannot force a scene the app does not allow, so the route is inside the app: behind a DEBUG-only launch argument (`--screen-arg NAME='-forceLandscape'`), call `windowScene.requestGeometryUpdate(.iOS(interfaceOrientations: .landscape))` after launch, and make the app's supported orientations include landscape on the outer display if Apple's guidance (landscape there) is to be met.

## Lessons from five apps

- Run long captures in the background: a tool call dies at 10 minutes, a full matrix takes longer. Redirect the output to a log and poll it.
- `--screen` and `--env` split on commas, so a launch value with a comma in it (a German question for a live model) fails with `expected KEY=VALUE` and, behind a `grep`, looks like a skipped locale. Export it as `SIMCTL_CHILD_<KEY>` in the environment of `capture.py` instead; `simctl launch` passes it through. (2026-11-04 App of the Dead)
- A full-bleed scroll view centred on `frameLayoutGuide` slides under the sidebar in the book pose: `UISplitViewController` lets the secondary column run under the primary and reports the overlap as a horizontal safe-area inset. Pin the scroll view's leading and trailing edges to `safeAreaLayoutGuide` and keep only the backdrop full-bleed. Flat inner landscape hid it; only the book-pose cell showed it. (2026-11-04 App of the Dead path map)
- Give every parallel agent its own simulator and pass its udid to duoctl (`-d`); the default only works when one Duo is booted. Sixteen at once worked: `xcrun simctl create "Duo-<app>" com.apple.CoreSimulator.SimDeviceType.iPhone-Duo com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4` per app (the plain `iOS-27-2` runtime refuses the device type), each shut down afterwards and deleted with its derived data.
- **Assert the display with every shot.** The active screen changes on its own as the simulator hands focus around — screenshots 90 seconds apart came back from different displays while nothing had been folded. `duoctl screenshot` photographs whichever is active, so read `duoctl state` beside the file name, and label each capture with what it says rather than with the pose you asked for. A capture written while the pose was still settling is worse than no capture.
- **Whether the hinge bends has changed under one runtime, so ask it.** In early December `duoctl hinge 127` on 27.2 did nothing for the app; on 2026-12-27 the same runtime bent for real: `UIHingeInteraction` streamed about ten reports in half a second, the `.division` region turned active, popovers and the keyboard moved to the lower half. `duoctl state` says `hingeAngle: null` either way. Log `reservedRegions(kind: .division)` once before you trust a `book-landscape` or `laptop-portrait` cell, and where it stays inactive say that the cell proves the layout at 180°, not the pose.
- **So give the app a DEBUG fold to photograph.** A launch flag that returns a synthetic division from the app's own fold reader (`TAILSCODE_FOLD=laptop|book`, a horizontal or vertical region across the middle of the view, marked active) makes every book and laptop layout capturable on a runtime that does not bend. Both poses of Tailscode's Home were unreadable until one existed; every screen that reads `reservedRegions` should answer that flag, and the report says the pose was forced.
- **The region turns after the hinge's last report**, both ways, and a layout pass follows it: read the fold in `viewDidLayoutSubviews`, never only in the hinge's handler, or what was placed for the laptop pose stays there on the flat screen.
- **A popover with a field in it is squeezed to one line in the laptop pose**: the system hangs it in the lower half, where the keyboard is. Give it a source on the upper edge of the fold with `permittedArrowDirections = .down` while the region is active (Solar Beam's `SkyListViewController`).
- **The software keyboard only appears when the simulator's hardware keyboard is off** (I/O → Keyboard → Connect Hardware Keyboard, ⌘⇧K). While it is on, taps focus the field and keystrokes reach it — a `K` lands in the box — but no keys are drawn, so a keyboard-state shot is impossible and a "hide keyboard" control keyed on focus is a dead button. Turn it off for the capture run; do not report the missing keyboard as an app defect.
- A screen with no launch-argument or environment route is a gap, not a pass: add one in `DEBUG` (the demo world seeded deterministically) so every screen is photographable, including the ones behind a sheet.

- `xcodebuild test` leaves the simulator shut down; boot it again before the next capture.
- `xcode-select` may point at Xcode 27.0, which never adapts the app: build with `DEVELOPER_DIR=$HOME/xcode-27.1/Xcode.app/Contents/Developer`.
- The Duo's runtime (27.1, and on Xcode 27.2 `iOS-27-2-iPhone19-4`) cannot create iPad devices, so check iPad on a simulator with the plain iOS runtime, and verify each screenshot is the app and not the home screen before trusting it.
- An app with an embedded Watch app fails simulator builds on this Mac (WatchKit unresolved): remove the Watch product from the built app and re-sign it.
- Release worktrees need the gitignored files copied in (`Secrets.swift`, `.env.local`) and `PATH=/opt/homebrew/bin` so git-lfs is found.
- Stage the release from a detached worktree so the rsync to the build host is small.
- Build numbers are per platform and version train, and must exceed the global maximum across all of them.
- Screenshot processing on the Duo type can take about 10 minutes for the last locales. Library images read `PREPARE_FOR_SUBMISSION` once uploaded; that is usable.
- A version created by API arrives with every localization copied from the previous one and an empty What's New: fill it for every locale.
- `asc validate` needs a single app info; while another platform's train is in review it fails with "N app infos match app", which `asc-ship.py stage` reports as "validate not run" and exits 0. Run it by hand once the Mac or tvOS train clears.

## Mock data for the shots

Seed it in a DEBUG-only mode switched by launch variables (`SIMCTL_CHILD_*`), never in release code. Checklist:

- **Volume:** enough rows and cards that every display, including inner landscape (951 × 669 pt), is full, not half empty. Keep under any free-tier cap or paywall threshold so the shot does not show an upsell.
- **Diversity:** several categories or groups; names of mixed length with at least one that truncates; prices or counts from small to large; every status the UI can show, in proportion; imagery that varies (different symbols, palettes or real artwork), not one repeated tile.
- **Realism:** documents and details that read as real (store, date, itemised lines, tax, order number), in the device locale's currency and date format; no lorem ipsum, no "Test 1".
- **Distinct shots:** route each screen to a different record with variables (`DEMO_CATEGORY`, `DEMO_ITEM` by name), so a gallery of detail screens shows a camera, a long-name appliance, an expiring item and an expired one, not the first row five times. `capture.py` fails a capture that is perceptually identical to another screen in the same state, which is the usual sign that routing failed.
- **Forms:** pre-fill the add or edit flow with plausible values instead of showing it empty.
- **Safe:** deterministic, no network, no real personal data, and wiping and reseeding inside `performAndWait` so relaunching cannot crash.

## Reading the result

`scripts/sheet.py --manifest <run>/manifest.json [--manifest ...] --out sheet.png` builds one PNG of every permutation in its device frame: rows are screens, columns are states, empty cells labelled `none`. Later manifests patch earlier ones, so a re-run of a few cells fixes a full run. Look at it first: columns and rows expose what single shots hide (a column where every title sits under the camera, a row that never changed).

Every cell gets looked at. Build a contact sheet per screen so one glance covers all states (Pillow: paste each raw image scaled to a common height). Things to find, from real runs:

- **Outer landscape facing the wrong way.** Closed, the camera and bar column are on the left in `landscape-flipped`, which is where Apple's frame artwork draws the camera. The other direction puts the bar on the right, so the frame's camera lands on the nav title. `capture.py` uses `landscape-flipped` for `outer-landscape` for that reason.
- A control hidden under the camera or status column (a Done or close button at the top trailing corner).
- Text clipped by the status column; content running under the vertical bar.
- A column straddling the fold in `book-landscape` (a 3-column grid on a 951 pt display puts the middle column on the fold).
- A phone layout merely stretched on the inner display.
- The home screen where the app should be: the app died. The script catches this, but a demo mode that wipes state at launch can crash on relaunch, so verify.

## What cannot be scripted

Split View halves, Picture in Picture, multiple windows, the software keyboard (partly), the inner camera and the outer-display accessory. Cover them in this order of preference: `duoctl tap`/`swipe` on the inner display (the only tool whose touches reach it; AXe, idb and `simctl` taps hit the cover touchscreen and report success while doing nothing), an XCUITest, then by hand in Device Hub. Mark what was done by hand in the report. Camera, haptics and thermals need a physical Duo; never claim them from the simulator.

## App Store Connect

Needs `asc` 5.12 or later (Duo support landed in 5.12.0; `asc version`, upgrade with the installer in the `app-store` skill). Read Apple's current numbers first, never from memory: `scripts/asc-specs.py` prints them from `asc asset-library specs`. As of 2026-10-09:

| Placement | Group | Max | Accepts |
|---|---|---|---|
| Duo screenshots (`APP_SCREENSHOT`, display type `APP_IPHONE_DUO`) | `IPHONE_DUO_PROFILE` | **10 in total** | 2034 × 1398, 1398 × 2034, 2853 × 2007, 2007 × 2853; PNG or JPEG; **no alpha** |
| Duo previews (`APP_PREVIEW`) | `IPHONE_DUO_PROFILE` | 3 | video 1920 × 886 or 886 × 1920, 23 fps, 15 to 30 s, **audio required** |
| Product page **Header** (`PRODUCT_PAGE_HEADER_ASSET`) | `DEFAULT_PROFILE` | 1 | image 5244 × 2950 PNG (16:9, universal) or 3840 × 1646 PNG (21:9); or video 3840 × 1646, 5 to 30 s |
| **Search Results** (`APP_STORE_SEARCH_RESULTS_ASSET`) | `DEFAULT_PROFILE` | 1 | image 5244 × 2950 PNG (universal) or 3:2 from 1920 × 1280 to 3840 × 2560, PNG or JPEG; or video 3:2, 5 to 30 s |

Header and Search Results are creative assets, one per localization, not Duo-specific and not screenshots: they are composed marketing images. The universal 5244 × 2950 PNG satisfies both. The Duo group is one set with a cap of 10 per localization, shared by all four sizes (the dry run accepts mixed sizes in one upload), so spend the ten deliberately; Duo screenshots are optional now and required for submissions built with the iOS 27.1 SDK from April 2027; optimised apps can be submitted today. The screenshot slots are by display and orientation, not pose, so tell the pose story inside them (flat, book and laptop shots in the inner slots, the bar-side layout in the outer ones). Resizing existing shots does not meet the spec.

Produce and place:

```bash
scripts/capture.py ... --spec spec.json                    # screenshots, all four sizes enforced
scripts/compose.py --out <dir> --hero <inner framed> --second <outer framed>   # Header and Search images
asc asset-library images upload --library-id <id> --file <png> --category CREATIVE_ASSETS
asc localizations placements create --localization-id <id> --image-id <id> \
    --placement-type PRODUCT_PAGE_HEADER_ASSET            # or APP_STORE_SEARCH_RESULTS_ASSET
asc screenshots upload --app <id> --version-id <v> --locale en-US --path <dir of RAW captures> \
    --device-type IPHONE_DUO [--dry-run | --replace --confirm]   # Duo screenshots, display type APP_IPHONE_DUO
```

`asc localizations placements create` takes `--placement-group IPHONE_DUO_PROFILE` for screenshots and previews, and `DEFAULT_PROFILE` for Header and Search. It never removes an existing placement and does not submit for review. The coverage spec for `capture.py --spec` is the four Duo sizes with the count you plan per locale, so none is forgotten:

```json
{"cells": [{"name": "inner landscape", "size": [2853, 2007], "min": 4,
            "states": ["inner-landscape", "book-landscape"]}]}
```

Plan per locale (ten shots in all, numbered so they sort in show order): lead with the inner landscape list-and-detail hero, then the book pose, inner portrait and laptop poses, then the outer portrait and landscape layouts; plus one Header and one Search image and, if wanted, previews. Multiply by every locale on the listing, and script it (`--arg -AppleLanguages`). Uploading changes the draft listing, so stage and review the files before placing them.

## Submitting

Order that worked end to end (Inventory 2.1.0, 2026-10-09): build and upload with `buildvm` on a stable Xcode 27.1 host, wait for the build to be `VALID`, `asc versions attach-build`, set What's New for every locale and read it back, upload the Duo sets and place Header and Search, `asc validate`, then create the review submission, add the app version, and submit.

- **`asc validate` first, fix every error.** It caught two newly required age-rating fields, `socialMedia` and `socialMediaAgeRestricted`; set them with `asc age-rating edit --app <id> --social-media false --social-media-age-restricted false` only when the app genuinely has no social features. It also flagged a copyright without a year and a locale description missing the Terms of Use link (a past rejection cause); fix those too.
- **Placed Header and Search images are reviewed with the version.** Adding them to the submission as separate items fails with "Asset is locked by an embedded review submission"; leave them out.
- **Submit:** `asc review submissions-create --app <id> --platform IOS`, `asc review items add --submission <id> --item-type appStoreVersions --item-id <version>`, `asc review submissions-submit --id <id> --confirm`; the version then reads `WAITING_FOR_REVIEW`.
- **Fan-out screenshot uploads can stop mid-run** with "Can't Add/Remove Relationship when reorder Set". Do not trust the exit text: list every locale (`asc screenshots list --version-id <v> --locale <l>`), check ten per locale, in order, no duplicates, all four sizes and `COMPLETE`. `--resume` once produced a duplicate and a wrong order; the reliable repair is one locale at a time with `--replace --confirm`, retrying after a pause.
- **Capture per locale with `--only`** (screen and state pairs) and `--arg=-AppleLanguages --arg="(<lang>)"`: ten captures take about a minute and a half per locale.

## Staging with asc-ship.py

`scripts/asc-ship.py stage --app <id> --platform IOS --version <V> --build <N> --ship <dir> --whatsnew <json> [--dry-run]` does the whole Submitting order up to `asc validate`, so a person only reviews and submits. `<dir>` holds `shots/<locale>/NN-*.png` (ten opaque RGB PNGs in the four Duo sizes), `placements/header-16x9.png` and `placements/search-3x2.png`.
- Reuses (renaming if needed) or creates the editable version, waits for the build to be `VALID` (30 s polls, 40 min), attaches it, checks export compliance, sets What's New per locale and reads it back, uploads one locale at a time with `--replace --confirm` (pausing on the reorder-set error) and verifies ten per locale in order, `COMPLETE`, Duo sizes only, then places Header and Search and prints `asc validate` verbatim. When validate fails with "N app infos match app" (another platform's train is in review) it prints `validate not run: <reason>; run it by hand after the Mac or tvOS train clears` and still exits 0; `stage` exits 2 only for real validate errors. `asc-ship.py selftest` checks both paths with a mocked asc.
- Safe to re-run: staged locales and placements are skipped. `--dry-run` runs every `asc` call with `--read-only`. It reports age rating, copyright and declarations, never edits them.
- It loads `ASC_*` from `~/.config/midgar/credentials.env` (without them `asc` hangs on the keychain). `submit --app <id> --platform IOS --version-id <v> --confirm` creates the review submission, adds the version and submits; without `--confirm` it prints the plan.

## Simulator quirks

Simulator screenshots carry an **alpha channel**, and App Store Connect rejects them ("image has an alpha channel or transparency"). `capture.py` rewrites every capture as opaque RGB; upload the raw captures, not the framed images (framed images have other dimensions and are for review and the Header and Search compositions). 
The active display decides what coordinates mean: `duoctl state` before any manual `tap`, because the cover display and the inner display have different sizes and `simctl launch` opens the app on whichever is active. The outer display can wedge (every rotate refused, the app launching without ever getting a scene); `simctl shutdown` then `boot` clears it. 
First launch takes several minutes; the first screenshots can be black for a few minutes after boot (the script retries). StandBy and most app extensions are unavailable; VoiceOver and the Accessibility Inspector do not work inside Device Hub. Xcode 27.1 needs macOS 26.6 or later to run.

- Film it with `xcrun simctl io <udid> recordVideo --display=1` (outer) or `--display=3` (inner); without `--display` nothing comes. Values changed through lldb in a running app do not reach the screen, so probe with a launch variable in a build of its own.
- Layout work judged on a 27.0-linked matrix is void: re-run the whole matrix after switching to a 27.1 build, and re-check the stamp after every rebuild.
- Keep the host idle during a matrix: load makes `simctl launch` fail (`FBSOpenApplicationServiceErrorDomain` code 4) for whole locales. An `app was not running` capture is a crash until the newest `~/Library/Logs/DiagnosticReports/<name>-*.ips` says otherwise.
