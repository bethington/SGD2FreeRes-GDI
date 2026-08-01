# SGD2FreeRes-GDI — Plan

GDI-only fork of [SlashGaming Diablo II Free Resolution](https://github.com/mir-diablo-ii-tools/SlashGaming-Diablo-II-Free-Resolution)
(AGPL v3+, © Mir Drualga). Goal: the game folder needs **no**
`D2DDraw.dll`, `D2Direct3D.dll`, `D2Glide.dll`, `ddraw.dll`, or `glide3x.dll` —
the GDI renderer is the only one supported, which is the only one a headless
container (or the D2Debugger panel pipeline) can use anyway.

## Decisions (locked 2026-08-01)

| Question | Decision |
| --- | --- |
| Repo shape | **Self-contained, vendored.** All 5 upstream submodules copied in flat; no submodules, no LFS hooks. Credit + AGPL retained. |
| Strip depth | **Remove renderer patch groups at compile time.** DDraw(8)/D3D(3)/Glide(3)/glide3x-wrapper(4) classes and their registrations deleted; d2client(49)/d2common(10)/d2gfx(9)/d2gdi(7)/d2win(4) untouched. |
| SGD2FreeDisplayFix | **Test without it first.** It also hard-requires the five DLLs; if GDI-windowed shows no regression, drop it. Fallback: fork it the same way. |
| Done means | **Measured checklist** (below), then an operator play session. |

## Why each decision is safe

- The unmodified upstream build (`C:\tmp\d2fr`) already runs PD2 with
  **byte-identical live patches** to the shipped DLL (verified by live-vs-disk
  diff: D2Gdi 77 bytes/5 regions, same RVAs). We are forking something proven.
- Measured with GDI active, SGD2FreeRes patches the inactive renderers too
  (27/24/23 bytes) — but those patches *do nothing we use*, since D2gfx only
  calls the selected renderer. Removing their patch classes removes the only
  reason those DLLs must exist.
- glide3x already receives **zero** patches here (wrapper not recognised), so
  the wrapper-detection code is pure dead weight in this install.

## Phases

### 0. Baseline fixtures (done / trivial)
- Unmodified build runs PD2: verified.
- Save the live-vs-disk patch diff of the kept modules as a fixture
  (`fixtures/patch-baseline.json`) — the Phase 3 gate compares against it.

### 1. Scaffold
- `git init` in this folder; README (fork notice, credits, license), COPYING +
  LICENSE.md from upstream, `.gitattributes` (eol=lf for sources).
- `build.ps1`: the proven recipe — VS2022, `-A Win32`, NASM path,
  `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`.

### 2. Vendor + flatten
- Copy from `C:\tmp\d2fr` (already at the pinned upstream revision):
  - `SlashGaming-Diablo-II-Free-Resolution/` → `src/`
  - `external/SlashGaming-Diablo-II-API/SlashGaming-Diablo-II-API/` → `vendor/sgd2mapi/`
  - `external/MirD-Common-C` → `vendor/mird-common-c/`, cJSON / rapidjson /
    Multi-JSON-Interface likewise (each keeps its own license file).
- Flattening the doubled `SlashGaming-Diablo-II-API/SlashGaming-Diablo-II-API`
  directory **also fixes the MAX_PATH overflow** (was 263 chars — over by 3);
  worst path drops to ~200, so the repo builds from any sane location.
- Rewrite the CMake path variables; drop rapidjson's gtest submodule and
  cJSON's test targets from the build.
- **Gate:** unmodified build from the new tree == the `C:\tmp\d2fr` build
  (same live patch diff).

### 3. Strip the renderer groups
- Delete the DDraw / Direct3D / Glide / glide3x patch sources and their
  entries in the patch aggregation + CMake source lists.
- Remove glide3x wrapper detection (the `NGlide_*` / `Sven_*` variants) and any
  config keys that only configured the removed renderers.
- If SGD2MAPI's default-library machinery still *eagerly* references the five
  DLLs with no patch class asking for them, make those entries lazy — but the
  expectation (measured: absent `D2Server.dll` is tolerated) is that loads are
  demand-driven and removing the demand removes the load.
- **Gates:**
  - launches with the five DLLs **absent** — no `LoadLibraryW` dialog;
  - live patch diff on kept modules **byte-identical** to the Phase 0 fixture;
  - UTF-16/ASCII string scan of the built DLL: informational listing of any
    remaining references to the removed DLL names.

### 4. DisplayFix experiment -- DONE (pending operator sign-off)

`SGD2FreeDisplayFix.dll` is a **separate prebuilt SlashGaming module** that links
the same API and independently demands the same five DLLs. It was identified as
the source of the remaining `LoadLibraryW ... 7e` dialog by the build path
embedded in it (`E:\Shared\Documents\Visual Studio 2019\...`, the upstream
author's tree) -- our build reports `C:\Users\benam\source\cpp\SGD2FreeRes-GDI\...`.

Its own description string states its entire scope:

> Patch to fix symbol cycling on resolution change.

It carries **no renderer patch classes** -- its only SGD2MAPI RTTI is
`GameLibrary@mapi` -- so it needs the five DLLs purely because the API's
`GameLibrary` loads its default set, not because it patches them.

Parked in `_disabled_mods/`. Evidence so far, all measured with it absent:

- game launches, renders at 25-29/sec via D2Gdi;
- 640x480, 800x600 **and** 1068x600 all seen in one session, i.e. resolution
  transitions have already occurred -- precisely when its bug would show;
- in-world frame visually correct (party portraits, tiles, lighting, effects).

**RESOLVED -- it is out of scope by design, not merely untriggered.** Upstream's
own README scopes every one of its three fixes to the renderers this fork
removes:

> "Removes the symbol cycling issue when changing resolutions for the
> DirectDraw, Direct3D, and Glide video modes"

> "Fixes crash when starting Direct3D in video mode for newer Windows versions
> and graphics cards"

> "DirectDraw can now be used in all versions above 1.13C, and the video mode
> can be selected by the appropriate entry in the registry"

GDI is not mentioned anywhere. The symbol-cycling bug is a real and serious one
-- it stalls startup on newer Windows and graphics hardware, sometimes to the
point of never finishing loading -- but it lives in DirectDraw, Direct3D and
Glide, none of which this build supports. No fork needed.

### 5. Verification gate + publish
- Full measured checklist:
  - launch with five DLLs + DisplayFix absent;
  - menu **and** in-world StretchBlt ≈25/s (the menu rate regression from the
    stub experiment is exactly the class of bug this catches);
  - patch diff on kept modules == fixture;
  - `mousemap` cursor sweep error 0;
  - dsound shim still registers its buffers (independent subsystem, cheap to
    check);
  - operator play session.
- CHANGELOG describing divergence from upstream; push.

## Build requirements

VS2022 (MSVC v143, x86), CMake ≥ 3.24, NASM (`C:\Program Files\NASM`).
One command: `./build.ps1` → `build/Release/SGD2FreeRes.dll`.

## Rollback at every step

`SGD2FreeRes.dll.pd2orig` (shipped PD2 build) stays in the game folder; any
step reverts with one file copy.
