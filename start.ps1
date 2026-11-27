# PANGID AI launcher (PowerShell 7 / pwsh dan Windows PowerShell 5.1)
# Jalankan di PowerShell 7:  .\start.ps1
# Jika skrip diblokir kebijakan eksekusi:
#   pwsh -ExecutionPolicy Bypass -File .\start.ps1        (PowerShell 7)
#   powershell -ExecutionPolicy Bypass -File .\start.ps1  (Windows PowerShell)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $python = $venvPython
} else {
    $python = "python"
}

Write-Host "PANGID AI - memulai..." -ForegroundColor Green
Write-Host "PowerShell $($PSVersionTable.PSVersion)" -ForegroundColor DarkGray
& $python -c "import sys; print('Python', sys.version.split()[0])"
& $python main.py

# Ctrl+C menghentikan server dengan shutdown aman (database di-checkpoint).
Write-Host "PANGID AI berhenti." -ForegroundColor Yellow
