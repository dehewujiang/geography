<#
render_slice.ps1 — 目标机一键跑 Blender 10 秒试片

用法（项目根目录）：
  预览三帧：
    powershell -ExecutionPolicy Bypass -File 引擎\render_slice.ps1 -Blender "C:\...\blender.exe" -Out "D:\数字资产\粮库_军事密码\渲染产物\蒙古大迂回\11_终章_试片" -Frames "1,150,300" -Scale 0.5
  全量渲染：
    powershell -ExecutionPolicy Bypass -File 引擎\render_slice.ps1 -Blender "C:\...\blender.exe" -Out "D:\...\11_终章_试片" -Frames "" -Render -Scale 1.0
  真 DEM（先经用户批准并准备好高度图）：
    ... -Stage dem -Heightmap "D:\...\dem_16bit.png"

日志追加到 evidence\trackA_render.log。
#>
param(
    [Parameter(Mandatory = $true)][string]$Blender,
    [string]$Config = "引擎\shot_11.json",
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Frames = "1,150,300",
    [switch]$Render,
    [string]$Scale = "0.5",
    [ValidateSet("synthetic", "dem")][string]$Stage = "synthetic",
    [string]$Heightmap = ""
)

$ErrorActionPreference = "Stop"
$root = (Get-Location).Path
$sceneScript = Join-Path $root "引擎\build_scene.py"
$logDir = Join-Path $root "evidence"
if (-not (Test-Path $logDir)) {
    New-Item -ItemType Directory -Path $logDir | Out-Null
}
$log = Join-Path $logDir "trackA_render.log"

$blenderArgs = @(
    "-b", "-P", $sceneScript, "--",
    "--config", $Config,
    "--stage", $Stage,
    "--out", $Out,
    "--scale", $Scale
)
if ($Frames -ne "") {
    $blenderArgs += @("--frames", $Frames)
}
if ($Render) {
    $blenderArgs += "--render"
}
if ($Heightmap -ne "") {
    $blenderArgs += @("--heightmap", $Heightmap)
}

Write-Host "Blender: $Blender"
Write-Host "Args: $($blenderArgs -join ' ')"
& $Blender @blenderArgs 2>&1 | Tee-Object -FilePath $log -Append
$code = $LASTEXITCODE
Write-Host "Blender exit code: $code"
exit $code
