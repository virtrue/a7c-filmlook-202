[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$deps = Join-Path $root 'vendor\python\zv-e10-toolkit'
$venv = Join-Path $root '.venv'

function Need-Command([string]$name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if (-not $cmd) { throw "Missing command: $name" }
    return $cmd
}

$git = Need-Command 'git'
$py = Get-Command 'py' -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command 'python' -ErrorAction SilentlyContinue }
if (-not $py) { throw 'Python 3.10+ is required.' }

if (-not (Test-Path $deps)) {
    New-Item -ItemType Directory -Force (Split-Path -Parent $deps) | Out-Null
    & $git.Source clone --recursive https://github.com/dino2048/zv-e10-toolkit.git $deps
    if ($LASTEXITCODE -ne 0) { throw 'Failed to clone zv-e10-toolkit.' }
}

if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    & $py.Source -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create virtual environment.' }
}

$vpy = Join-Path $venv 'Scripts\python.exe'
& $vpy -m pip install --upgrade pip
& $vpy -m pip install -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Failed to install Python requirements.' }

Write-Host ''
Write-Host 'Setup complete. Activate the environment with:' -ForegroundColor Green
Write-Host "  .\.venv\Scripts\Activate.ps1"
