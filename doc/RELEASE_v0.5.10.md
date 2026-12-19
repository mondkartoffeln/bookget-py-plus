# Bookget Python版+ v0.5.10

书库文件打开方式修正：

- 点击“我的书库”中的单个文件（PDF、图片等）时，直接用系统默认关联程序打开。PDF 会用默认 PDF 阅读器打开，不再打开所在文件夹。
- 点击“我的书库”中的文件夹仍用系统文件管理器打开；点击“打开下载目录”仍打开书库根目录。
- 书卡文件入口文字由“在目录中显示”改为“用默认应用打开”。
- Windows 使用 `os.startfile`；Linux 使用 `xdg-open`；macOS 使用 `open`，都直接传目标文件给默认程序。

验证：
- 新增单测断言文件/文件夹/根目录三种打开目标传给系统启动器；接口回归通过。
- Windows 全量测试 **860 passed, 1 skipped**；Ubuntu WSL **859 passed, 2 skipped**；ruff 通过。新增单测覆盖文件/文件夹/根目录的打开目标；接口测试回归通过。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
