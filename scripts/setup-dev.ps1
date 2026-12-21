# Build (or rebuild) the local dev environment on native Windows.
#
# Usage, from the repo root:
#   powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1
#
# Safe to re-run. Requires uv (pip install uv, or winget install astral-sh.uv)
# and Node >= 22.12 (Vite 8). uv provides Python 3.14 itself, matching the
# python:3.14-slim image in backend/Dockerfile, so no system Python is needed.
#
# Keep this file ASCII-only: Windows PowerShell 5.1 misreads BOM-less UTF-8.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)   # repo root

function Invoke-Native {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe $($Arguments -join ' ') failed (exit $LASTEXITCODE)" }
}

# --- 1. Toolchain check ------------------------------------------------------
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw 'uv not found; install it with: pip install uv  (or: winget install astral-sh.uv)'
}
$node = [version]((node -v).TrimStart('v'))
if ($node -lt [version]'22.12.0') {
    throw "Node $node is too old for Vite 8 (needs >= 22.12); install the LTS from https://nodejs.org"
}

# Line endings are enforced by .gitattributes; keep git itself from converting.
Invoke-Native git @('config', 'core.autocrlf', 'false')

# --- 2. Backend: Python 3.14 venv at the repo root ---------------------------
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    Invoke-Native uv @('venv', '.venv', '--python', '3.14')
}
$py = '.venv\Scripts\python.exe'
Invoke-Native uv @('pip', 'install', '--python', $py, '-r', 'backend\requirements\dev.txt', 'pre-commit')

# --- 3. Frontend -------------------------------------------------------------
Invoke-Native npm @('--prefix', 'frontend', 'ci')   # ci never rewrites package-lock.json

# --- 4. Env files and git hooks ----------------------------------------------
foreach ($d in 'backend', 'frontend') {
    if (-not (Test-Path "$d\.env")) {
        Copy-Item "$d\.env.example" "$d\.env"
        Write-Host "created $d\.env from .env.example; review its values"
    }
}
Invoke-Native $py @('-m', 'pre_commit', 'install', '--overwrite')

Write-Host ''
Write-Host 'Done. Activate the venv with:  .venv\Scripts\Activate.ps1'
