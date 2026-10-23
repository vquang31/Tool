param(
    [string]$Executable = "dist\ChangeLinkTool\ChangeLinkTool.exe"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $Executable)) {
    throw "Executable not found: $Executable"
}

$env:QT_QPA_PLATFORM = "offscreen"
$SmokeProcess = Start-Process -FilePath $Executable -ArgumentList "--smoke-test" -Wait -PassThru -WindowStyle Hidden
exit $SmokeProcess.ExitCode
