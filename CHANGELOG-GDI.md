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

## Removed: the renderer-detection helpers

An earlier revision of this file claimed `helper/glide3x_*` and
`helper/file_version.*` were "reachable only from the deleted patch groups, so
nothing calls them". **That was wrong**, and the mistake hid a real hazard.

The live chain was `game_resolution.cc` → `ddraw_version.hpp` →
`file_string.hpp` → `file_version.hpp` → `glide3x_version.hpp`. Its one entry
point was the resolution filter in `GetNonCrashingIngameResolutions`:

```cpp
if (current_video_mode == kDirect3D
    || (current_video_mode == kDirectDraw
        && ddraw_version::GetRunning() != DDrawVersion::kCnC
        && ddraw_version::GetRunning() != DDrawVersion::kD2gl)) {
```

`ddraw_version::GetRunning()` reads the version resource of **`ddraw.dll`** by
bare filename — a library this build deliberately does not require, and which
was deleted from the game folder.

It is worth being precise about what that did and did not mean, because the
obvious reading is wrong. `GetFileVersionInfoSizeW` resolves a bare name
through the loader search path, so it does **not** fail here: it finds
Windows' own `ddraw.dll` in SysWOW64 and returns version info (measured: 1812
bytes, with no other `ddraw.dll` on the path). The answer would have been
`kWindowsDefault` and the branch would have behaved exactly as upstream
intended. No crash, no misleading Win32 error — the `ExitOnWindowsFunctionError`
path in `FileString::ReadFileString` stays unreached.

What it actually was: a GDI-only build asking the filesystem, at runtime, which
DirectDraw wrapper sits in front of a renderer it cannot use — and that dead
question was the sole live caller keeping six helper files, and their
D2DX/D2GL/cnc-ddraw detection strings, compiled into the shipped DLL.

The filter existed solely to trim non-standard resolutions for Direct3D and
bare DirectDraw, neither of which this build supports, so it is gone — and with
it the whole six-file cluster (`ddraw_version`, `file_string`, `file_version`,
`glide3x_d2dx`, `glide3x_d2gl`, `glide3x_version`) plus `third_party/d2dx/`,
whose license covered only the D2DX detection code that just left.

Measured on the built DLL: `ddraw.dll`, `glide3x.dll`, `cnc-ddraw` and
`_D2DXGetConfigurator@0` no longer appear in it, and it shrank by 3,072 bytes.
The three surviving `D2DDraw.dll` / `D2Direct3D.dll` / `D2Glide.dll` strings
come from the vendored API's `default_game_library.cc` filename switch, which
stays reachable for D2Client and D2Common; nothing asks it for those entries.

Verified live against a running game: **D2Gdi 77 bytes in 5 regions, D2gfx 160
bytes — the same totals at the same addresses as before the strip.**

## The patch gate is now a committed tool

`fixtures/patch-baseline.txt` was captured by an ad-hoc script that no longer
exists, which made the project's central claim unreproducible. It is now
`tools/verify_live_patches.py` (+ `verify-live-patches.ps1` for the UAC half):

```powershell
./tools/verify-live-patches.ps1 -Compare ./fixtures/patch-gdi-only.txt
```

Three things it has to get right, each of which produced a wrong answer first:

- **Elevation is necessary but not sufficient.** PD2 self-elevates, so
  `OpenProcess` needs admin *and* an explicitly enabled `SeDebugPrivilege` --
  an admin token carries it DISABLED. Worse, a missing ctypes `restype` turns
  `GetCurrentProcess()`'s `(HANDLE)-1` into a truncated 32-bit value, so the
  privilege silently fails to enable and the only symptom is
  `ERROR_ACCESS_DENIED` several calls later -- identical to "UAC was declined".
- **Relocation slots are excluded always, not only when the module is
  rebased.** D2Gdi and D2gfx both load at their preferred base here, so the
  "no rebase means no relocations to exclude" shortcut looks right and gives
  89 bytes in 2 regions instead of 77 in 5: a patch's NOP fill runs straight
  over three `mov dword ptr [abs], imm32` operands that live in `.reloc`.
- **The comparison is against a fixture recaptured by this tool.** The old
  fixture's D2gfx regions sum to 162 while its own header says 160, because
  the ad-hoc script merged across single matching bytes at `0x815a`/`0x8409`
  when printing spans but not when counting. The totals it reported -- 77 and
  160 -- are reproduced here exactly; only the region printing changed.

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

Removing it is safe by design rather than by luck. Upstream scopes all three of
its fixes to the renderers this build drops: symbol cycling on resolution change
"for the DirectDraw, Direct3D, and Glide video modes", a Direct3D startup crash
on modern hardware, and enabling DirectDraw above 1.13C. GDI appears in none of
them, and DisplayFix carries no renderer patch classes of its own — its only
SGD2MAPI RTTI is `GameLibrary@mapi`.

The symbol-cycling bug itself is real and severe on the affected renderers: it
slows startup on newer Windows and graphics hardware, to the point that loading
can appear to hang. It simply does not occur on the GDI path.

## Build

Vendored flat: no submodules, no Git LFS, so a plain `git clone` builds. See
`build.ps1`, which encodes Win32 (Diablo II is a 32-bit process), NASM
discovery, and `CMAKE_POLICY_VERSION_MINIMUM=3.5` for vendored cJSON's pre-3.5
`cmake_minimum_required`.

Keep the repo path short — MSVC resolves relative includes against the 260-char
`MAX_PATH` and ignores the system long-path setting for them.
