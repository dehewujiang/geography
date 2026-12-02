<#
preflight.ps1 — 目标机体检（只读，不下载任何数据）

用法（在项目根目录）：
  powershell -ExecutionPolicy Bypass -File 引擎\preflight.ps1
  或指定 Blender：
  powershell -ExecutionPolicy Bypass -File 引擎\preflight.ps1 -Blender "D:\Program Files\Blender Foundation\Blender 4.2\blender.exe"

输出：evidence\trackA_preflight.json + 控制台摘要
#>
param(
    [string]$Blender = "",
    [string]$Out = "evidence\trackA_preflight.json"
)

$ErrorActionPreference = "Continue"
$result = [ordered]@{
    timestamp = (Get-Date).ToString("s")
    computer  = $env:COMPUTERNAME
    blender   = @{}
    gpu       = @()
    ffmpeg    = $null
    ffprobe   = $null
    disks     = @()
    fonts     = @{}
    qgis      = @{}
}

# ---- Blender ----
$candidates = @()
if ($Blender) { $candidates += $Blender }
$cmd = Get-Command blender -ErrorAction SilentlyContinue
if ($cmd) { $candidates += $cmd.Source }
$candidates += Get-ChildItem "C:\Program Files\Blender Foundation" -Filter "blender.exe" -Recurse -ErrorAction SilentlyContinue |
    ForEach-Object { $_.FullName }
$candidates += Get-ChildItem "D:\Program Files\Blender Foundation" -Filter "blender.exe" -Recurse -ErrorAction SilentlyContinue |
    ForEach-Object { $_.FullName }
$candidates = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
$blenderPath = $candidates | Select-Object -First 1
$result.blender["path"] = $blenderPath
if ($blenderPath) {
    $versionLines = & $blenderPath --version 2>&1 | Select-Object -First 2
    $result.blender["version"] = ($versionLines -join " | ")
    $expr = "import bpy; print('VERSION=' + bpy.app.version_string); print('ENGINES=' + ','.join([i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]))"
    $engineLines = & $blenderPath -b --factory-startup --python-expr $expr 2>&1
    $result.blender["python_expr"] = ($engineLines -join "`n")
} else {
    $result.blender["version"] = "NOT FOUND"
}

# ---- GPU ----
$result.gpu = Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue |
    Select-Object Name, DriverVersion, AdapterRAM

# ---- ffmpeg / ffprobe ----
$ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
if ($ffmpeg) {
    $result.ffmpeg = (& $ffmpeg.Source -version 2>&1 | Select-Object -First 1)
} else {
    $result.ffmpeg = "NOT FOUND"
}
$ffprobe = Get-Command ffprobe -ErrorAction SilentlyContinue
if ($ffprobe) {
    $result.ffprobe = (& $ffprobe.Source -version 2>&1 | Select-Object -First 1)
} else {
    $result.ffprobe = "NOT FOUND"
}

# ---- 磁盘 ----
$result.disks = Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue |
    Select-Object Name, Used, Free, Root

# ---- 字体 ----
$fontNames = @("msyh.ttc", "simhei.ttf", "SourceHanSansSC-Regular.otf", "NotoSansCJKsc-Regular.otf")
foreach ($font in $fontNames) {
    $result.fonts[$font] = Test-Path (Join-Path $env:WINDIR "Fonts\$font")
}

# ---- QGIS ----
$qgisCmd = Get-Command qgis -ErrorAction SilentlyContinue
$qgisDirs = @()
$qgisDirs += Get-ChildItem "C:\Program Files" -Filter "QGIS*" -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { $_.FullName }
$qgisDirs += Get-ChildItem "D:\Program Files" -Filter "QGIS*" -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { $_.FullName }
$result.qgis["command"] = if ($qgisCmd) { $qgisCmd.Source } else { $null }
$result.qgis["dirs"] = $qgisDirs

# ---- 落盘 ----
$parent = Split-Path -Parent $Out
if ($parent -and -not (Test-Path $parent)) {
    New-Item -ItemType Directory -Path $parent | Out-Null
}
$json = $result | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location).Path $Out),
    $json,
    (New-Object System.Text.UTF8Encoding($false))
)

Write-Host "preflight -> $Out"
Write-Host $json
