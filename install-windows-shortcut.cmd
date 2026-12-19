@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install-windows-shortcut.ps1"
if errorlevel 1 (
  echo.
  echo 安装快捷方式没有完成，请查看上面的错误。
  pause
  exit /b 1
)
