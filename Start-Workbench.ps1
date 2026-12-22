$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    Write-Host 'First install: python -m venv .venv'
    Write-Host 'Then run: .\.venv\Scripts\python.exe -m pip install -e ".[dev]"'
    exit 1
}
Start-Process 'http://127.0.0.1:8848'
& $projectPython -m mathbranch serve
