<#
.SYNOPSIS
    Capture (or gate on) the live-vs-disk patch diff of a running Diablo II.

.DESCRIPTION
    Thin elevating wrapper around verify_live_patches.py.

    Project Diablo 2 self-elevates (LaunchPD2-Oracle.bat), so a
    normal-integrity process cannot OpenProcess it for VM_READ -- the call
    fails with ERROR_ACCESS_DENIED and the report cannot be produced at all.
    This script re-launches itself via UAC when it is not already elevated,
    which is the same bootstrap fun-doc's install-scheduled-task.ps1 uses.

    If you already have an elevated shell -- or run this from the elevated
    fun-doc dashboard's context -- there is no prompt.

    The report is written to a file as well as the console, because an
    elevated relaunch gets its own window and its stdout does not come back
    here.

.PARAMETER Compare
    Fixture to gate against. The script exits non-zero on any difference,
    which is what makes this usable as a build gate.

.PARAMETER Out
    Write the captured report here (defaults to a temp file).

.EXAMPLE
    ./tools/verify-live-patches.ps1 -Compare ./fixtures/patch-gdi-only.txt

.EXAMPLE
    ./tools/verify-live-patches.ps1 -Out ./fixtures/patch-gdi-only.txt
#>
[CmdletBinding()]
param(
    [string]$Compare,
    [string]$Out,
    [string]$Process = 'Game.exe'
)

$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'verify_live_patches.py'
if (-not (Test-Path $script)) { throw "not found: $script" }

if (-not $Out) { $Out = Join-Path $env:TEMP 'sgd2fr-live-patches.txt' }

# Absolute paths are not tidiness here. An elevated Start-Process gets its own
# working directory (System32), so a relative -Compare/-Out silently resolves
# somewhere else and the run dies with an argparse error before it reads a
# single byte of the game.
$Out = [System.IO.Path]::GetFullPath(
    [System.IO.Path]::Combine((Get-Location).Path, $Out))
if ($Compare) {
    $Compare = [System.IO.Path]::GetFullPath(
        [System.IO.Path]::Combine((Get-Location).Path, $Compare))
    if (-not (Test-Path $Compare)) { throw "fixture not found: $Compare" }
}

function Test-Elevated {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal $id).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}

# Resolve a python. Any interpreter will do -- the script is stdlib-only
# precisely so an elevated shell that never had pip run against it still works.
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { $python = (Get-Command py -ErrorAction SilentlyContinue).Source }
if (-not $python) { throw 'No python on PATH.' }

$argv = @($script, '--process', $Process, '--out', $Out)
if ($Compare) { $argv += @('--compare', $Compare) }

if (Test-Elevated) {
    & $python @argv
    exit $LASTEXITCODE
}

Write-Host 'Not elevated -- requesting UAC (PD2 runs elevated, so its memory is unreadable otherwise)...'
$quoted = $argv | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }
$p = Start-Process -FilePath $python -ArgumentList $quoted -Verb RunAs -PassThru -Wait `
     -WorkingDirectory $PSScriptRoot
if (Test-Path $Out) {
    Write-Host ''
    Get-Content $Out
    Write-Host ''
    Write-Host "report: $Out"
}
if ($p.ExitCode -ne 0) {
    Write-Warning "verify_live_patches.py exited $($p.ExitCode)"
}
exit $p.ExitCode
