param(
    [switch]$ListAudioDevices,
    [string]$WindowTitle = "",
    [string]$AudioDevice = "",
    [string]$OutputName = "",
    [int]$MaxDurationSeconds = 180,
    [string]$TrimInput = "",
    [string]$TrimStart = "00:00:00",
    [int]$TrimDuration = 175
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RecDir = Join-Path $RepoRoot ".local\demo\recordings"
New-Item -ItemType Directory -Force -Path $RecDir | Out-Null

if ($MaxDurationSeconds -gt 180) {
    throw "Thời lượng video demo không được vượt quá 180 giây (3 phút)."
}

if ($ListAudioDevices) {
    ffmpeg -hide_banner -list_devices true -f dshow -i dummy 2>&1 | Select-String -Pattern "audio|Alternative"
    exit 0
}

function Test-VideoDuration {
    param([string]$FilePath)
    $durRaw = ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $FilePath
    $dur = [double]::Parse($durRaw.Trim(), [System.Globalization.CultureInfo]::InvariantCulture)
    Write-Output ("Kiểm tra ffprobe: {0} | thời lượng = {1:N2}s" -f $FilePath, $dur)
    if ($dur -gt 180.0) {
        Write-Warning "Video vượt quá 180 giây! Hãy cắt ngắn bằng -TrimInput / -TrimDuration."
        exit 1
    }
    Write-Output "ĐẠT giới hạn thời lượng <= 180 giây."
}

if ($TrimInput) {
    if (-not (Test-Path $TrimInput)) {
        throw "Không tìm thấy file cần cắt: $TrimInput"
    }
    if ($TrimDuration -gt 180) {
        throw "TrimDuration phải <= 180 giây."
    }
    $stamp = Get-Date -Format "yyyyMMddTHHmmss"
    $outFile = if ($OutputName) { Join-Path $RecDir $OutputName } else { Join-Path $RecDir "techcare-trimmed-$stamp.mp4" }
    ffmpeg -y -hide_banner -ss $TrimStart -i $TrimInput -t $TrimDuration -c:v libx264 -pix_fmt yuv420p -movflags +faststart -c:a aac $outFile
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Test-VideoDuration -FilePath $outFile
    exit 0
}

$stamp = Get-Date -Format "yyyyMMddTHHmmss"
$outFile = if ($OutputName) { Join-Path $RecDir $OutputName } else { Join-Path $RecDir "techcare-live-$stamp.mp4" }
$inputSource = if ($WindowTitle) { "title=$WindowTitle" } else { "desktop" }

$ffArgs = @("-y", "-hide_banner", "-f", "gdigrab", "-framerate", "30", "-i", $inputSource)
if ($AudioDevice) {
    $ffArgs += @("-f", "dshow", "-i", "audio=$AudioDevice")
}
$ffArgs += @("-t", "$MaxDurationSeconds", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart")
if ($AudioDevice) {
    $ffArgs += @("-c:a", "aac", "-b:a", "128k")
}
$ffArgs += $outFile

Write-Output "Bắt đầu quay vào: $outFile (giới hạn ${MaxDurationSeconds}s; nhấn 'q' trong cửa sổ này để dừng sớm)."
& ffmpeg @ffArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Test-VideoDuration -FilePath $outFile
