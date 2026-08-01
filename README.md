# SGD2FreeRes-GDI

A GDI-only fork of [SlashGaming Diablo II Free Resolution](https://github.com/mir-diablo-ii-tools/SlashGaming-Diablo-II-Free-Resolution).

Upstream SGD2FreeRes supports four Diablo II renderers — GDI, DirectDraw,
Direct3D and Glide — and eagerly loads all of them at startup. Removing any one
of `D2DDraw.dll`, `D2Direct3D.dll`, `D2Glide.dll`, `ddraw.dll` or `glide3x.dll`
makes it fail with `LoadLibraryW ... error code 7e` before the game starts.

This fork supports **GDI only**, so those five files are not required.

## Why

GDI is the only Diablo II renderer that presents through a CPU-readable
surface, which makes it the only one that works when there is no GPU and no
display at all: headless servers, containers, and frame-capture/streaming
pipelines. Everything else in the folder is dead weight there — and worse than
dead weight, because their absence is fatal.

Measured on a live 1.13c install with GDI active, upstream patches the
renderers it is not using (D2DDraw 27 bytes, D2Direct3D 24, D2Glide 23) purely
because they were loaded. Those patches are the only reason the libraries must
exist.

GDI costs nothing here: Diablo II's engine runs at 25 fps, and GDI presents at
25 fps, so it is not the limiting factor.

## Status

Working. The game runs with all five libraries deleted from the folder,
rendering through GDI at the usual 25 fps with 640x480 / 800x600 / 1068x600
intact. Verified against a patch fixture captured from the unmodified build on
the same install: the modules still patched (D2Gdi, D2gfx, D2Client, D2Common,
D2Win) receive byte-identical patches at identical addresses.

## Installing

1. Build, then copy `SGD2FreeRes.dll` into the game folder (`./build.ps1 -Install`).
2. Delete (or move aside) `D2DDraw.dll`, `D2Direct3D.dll`, `D2Glide.dll`,
   `ddraw.dll` and `glide3x.dll`.
3. **Also remove `SGD2FreeDisplayFix.dll`** if present.

Step 3 is not optional. DisplayFix is a *separate* prebuilt SlashGaming module
that links the same API and independently demands all five libraries, so leaving
it in place reproduces the original `LoadLibraryW ... error code 7e` dialog even
with this fork installed.

Removing it costs nothing here. Upstream scopes all three of its fixes to the
renderers this build drops — symbol cycling on resolution change "for the
DirectDraw, Direct3D, and Glide video modes", a Direct3D startup crash, and
enabling DirectDraw above 1.13C. GDI is not among them.

That symbol-cycling bug is worth knowing about if you ever go back to another
renderer: on newer Windows and graphics hardware it stalls startup badly, and
can leave the game apparently hung mid-load.

Make sure the game is actually set to the GDI video mode. This build does not
support the others, and selecting one now reaches a mapping-error path rather
than silently misbehaving.

## Building

Requires **Visual Studio 2022**, **CMake ≥ 3.24** and
[**NASM**](https://www.nasm.us) (PATH not required; the script finds common
install locations).

```powershell
./build.ps1                 # -> build/Release/SGD2FreeRes.dll
./build.ps1 -Install        # also copies into the game folder, backing up the
                            #    existing DLL as SGD2FreeRes.dll.pd2orig
```

Two things the build script handles that trip people up:

- **Win32, not x64.** Diablo II is a 32-bit process; an x64 build cannot load.
- **Keep the repo path short.** MSVC resolves relative `#include`s against the
  260-char `MAX_PATH` and ignores the system long-path setting for them. The
  deepest include in the vendored API sits ~200 characters below the repo root,
  so a long path fails with `C1083: cannot open include file` on files that are
  plainly present. The script warns if the root looks risky.

No submodules and no Git LFS: everything needed is committed here, so a plain
`git clone` is enough.

## Relationship to upstream

Vendored, not tracked. Upstream's sources live under
`SlashGaming-Diablo-II-Free-Resolution/` and its dependencies under `external/`,
each keeping its own license. The intent is divergence rather than merging;
Project Diablo 2 ships an older revision than upstream master in any case.

## License

AGPL v3+ with additional permissions under section 7, © 2019–2022 Mir Drualga —
see [LICENSE.md](LICENSE.md) and [COPYING](COPYING). Vendored dependencies are
under their own licenses (cJSON: MIT, rapidjson: MIT, Multi-JSON-Interface:
Apache 2.0).

Note that AGPL obligations extend to network use: offering a modified build as
a hosted service carries source-disclosure requirements.

Diablo II is a registered trademark of Blizzard Entertainment. This project is
not affiliated with Blizzard Entertainment.
