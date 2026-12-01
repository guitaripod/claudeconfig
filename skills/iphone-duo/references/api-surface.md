# iPhone Duo API surface

Version tags are the SDK the symbol appears in, not the deployment target. Every Duo symbol needs `#available(iOS 27.1, *)` unless the app's deployment target is already 27.1.

**Availability, verified against the Xcode 27.1 SDK headers:** every Duo symbol is `@available(anyAppleOS 27.1, *)` in SwiftUI/SwiftUICore and `API_AVAILABLE(ios(27.1), tvos(27.1), visionos(27.1)) API_UNAVAILABLE(watchos)` in UIKit. So UIKit's Duo symbols exist on iOS, tvOS and visionOS only (UIKit has no watchOS), while Apple's SwiftUI doc pages list the SwiftUI symbols (`ArrangementView`, `toolbarVerticalEdge`, …) on every platform including watchOS and macOS at 27.1. Gate on iOS/iPadOS and let the compiler report the rest.

**Compile-time gating:** Xcode 27.0 and 27.1 ship the same Swift 6.4, so `compiler(>=6.4)` cannot distinguish them. Use `canImport(SwiftUI, _version: 8.0.85)` (27.1 ships `8.0.85.29`, 27.0 ships `8.0.84.1.104`) or `canImport(UIKit, _version: 9127.0.85)` (27.1 `9127.0.85.32`, 27.0 `9127.0.84`). The SwiftUI Duo symbols live in **SwiftUICore**, not SwiftUI — they are re-exported by `import SwiftUI`. Runtime gating is `#available(iOS 27.1, *)`.

---

## Contents

