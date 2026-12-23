<#
.SYNOPSIS
    Starts both the TruthLens FastAPI backend and Next.js frontend, then opens the app in a browser.

.PARAMETER BackendPort
    Port for the FastAPI backend server (default: 8000).

.PARAMETER FrontendPort
    Port for the Next.js frontend server (default: 3000).

.PARAMETER NoBrowser
    Start the servers without opening the browser automatically.

.PARAMETER Install
    Force reinstalling backend Python requirements and frontend npm dependencies.

.EXAMPLE
    .\start.ps1
    .\start.ps1 -NoBrowser
    .\start.ps1 -BackendPort 8001 -FrontendPort 3001
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [switch]$NoBrowser,
    [switch]$Install
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RootDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvUvicorn = Join-Path $VenvDir "Scripts\uvicorn.exe"
$RequirementsFile = Join-Path $BackendDir "requirements.txt"
$NodeModulesDir = Join-Path $FrontendDir "node_modules"

$BackendUrl = "http://localhost:$BackendPort"
$HealthUrl = "$BackendUrl/api/health"
$FrontendUrl = "http://localhost:$FrontendPort"

function Write-Step {
    param([string]$Message)
    Write-Host "[TruthLens] $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[TruthLens] $Message" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[TruthLens] $Message" -ForegroundColor Yellow
}

function Escape-SingleQuoted {
    param([string]$Value)
    return $Value.Replace("'", "''")
}

function ConvertTo-EncodedCommand {
    param([string]$Script)
    $bytes = [System.Text.Encoding]::Unicode.GetBytes($Script)
    return [Convert]::ToBase64String($bytes)
}

function Test-PortOpen {
    param(
        [string]$HostName = "127.0.0.1",
        [int]$Port
    )
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($HostName, $Port, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne(300, $false)) {
            $client.EndConnect($async)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Wait-ForHttp {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 60,
        [string]$Name = "Service"
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500) {
                Write-Ok "$Name is ready at $Url"
                return $true
            }
        } catch {
            # Not ready yet
        }
        Start-Sleep -Milliseconds 750
    }
    Write-Warn "$Name did not respond within ${TimeoutSeconds}s ($Url). Check its terminal window for logs."
    return $false
}

function Find-SystemPython {
    $pyCmd = Get-Command "py" -ErrorAction SilentlyContinue
    if ($pyCmd) {
        try {
            & $pyCmd.Source -3.12 --version *> $null
            if ($LASTEXITCODE -eq 0) {
                return @{ Exe = $pyCmd.Source; Args = @("-3.12") }
            }
        } catch {}
        return @{ Exe = $pyCmd.Source; Args = @("-3") }
    }

    $pythonCmd = Get-Command "python" -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        return @{ Exe = $pythonCmd.Source; Args = @() }
    }

    throw "Python 3 was not found on PATH. Install Python 3.12+ and re-run this script."
}

# Verify expected folders exist
if (-not (Test-Path $BackendDir)) {
    throw "Backend directory not found at: $BackendDir"
}
if (-not (Test-Path $FrontendDir)) {
    throw "Frontend directory not found at: $FrontendDir"
}

$ShellExe = (Get-Process -Id $PID).Path
if (-not $ShellExe) {
    $ShellExe = if (Get-Command "pwsh" -ErrorAction SilentlyContinue) { "pwsh" } else { "powershell" }
}

# --- 1. Backend setup & start ---
$BackendEnvFile = Join-Path $BackendDir ".env"
if (-not (Test-Path $BackendEnvFile)) {
    Write-Warn "No backend\.env found - running in local deterministic mode (RapidOCR). Add GEMINI_API_KEY in backend\.env to enable Gemini Vision."
}

