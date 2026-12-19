[CmdletBinding()]
param([switch]$Remove)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\BookgetPYPlus'
$desktop = [Environment]::GetFolderPath('Desktop')
$startPrograms = [Environment]::GetFolderPath('Programs')
$links = @(
    (Join-Path $desktop 'Bookget PY+.lnk'),
    (Join-Path $startPrograms 'Bookget PY+.lnk')
)

if ($Remove) {
    foreach ($link in $links) {
        if (Test-Path -LiteralPath $link) {
            Remove-Item -LiteralPath $link -Force
            Write-Host "已移除快捷方式: $link"
        }
    }
    if (Test-Path -LiteralPath $installDir) {
        Remove-Item -LiteralPath $installDir -Recurse -Force
        Write-Host "已移除本地程序副本: $installDir"
    }
    exit 0
}

$dist = Join-Path $repo 'dist'
$files = @{
    'bookget-ui.exe' = 'bookget-ui.exe'
    'bookget-cli.exe' = 'bookget.exe'
}
foreach ($name in $files.Keys) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $name))) {
        throw "缺少成品文件: $(Join-Path $dist $name)"
    }
}
$icon = Join-Path $repo 'assets\bookget-pyplus.ico'
if (-not (Test-Path -LiteralPath $icon)) {
    throw "缺少图标文件: $icon"
}

$running = Get-Process -Name 'bookget-ui' -ErrorAction SilentlyContinue | Where-Object {
    $_.Path -and ([IO.Path]::GetFullPath($_.Path) -ieq [IO.Path]::GetFullPath((Join-Path $installDir 'bookget-ui.exe')))
}
if ($running) {
    throw 'Bookget PY+ 界面正在运行。请先在界面左侧底部点“退出界面服务”，再重新运行安装脚本。'
}

New-Item -ItemType Directory -Force -Path $installDir | Out-Null
foreach ($name in $files.Keys) {
    Copy-Item -LiteralPath (Join-Path $dist $name) -Destination (Join-Path $installDir $files[$name]) -Force
}
Copy-Item -LiteralPath $icon -Destination (Join-Path $installDir 'bookget-pyplus.ico') -Force

$shell = New-Object -ComObject WScript.Shell
foreach ($link in $links) {
    $parent = Split-Path -Parent $link
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = Join-Path $installDir 'bookget-ui.exe'
    $shortcut.WorkingDirectory = $installDir
    $shortcut.IconLocation = (Join-Path $installDir 'bookget-pyplus.ico') + ',0'
    $shortcut.Description = 'Bookget PY+ 古籍数字资源下载图形界面'
    $shortcut.WindowStyle = 1
    $shortcut.Save()
}

Write-Host ''
Write-Host 'Bookget PY+ 已安装。' -ForegroundColor Green
Write-Host '双击桌面上的「Bookget PY+」即可打开图形界面。'
Write-Host '需要任务栏入口时，右键该快捷方式选择“固定到任务栏”。'
Write-Host "程序副本: $installDir"
