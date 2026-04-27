@echo off
setlocal

set "NC_BIOTECH_LAUNCHER=%~f0"

where powershell >nul 2>nul
if errorlevel 1 (
  echo.
  echo ERROR: PowerShell was not found. PowerShell is included with supported Windows versions and is required by this launcher.
  echo.
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$content = Get-Content -Raw -LiteralPath $env:NC_BIOTECH_LAUNCHER; $script = ($content -split '# POWERSHELL_SCRIPT_BELOW', 2)[1]; Invoke-Expression $script"
exit /b %ERRORLEVEL%

# POWERSHELL_SCRIPT_BELOW
$ErrorActionPreference = "Stop"

$AppUrl = "http://localhost:3000"
$BackendPort = 8000
$FrontendPort = 3000

$RepoRoot = Split-Path -Parent $env:NC_BIOTECH_LAUNCHER
$BackendDir = Join-Path $RepoRoot "app\backend"
$FrontendDir = Join-Path $RepoRoot "app\frontend"
$BackendRequirements = Join-Path $BackendDir "requirements.txt"
$BackendVenv = Join-Path $BackendDir ".venv"
$BackendVenvPython = Join-Path $BackendVenv "Scripts\python.exe"

$BackendProcess = $null
$FrontendProcess = $null

function Fail($Message) {
    Write-Host ""
    Write-Host "ERROR: $Message" -ForegroundColor Red
    Write-Host ""
    exit 1
}

function Test-PortInUse($Port) {
    $Client = New-Object System.Net.Sockets.TcpClient
    try {
        $Connect = $Client.BeginConnect("127.0.0.1", $Port, $null, $null)
        $Connected = $Connect.AsyncWaitHandle.WaitOne(500, $false)
        if ($Connected -and $Client.Connected) {
            $Client.EndConnect($Connect)
            return $true
        }
        return $false
    }
    catch {
        return $false
    }
    finally {
        $Client.Close()
    }
}

function Stop-Services {
    if ($script:FrontendProcess -and -not $script:FrontendProcess.HasExited) {
        Write-Host "Stopping Next.js frontend..."
        Stop-Process -Id $script:FrontendProcess.Id -Force -ErrorAction SilentlyContinue
    }

    if ($script:BackendProcess -and -not $script:BackendProcess.HasExited) {
        Write-Host "Stopping FastAPI backend..."
        Stop-Process -Id $script:BackendProcess.Id -Force -ErrorAction SilentlyContinue
    }

    foreach ($Port in @($FrontendPort, $BackendPort)) {
        try {
            $Connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
            $ProcessIds = $Connections | Select-Object -ExpandProperty OwningProcess -Unique
            foreach ($ProcessId in $ProcessIds) {
                Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
            }
        }
        catch {
        }
    }
}

function Invoke-CheckedCommand($FilePath, $Arguments, $WorkingDirectory, $FailureMessage) {
    Push-Location $WorkingDirectory
    try {
        & $FilePath @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw $FailureMessage
        }
    }
    finally {
        Pop-Location
    }
}

function Wait-ForPort($Port, $Process, $Name) {
    for ($Attempt = 1; $Attempt -le 60; $Attempt++) {
        if (Test-PortInUse $Port) {
            return
        }

        if ($Process.HasExited) {
            throw "$Name stopped before it was ready. Check the messages above for details."
        }

        Start-Sleep -Seconds 1
    }

    throw "$Name did not start listening on port $Port within 60 seconds."
}

try {
    Write-Host "Starting NC Biotech localhost web application..."
    Write-Host "Repository: $RepoRoot"

    if (-not (Test-Path -LiteralPath $BackendDir -PathType Container)) {
        Fail "The backend folder was not found at app\backend. Make sure this script is in the repository root."
    }

    if (-not (Test-Path -LiteralPath $FrontendDir -PathType Container)) {
        Fail "The frontend folder was not found at app\frontend. Make sure this script is in the repository root."
    }

    if (-not (Test-Path -LiteralPath $BackendRequirements -PathType Leaf)) {
        Fail "The backend requirements file was not found at app\backend\requirements.txt."
    }

    $PythonCommand = Get-Command py -ErrorAction SilentlyContinue
    $PythonArgs = @("-3")
    if (-not $PythonCommand) {
        $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
        $PythonArgs = @()
    }
    if (-not $PythonCommand) {
        Fail "Python was not found. Install Python 3, then run this launcher again."
    }

    $NpmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $NpmCommand) {
        $NpmCommand = Get-Command npm -ErrorAction SilentlyContinue
    }
    if (-not $NpmCommand) {
        Fail "npm was not found. Install Node.js and npm, then run this launcher again."
    }

    if (Test-PortInUse $BackendPort) {
        Fail "Port 8000 is already in use. The backend may already be running, or another app is using that port. Close the other process and run this launcher again."
    }

    if (Test-PortInUse $FrontendPort) {
        Fail "Port 3000 is already in use. The frontend may already be running, or another app is using that port. Close the other process and run this launcher again."
    }

    if (-not (Test-Path -LiteralPath $BackendVenvPython -PathType Leaf)) {
        Write-Host "Creating backend Python virtual environment at app\backend\.venv..."
        Invoke-CheckedCommand $PythonCommand.Source ($PythonArgs + @("-m", "venv", $BackendVenv)) $RepoRoot "Could not create app\backend\.venv. Make sure Python includes the venv module."
    }

    Write-Host "Installing backend dependencies..."
    Invoke-CheckedCommand $BackendVenvPython @("-m", "pip", "install", "--upgrade", "pip") $BackendDir "Could not upgrade pip in app\backend\.venv."
    Invoke-CheckedCommand $BackendVenvPython @("-m", "pip", "install", "-r", $BackendRequirements) $BackendDir "Could not install backend dependencies from app\backend\requirements.txt."

    if (-not (Test-Path -LiteralPath (Join-Path $FrontendDir "node_modules") -PathType Container)) {
        Write-Host "Installing frontend dependencies with npm install..."
        Invoke-CheckedCommand $NpmCommand.Source @("install") $FrontendDir "Could not install frontend dependencies. Check npm and your network connection."
    }
    else {
        Write-Host "Frontend dependencies already installed. Skipping npm install."
    }

    Write-Host "Starting FastAPI backend on http://127.0.0.1:8000..."
    $script:BackendProcess = Start-Process -FilePath $BackendVenvPython -ArgumentList @("-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "$BackendPort") -WorkingDirectory $BackendDir -NoNewWindow -PassThru

    Write-Host "Starting Next.js frontend on http://localhost:3000..."
    $script:FrontendProcess = Start-Process -FilePath $NpmCommand.Source -ArgumentList @("run", "dev") -WorkingDirectory $FrontendDir -NoNewWindow -PassThru

    Write-Host "Waiting for services to be ready..."
    Wait-ForPort $BackendPort $script:BackendProcess "The backend"
    Wait-ForPort $FrontendPort $script:FrontendProcess "The frontend"

    Start-Process $AppUrl

    Write-Host ""
    Write-Host "NC Biotech is running at $AppUrl"
    Write-Host "Leave this window open while using the app."
    Write-Host "Press Ctrl+C or close this window to stop the backend and frontend."

    while ($true) {
        if ($script:BackendProcess.HasExited) {
            throw "The backend stopped unexpectedly. Check the messages above for details."
        }

        if ($script:FrontendProcess.HasExited) {
            throw "The frontend stopped unexpectedly. Check the messages above for details."
        }

        Start-Sleep -Seconds 2
    }
}
catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
    exit 1
}
finally {
    Stop-Services
}
