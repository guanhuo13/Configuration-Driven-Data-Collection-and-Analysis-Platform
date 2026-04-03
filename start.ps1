param(
    [switch]$SkipBrowser
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = Split-Path -Parent $PSCommandPath
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$backendHealth = 'http://127.0.0.1:8000/api/v1/health'
$backendDocs = 'http://127.0.0.1:8000/docs'
$frontendUrl = 'http://127.0.0.1:5173/'

function Test-HttpOk {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [int]$TimeoutSec = 4
    )

    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400)
    }
    catch {
        return $false
    }
}

function Wait-HttpOk {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [int]$WaitSec = 75
    )

    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-HttpOk -Url $Url) {
            return $true
        }
        Start-Sleep -Seconds 1
    }
    return $false
}

function Start-Backend {
    if (Test-HttpOk -Url $backendHealth) {
        Write-Host '[OK] backend already running'
        return
    }

    if (-not (Test-Path $backendDir)) {
        throw "Backend folder not found: $backendDir"
    }

    $venvPy = Join-Path $backendDir '.venv\Scripts\python.exe'
    $cmd = if (Test-Path $venvPy) {
        "Set-Location -LiteralPath '$backendDir'; & '$venvPy' -m uvicorn dcap.main:app --reload --host 127.0.0.1 --port 8000"
    }
    else {
        "Set-Location -LiteralPath '$backendDir'; python -m uvicorn dcap.main:app --reload --host 127.0.0.1 --port 8000"
    }

    Start-Process -FilePath 'powershell' -WorkingDirectory $backendDir -ArgumentList @(
        '-NoExit',
        '-ExecutionPolicy', 'Bypass',
        '-Command', $cmd
    ) | Out-Null

    Write-Host '[INFO] backend start command sent'
}

function Start-Frontend {
    if (Test-HttpOk -Url $frontendUrl) {
        Write-Host '[OK] frontend already running'
        return
    }

    if (-not (Test-Path $frontendDir)) {
        throw "Frontend folder not found: $frontendDir"
    }

    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw 'npm was not found in PATH. Install Node.js and npm first.'
    }

    $cmd = "Set-Location -LiteralPath '$frontendDir'; npm run dev -- --host 127.0.0.1 --port 5173"
    Start-Process -FilePath 'powershell' -WorkingDirectory $frontendDir -ArgumentList @(
        '-NoExit',
        '-ExecutionPolicy', 'Bypass',
        '-Command', $cmd
    ) | Out-Null

    Write-Host '[INFO] frontend start command sent'
}

Write-Host 'Starting backend and frontend...'
Start-Backend
Start-Frontend

$backendReady = Wait-HttpOk -Url $backendHealth -WaitSec 90
$frontendReady = Wait-HttpOk -Url $frontendUrl -WaitSec 90

Write-Host ''
if ($backendReady) {
    Write-Host "[OK] Backend API: $backendHealth"
    Write-Host "[OK] Backend Docs: $backendDocs"
}
else {
    Write-Host "[WARN] Backend not ready: $backendHealth"
    Write-Host "[INFO] Backend Docs URL: $backendDocs"
}

if ($frontendReady) {
    Write-Host "[OK] Frontend: $frontendUrl"
}
else {
    Write-Host "[WARN] Frontend not ready: $frontendUrl"
}
Write-Host ''

if ((-not $SkipBrowser) -and $frontendReady) {
    Start-Process $frontendUrl | Out-Null
}

if (-not ($backendReady -and $frontendReady)) {
    Write-Host 'One or more services are not ready. Check the spawned terminal windows for details.'
    exit 1
}

Write-Host 'All services are running.'
