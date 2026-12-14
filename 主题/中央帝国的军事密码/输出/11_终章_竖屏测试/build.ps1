<#
build.ps1 — Track B：把既有 11 秒横屏样片做成 1080x1920 竖屏测试版

用法（在本目录或项目根目录）：
  powershell -ExecutionPolicy Bypass -File 输出\11_终章_竖屏测试\build.ps1
  或指定 ffmpeg：
  ... -Ffmpeg "D:\ffmpeg\bin\ffmpeg.exe"

输出：11_终章_竖屏_1080x1920.mp4 + 两版封面 PNG + build.log
注意：公开版字体必须是可商用字体（Source Han Sans SC / Noto Sans CJK SC）。
#>
param(
    [string]$Source = "D:\数字资产\粮库_军事密码\出厂样片\蒙古大迂回\11_终章.mp4",
    [string]$Ffmpeg = "ffmpeg",
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
if ($OutDir -eq "") {
    $OutDir = $PSScriptRoot
}
if (-not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir | Out-Null
}
if (-not (Test-Path $Source)) {
    throw "找不到源片：$Source"
}
$ffmpegCmd = Get-Command $Ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpegCmd) {
    throw "找不到 ffmpeg：$Ffmpeg。可改用剪映按同一版式手工排。"
}
$ffmpegPath = $ffmpegCmd.Source

$assPath = Join-Path $OutDir "sub.ass"
if (-not (Test-Path $assPath)) {
    throw "找不到字幕：$assPath"
}
$output = Join-Path $OutDir "11_终章_竖屏_1080x1920.mp4"
$log = Join-Path $OutDir "build.log"

# 字体检查：只警告，不阻断（内部预览可以先跑）
$fontFiles = Get-ChildItem (Join-Path $env:WINDIR "Fonts") -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match "SourceHan|NotoSansCJK|NotoSansSC" }
if (-not $fontFiles) {
    Write-Warning "未发现思源/Noto 中文字体；公开前请安装可商用字体，否则字幕会回退到默认字体。"
}

$vf = "scale=1080:-2,pad=1080:1920:0:150:color=0x0E1116,ass=sub.ass"
$ffmpegArgs = @(
    "-y", "-i", $Source,
    "-vf", $vf,
    "-c:v", "libx264", "-crf", "18", "-preset", "slow",
    "-pix_fmt", "yuv420p", "-r", "30", "-t", "11", "-an",
    $output
)

Write-Host "ffmpeg: $ffmpegPath"
Write-Host "source: $Source"
Write-Host "output: $output"
Push-Location $OutDir
try {
    & $ffmpegPath @ffmpegArgs 2>&1 | Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) {
        throw "ffmpeg 合成失败，退出码 $LASTEXITCODE；见 $log"
    }

    # 两版封面：4.5s 近景、8.5s 拉起
    $coverFilter = "scale=1080:-2,pad=1080:1920:0:150:color=0x0E1116"
    & $ffmpegPath -y -ss 4.5 -i $Source -frames:v 1 -vf $coverFilter "封面_近景_4.5s.png" 2>&1 |
        Tee-Object -FilePath $log -Append
    & $ffmpegPath -y -ss 8.5 -i $Source -frames:v 1 -vf $coverFilter "封面_拉起_8.5s.png" 2>&1 |
        Tee-Object -FilePath $log -Append

    Write-Host "OK -> $output"
} finally {
    Pop-Location
}
