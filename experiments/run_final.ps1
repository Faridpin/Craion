# Final comparative evaluation: v1.0 vs v2.0 on the unseen V1-V7 suite (Windows PowerShell).
# Usage:  powershell -ExecutionPolicy Bypass -File experiments\run_final.ps1 [-Reps 5] [-Platform windows]
param([int]$Reps = 5, [string]$Platform = "windows")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$py = ".\.venv\Scripts\python.exe"
foreach ($engine in @("v1", "v2")) {
    & $py -m craion.cli experiment final --engine $engine --seed 7919 --reps $Reps --out "results\final\$Platform\$engine"
    & $py -m craion.cli analyze --results "results\final\$Platform\$engine"
}
Write-Host "Done: results\final\$Platform\{v1,v2}"
