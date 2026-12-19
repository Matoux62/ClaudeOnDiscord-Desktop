$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
$python = ".venv\Scripts\python.exe"

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Output "== $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Failed: $Name (code $LASTEXITCODE)" }
}

if (-not (Test-Path $python)) {
    Invoke-Step "Python environment" { py -3.12 -m venv .venv }
    Invoke-Step "Dependencies" { & $python -m pip install --quiet -r requirements-dev.txt }
}

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 was not found. Install it with: winget install JRSoftware.InnoSetup" }

$version = & $python -c "import sys; sys.path.insert(0, 'src'); import claude_on_discord as c; print(c.__version__)"

Invoke-Step "Lint" { & $python -m ruff check . }
Invoke-Step "Tests" { & $python -m pytest -q }
Invoke-Step "Executable" { & $python -m PyInstaller packaging\app.spec --noconfirm --clean --log-level WARN }
Invoke-Step "Installer $version" { & $iscc /Qp "/DAppVersion=$version" packaging\installer.iss }

Write-Output "Created $((Get-Item release\setup.exe).FullName)"
