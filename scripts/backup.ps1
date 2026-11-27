# Backup manual PANGID AI
# Jalankan:  .\scripts\backup.ps1
# Aplikasi boleh sedang berjalan; backup memakai API SQLite yang aman.

$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)

$venvPython = Join-Path (Get-Location) ".venv\Scripts\python.exe"
$python = if (Test-Path $venvPython) { $venvPython } else { "python" }

& $python -c "from app.backup import backup_manager; b = backup_manager.create_backup('cli'); print('Backup terverifikasi:', b['path'], b['size_bytes'], 'bytes')"