[Reserved regions](#reserved-regions) · [Arrangements](#arrangements) · [Vertical bars](#vertical-bars) · [Hinge](#hinge) · [Scenes and multiple displays](#scenes-and-multiple-displays) · [Container margins](#container-margins) · [Camera](#camera) · [Concentricity and corners](#concentricity-and-corners) · [Adjacent APIs](#adjacent-apis-the-duo-work-depends-on) · [Not available](#not-available)

---

## Reserved regions

Regions of your view's coordinate space that hardware or the system reserves. Query them; do not compute them.

| SwiftUI | UIKit | Notes |
|---|---|---|
| `GeometryProxy.reservedRegions(kind:options:layoutDirectionBehavior:)` | `UIView.reservedRegions(kind:options:)` | Returns regions that **intersect** your view, active or not |
| `ReservedRegion` | `UIView.ReservedRegion` | — |
| `.frame`, `.margins`, `.isActive`, `.kind`, `.id` | same | `frame` **already includes** margins |
| `ReservedRegion.Kind` | `UIView.ReservedRegion.Kind` | `.division` (the fold), `.occlusion` (cameras) |
| `ReservedRegion.QueryOptions.includeInactive` | `UIView.ReservedRegion.QueryOptions` | Default returns only active |
| `LayoutDirectionBehavior.fixed` | — | Regions are mirrored for RTL by default; pass `.fixed` for physical positions |

[SwiftUI](https://developer.apple.com/documentation/swiftui/reservedregion) · [UIKit](https://developer.apple.com/documentation/uikit/uiview/reservedregion)

Verified signatures:

```swift
public func reservedRegions(kind: ReservedRegion.Kind,
                            options: ReservedRegion.QueryOptions = [],
                            layoutDirectionBehavior: LayoutDirectionBehavior = .mirrors) -> [ReservedRegion]
```

```objc
- (NSArray<UIViewReservedRegion *> *)reservedRegionsOfKind:(UIViewReservedRegionKind *)kind
                                                   options:(UIViewReservedRegionQueryOptions)options;
```

Objective-C uses opaque reference types — `UIViewReservedRegionKind`, `UIViewReservedRegionIdentifier`, `UIViewReservedRegionQueryOptions` — with `frame`, `margins`, `kind`, `identifier` and `isActive` on the region itself.

Division is active only while partially folded — flat it is inactive with a zero-width fold line. The inner camera is an occlusion region, active only while the camera is active. Regions arrive after the first layout pass; never cache them. Region frames are mirrored for RTL by default, so `.fixed` is what you want when you need physical positions.

## Arrangements

A container that holds a primary and a secondary view and lays them out from the environment — size, size class, and hardware features. Choose by the relationship you already have: an `HStack`/`VStack` becomes `.split`, a `ZStack` becomes `.overlay`.

| SwiftUI | UIKit | Version |
|---|---|---|
| `ArrangementView` | `UIArrangementViewController` | 27.1 |
| `View.arrangementViewStyle(_:)` | `updateArrangement(_:animated:)` | 27.1 |
| `.split`, `.overlay`, `.automatic` (defaults to split) | `UISplitArrangement`, `UIOverlayArrangement` | 27.1 |
| `SplitArrangementViewStyle.axes(_:)` | `UISplitArrangement.axes(_:)` | 27.1 |
| `OverlayArrangementViewStyle.axes(_:)` | `UIOverlayArrangement.axes(_:)` | 27.1 |
| `splitArrangementLayoutRatio(_:)` | — | 27.1 |
| `splitArrangementLayoutRatio(minHorizontal:idealHorizontal:maxHorizontal:…)` | — | 27.1 |
| `splitArrangementLayoutSize(minWidth:idealWidth:maxWidth:…)` | — | 27.1 |
| `splitArrangementFixedLayoutSize(horizontal:vertical:)` | — | 27.1 |
| `overlayArrangementEdge(_:)` | — | 27.1 |
| `EnvironmentValues.overlayArrangementZIndex` | `state(for:)` → `ViewState.zIndex` | 27.1 |
| `ArrangementViewStyle` protocol | `UIArrangementViewController.Arrangement` | 27.1 |

`UIArrangementViewController` also exposes `ViewPlacement`, `ViewState` (`.isHidden`, `.splitAxis`, `.zIndex`), `setViewController(_:for:animated:)`, `viewController(for:)`, `placement(for:)`.

[SwiftUI](https://developer.apple.com/documentation/swiftui/arrangementview) · [UIKit](https://developer.apple.com/documentation/uikit/uiarrangementviewcontroller)

**Do not** put a navigation container inside an arrangement, or an arrangement inside a `List`/`ScrollView`. Navigation goes *around* it.

## Vertical bars

Bars move to a side edge on the outer display and on the inner display in landscape. Horizontal only in the inner display's tall layout, and in inspectors and split-view sidebar/content columns.

| SwiftUI | UIKit | Version |
|---|---|---|
| `EnvironmentValues.toolbarVerticalEdge` → `HorizontalEdge?` (nil = no vertical bar, or unresolved) | `UITraitCollection.verticalBarEdge` → `UIVerticalBarEdge` (`.leading`/`.trailing`/`unspecified`) | 27.1 |
| `View.toolbarVerticalBehavior(_:)` | `UIViewController.preferredVerticalBarBehavior` | 27.1 |
| `View.toolbarVerticalCompressionBehavior(_:)` | `UINavigationItem.verticalBarCompressionBehavior` | 27.1 |
| `ToolbarVerticalCompressionBehavior` (`.automatic`, `.prefersTabBar`, `.prefersToolbarItems`) | `UIVerticalBarCompressionBehavior` (`.automatic`, `.prefersTabBar`, `.prefersBarItems`) | 27.1 |
| `ToolbarContent.axisBehavior(_:)` (`.verticalPreferred`, `.horizontalOnly`) | `UIBarButtonItem.axisBehavior` | 27.1 |
| `ToolbarContent.visibilityPriority(_:)` | `UIBarButtonItem.visibilityPriority` | **27.0** |
| `ToolbarItemVisibilityPriority` (`.low`, `.high`, `.automatic`, `init(lowerThan:)`, `init(higherThan:)`) | `UIBarButtonItemVisibilityPriority` | — |
| `ToolbarItemPlacement.topBarPinnedTrailing` | `UINavigationItem.pinnedTrailingGroup` | 27.0 |
| `ToolbarItemPlacement.cancellationAction` | `UINavigationItem.leadingItemGroups` | 27.0 |
| `ToolbarOverflowMenu` | `UINavigationItem.additionalOverflowItems` | 27.1 |
| `View.presentationPlacement(_:)` | `UISheetPresentationController.preferredPlacement` | 27.0 |

`verticalBarEdge` resolves `leading`/`trailing` (follows layout direction) while `safeAreaInsets` uses physical edges. `unspecified` is ambiguous — it covers both "no bar possible" and "bar allowed but edge unresolved". Read the inset when you need the size.

Only bars owned by a navigation container go vertical. A bare `UIToolbar`, `UINavigationBar`, `UITabBar`, or a SwiftUI `HStack` of buttons does not.

## Hinge

| SwiftUI | UIKit | Version |
|---|---|---|
| `View.onHingeChange(isEnabled:_:)` | `UIHingeInteraction` | 27.1 |
| `DeviceHingeContext.hinge` | `UIHingeInteraction` | 27.1 |
| `DeviceHinge.angle` (`Angle`, 180° flat) | same | 27.1 |
| `DeviceHinge.status` (`.closed`, `.partiallyOpen`, `.fullyOpen`) | same | 27.1 |

`hinge` is `nil` on devices without one — check rather than assume. Effects and interaction only; layout comes from reserved regions and arrangements. Updates have **no guaranteed frequency or angle increment** (Apple framework engineer, Developer Forums thread 847866): use them directly where that is fine, otherwise smooth with a spring animation and feed the latest value to an existing animation or render loop as a target.

## Scenes and multiple displays

| SwiftUI | UIKit | Version |
|---|---|---|
| `View.sceneAccessory(content:)` | `UIViewController.registerSceneAccessory(_:)` / `unregisterSceneAccessory(_:)` | 27.1 |
| `CameraCaptureAccessory` | `UISceneAccessory.cameraCapture(sceneConfiguration:userInfo:)` | 27.1 |
| `SceneAccessoryContent.onAvailabilityChange(perform:)` | observation tracking | 27.1 |
| — | `UISceneAccessoryRegistration` | 27.1 |
| — | `UISceneSession.Role.windowCameraCaptureAccessory` | 27.1 |
| — | `UIScene.ConnectionOptions.sceneAccessoryUserInfo` | 27.1 |
| `UIWindowSceneActivation` | same | — |

All apps participate in Split View multitasking. New windows can only be created on the inner display, and availability is dynamic — handle the activation error. `UIWindowSceneActivation` hides itself when window creation is unavailable.

### The display move, which the system does not animate

| What | Where | Version |
|---|---|---|
| `windowScene(_:didUpdateEffectiveGeometry:)` | `UIWindowSceneDelegate` | 26.0 |
| `displayLink(target:selector:)` — retargeted automatically when the scene moves displays | `UIWindowScene` | 27.0 |

The geometry callback is **the** "the phone was unfolded" signal: it is delivered on every move between the two displays, and it arrives *before* the window takes its new size. Measured 2026-12-01: the callback reported a scene of 951 × 669 while `window.bounds` was still 466 × 678, and the first layout at the new size came 110–130 ms later. Left alone the app paints its phone layout on the panel that has just lit up, holds it, and snaps.

- `UIWindowSceneGeometry.coordinateSpace` is **null** in the callback that arrives while the scene connects, although it is declared non-optional; reading `.bounds` off it crashed with SIGSEGV in `swift_getObjectType`. Read the size from `windowScene.coordinateSpace` instead — it already wears the new size — and skip the call when `window` is nil.
- Take the picture and resize in the same callback, or the picture is the new layout too. `MidgarDisplayMove` in MidgarKit ≥ 4.9.2 does the whole thing: photograph, `window.bounds.size = size`, `layoutIfNeeded()`, then dissolve the picture out over 0.24 s. Animating the window's own bounds is not an option — the layer exposes black at the edges while it grows.
- `UIAccessibility.isReduceMotionEnabled` cuts straight.


## Container margins

Not a Duo API — `contentMargins` arrived in **iOS 17** and is listed here only because the iOS 27.1 layout-margins change makes it relevant.

```swift
contentMargins(_ edges: EdgeInsets.Set = .all, _ insets: EdgeInsets, for placement: ContentMarginPlacement = .automatic)
contentMargins(_ edges: EdgeInsets.Set = .all, _ length: CGFloat?, for placement: ContentMarginPlacement = .automatic)
```

`ContentMarginPlacement` carries `.container`. UIKit's equivalent is `view.systemMinimumLayoutMargins` with `preservesSuperviewLayoutMargins` on the subview — see `audit-rules.md` tier 2. For reading rather than setting, `GeometryProxy.contentMargins(for:)` is separate and is also iOS 17.

## Camera

Full detail in `camera.md`. Summary: two physical front cameras, a **Virtual Front Camera** that follows the app across displays, and `AVCaptureDeviceDirectionCoordinator` to learn which way each camera faces.

| Symbol | Version |
|---|---|
| `AVCaptureDevice.DeviceType.builtInOuterUltraWideCamera` | 27.1 |
| `AVCaptureDevice.DeviceType.builtInInnerUltraWideCamera` | 27.1 |
| `AVCaptureDevice.isVirtualDevice`, `.activePrimaryConstituent` | 27.1 |
| `AVCaptureDevice.dynamicAspectRatio` | 27.1 |
| `AVKit.AVCaptureDeviceDirectionCoordinator` | 27.1 |
| `AVCaptureDeviceDescriptor`, `AVCaptureDeviceDirectionMap` | 27.1 |
| `AVCaptureConnection.automaticallyAdjustsVideoMirroring`, `.isVideoMirrored` | — |
| `AVCapturePhotoOutput.isCameraSensorOrientationCompensationEnabled` | — |

## Concentricity and corners

From iOS 26, called out in the Duo Tech Talk because the screen shapes are new.

| SwiftUI | UIKit | Version |
|---|---|---|
| `ConcentricRectangle` | `UICornerConfiguration` | 26 |
| `GeometryProxy.concentricCornerRadii`, `concentricCornerRadii(in:)` | — | 27 |
| `UIView.layoutGuide(for: .safeArea(cornerAdaptation: .horizontal))` | — | 26 |
| `UIView.directionalEdgeInsets(for: .safeArea(cornerAdaptation:))` | — | 26 |

## Adjacent APIs the Duo work depends on

- `View.backgroundExtensionEffect()` / `UIBackgroundExtensionView` (iOS 26) — fills the gutter under a vertical bar with mirrored, blurred content instead of a hard edge.
- `.defaultTabBarPlacement(.sidebar)` / `UITabBarController.sidebar.preferredPlacement` (iOS 27) — a sidebar on the inner display. Check `sidebar.isAvailable`.
- `UINavigationItem.navigationBarMinimization` (iOS 27) — replaces `barMinimizeBehavior` / `barMinimizationSafeAreaAdjustment`.
- `UIView.updateProperties()` — the UIKit trait-tracking entry point; automatic trait tracking re-runs it on size-class change.
- `UIView.registerForTraitChanges(_:)` with `UITraitCollection.systemTraitsAffectingVerticalBarEdge`.

## Not available

No Stage Manager on Duo (`DeviceSupportsEnhancedMultitasking` is false). No Slide Over — do not write or test for it; no Apple source documents it. `splitArrangementAxis` reads `nil` in every simulator configuration tested.
