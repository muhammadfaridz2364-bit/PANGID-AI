# PANGID AI installer (PowerShell 7 / pwsh dan Windows PowerShell 5.1)
# Jalankan:  .\install.ps1
# Diblokir?  pwsh -ExecutionPolicy Bypass -File .\install.ps1
# Tidak mengubah firewall, antivirus, atau kebijakan keamanan Windows.
# Tidak memasang dependency pihak ketiga (aplikasi memakai Python Standard Library).

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "=== PANGID AI INSTALLER ===" -ForegroundColor Green

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Host "Python tidak ditemukan di PATH. Pasang Python 3.11+ lalu jalankan ulang." -ForegroundColor Red
    exit 1
}

& python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Python terlalu lama. Butuh 3.11 atau lebih baru." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path (Join-Path $PSScriptRoot ".venv"))) {
    Write-Host "Membuat virtual environment .venv ..."
    & python -m venv .venv
}

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    Write-Host "Menggunakan .venv"
    & $venvPython scripts\check_environment.py
} else {
    Write-Host "Virtual environment tidak dapat dibuat; memakai Python global."
    & python scripts\check_environment.py
}

Write-Host ""
Write-Host "Selesai. Jalankan aplikasi dengan:  .\start.ps1" -ForegroundColor Green
Write-Host "Lalu buka http://127.0.0.1:8000"
