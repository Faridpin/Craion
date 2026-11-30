# Reproduce the CRAION v1.0 baseline experiments on Windows (PowerShell).
# Usage:  powershell -ExecutionPolicy Bypass -File experiments\run_baseline.ps1 [-Reps 5]
# Writes results to results\baseline-windows so they never overwrite the Linux datasets.
param([int]$Reps = 5)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt
    .\.venv\Scripts\pip install -e .
}
$py = ".\.venv\Scripts\python.exe"
$out = "results\baseline-windows"
New-Item -ItemType Directory -Force -Path $out | Out-Null

& $py -m pytest -q
& $py -m craion.cli sysinfo | Out-File -Encoding utf8 "$out\sysinfo.json"
& $py -m craion.cli experiment all --engine v1 --reps $Reps --out $out
& $py -m craion.cli report --results $out --out "reports\windows\baseline_report_windows.md"
Write-Host "Done. See reports\windows\baseline_report_windows.md"
