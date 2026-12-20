# Bookget Python版+ v0.5.12

把 Go版+ 的 Windows 文件夹置前逻辑移植到 Python版+：

- “我的书库”里点击文件夹或“当前书库/打开下载目录”时，调用 `os.startfile(folder)` 后短暂轮询资源管理器窗口：
  - 仅匹配可见的 `CabinetWClass` / `ExploreWClass` 窗口；
  - 标题等于文件夹名，或以 `<文件夹名> - ` 开头（兼容中文/英文 File Explorer 标题）；
  - 用 `AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow` 把它置前，并在最小化时 `SW_RESTORE`。
- 因此前台会直接切换到对应的文件资源管理器，而不再只在任务栏闪烁。
- 单文件卡片保持上一版要求：整卡点击直接用系统默认应用打开（PDF 用默认 PDF 阅读器），不改为旧的“在目录中显示”。
- 顺带把错误文案改成“无效的文件或文件夹名”“这个文件或文件夹不存在，可能已被移动”。

## 验证

- 新增 `_explorer_title_matches` 的中文/英文窗口标题匹配测试；打开目标测试确认文件不触发窗口轮询、文件夹与根目录触发。
- Windows 全量测试 **861 passed, 1 skipped**；Ubuntu WSL **860 passed, 2 skipped**；ruff 通过；前端 `tsc --noEmit`、Vite 构建通过。
- Windows 真机实调用临时文件夹：调用后 `GetForegroundWindow()` 的窗口类为 `CabinetWClass`、标题为 `置前验收 - 文件资源管理器`，确认已直接切到前台（不是只闪任务栏）。
- Windows 安装版构建后实际升级并复验。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
