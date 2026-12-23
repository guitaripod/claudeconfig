# Audit rules

Detection patterns and replacements, in fix order. Each tier assumes the previous one is clean. `scripts/audit.sh` automates detection and reports file:line; this file is the replacement guidance.

[Running on a real repo](#running-on-a-real-repo) · [Tier 1](#tier-1--screen-orientation-idiom) · [Tier 2](#tier-2--safe-areas-and-layout-margins) · [Tier 3](#tier-3--bars) · [Tier 4](#tier-4--plumbing) · [Tier 5](#tier-5--custom-layout-last) · [Review-only hints](#review-only-hints-from-real-runs) · [SwiftUI](#swiftui-specific) · [Objective-C](#objective-c)

In the script, DEFECT patterns gate the exit code; REVIEW patterns (including `ignoresSafeArea()` with no edges, which is correct for a background, and every Tier 4 check) never do. Tier 5 is review-only.

---

## Running on a real repo

- **`--ios-only`** skips the other platforms and the non-app directories of a shared repo, so only the iPhone target is audited: directories named `macos`, `Mac`, `mac`, `watch`, `Watch`, `linux`, `Linux`, `tvos`, `vision`, `android`, `Design`, `marketing`, `build`, `build-*`, `.build`, `DerivedData`, `Pods`, anything matching `*Tests*`, and names ending in `Mac`, `Linux` or `Watch App` (a `flaccyMac` target). When the repo keeps the iOS app in a subdirectory (`ios/`), point ROOT at it. Without the flag the whole tree is scanned.
- **`// duo-audit:ignore <reason>`** keeps a legitimate use. Put it at the end of the line the audit prints, on the last line of a multi-line statement, or on a comment line directly above. It suppresses a **DEFECT** only, and the reason is required: a bare directive suppresses nothing and the audit says so. Ignored hits are counted in the summary, listed by `--review` and emitted by `--json` with kind `IGNORED`, so the exceptions stay visible. Typical uses: an orientation policy that must read `userInterfaceIdiom` or `interfaceOrientation`, or call `requestGeometryUpdate`; a sidebar column or overlay panel whose list section sits inside the safe area on purpose. Do not use it to hide a fix that is still owed.

---

## Tier 1 — screen, orientation, idiom

The question this tier answers is wrong on Duo: *what device am I on, and which way is it rotated*. On a device that changes displays and folds mid-session, neither is knowable or meaningful.

**Detection**

| Pattern | Languages |
|---|---|
| `UIScreen.main`, `[UIScreen mainScreen]` | Swift, ObjC |
| `UIScreen.main.bounds` used for size classes | Swift |
| `UIDevice.current.orientation` | Swift |
| `statusBarOrientation`, `windowScene.effectiveGeometry.interfaceOrientation` | Swift, ObjC |
| `interfaceOrientation` in a layout decision | Swift, ObjC |
| `userInterfaceIdiom`, `UI_USER_INTERACE_IDIOM()`, `UI_USER_INTERFACE_IDIOM()` | Swift, ObjC |
| `horizontalSizeClass == .regular` / `.compact` treated as iPad or iPhone | Swift, ObjC |
| `bounds.height == <literal>` or a list of known iPhone heights | Swift, ObjC |
| `UIApplication.shared.keyWindow` / `.windows` (one-window assumption, wrong with multiple windows and Split View) | Swift, ObjC |
| `UIApplication.shared.statusBarFrame` | Swift, ObjC |

**Replacements**

| Before | After |
|---|---|
| `UIScreen.main.scale` in a view/controller instance method | `traitCollection.displayScale` (Swift) or `self.traitCollection.displayScale` (ObjC) |
| `UIScreen.main.scale` in `layoutSubviews` / `draw(_:)` / `updateConstraints()` / `viewIsAppearing(_:)` | same — no registration needed, UIKit re-calls these on trait change |
| `UIScreen.main.bounds` as a size | `view.bounds` (view controller), `superview.bounds` (view), or `GeometryReader`/`onGeometryChange` (SwiftUI) |
| `UIScreen.main` as a screen | `view.window?.windowScene?.screen` — and prefer not needing a screen at all |
| `UIDevice.current.orientation` / `statusBarOrientation` in layout | compare `view.bounds.width` to `view.bounds.height`, or read size classes |
| `userInterfaceIdiom == .phone` / `== .pad` | size classes, or available space |
| `bounds.height == 844` | nothing — derive from the container |
| `UIApplication.shared.keyWindow` / `.windows.first` | `view.window` or `view.window?.windowScene`; for the active scene's window, iterate `UIApplication.shared.connectedScenes` |
| `statusBarFrame` | the safe area, or `windowScene.statusBarManager` where the frame is genuinely needed |

Two habits matter more than the individual substitutions:

- **Re-read size when it changes.** Reading once at launch or in `viewIsAppearing` is not enough — a fold can resize the app mid-session. Do size-dependent layout in `layoutSubviews` / `viewDidLayoutSubviews`, and use `viewWillTransition(to:with:)` for work that must run on size change.
- **Scale comes from the trait collection**, never from the screen.

**Consuming size in UIKit:** read inside `updateProperties()` (automatic trait tracking re-runs it on change), or register explicitly:

```swift
registerForTraitChanges([UITraitHorizontalSizeClass.self, UITraitVerticalSizeClass.self]) {
    (self: Self, _) in self.view.setNeedsLayout()
}
```

**Monitoring the scene:** `windowScene(_:didUpdateEffectiveGeometry:)` for the coordinate space, `viewDidLayoutSubviews` for available space.

---

## Tier 2 — safe areas and layout margins

Vertical bars mean one horizontal edge carries the whole inset and the opposite edge carries zero. **Symmetric-inset code is wrong by default, and the inset is much larger than any earlier horizontal inset on iPhone.**

**Detection**

| Pattern | Why it breaks |
|---|---|
| `safeAreaInsets.left` applied to leading *and* trailing | collapses an asymmetric pair to one number |
| `max(safeAreaInsets.left, safeAreaInsets.right)` applied to both sides | same |
| `safeAreaInsets.top` used for top and bottom | values vary independently |
| `bounds.width - safeAreaInsets.left * 2` | subtracting a doubled inset from a single width |
| A threshold test such as `safeAreaInsets.left > 0` gating a layout branch | a layout never needs to know *whether* an inset exists; applying a zero inset is already correct |
| An inset stored in a property, ivar, `lazy var`, or `static let` | stale from the first resize onward |
| An inset read in `init`, `viewDidLoad`, `awakeFromNib`, or `viewWillAppear` | runs before the view reaches a window, so it reads zero and caches zero |
| `additionalSafeAreaInsets` set from the current safe area | double-counts; the property adds to system insets, it does not replace them |
| `topLayoutGuide` / `bottomLayoutGuide` | deprecated |
| `contentInsetAdjustmentBehavior = .never` | the scroll view stops adjusting for the bar |
| `contentInset` or `scrollIndicatorInsets` assigned from `safeAreaInsets` | `adjustedContentInset` already contains them |
| Hardcoded bar heights as constraint constants: `20`, `44`, `64`, `88`, `34`, `49`, `83` | cannot follow an inset that appears at runtime |
| `UIKeyboardWillShowNotification` + `UIKeyboardFrameEndUserInfoKey` driving a constraint | screen coordinates, stale on the next resize |
| `ignoresSafeArea()` with no `edges:` argument | extends content under the vertical bar |
| `x.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 20)` (same for `trailingAnchor`) on foreground content | Pins to the full view, so it runs under the 84 pt status column. Found in a real app as clipped trailing text, a hidden **Done** button and a hidden paywall **close** button. A zero constant on a background or scroll view is fine; the audit flags only non-zero constants. Replace `view` with `view.safeAreaLayoutGuide`. The same pin split over several lines (`constraint(`, `equalTo:` and `constant:` on separate lines), through `self.view` or `view!`, on `leftAnchor`/`rightAnchor`, or written as `NSLayoutConstraint(item:...toItem: view...)` is flagged as a multi-line pin: one app had about 25 that a single-line search missed. |
| SnapKit `$0.leading.trailing.equalTo(view).inset(20)`, or `.edges`/`.horizontalEdges.equalToSuperview().inset(20)` on a subview added straight to the controller's `view` | The SnapKit form of the same pin. Replace with `.equalTo(view.safeAreaLayoutGuide)`. A plain `.edges.equalToSuperview()` with no inset, or any inset on a view inside a cell or container, is not flagged. |
| `readableContentGuide.leadingAnchor` / `.trailingAnchor` as the only horizontal pin | **iOS 27.1: the readable guide has zero margins**, so text sits flush to the screen edge. **DEFECT** alone, **REVIEW** when the same statement adds a margin (`constant:`, `max(`, `layoutMargins`) or the file pairs it with a `>=` pin to `safeAreaLayoutGuide`. |
| `NSCollectionLayoutSection` (or `.list(using:)`) in a file that never sets `contentInsetsReference` and does not pin to the safe area | A list or grid section is inset from the collection view, which sits under the vertical bar when it is pinned to `view`. Rows run under the bar. |
| `NSCollectionLayoutGroup.horizontal(layoutSize:repeatingSubitem:count:)` whose item is `.fractionalWidth(1)` or `.fractionalWidth(1.0)` and whose count is more than 1 (a variable counts) | Each column is as wide as the whole group, so the second column lands off screen. Not a fold rule: it breaks at every width where the count exceeds 1. It sits in Tier 2 because the grid must be right before the safe-area fixes can be judged. |
| `layoutMargins.left` applied to leading and trailing | same asymmetry defect |
| `viewRespectsSystemMinimumLayoutMargins = false` | report, do not silently change |
| Subviews relying on **inherited** layout margins | **iOS 27.1 changed a `UIView`'s default layout margins to zero** |

**Replacements**

- Foreground content to `safeAreaLayoutGuide`; background and hero media to the superview's edges or `ignoresSafeArea()` with named edges.
- **Readable guide:** keep `readableContentGuide` for the column width and add the margin yourself, as `equalTo: view.readableContentGuide.leadingAnchor, constant: 16`, or add `greaterThanOrEqualTo: view.safeAreaLayoutGuide.leadingAnchor, constant: 16` beside it. A readable guide on a card inside a padded container is a false positive worth a `duo-audit:ignore`.
- **Compositional sections:** `section.contentInsetsReference = .safeArea` (or `.layoutMargins` when the screen already supplies margins) on every list and grid section. Setting it once in the file silences the audit, so check the other sections by eye. Pinning the collection view itself to `view.safeAreaLayoutGuide` also works but clips scrolling at the bar.
- **Repeated items:** make the item `.fractionalWidth(1.0 / CGFloat(count))` and keep the group at `.fractionalWidth(1)`; derive `count` from `environment.container.effectiveContentSize.width`, and make it even for a grid (Tier 5).
- `bounds.width - safeAreaInsets.left - safeAreaInsets.right` is **correct as written** — it accounts for both edges. Leave it alone.
- `view.keyboardLayoutGuide` for keyboard avoidance. Delete the observer and the stored frame.
- Corners: `view.layoutGuide(for: .safeArea(cornerAdaptation: .horizontal))` or `view.directionalEdgeInsets(for: .safeArea(cornerAdaptation:))` — iOS 26.
- Respond to change with `safeAreaInsetsDidChange()` / `viewSafeAreaInsetsDidChange()`, calling `super`, and invalidate layout — do not recompute a cached copy. `setNeedsUpdateConstraints()` if the read lives in `updateConstraints`.
- **Layout margins (iOS 27.1):** a `UIView`'s default margins are now zero. A view controller still supplies `systemMinimumLayoutMargins`. A subview that must inherit them needs `preservesSuperviewLayoutMargins = true`. This is a silent layout change on upgrade — audit every view that relies on inheriting margins.
- SwiftUI: `safeAreaInset(edge:)` for content, `safeAreaBar(edge:)` (iOS 26) for bars, `safeAreaPadding(edge, length)` only for a margin that is a design value in its own right. Reading insets from a `GeometryProxy` to apply as padding inside the view that reported them counts the inset twice.

**Which edge holds the bar**

Read `traitCollection.verticalBarEdge` (UIKit) or `@Environment(\.toolbarVerticalEdge)` (SwiftUI) — iOS 27.1. In a layout method nothing else is needed; elsewhere pair it with `registerForTraitChanges(UITraitCollection.systemTraitsAffectingVerticalBarEdge)`.

Two limits: it resolves `leading`/`trailing` (follows layout direction) while `safeAreaInsets` is physical; and `unspecified` is ambiguous. Read the inset when you need the size.

**Telling which half of Split View you are in.** Converting the window to screen coordinates returns `{0,0}` for both halves, and `toolbarVerticalEdge` alone is ambiguous. The reliable trick: a reserved-region frame is **clipped to your view**, so a narrow sliver at the shared edge tells you the side. Measured: full-screen fold region x 455.5, w 40; Split View left x 455.5, w 13.5; Split View right x 0, w 13.5; window 469 × 669 per side.

**Physical vs directional.** `safeAreaInsets` describes the physical enclosure — `.left` is physical left in both directions. Constrain to `safeAreaLayoutGuide.leadingAnchor` / `.trailingAnchor` when the code means a direction. The same applies on the write side: `additionalSafeAreaInsets` lands on the opposite side in RTL.

---

## Tier 3 — bars

**Detection**

| Pattern | Problem |
|---|---|
| `UIToolbar()` constructed directly, `UINavigationBar()`, `UITabBar()` | Custom bars are never considered for the vertical axis |
| A SwiftUI `HStack`/`VStack` of buttons standing in for a toolbar | Same |
| `ToolbarItem` placed outside a `NavigationStack`/`NavigationSplitView`/`TabView` | The bar has no owning container to adapt it |
| Fixed or flexible spacers added manually alongside `ToolbarItemGroup` | Groups already space themselves |
| No `visibilityPriority` on any toolbar item | Overflow order is default bottom-to-top |
| Text-only toolbar items | Stay horizontal by design, taking space from the vertical bar |
| Keyboard input accessory view | Must stay attached to the keyboard, not go vertical |
| `preferredVerticalBarBehavior` / `toolbarVerticalBehavior` never set | Cannot opt out where a vertical bar is wrong |

**Replacements**

- Put the content in a navigation container. Set toolbar items on a view controller placed inside a `UINavigationController` or `UITabBarController`; in SwiftUI, pair `.toolbar` with `NavigationStack`/`NavigationSplitView`.
- Item ordering: primary navigation at the top of the vertical axis (`.cancellationAction` / `leftItemsSupplementBackButton = false` + `leadingItemGroups`), then prominent actions (`.topBarPinnedTrailing` / `pinnedTrailingGroup`). Remaining items keep their original groupings; the system inserts a vertical spacer between top and bottom placements.
- Give every item **both a title and a symbol**. The system picks: icon vertical, icon or title horizontal (icon preferred), icon + title in overflow. A title-only item never goes vertical.
- Overflow: consolidate your own menus into `ToolbarOverflowMenu` / `navigationItem.additionalOverflowItems`. Reserve the ellipsis for overflow only.
- Visibility: assign `visibilityPriority` by group first, then within groups. Keep frequently used actions and anything carrying a badge visible longest.
- Compression: `toolbarVerticalCompressionBehavior(.prefersToolbarItems)` (default, navigation-focused) or `.prefersTabBar` (task-oriented).
- Custom views: `.axisBehavior(.verticalPreferred)` to allow it, `.horizontalOnly` to keep it out. Fixed width or a vertically adapted layout is required.
- Read `@Environment(\.toolbarVerticalEdge)` / `traitCollection.verticalBarEdge` inside a custom view to adapt when a vertical bar appears. It is populated only when items *can* be on the vertical axis.
- Opt out with `toolbarVerticalBehavior(.disabled)` / `preferredVerticalBarBehavior` for single-page bottom-heavy layouts (Calculator) and single-item control-heavy sheets.
- Adopt the iOS 26 `.badge(_:)` / `UIBarButtonItem.badge` — a badge turns a text+symbol item into a symbol-only one that fits a vertical bar.
- Vertical bars have no scroll-edge effect by default but do have a background under Reduce Transparency. Flexible spacers are zero-sized on the vertical axis; fixed spacers keep their minimum.

**The tab column is not laid out again by itself** (iOS 27.3, measured in Embr on 2026-12-23):

- `setTabs` with as many tabs coming as going leaves the buttons that stay where they stood, so after a sign-in that swaps rooms two icons lie on each other.
- Shrunk to one button (closed device, or a short column) it keeps the icon of the room before when the app itself sets `selectedTab`; a tap is fine.
- A `badgeValue` set while it is one button, or the change between one button and all of them, puts the badge beside another room.
- `setNeedsLayout`, animated `setTabs`, the same tabs again and `isHidden` on a tab do not help. In one pass, `setTabBarHidden(true, animated: false)`, `view.layoutIfNeeded()`, `setTabBarHidden(false, animated: false)`, then every badge set to nil and back does, and nobody sees it. Call it after `setTabs`, after an own `selectedTab`, after a badge, after a push or pop that hid the bar and after a turn; skip it while a page with `hidesBottomBarWhenPushed` is on top.
- The column has places for five rooms. A sixth is dropped without a word, so what it opened needs a button of its own.

**Other bar traps** (iOS 27.x): with a vertical bar the horizontal title bar folds away as the content scrolls, and `navigationItem.navigationBarMinimization.minimizationBehavior = .never` keeps it. A plain list layout ignores the column's safe area until its section has `contentInsetsReference = .safeArea`. The column makes the safe area lopsided, so what is centered in it stands 42 pt off the middle of the window: center on the window, or on the picture. A popover stays in the half of a folded phone its source rect lies in, and `sourceItem` set after a `sourceRect` keeps the old rect (`sourceView` with `sourceRect = .null`).

**Contexts where bars stay horizontal:** inspectors; the sidebar and content columns of a split view (only the detail column goes vertical); inner-display sheets for centered or leading placements (trailing placements get a vertical bar); the inner display in the tall layout.

---

## Tier 4 — plumbing

Read-only checks. Report, never change silently.

| Check | Fail action |
|---|---|
| **None** of `UILaunchScreen` / `UILaunchScreens` / `UILaunchStoryboardName` / `UILaunchStoryboards` / `INFOPLIST_KEY_UILaunchScreen_Generation` anywhere | A build linked against the iOS 27 SDK is rejected at upload with `ITMS-90870` (TN3208). At least one key must be present; one is enough. The audit reports the absence as a defect. |
| `UISupportedInterfaceOrientations~ipad` lists all four | Name what is missing. A controller-level `supportedInterfaceOrientations` override can still lock the scene. |
| `UIRequiresFullScreen` | Report it. **Never delete it** — deletion makes the app resizable immediately and the layouts may not be ready. **Never add `UIRequiresFullScreenIgnoredStartingWithVersion`** — its value decides which releases keep the old behaviour, which is the developer's call. See TN3192. |
| `UIApplicationDelegate` instead of scene lifecycle | Migrate; apps built with the latest SDK must adopt the scene-based life cycle. |
| Portrait-only iPhone declaration | Normal — leave it. |
| `UISupportedInterfaceOrientations` restricting an iPad target | iOS 27 treats it as non-continuously-resizable. |

Read `Info.plist`, the project file, and any `.xcconfig` — the build merges all of them, and the project file wins on conflict.

---

## Tier 5 — custom layout, last

Only when the system genuinely cannot do it.

1. **Audit centred layouts first.** A centred element is the thing that lands in the fold. Ask whether it should become a two-column layout, or what displacement pattern fits. Displacement moves elements by purpose: alerts and contextual overlays toward the trailing side in book pose; media toward the top region and controls toward the bottom in tabletop pose.
2. **Prefer standard containers.** `NavigationSplitView` / `UISplitViewController` collapse on the outer display and adjust column widths around the fold. Alerts, context menus, sheets and menus already move away from the fold.
3. **Arrangements for two-view relationships.** An existing `HStack`/`VStack` pair becomes `.split`; a `ZStack` pair becomes `.overlay`. `.split` for main-detail where neither may be obscured; `.overlay` for foreground/background where the background may be partly hidden.
4. **Reserved regions for custom edge-to-edge chrome only.** Not for content a system container already handles.
5. **Grids: prefer an even number of columns** so content divides cleanly across the fold. Use the *inactive* division region for that decision — it is present whether or not the device is folded.

**Never:** an `ArrangementView` inside a `NavigationSplitView`, `List`, or `ScrollView`; a navigation container inside an `ArrangementView`; a hinge angle in a layout decision; a pose-specific layout that drops controls available in other poses.

---

## Review-only hints from real runs

No grep finds these reliably, so the audit does not report them. Look for each while reading a screen, and confirm on the matrix.

| Hint | What goes wrong | What to do |
|---|---|---|
| **Stale cell registrations** | A `CellRegistration` or `configurationUpdateHandler` that captures a size class (or any width) when the registration is created answers once and never again after a fold. | Read `cell.traitCollection` or the current bounds inside the handler. |
| **Flow-layout item widths cached across a column resize** | `itemSize` or a stored `itemWidth` computed in `viewDidLoad` or `viewWillAppear` outlives a column resize (book pose, Split View, rotation). | Compute from the current bounds in `sizeForItemAt`, and call `invalidateLayout()` when the width changes. |
| **Horizontally scrolling rails under the vertical bar** | A rail pinned edge to edge starts its first item under the bar column. | Give the content a leading and trailing inset from the safe area (`contentInsetsReference = .safeArea` on an orthogonal section); do not shrink the scroll view. |
| **A vertical bar overlaying a split-view pane** | The bar sits on the outer edge of the window and covers a pane that was pinned to that edge. | Check the pane on the bar side in the Split View and book captures; pin it to the safe area. |
| **`GeometryReader` in a `ScrollView` background with a `PreferenceKey`** | The reserved region never arrives through the preference. | Put the reader above the `ScrollView` and pass the value down. |
| **Reserved regions only intersect the view that asks** | A small subview sees `[]` while the fold is elsewhere. | Ask the window or a full-screen view and convert the frames. |
| **`ArrangementView` ratio** | The primary pane gets about 57% of the width, and the fold overrides `splitArrangementLayoutRatio` in book pose. | Tune the ratio only for the poses where it applies; do not expect it in book pose. |
| **The idiom-for-policy exception** | `userInterfaceIdiom` is a Tier 1 defect for layout, but an orientation policy (which orientations to support, a `requestGeometryUpdate` call) has to read it. | Keep it with `// duo-audit:ignore orientation policy` and never branch layout on it. |

---

## SwiftUI-specific

- `GeometryReader` for insets used in a layout decision — stop needing the number. `proxy.size` is fine; it is already inset. Subtracting insets from it counts them twice.
- A bar in a `ZStack` or `overlay` — move it to `safeAreaBar(edge:)` so its space is reserved, not just its position.
- Full-bleed media with `.scaleAspectFill` / `.aspectRatio(contentMode: .fill)` — choose fill vs fit from the current size class or aspect ratio, or set a focal point. A 16:9 frame on the inner display leaves ~134 pt letterboxed, a fifth of the screen.
- Hardcoded horizontal padding standing in for a side inset — delete it; no padding is the correct result.

## Objective-C

Every rule applies. `UIScreen.mainScreen`, `UI_USER_INTERFACE_IDIOM()`, and `topLayoutGuide`/`bottomLayoutGuide` all have direct mappings. Note that ObjC has no equivalent for `axisBehavior`'s SwiftUI form — set `UIBarButtonItem.axisBehavior` directly.
