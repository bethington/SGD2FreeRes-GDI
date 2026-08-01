<#
    Build SGD2FreeRes-GDI.

    Win32 is not optional: Diablo II is a 32-bit process, so an x64 build
    produces a DLL the game cannot load.

    NASM is required (the upstream project enables ASM_NASM) and is commonly
    installed without being added to PATH, so it is located explicitly.

    CMAKE_POLICY_VERSION_MINIMUM=3.5 is needed because vendored cJSON declares a
    pre-3.5 cmake_minimum_required, which CMake 4 rejects outright. This is
    CMake's own documented escape hatch and avoids editing vendored source.
#>
[CmdletBinding()]
param(
    [ValidateSet('Release', 'Debug')]
    [string]$Config = 'Release',

    # Wipe the build tree first. Needed after moving the repo, since the
    # generated project files bake in absolute paths.
    [switch]$Clean,

    # Copy the result over the game's SGD2FreeRes.dll, keeping a one-time
    # backup of whatever was there first.
    [switch]$Install,

    [string]$GameDir = 'C:\Diablo2\ProjectD2'
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$build = Join-Path $root 'build'

# --- NASM -----------------------------------------------------------------
$nasm = @(
    'C:\Program Files\NASM\nasm.exe',
    'C:\Program Files (x86)\NASM\nasm.exe',
    "$env:LOCALAPPDATA\bin\NASM\nasm.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $nasm) {
    $cmd = Get-Command nasm -ErrorAction SilentlyContinue
    if ($cmd) { $nasm = $cmd.Source }
}
if (-not $nasm) {
    throw "NASM not found. Install it (https://www.nasm.us) or add it to PATH."
}
Write-Host "NASM:   $nasm"

# --- path length ----------------------------------------------------------
# MSVC resolves relative includes against MAX_PATH (260) and does not honour
# the system-wide long-path setting for them. The deepest include in the
# vendored API sits ~200 chars below the repo root, so a long root silently
# breaks the build with 'cannot open include file' on files that plainly exist.
if ($root.Length -gt 60) {
    Write-Warning ("Repo root is {0} chars. MSVC has a 260-char include limit; " -f $root.Length +
                   "if the build fails with C1083 on files that exist, move the repo somewhere shorter.")
}

if ($Clean -and (Test-Path $build)) {
    Write-Host 'Cleaning build tree...'
    Remove-Item -Recurse -Force $build
}

Write-Host 'Configuring...'
cmake -S $root -B $build -G 'Visual Studio 17 2022' -A Win32 `
      "-DCMAKE_ASM_NASM_COMPILER=$nasm" `
      '-DCMAKE_POLICY_VERSION_MINIMUM=3.5'
if ($LASTEXITCODE -ne 0) { throw "CMake configure failed ($LASTEXITCODE)." }

Write-Host "Building ($Config)..."
cmake --build $build --config $Config
if ($LASTEXITCODE -ne 0) { throw "Build failed ($LASTEXITCODE)." }

$dll = Join-Path $build "$Config\SGD2FreeRes.dll"
if (-not (Test-Path $dll)) { throw "Build reported success but $dll is missing." }
Write-Host ("`nBuilt: {0} ({1:N0} bytes)" -f $dll, (Get-Item $dll).Length)

if ($Install) {
    $target = Join-Path $GameDir 'SGD2FreeRes.dll'
    $backup = "$target.pd2orig"
    if ((Test-Path $target) -and -not (Test-Path $backup)) {
        Copy-Item $target $backup
        Write-Host "Backed up original -> $backup"
    }
    Copy-Item $dll $target -Force
    Write-Host "Installed -> $target"
}
