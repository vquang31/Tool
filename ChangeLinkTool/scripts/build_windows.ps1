param(
    [string]$PythonExecutable = ".venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not [System.IO.Path]::IsPathRooted($PythonExecutable)) {
    $PythonExecutable = Join-Path $ProjectRoot $PythonExecutable
}

if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    throw "Python executable not found: $PythonExecutable"
}

Push-Location $ProjectRoot
try {
    & $PythonExecutable -m ruff check .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $PythonExecutable -m mypy
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $PythonExecutable -m pytest
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $PythonExecutable -m PyInstaller --noconfirm --clean packaging\ChangeLinkTool.spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    $Executable = Join-Path $ProjectRoot "dist\ChangeLinkTool\ChangeLinkTool.exe"
    if (-not (Test-Path -LiteralPath $Executable)) {
        throw "Packaged executable was not created: $Executable"
    }
    $env:QT_QPA_PLATFORM = "offscreen"
    $SmokeProcess = Start-Process -FilePath $Executable -ArgumentList "--smoke-test" -Wait -PassThru -WindowStyle Hidden
    if ($SmokeProcess.ExitCode -ne 0) { exit $SmokeProcess.ExitCode }

    $ReleaseZip = Join-Path $ProjectRoot "dist\ChangeLinkTool_0.2.0_windows_x64.zip"
    Compress-Archive -LiteralPath (Join-Path $ProjectRoot "dist\ChangeLinkTool") -DestinationPath $ReleaseZip -Force
    Get-FileHash -LiteralPath $ReleaseZip -Algorithm SHA256
}
finally {
    Pop-Location
}
