param(
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $repoRoot '.run'
$logsDir = Join-Path $runDir 'logs'
$processFile = Join-Path $runDir 'processes.json'

New-Item -ItemType Directory -Force -Path $logsDir | Out-Null

function Resolve-Python {
    $candidates = @(
        (Join-Path (Split-Path -Parent $repoRoot) 'venv\Scripts\python.exe'),
        (Join-Path $repoRoot '.venv\Scripts\python.exe'),
        (Join-Path $repoRoot 'venv\Scripts\python.exe')
    )

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return $python.Source
    }

    throw 'Python introuvable. Installe Python ou cree un venv voisin du repo.'
}

function Test-PortInUse {
    param([int]$Port)
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Start-WindowProcess {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$Command,
        [int]$Port
    )

    if (Test-PortInUse -Port $Port) {
        Write-Host "[$Name] port $Port deja utilise, lancement saute."
        return $null
    }

    $wrapped = "Set-Location '$WorkingDirectory'; $Command"
    $process = Start-Process -FilePath 'powershell.exe' `
        -ArgumentList @('-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', $wrapped) `
        -WorkingDirectory $WorkingDirectory `
        -WindowStyle Normal `
        -PassThru

    Write-Host "[$Name] demarre (PID $($process.Id))"

    [pscustomobject]@{
        name = $Name
        pid = $process.Id
        port = $Port
        working_directory = $WorkingDirectory
        started_at = (Get-Date).ToString('s')
    }
}

$pythonExe = Resolve-Python
$backendDir = Join-Path $repoRoot 'backend'
$frontendDir = Join-Path $repoRoot 'frontend'
$visionDir = Join-Path $repoRoot 'ai-vision'
$defaultVideoDir = Join-Path (Split-Path -Parent $repoRoot) 'videostest'

$started = @()

$backendCmd = "& '$pythonExe' 'main.py'"
$backendProc = Start-WindowProcess -Name 'backend' -WorkingDirectory $backendDir -Command $backendCmd -Port 2000
if ($backendProc) { $started += $backendProc }

$videoCmd = "`$env:VIDEO_DIR = '$defaultVideoDir'; & '$pythonExe' 'video_server.py'"
$videoProc = Start-WindowProcess -Name 'video-server' -WorkingDirectory $visionDir -Command $videoCmd -Port 2002
if ($videoProc) { $started += $videoProc }

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    $ollamaCmd = "ollama serve"
    $ollamaProc = Start-WindowProcess -Name 'ollama' -WorkingDirectory $repoRoot -Command $ollamaCmd -Port 11434
    if ($ollamaProc) { $started += $ollamaProc }
}

$frontendCmd = "npm run dev -- --host 127.0.0.1 --port 2001"
$frontendProc = Start-WindowProcess -Name 'frontend' -WorkingDirectory $frontendDir -Command $frontendCmd -Port 2001
if ($frontendProc) { $started += $frontendProc }

$started | ConvertTo-Json | Set-Content -Path $processFile -Encoding UTF8

Write-Host ''
Write-Host 'Services attendus:'
Write-Host '  Frontend: http://127.0.0.1:2001'
Write-Host '  Review:   http://127.0.0.1:2001/review'
Write-Host '  Backend:  http://127.0.0.1:2000'
Write-Host '  Video:    http://127.0.0.1:2002/video_feed'

if (-not $NoBrowser) {
    Start-Sleep -Seconds 4
    Start-Process 'http://127.0.0.1:2001'
    Start-Process 'http://127.0.0.1:2001/review'
}
