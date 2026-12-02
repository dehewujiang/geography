<#
benchmark.ps1 — 目标机渲染基准（只测速，不改参数）

用法（项目根目录）：
  powershell -ExecutionPolicy Bypass -File 引擎\benchmark.ps1 `
    -Blender "C:\...\blender.exe" `
    -Out "D:\数字资产\粮库_军事密码\渲染产物\蒙古大迂回\11_终章_试片\benchmark"

会跑：
  1. 草稿 1 帧（shot_11_draft.json，scale 0.5）
  2. 正式 1 帧（shot_11.json，scale 1.0）
  3. 正式 10 帧（跨全片取样）
  4. 草稿 300 帧（全量草稿）

输出：
  evidence\render_benchmark.json
  evidence\render_benchmark.log
#>
param(
    [Parameter(Mandatory = $true)][string]$Blender,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$DraftConfig = "引擎\shot_11_draft.json",
    [string]$FinalConfig = "引擎\shot_11.json"
)

$ErrorActionPreference = "Continue"
$root = (Get-Location).Path
$scene = Join-Path $root "引擎\build_scene.py"
$evidence = Join-Path $root "evidence"
if (-not (Test-Path $evidence)) {
    New-Item -ItemType Directory -Path $evidence | Out-Null
}
$log = Join-Path $evidence "render_benchmark.log"

function Invoke-Bench {
    param(
        [string]$Name,
        [string]$Config,
        [string]$Frames,
        [string]$Scale,
        [switch]$Render
    )

    $runOut = Join-Path $Out $Name
    $blenderArgs = @(
        "-b", "-P", $scene, "--",
        "--config", $Config,
        "--stage", "synthetic",
        "--out", $runOut,
        "--scale", $Scale
    )
    if ($Frames -ne "") {
        $blenderArgs += @("--frames", $Frames)
    }
    if ($Render) {
        $blenderArgs += "--render"
    }

    $frameCount = if ($Render) { 300 } else { ($Frames -split ",").Count }
    Write-Host "=== $Name : $frameCount frame(s), scale $Scale ==="
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    & $Blender @blenderArgs 2>&1 | Tee-Object -FilePath $log -Append | Out-Host
    $code = $LASTEXITCODE
    $sw.Stop()

    $seconds = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    $perFrame = [math]::Round($sw.Elapsed.TotalSeconds / [math]::Max($frameCount, 1), 3)
    Write-Host ("{0}: {1}s total, {2}s/frame, exit {3}" -f $Name, $seconds, $perFrame, $code)

    return [ordered]@{
        name              = $Name
        config            = $Config
        frames            = $frameCount
        scale             = [double]$Scale
        seconds           = $seconds
        seconds_per_frame = $perFrame
        exit_code         = $code
        command           = ($blenderArgs -join " ")
    }
}

$results = @()
$results += Invoke-Bench -Name "draft_1f" -Config $DraftConfig -Frames "1" -Scale "0.5"
$results += Invoke-Bench -Name "final_1f" -Config $FinalConfig -Frames "1" -Scale "1.0"
$results += Invoke-Bench -Name "final_10f" -Config $FinalConfig -Frames "1,30,60,90,120,150,180,210,240,300" -Scale "1.0"
$results += Invoke-Bench -Name "draft_300f" -Config $DraftConfig -Frames "" -Scale "0.5" -Render

$payload = [ordered]@{
    timestamp    = (Get-Date).ToString("s")
    computer     = $env:COMPUTERNAME
    blender      = $Blender
    draft_config = $DraftConfig
    final_config = $FinalConfig
    out          = $Out
    results      = $results
}

$outPath = Join-Path $evidence "render_benchmark.json"
$json = $payload | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($outPath, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Wrote $outPath"
$failed = $results | Where-Object { $_.Contains("exit_code") -and $_.exit_code -ne 0 }
if ($failed) { exit 1 }
