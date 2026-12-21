# Regenerate the pinned lockfiles in requirements/ from their .in files.
#
#   base.txt, prod.txt -> resolved for the deploy target (Railway runs
#                         python:3.14-slim on Linux x86_64), whatever OS this
#                         runs on. Resolving them on Windows would add
#                         win32-only deps (tzdata, colorama) and could drop
#                         Linux-only ones.
#   dev.txt            -> resolved for this machine (Windows dev environment).
#
# Existing pins are kept unless an upgrade is asked for:
#   scripts\compile-requirements.ps1                       # after editing a .in file
#   scripts\compile-requirements.ps1 -Upgrade django,gunicorn
#   scripts\compile-requirements.ps1 -UpgradeAll
#
# Requires uv (pip install uv, or winget install astral-sh.uv).
# Keep this file ASCII-only: Windows PowerShell 5.1 misreads BOM-less UTF-8.
param([string[]]$Upgrade = @(), [switch]$UpgradeAll)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)   # backend/

$common = @('--python-version', '3.14', '--quiet')
if ($UpgradeAll) { $common += '--upgrade' }
foreach ($p in $Upgrade) { $common += @('--upgrade-package', $p) }
# manylinux_2_28 = glibc >= 2.28; the Debian-based python:3.14-slim satisfies it.
$linux = @('--python-platform', 'x86_64-manylinux_2_28')

function Invoke-Compile([string]$In, [string]$Out, [string[]]$Extra) {
    & uv pip compile $In -o $Out @common @Extra
    if ($LASTEXITCODE -ne 0) { throw "uv pip compile $In failed (exit $LASTEXITCODE)" }
}

Invoke-Compile 'requirements/base.in' 'requirements/base.txt' $linux
Invoke-Compile 'requirements/prod.in' 'requirements/prod.txt' $linux
Invoke-Compile 'requirements/dev.in'  'requirements/dev.txt'  @()

git --no-pager diff --stat -- requirements/
Write-Host 'Review the diff: a package DISAPPEARING from prod.txt deserves a closer look.'
