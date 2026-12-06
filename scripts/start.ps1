param(
    [switch]$Cpu,
    [switch]$Offline,
    [switch]$SetupOnly,
    [ValidateRange(1, 65535)][int]$Port = 8000
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$projectRoot = Split-Path -Parent $PSScriptRoot
$uvVersion = '0.12.21'
$toolsDirectory = Join-Path $projectRoot '.tools'
$uvExecutable = Join-Path $toolsDirectory 'uv.exe'
$pythonExecutable = Join-Path $projectRoot '.venv\Scripts\python.exe'
$requirements = Join-Path $projectRoot 'requirements.txt'

try {
    if (-not [Environment]::Is64BitOperatingSystem) {
        throw 'This launcher requires 64-bit Windows.'
    }
    Set-Location -LiteralPath $projectRoot
    $env:UV_CACHE_DIR = Join-Path $projectRoot '.cache\uv'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $toolsDirectory 'python'
    $env:PYTHONUTF8 = '1'
    $env:PYTHONUNBUFFERED = '1'
    if ($Offline) {
        $env:UV_OFFLINE = 'true'
        $env:HF_HUB_OFFLINE = '1'
    }
    if (-not (Test-Path -LiteralPath $uvExecutable)) {
        if ($Offline) { throw 'Initial setup requires internet access. Run start.bat once without -Offline.' }
        Write-Host 'Downloading the local Python setup tool...'
        New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null
        $installer = Join-Path $toolsDirectory 'install-uv.ps1'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri "https://astral.sh/uv/$uvVersion/install.ps1" -OutFile $installer
        $env:UV_UNMANAGED_INSTALL = $toolsDirectory
        & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $installer
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $uvExecutable)) {
            throw 'Unable to install the Python setup tool.'
        }
    }
    if (-not (Test-Path -LiteralPath $pythonExecutable)) {
        Write-Host 'Preparing an isolated Python 3.12 environment...'
        & $uvExecutable venv --managed-python --python 3.12.10 (Join-Path $projectRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Unable to create the Python environment.' }
    }
    $backend = 'cpu'
    $nvidia = Get-Command nvidia-smi -CommandType Application -ErrorAction SilentlyContinue
    if ($nvidia) {
        & $nvidia.Source -L 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $backend = 'cu126' }
    }
    Write-Host "Preparing runtime dependencies ($backend)..."
    & $uvExecutable pip install --python $pythonExecutable --torch-backend $backend --requirement $requirements
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check your connection and run start.bat again.' }
    $serverArguments = @((Join-Path $PSScriptRoot 'serve.py'), '--port', "$Port")
    if ($Cpu) { $serverArguments += '--cpu' }
    if ($SetupOnly) { $serverArguments += '--check' }
    & $pythonExecutable @serverArguments
    exit $LASTEXITCODE
} catch {
    Write-Host "Startup failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
