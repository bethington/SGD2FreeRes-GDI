<#
    Build SGD2FreeRes-GDI WITH debug symbols, preserving the Release build's
    function layout so the resulting PDB describes the binary that actually
    ships.

    Why this exists: reverse-engineering work against the deployed DLL needs
    ground truth -- real names, signatures, source files and lines. A PDB only
    provides that if its addresses correspond to the deployed binary's
    functions. A naive debug build does not satisfy that.

    THREE traps, all measured on 2026-08-04:

      1. Stock RelWithDebInfo compiles /O2 /Ob1, while Release compiles
         /O2 /Ob2. The smaller inlining budget changes codegen, so function
         layout does not match. We therefore add /Zi to the REAL Release flags
         instead of switching configuration.

      2. Passing /DEBUG flips the linker's defaults from /OPT:REF /OPT:ICF to
         /OPT:NOREF /OPT:NOICF. Identical COMDATs stop being folded and unused
         ones stop being stripped, which relayouts the image. /OPT:REF /OPT:ICF
         are therefore restored explicitly.

      3. The toolset must be pinned for the same reason build.ps1 pins it --
         this machine has two v143 toolsets and the v143 default is the older
         one. See the note in build.ps1.

    WHAT THIS DOES AND DOES NOT GUARANTEE.

    It does NOT produce a byte-identical .text. /Zi genuinely changes codegen:
    MSVC packs locals less aggressively when it has to describe them, so
    ebp-relative displacements shift. Measured: 381 of 175,104 .text bytes
    differ (0.22%), essentially all stack displacements shifted by 4.

    It DOES produce an identical function layout, which is what ground truth
    requires. Measured: .text vsize identical at 174,676; all 992 int3 padding
    runs at identical offsets; all 848 aligned function starts matching, zero
    mismatches. -Verify re-checks this on every run.
#>
[CmdletBinding()]
param(
    # Pinned; see build.ps1's note on Microsoft.VCToolsVersion.v143.default.txt.
    [string]$ToolsVersion = '14.44.35207',

    # Compare the symbol build's function layout against a reference DLL --
    # normally the one deployed to the game. Skipped if the file is absent.
    [string]$VerifyAgainst = 'C:\Diablo2\ProjectD2\SGD2FreeRes.dll'
)

$ErrorActionPreference = 'Stop'
$root  = $PSScriptRoot
$build = Join-Path $root 'build-sym'

# --- NASM (same discovery as build.ps1) -----------------------------------
$nasm = @(
    'C:\Program Files\NASM\nasm.exe',
    'C:\Program Files (x86)\NASM\nasm.exe',
    "$env:LOCALAPPDATA\bin\NASM\nasm.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $nasm) {
    $cmd = Get-Command nasm -ErrorAction SilentlyContinue
    if ($cmd) { $nasm = $cmd.Source }
}
if (-not $nasm) { throw "NASM not found. Install it (https://www.nasm.us) or add it to PATH." }

$vsRoot = 'C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC'
if (Test-Path $vsRoot) {
    $installed = Get-ChildItem $vsRoot -Directory | Select-Object -ExpandProperty Name
    if ($installed -notcontains $ToolsVersion) {
        throw ("MSVC toolset {0} not installed. Present: {1}." -f $ToolsVersion, ($installed -join ', '))
    }
}
$env:VCToolsVersion = $ToolsVersion
Write-Host "NASM:    $nasm"
Write-Host "Toolset: $ToolsVersion (pinned)"

if (Test-Path $build) { Remove-Item -Recurse -Force $build }

Write-Host 'Configuring (Release codegen + /Zi)...'
cmake -S $root -B $build -G 'Visual Studio 17 2022' -A Win32 `
      "-DCMAKE_ASM_NASM_COMPILER=$nasm" `
      '-DCMAKE_POLICY_VERSION_MINIMUM=3.5' `
      '-DCMAKE_C_FLAGS_RELEASE=/O2 /Ob2 /DNDEBUG /Zi' `
      '-DCMAKE_CXX_FLAGS_RELEASE=/O2 /Ob2 /DNDEBUG /Zi' `
      '-DCMAKE_SHARED_LINKER_FLAGS_RELEASE=/INCREMENTAL:NO /DEBUG /OPT:REF /OPT:ICF'
if ($LASTEXITCODE -ne 0) { throw "CMake configure failed ($LASTEXITCODE)." }

Write-Host 'Building...'
cmake --build $build --config Release
if ($LASTEXITCODE -ne 0) { throw "Build failed ($LASTEXITCODE)." }

$dll = Join-Path $build 'Release\SGD2FreeRes.dll'
$pdb = Join-Path $build 'Release\SGD2FreeRes.pdb'
foreach ($f in @($dll, $pdb)) {
    if (-not (Test-Path $f)) { throw "Build reported success but $f is missing." }
    Write-Host ("Built: {0} ({1:N0} bytes)" -f $f, (Get-Item $f).Length)
}

# --- layout verification --------------------------------------------------
# Compares int3 function-alignment padding positions between the two images.
# Identical padding sets imply identical function boundaries, which is the
# property the PDB's addresses depend on. Cheap: no PDB parser required.
if ($VerifyAgainst -and (Test-Path $VerifyAgainst)) {
    Write-Host "`nVerifying function layout against $VerifyAgainst ..."
    $py = @'
import struct, re, sys
def text(p):
    d = open(p, "rb").read()
    e = struct.unpack_from("<I", d, 0x3c)[0]
    nsec = struct.unpack_from("<H", d, e + 6)[0]
    szopt = struct.unpack_from("<H", d, e + 20)[0]
    off = e + 24 + szopt
    for _ in range(nsec):
        n = d[off:off+8].rstrip(b"\x00").decode()
        vsz, va, rsz, ra = struct.unpack_from("<IIII", d, off + 8)
        if n == ".text":
            return d[ra:ra+rsz], vsz
        off += 40
    raise SystemExit("no .text in " + p)
a, va_ = text(sys.argv[1])
b, vb_ = text(sys.argv[2])
pad = lambda s: {m.start() for m in re.finditer(rb"(?:\xcc){2,}", s)}
starts = lambda s: {m.end() for m in re.finditer(rb"(?:\xcc){2,}", s) if m.end() % 16 == 0}
pa, pb = pad(a), pad(b)
sa, sb = starts(a), starts(b)
print("  .text vsize    : %d vs %d" % (va_, vb_))
print("  padding runs   : %d vs %d, matching %d" % (len(pa), len(pb), len(pa & pb)))
print("  function starts: %d vs %d, matching %d" % (len(sa), len(sb), len(sa & sb)))
ok = (va_ == vb_) and pa == pb and sa == sb
print("  LAYOUT: " + ("IDENTICAL - PDB addresses map 1:1" if ok else "DIVERGED - do not trust PDB addresses"))
sys.exit(0 if ok else 1)
'@
    $tmp = Join-Path $env:TEMP 'sgd2fr_verify_layout.py'
    Set-Content -Path $tmp -Value $py -Encoding UTF8
    & python $tmp $VerifyAgainst $dll
    if ($LASTEXITCODE -ne 0) {
        throw "Function layout diverged from $VerifyAgainst -- the PDB cannot be used as ground truth for it."
    }
} else {
    Write-Warning "Reference DLL not found at $VerifyAgainst; layout NOT verified."
}
