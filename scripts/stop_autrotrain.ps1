$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$processFile = Join-Path $repoRoot '.run\processes.json'

if (-not (Test-Path $processFile)) {
    Write-Host 'Aucun fichier de processus trouve.'
    exit 0
}

$processes = Get-Content $processFile -Raw | ConvertFrom-Json
if ($processes -isnot [System.Collections.IEnumerable]) {
    $processes = @($processes)
}

foreach ($proc in $processes) {
    if (-not $proc.pid) { continue }

    $running = Get-Process -Id $proc.pid -ErrorAction SilentlyContinue
    if ($running) {
        Write-Host "Arret de $($proc.name) (PID $($proc.pid))"
        taskkill /PID $proc.pid /T /F | Out-Null
    } else {
        Write-Host "$($proc.name) deja arrete."
    }
}

Remove-Item $processFile -Force -ErrorAction SilentlyContinue
Write-Host 'Autrotrain arrete.'
