# Changes from upstream SGD2FreeRes

Upstream: [SlashGaming Diablo II Free Resolution](https://github.com/mir-diablo-ii-tools/SlashGaming-Diablo-II-Free-Resolution)
(see `CHANGELOG.md` for upstream's own history).

## Removed: DirectDraw, Direct3D and Glide support

Deleted `patches/required/{d2ddraw,d2direct3d,d2glide,glide3x}` — 70 files, 6
patch classes — along with their includes, members, `Apply`/`Remove` calls and
`add_subdirectory` lines, plus the three non-GDI cases in
`GetVideoModeDisplayResolution`.

Those cases mattered as much as the patches: asking `d2ddraw`/`d2glide`/
`d2direct3d` for a display size is itself a reason to load the library. They now
fall through to the pre-existing mapping-error path, which reports the video mode
that was selected — the right outcome for a build that cannot patch it.

**Kept:** `d2client` (9), `d2gdi` (2), `d2gfx` (3), `d2win` (1).

### Verification

A patch fixture was captured from the *unmodified* build running the same
Project Diablo 2 install (`fixtures/patch-baseline.txt`), by diffing each
module's live `.text` against its on-disk bytes with relocations excluded. After
the strip, the kept modules patch **byte-identically at identical addresses**:

| Module | Before | After |
| --- | --- | --- |
| D2Gdi.dll | 77 bytes / 5 regions | 77 bytes / 5 regions |
| D2gfx.dll | 160 bytes / 7 regions | 160 bytes / 7 regions |
| D2DDraw / D2Direct3D / D2Glide / glide3x | patched | absent |

The game launches with all five libraries deleted and renders at 25–39/sec via
`D2Gdi.dll`, with 640×480, 800×600 and 1068×600 all intact.

### Left in place

`helper/glide3x_*.{cc,cpp,hpp}` and `helper/file_version.*` are reachable only
from the deleted patch groups, so nothing calls them and they create no
dependency. Removing them would mean unpicking `file_version.hpp`'s include of
`glide3x_version.hpp` for no functional gain — dead, not dangerous. The built
DLL therefore still *contains* strings naming the removed libraries; it never
acts on them.

## Also required: remove SGD2FreeDisplayFix.dll

Not a change to this code, but a deployment requirement. `SGD2FreeDisplayFix.dll`
is a separate prebuilt SlashGaming module that links the same API and
independently demands the same five libraries, so leaving it in place reproduces
the original `LoadLibraryW ... error code 7e` dialog even with this fork
installed.

It was identified from the build path embedded in it — the upstream author's
`E:\Shared\Documents\Visual Studio 2019\...` tree, where our build reports this
repo's path. That distinguished "our strip is incomplete" from "a different
module wants them".

Its documented scope is *"fix symbol cycling on resolution change"*, and it
carries no renderer patch classes of its own.

## Build

Vendored flat: no submodules, no Git LFS, so a plain `git clone` builds. See
`build.ps1`, which encodes Win32 (Diablo II is a 32-bit process), NASM
discovery, and `CMAKE_POLICY_VERSION_MINIMUM=3.5` for vendored cJSON's pre-3.5
`cmake_minimum_required`.

Keep the repo path short — MSVC resolves relative includes against the 260-char
`MAX_PATH` and ignores the system long-path setting for them.
