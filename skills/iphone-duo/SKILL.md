---
name: iphone-duo
description: Take an iOS app from "works" to excellent on every iPhone Duo state (iOS 27.1, Apple's folding iPhone). Audits the code, fixes layout in a fixed tier order, scripts the simulator through every display, orientation and fold pose to capture and inspect each, optimises the app for each state instead of just surviving it, and produces the framed App Store screenshots for all four Duo slots. Use for "prepare for iPhone Duo", foldable iPhone, Duo screenshots, resizable windows, iPhone Split View, content colliding with the fold or cameras, or bars moving to a side edge.
---

# iPhone Duo

iPhone Duo (iOS 27.1) changes four things about layout:

1. **The scene changes displays mid-session**: 466 × 678 pt outer, 669 × 951 pt inner. The window is not the screen, and its size changes while the app runs.
2. **Bars go vertical**: status, navigation, toolbars and tab bars sit on one side edge on the outer display and on the inner display in landscape. Only the inner display in its tall layout keeps horizontal bars.
3. **The fold and the cameras reserve regions** that content must avoid.
4. **Split View and multiple windows arrive on iPhone**, so the app can be half the screen with its bar on either edge.

This is the adaptive-layout discipline iPad already demanded, with every escape hatch removed. The target is not "does not break" but excellent in every state: the inner display is an iPad-class canvas, the fold and laptop poses reward a deliberate layout, and App Store Connect wants screenshots for all four display slots. Most apps need tiers 1–4 for correctness and then a per-state optimisation pass.

## Workflow

Copy this checklist and work down it. Do not skip a gate.

```
- [ ] 0. SDK: links iOS 27.1, stamped correctly ("SDK first")
- [ ] 1. Baseline: scripts/audit.sh <repo>   (record the counts)
- [ ] 2. Tier 1 fixed, then: scripts/audit.sh --tier 1 reports 0 defects
- [ ] 3. Tier 2 fixed, then: scripts/audit.sh --tier 2 reports 0 defects
- [ ] 4. Tier 3 fixed, then: scripts/audit.sh --tier 3 reports 0 defects
- [ ] 5. Tier 4 reported to the owner (read-only)
- [ ] 6. Baseline matrix: scripts/capture.py over every screen and state, every cell looked at
- [ ] 7. Optimise: answer the questions in references/states.md per screen — starting with the bar's foot and the leading edge, which were empty in all eighteen apps swept on 2026-11-30 — then implement
- [ ] 8. Tier 5 only for what the system cannot do ("Does the system already do it?")
- [ ] 9. Full audit exits 0, builds against 27.1, matrix re-run: 0 failed, every cell reviewed
- [ ] 10. Ship: Duo screenshots, Header and Search images, every locale (`asc-specs.py`, `capture.py --spec`, `compose.py`), build host verified ("Shipping")
```

### SDK first

Behaviour is stamped by the linked SDK, not the deployment target. An app linked against 27.0 or earlier **never adapts**: it gets a 386 × 678 window beside an 80 pt black rail, horizontal bars and no reserved regions. Nothing errors, so check it:

- `xcodebuild -showsdks` lists an iOS Simulator 27.1 SDK.
- `xcrun vtool -show-build <binary>` reads `sdk 27.1`. A command-line build with `-sdk` but no `SDKROOT` was stamped 27.0 and silently lost the vertical bar and `toolbarVerticalEdge`.
- The Duo simulator runtime is a separate multi-GB download (`xcodebuild -downloadPlatform iOS`).
- **A 27.0 build looks like** a phone-sized window beside a solid black rail (about 8% of the inner display, 17% of the outer). `capture.py` refuses an app stamped below 27.1 and fails captures showing a rail (`--allow-legacy-sdk`, `--allow-black-rail` override).
- **Host with only Xcode 27.0:** `xip --expand` the 27.1 release candidate into a spare directory and build with `DEVELOPER_DIR=<dir>/Xcode.app/Contents/Developer xcodebuild … -destination "platform=iOS Simulator,id=<duo udid>"` (no `-sdk`); `vtool -show-build` on the `.debug.dylib` must read `sdk 27.1`; reinstall on the simulator.

The audit and every source fix work without the SDK. Only compiling Duo symbols and pose screenshots need it. For Apple's generic half (scene lifecycle, orientation, idiom), also run its `app-resizability` skill: `xcrun agent skills export --output-dir ~/duo-skills` (needs a running Xcode). This skill is the Duo layer on top.

### Audit and fix, in tier order

`scripts/audit.sh <repo>` is grep-based, prints file:line, and exits 1 only on **DEFECT** (wrong on Duo). **REVIEW** hits need judgement and never gate. `--review` lists them, `--json` emits one object per hit, `--exclude '*Tests*'` skips paths, `--ios-only` skips the other platforms of a shared repo. A DEFECT that is genuinely fine (an orientation policy that must read the idiom, a deliberate `UIScreen.main` in a non-UI utility) gets rewritten, or marked `duo-audit:ignore <reason>` on that line, never silently skipped.

**Do not reorder.** Each tier assumes the previous one is clean:

| Tier | Fixes | Why it comes here |
|---|---|---|
| 1 | Screen, orientation, idiom, key window | Neither device nor rotation is knowable when the display changes |
| 2 | Safe areas, layout margins, keyboard | A vertical bar puts the whole inset on one edge and zero on the other; iOS 27.1 also zeroed a `UIView`'s default layout margins |
| 3 | Bars | Custom `UIToolbar`/`UINavigationBar`/`UITabBar` and hand-rolled `HStack` toolbars never go vertical; only bars owned by `UINavigationController`, `UITabBarController`, `NavigationStack` or `NavigationSplitView` do |
| 4 | Plumbing | Launch screen, `UIRequiresFullScreen`, scene lifecycle, orientations. **Report, never change silently** |
| 5 | Arrangements, reserved regions | Last. Reaching here early is the most common mistake |

Detection patterns and the replacement for each are in `references/audit-rules.md`. After each tier, re-run that tier's audit and the build before moving on.

## Does the system already do it?

**Inherited with standard components, no code:** `NavigationSplitView`/`UISplitViewController` collapse on the outer display and adjust around the fold. `TabView`/`UITabBarController` go vertical and can become a sidebar on the inner display. Sheets, alerts, menus and popovers move away from the fold (a plain `.sheet` takes the leading panel in book pose, the lower panel in the laptop pose). `.split` arrangements divide across the fold.

**Yours to handle:**

| Situation | Tool |
|---|---|
| Two views, main–detail | `ArrangementView` with `.split` |
| Two views, foreground over background | `ArrangementView` with `.overlay` |
| Grid that should divide across the fold | Even column count, decided from the *inactive* division region |
| Custom edge-to-edge chrome a container does not move | `reservedRegions(kind:)` |
| Effect that tracks how far it is folded | `onHingeChange`, **never for layout** |
| Camera UI that must follow the user between displays | `AVCaptureDeviceDirectionCoordinator` (`references/camera.md`) |

Move elements by purpose, not geometry: alerts toward the trailing side in book pose, media to the top region and controls to the stable bottom region in the laptop pose (Apple's name for a portrait inner display with a horizontal fold). Scrolling content does not displace; it already scrolls. Audit centred layouts first, since the centre is where the fold lands. Never drop a control in one pose that exists in another.

### The bar's foot is the screen's own

The eighteen apps swept on 2026-11-30 all arrived with the same defect: the top of the column carried Done and the overflow, and the rest of it — the half the thumb rests on — was empty. Fill it per screen, out of the app's own model:

| Bottom group, one press each | Top group |
|---|---|
| the screen's rooms — the list, the machine, the library, the camera, the cart | Back, Close, Select |
| its primary action — Record, Render, Save, Play, Send | menus and the overflow `…` |
| the way out of the keyboard, while a field holds focus **and the keyboard actually covers part of the window** — with a hardware keyboard attached the field still takes keystrokes and the item is a dead button | nothing else |

- **One-press actions only at the foot**: a menu opened from the foot closes itself on 27.1.
- Plain `UIBarButtonItem`s with an icon and a title. A custom-view item never goes vertical, and in a narrow column UIKit may draw the item icon-only — keep the title for VoiceOver and for the overflow.
- Show the toolbar **only** while `verticalBarEdge` is set: without a vertical bar the same items become a strip under the composer and cost 82 pt of screen.
- Where the screen already draws its verbs inline under the stage, let that bar step aside while the bar's foot carries them, so one action lives in one place and the stage keeps the room.
- Same functions in every pose: the vertical bar is a re-placement, never a different feature set.

Two layout lesions cost nearly every one of those apps a screenful. **A footer whose content is pinned to the chain above *and* to `keyboardLayoutGuide`** is over-constrained: the content floats mid-card and the card runs past the bottom edge. Let the brief's own content decide the container's height, and let the stage above absorb the remainder. And **a fixed-size action button with a long title** wraps to three clipped lines on a wide canvas: give it the words beside the mark (`.leading`, a width that fits) where the canvas is wide, and keep the square on a phone.

### The display move is the transition

Unfolding is the one moment the app must not snap, and the system does not animate it. `windowScene(_:didUpdateEffectiveGeometry:)` arrives before the window takes its new size — the scene already wears 951 × 669 while the window is still 466 × 678 — so without an answer the app paints its phone layout on the panel that has just lit up and jumps 110 ms later.

Take the window's picture *before* resizing it, settle the new size at once (`window.bounds.size = size; layoutIfNeeded()`), lay the picture over the new layout at its own aspect, and dissolve it out over about a quarter of a second. Animating the window's bounds instead exposes black at the edges; cross-dissolving the *live* layouts instead ghosts every line of text. Reduce Motion cuts straight. `MidgarDisplayMove` in MidgarKit ≥ 4.9.2 is this, one call from the scene delegate; every Midgar app answers with it since 2026-12-01.

The hinge is a second, earlier signal and a different job: `UIHingeInteraction` streams the angle while the device is being opened, for effects that track the fold. It is not a layout input, and whether the 27.2 simulator reports it has changed (`references/capture.md`).

## Traps that are not in Apple's docs

Measured on the 27.1 simulator unless marked.

- **Never derive posture from the hinge angle.** `status` flips to `partiallyOpen` at ~20° and back to `closed` at 27° or 46° while dragging, but settles by band after a click. Same angle, different pose. Branch on `status`, scene geometry and reserved regions; use the angle only for effects. Apple's framework engineers confirm there is **no guaranteed update frequency**, so smooth with a spring and treat the angle as a target, not a per-frame input.
- **Reserved regions arrive after the first layout pass, and an empty result is not proof.** Read them inside the `GeometryReader` body or `layoutSubviews` on every pass; never cache, never decide once at launch. Even `.includeInactive` has returned `[]` on a Duo in `viewDidAppear` (Apple Developer Forums thread 847902, unanswered). Do not build a "detect Duo at startup" branch; lay out from what you are told.
- **The outer display reported no regions at all** in a live 27.1 probe, not even inactive ones. Empty does not mean "no camera to avoid".
- **`GeometryProxy.size` is already inset.** Subtracting the safe area again counts it twice.
- **`UIScreen.main` stays 466 × 678 on the inner display**, with its own size classes.
- **The vertical bar follows the camera.** A closed device rotated flips the 84 pt column between trailing and leading. A control "on the right" must read the edge. `toolbarVerticalEdge` is `HorizontalEdge?` in SwiftUI (nil = none or unresolved) and `UIVerticalBarEdge` in UIKit (`unspecified`); it resolves leading/trailing while `safeAreaInsets` is physical.
- **UIKit's reserved regions are physical, SwiftUI's are mirrored.** `UIView.reservedRegions` measures from the left edge in every language, while SwiftUI's `GeometryProxy.reservedRegions` mirrors for right to left by default. A SwiftUI layout fed a UIKit frame (`.frame(width: fold.minX)` for the leading pane) puts the divider off the fold in Arabic and Hebrew, by the width of the vertical bar (about 80 pt on the inner display), which no LTR capture shows. Mirror the frame for the environment's layout direction, as MidgarUI's `midgarFold` does, and capture one RTL locale in the book pose. (2026-11-30, Double Kick)
- **In Split View the bar can be on either edge**, and window-to-screen conversion returns `{0,0}` for both halves. A reserved-region frame is clipped to your view, so a narrow sliver at the shared edge tells you the side (`references/audit-rules.md`, tier 2).
- **`.overlay`: the *primary* view floats** top-leading over the secondary; `overlayArrangementZIndex` reads 0 at the root, so read it from a subview. **`.split` can drop the secondary view** when both do not fit along an allowed axis, with no error. **The fold overrides `splitArrangementLayoutRatio`** in book pose.
- **UIKit does not lay the tab column out again** when rooms are swapped, when the app selects a room or when a badge comes: icons lie on each other and badges hang beside the wrong room (`references/audit-rules.md`, tier 3, has the nudge that cures it). Look at the column after signing in and out.
- **The inner display is landscape-native (270°) and ignores `supportedInterfaceOrientations`.**
- **New windows cannot be created on the outer display**; handle the activation error.
- **Fill-cropped 16:9 media on the inner display wastes about 134 pt**, a fifth of the screen. Pick fill or fit from the current aspect ratio.
- **Accessibility frames lie across displays.** `duoctl elements` reports the app at 466 × 678 — that is `UIScreen.main.bounds`, not the window — and an element's frame belongs to whichever window is foreground, which changes as the simulator hands focus between displays. Measured 2026-11-30: an element read at y 518 in a 951 × 669 scene while the tree insisted the app was 669 × 951. `duoctl state` says which display is active; screenshot it and read the picture. Never measure a layout from the tree.
- **A sheet keeps the height it was presented at.** Unfold under a page sheet and its bottom lands off the display with the last rows unreachable, because the detent was resolved against the display it rose on. A form sheet with a grabber, or the whole window while a vertical bar is present, and it is looked at in all six poses.
- **`readableContentGuide` brings no margins on 27.1.** A column pinned to it sits flush against the safe area, on every size. Pin to `safeAreaLayoutGuide` and add the margins yourself.
- **A floating search field or tab bar does not grow the safe area.** It floats over the content, so a list's last row hides under it: measure the field's own frame and inset the list by the overlap.
- **A menu opened while a field holds focus opens behind the keyboard**, with its lower rows unreachable. End editing before presenting any menu or sheet from a screen with a text field.

## Cover every state

Only the iPhone Duo simulator shows vertical bars, reserved regions and the fold. The state space is large: two displays, both orientations, flat, book and laptop poses, any angle between, Split View halves, Picture in Picture, windows, keyboard, camera, dark mode, Dynamic Type, locales. `references/states.md` lists every state with Apple's wording, what the system does, and what excellent means; `references/capture.md` has the tools.

**Fill every view with diverse, realistic data first.** A shot of an empty or uniform view is a failed shot. Seed enough content to fill the largest display (inner landscape is 951 × 669 pt: a dozen or more rows, several grid rows), with varied names including one long enough to truncate, a spread of magnitudes, every badge and state the UI can show (fine, expiring, expired, unread, error), varied imagery rather than one tile style, and believable documents (an itemised receipt, not a placeholder). Route different shots to different records through launch variables so no two screens show the same item, keep currency and dates in the device locale, use fictional people and no third-party platform names, and make the seeding deterministic, offline and safe to relaunch. `references/capture.md` has the checklist.

**Script the matrix, then look at it.** Install `duoctl` (`references/capture.md`; no GUI permission needed), then:

```bash
scripts/capture.py --udid <udid> --bundle-id <id> --out <dir> --env <K=V> \
  --screen items:<K=V> --screen detail:<K=V> --screen settings:<K=V> \
  --screen-arg settings="-screenshotRoute settings"
```

It folds, unfolds, sets 127° and rotates through six states (outer portrait and landscape, inner landscape and portrait, book, laptop), launches each screen, rejects black, mis-sized or dead-app captures, frames the rest with `frames`, and writes a manifest. Skipped is not passed: a state the app refuses (landscape on the outer display of a portrait-only app) is a decision to make, not a gap to hide. If the app has a launch-argument demo mode, each screen is one flag; otherwise add one in DEBUG, with its seeding made safe to relaunch.

The script first resets the simulator (closed, portrait, app foreground), recovers a wedged cover display once, pins the status bar to 9:41 and rejects a capture that shows the home screen. `--screen-arg NAME=ARG` passes launch arguments per screen and `--allow-identical SCREEN[:STATE]` accepts a pair that is legitimately identical. Run long matrices in the background; "Lessons from five apps" in `references/capture.md` lists what the first five apps cost.

**Continuity matters as much as poses:** `--states fold-cycle` folds the device closed and open again without relaunching, so what the person was looking at must survive. **Then inspect every cell.** `scripts/sheet.py` builds one framed PNG of every screen × state, which exposes patterns single shots hide (a column where the camera covers every title, a row that never changed). Look for controls under the camera or status column (a Done or close button at the top trailing corner), clipped text, content under the vertical bar, a grid column on the fold, a phone layout stretched across the inner display, and a launcher screen where the app should be.

**Optimise, do not just repair.** For each screen answer the questions in `references/states.md` and implement the answers: the inner display wants an iPad-class layout (split view, sidebar, columns), book pose wants an even column count, the laptop pose can split content above controls below without removing anything, Apple asks for landscape on the outer display. Re-run the matrix after.

**Not scriptable:** Split View halves, Picture in Picture, windows, the inner camera and the outer-display accessory. Drive what `duoctl tap`/`swipe` can reach, do the rest by hand, and say which cells were manual. Camera, haptics and thermals need a physical Duo; never claim them from the simulator.

**Frame every shot with `frames`** (the `frames-cli` skill); the script does it and the framed output is the deliverable. Run `frames doctor` first; it needs Pillow (`pip3 install --user Pillow`).

Done means the SDK checks pass, the full audit exits 0, the matrix has 0 failed, and each cell has been looked at, not assumed.

## Shipping

App Store Connect takes four Duo screenshot sizes (outer 1398 × 2034 and 2034 × 1398, inner 2007 × 2853 and 2853 × 2007), **ten in total per localization** (one set shared by all four sizes), plus one product page **Header** image, one **Search Results** image and optional previews. Header and Search Results are composed creative assets (5244 × 2950 PNG serves both), not screenshots. Read the live limits with `scripts/asc-specs.py` (needs `asc` 5.12 or later), build the screenshots with `capture.py --spec`, the Header and Search images with `compose.py`, and place them with `asc`. Run it per locale. Placements, commands and the screenshot story are in `references/capture.md`. `scripts/asc-ship.py stage` does the App Store Connect side in one idempotent run (version, build, What's New, screenshots, placements, `asc validate`) and `submit --confirm` sends it to review. While another platform's train is in review, `asc validate` cannot run ("N app infos match app"); `stage` warns and exits 0, so run validate by hand afterwards.

**Build host.** The Duo adaptation exists only in a binary linked against the iOS 27.1 SDK, so the build host must run Xcode 27.1 (needs macOS 26.6 or later) **and** be a stable macOS: a beta host stamps `BuildMachineOSBuild` and the upload is rejected (ITMS-90111). A host or VM still on Xcode 26.x produces a binary that never adapts. Tart guests cannot update their own macOS (`softwareupdate` fails with "Failed to find SFR recovery volume"), so a new guest has to be created from an IPSW. Check all three before starting the release: `xcodebuild -version`, `sw_vers -buildVersion`, `xcrun vtool -show-build <archive binary>` reads `sdk 27.1`. A recipe that worked (2026-10-09): pull Cirrus Labs' `macos-tahoe-base` image (it tracks the latest macOS 26.x, 26.6.2 then), clone it, grow the disk (`tart set <name> --disk-size 100`, then `sudo diskutil apfs resizeContainer disk0s2 0` in the guest), copy Xcode 27.1 into `/Applications` and select it, then run `buildvm provision` with `BUILDVM_NAME=<name>`; it skips the Xcode copy when one exists. Budget about 45 GB of host disk, and the first archive downloads the iOS platform (about 13 GB). Password ssh to a fresh guest needs `-o PubkeyAuthentication=no`, or the agent's keys exhaust the server's attempts.

A featuring nomination's free-text Helpful Details can state support for all poses.

## References

| File | Load when |
|---|---|
| `references/audit-rules.md` | Triaging audit findings: patterns and replacements per tier, SwiftUI and UIKit |
| `references/api-surface.md` | Writing Duo code: every symbol, version-tagged, with gating recipes |
| `references/states.md` | Planning the optimisation: every state, Apple's rules, use-case patterns, per-screen questions |
| `references/capture.md` | Capturing: duoctl install, the matrix script, the four App Store slots, what cannot be scripted |
| `references/measured.md` | Needing a number: displays, insets, fold geometry, keyboards, device identity |
| `references/camera.md` | The app uses AVFoundation, the one area with no system fallback |

Apple, in reading order: [Prepare](https://developer.apple.com/iphone-duo/prepare/) → [Preparing your app for iPhone Duo](https://developer.apple.com/documentation/technologyoverviews/preparing-your-app-for-iphone-duo) → [Designing for iPhone Duo](https://developer.apple.com/design/human-interface-guidelines/designing-for-iphone-duo). Tech Talks 111461 (prepare), 111462 (bars), 111463 (adaptive layouts), 111464 (displays and scenes), 111465 (camera), 111466 (design). Apple's doc pages need JavaScript; swap `developer.apple.com` for `sosumi.ai` to fetch them as Markdown.
