param(
    [ValidateSet("mock", "real")]
    [string]$Mode = "mock",
    [ValidateSet("capture-pending", "collect-approved")]
    [string]$Phase = "capture-pending",
    [ValidateSet("auto", "official", "demo-fresh")]
    [string]$FixtureDates = "auto",
    [double]$PauseSeconds = 0.0,
    [switch]$InteractiveStaff,
    [switch]$ClearScreen
)

$ErrorActionPreference = "Stop"
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = $env:TECHCARE_PYTHON
if (-not $PythonExe) {
    $LocalVenv = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    $SiblingVenv = Join-Path (Split-Path $RepoRoot -Parent) "techcare-agent\.venv\Scripts\python.exe"
    if (Test-Path $LocalVenv) {
        $PythonExe = $LocalVenv
    } elseif (Test-Path $SiblingVenv) {
        $PythonExe = $SiblingVenv
    } else {
        throw "Không tìm thấy .venv\Scripts\python.exe. Đặt biến môi trường TECHCARE_PYTHON."
    }
}

if ($ClearScreen) {
    Clear-Host
}

$PyArgs = @(
    (Join-Path $PSScriptRoot "rehearse.py"),
    "--mode", $Mode,
    "--phase", $Phase,
    "--fixture-dates", $FixtureDates,
    "--pause", "$PauseSeconds"
)
if ($InteractiveStaff) {
    $PyArgs += "--interactive-staff"
}

Set-Location $RepoRoot
& $PythonExe @PyArgs
exit $LASTEXITCODE
