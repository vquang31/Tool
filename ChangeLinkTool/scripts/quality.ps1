param(
    [string]$PythonExecutable = ".venv\Scripts\python.exe"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $PythonExecutable)) {
    $PythonExecutable = "python"
}

& $PythonExecutable -m ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $PythonExecutable -m mypy
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $PythonExecutable -m pytest
exit $LASTEXITCODE

