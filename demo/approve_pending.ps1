param(
    [ValidateSet("mock", "real")]
    [string]$Mode = "mock",
    [string]$StateDir = ""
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

$ResolvedState = if ($StateDir) {
    if ([System.IO.Path]::IsPathRooted($StateDir)) { $StateDir } else { Join-Path $RepoRoot $StateDir }
} else {
    Join-Path $RepoRoot ".local\demo\rehearsal-$Mode"
}

$CapturePath = Join-Path $ResolvedState "capture.json"
if (-not (Test-Path $CapturePath)) {
    throw "Không tìm thấy $CapturePath. Hãy chạy .\demo\run_demo.ps1 -Mode $Mode trước."
}

$Capture = Get-Content -Raw -Encoding UTF8 $CapturePath | ConvertFrom-Json
$WorkflowId = $Capture.scenes.scene3.staff.workflow_id
if (-not $WorkflowId) {
    throw "capture.json không có workflow_id đang chờ duyệt."
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
# main.py staff only operates on the persisted SQLite DB & LangGraph checkpoint
# and never calls the LLM; using mock avoids requiring .env inside the isolated worktree.
$env:TECHCARE_MODE = "mock"
$env:TECHCARE_STATE_DIR = $ResolvedState
if ($Capture.fixture_dates -and $Capture.fixture_dates.data_dir_override) {
    $env:TECHCARE_DATA_DIR = $Capture.fixture_dates.data_dir_override
} else {
    Remove-Item Env:TECHCARE_DATA_DIR -ErrorAction SilentlyContinue
}

Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "  GIAO DIỆN DUYỆT NHÂN VIÊN THẬT (KHÔNG TỰ ĐỘNG / KHÔNG BYPASS)" -ForegroundColor Cyan
Write-Host "========================================================================" -ForegroundColor Cyan
Write-Host "Mode        : $Mode"
Write-Host "State dir   : $ResolvedState"
Write-Host "Workflow ID : $WorkflowId"
Write-Host "Hướng dẫn   : nhập lần lượt  approve  ->  STAFF001  ->  confirm" -ForegroundColor Yellow
Write-Host "              (hoặc nhập reject để từ chối / Enter để giữ pending)`n"

Set-Location $RepoRoot
& $PythonExe (Join-Path $RepoRoot "main.py") staff --workflow-id $WorkflowId
$StaffExit = $LASTEXITCODE

if ($StaffExit -ne 0) {
    Write-Host "`nNhân viên chưa hoàn tất phê duyệt (exit=$StaffExit). Workflow vẫn giữ nguyên trạng thái an toàn." -ForegroundColor Yellow
    exit $StaffExit
}

Write-Host "`nĐang đọc lại refund_ledger và audit.jsonl từ cùng DB đã lưu..." -ForegroundColor Green
& $PythonExe (Join-Path $PSScriptRoot "rehearse.py") --mode $Mode --phase collect-approved --state-dir $ResolvedState --output $CapturePath
exit $LASTEXITCODE