if (Test-PortOpen -Port $BackendPort) {
    Write-Warn "Port $BackendPort is already in use; assuming backend is already running."
} else {
    $CreatedVenv = $false
    if (-not (Test-Path $VenvPython)) {
        Write-Step "Creating Python virtual environment in backend\.venv..."
        $sysPy = Find-SystemPython
        $venvArgs = @() + $sysPy.Args + @("-m", "venv", $VenvDir)
        & $sysPy.Exe @venvArgs
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPython)) {
            throw "Failed to create virtual environment at $VenvDir"
        }
        $CreatedVenv = $true
    }

    if ($CreatedVenv -or $Install -or -not (Test-Path $VenvUvicorn)) {
        Write-Step "Installing backend Python dependencies..."
        & $VenvPython -m pip install -r $RequirementsFile
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install backend dependencies from $RequirementsFile"
        }
    }

    $escapedRoot = Escape-SingleQuoted $RootDir
    $escapedUvicorn = Escape-SingleQuoted $VenvUvicorn
    $escapedPython = Escape-SingleQuoted $VenvPython
    $backendRunner = if (Test-Path $VenvUvicorn) {
        "& '$escapedUvicorn' app.main:app --app-dir backend --reload --port $BackendPort"
    } else {
        "& '$escapedPython' -m uvicorn app.main:app --app-dir backend --reload --port $BackendPort"
    }

    $backendScript = @(
        "`$Host.UI.RawUI.WindowTitle = 'TruthLens Backend (:$BackendPort)'"
        "Set-Location -LiteralPath '$escapedRoot'"
        "`$env:CORS_ORIGINS = 'http://localhost:$FrontendPort,http://127.0.0.1:$FrontendPort'"
        $backendRunner
    ) -join "`r`n"
    $backendEncoded = ConvertTo-EncodedCommand $backendScript

    Write-Step "Starting backend on $BackendUrl..."
    Start-Process -FilePath $ShellExe -ArgumentList @("-NoExit", "-EncodedCommand", $backendEncoded) -WorkingDirectory $RootDir | Out-Null
}

# --- 2. Frontend setup & start ---
if (Test-PortOpen -Port $FrontendPort) {
    Write-Warn "Port $FrontendPort is already in use; assuming frontend is already running."
} else {
    $npmCmd = Get-Command "npm" -ErrorAction SilentlyContinue
    if (-not $npmCmd) {
        throw "npm was not found on PATH. Install Node.js (LTS) and re-run this script."
    }

    if ($Install -or -not (Test-Path $NodeModulesDir)) {
        Write-Step "Installing frontend npm dependencies..."
        Push-Location $FrontendDir
        try {
            & $npmCmd.Source install
            if ($LASTEXITCODE -ne 0) {
                throw "npm install failed in $FrontendDir"
            }
        } finally {
            Pop-Location
        }
    }

    $escapedFrontend = Escape-SingleQuoted $FrontendDir
    $frontendScript = @(
        "`$Host.UI.RawUI.WindowTitle = 'TruthLens Frontend (:$FrontendPort)'"
        "Set-Location -LiteralPath '$escapedFrontend'"
        "`$env:NEXT_PUBLIC_API_BASE_URL = '$BackendUrl'"
        "npx next dev -p $FrontendPort -H localhost"
    ) -join "`r`n"
    $frontendEncoded = ConvertTo-EncodedCommand $frontendScript

    Write-Step "Starting frontend on $FrontendUrl..."
    Start-Process -FilePath $ShellExe -ArgumentList @("-NoExit", "-EncodedCommand", $frontendEncoded) -WorkingDirectory $FrontendDir | Out-Null
}

# --- 3. Wait for readiness & open browser ---
Write-Step "Waiting for services to come online..."
$null = Wait-ForHttp -Url $HealthUrl -TimeoutSeconds 60 -Name "Backend API"
$frontendReady = Wait-ForHttp -Url $FrontendUrl -TimeoutSeconds 90 -Name "Frontend UI"

Write-Host ""
Write-Host "  Frontend : $FrontendUrl" -ForegroundColor White
Write-Host "  Backend  : $BackendUrl" -ForegroundColor White
Write-Host "  API Docs : $BackendUrl/docs" -ForegroundColor White
Write-Host ""
Write-Host "To stop TruthLens, close the two opened terminal windows (or press Ctrl+C in each)." -ForegroundColor DarkGray

if (-not $NoBrowser) {
    if ($frontendReady) {
        Write-Step "Opening $FrontendUrl in your default browser..."
        Start-Process $FrontendUrl | Out-Null
    } else {
        Write-Warn "Skipping browser launch because the frontend did not respond in time."
    }
}
