# Bookget Python版+ v0.5.3

补上 Windows 图形版：新版网页界面、桌面/开始菜单快捷方式、可固定到任务栏，双击直接打开默认浏览器。图形版仍然完全在本机运行。

## Windows 图形版

- 新增 `BookgetPYPlus-Setup.exe`：安装到 `%LOCALAPPDATA%\Programs\BookgetPYPlus`（当前用户，不需要管理员权限），创建桌面和开始菜单的 **Bookget PY+** 快捷方式。
- 双击快捷方式运行 `bookget-ui.exe`；首次启动本地服务（默认 `127.0.0.1:8765`）并用 Windows 默认浏览器打开。已在运行时不重复起进程，只重新打开网页。
- 右键快捷方式可“固定到任务栏”。Windows 不允许安装器代替用户静默固定，这一步保留给用户。
- 图形版默认保存目录为 `%USERPROFILE%\Downloads\bookget`，`GUJI_OUTPUT_DIR` 仍然优先；界面显示实际绝对路径，也可修改本次保存目录。
- 新增“退出界面服务”：`POST /api/shutdown`，1 秒左右停止服务并退出进程，不删除已下载文件，不再要用户到任务管理器结束进程。

## 新的网页界面

- 按 Go版+ 的暖白书库风格重做：左侧导航为「新下载」「搜索书目」，右侧是 URL 输入、站点识别、保存目录、书目树和下载任务卡。
- 全部改为中文用户用语；去掉了“Mock 模式 / 已连接 bookget server”这种开发态文案，保留“仅本机 / 本地服务已连接”。
- 新下载页：粘贴馆藏页、IIIF manifest 或 e-rara zoom 页 → 识别这本书 → 下载全部/所选卷册。任务卡在完成或失败后保留，不再刚完成就消失。
- 书籍识别树、下载/停止/删除、并发数、章节展开等原有能力保留；未改变 API 兼容接口。
- 页面标题改为 `bookget PY+ · 古籍数字资源下载`，应用图标与快捷方式使用书本图标。

## 顺带修正

- 所有 ResourceManager 入口（get_metadata、discover、expand、download、download_incremental）现在统一调用可选的异步 `resolve_book_id`。此前只有 `download` 解析 e-rara zoom，GUI 走的 `discover`/`download_incremental` 会拿到 `zoom:` 占位编号。
- `discover` 也会为 e-rara 保存 `raw.erara.json` 与 `structure.json`，图形界面发现过的书可直接再用 `bookget pdf` 做离线 PDF。
- 更新 `ui.spec` 的新目录隐藏导入、图标；新增 Windows 安装器、快捷方式脚本和使用说明。

## 边界

- 图形界面当前负责发现和分段下载；无损 PDF 合成、自动目录/TSV 仍由 CLI 提供。图形界面与新 PDF 能力不是替代关系。
- 本版 Windows 安装器未做商业代码签名，SmartScreen 可能提示未知发布者。

## 验证

- Windows 全量测试 **843 passed, 1 skipped**；Ubuntu WSL **842 passed, 2 skipped**；ruff 通过。
- 前端 `tsc --noEmit`、Vite 生产构建通过；无头 Chrome 检查标题为 `bookget PY+ · 古籍数字资源下载`，读到 46 个站点适配器，无 JS 页面错误。用本地 408 页 IIIF 清单验证了“识别这本书→书目卡片”→Mock 流程验证了进度从下载中更新到 **100% 已完成**，完成后任务卡仍保留。
- `python packaging/build.py cli/ui/setup` 生成 Windows CLI、`bookget-ui.exe` 和 `BookgetPYPlus-Setup.exe`；安装器内嵌的 UI 与当前 `dist/bookget-ui.exe` 哈希一致。
- 实际运行 `BookgetPYPlus-Setup.exe` 安装到 `%LOCALAPPDATA%\Programs\BookgetPYPlus`。桌面和开始菜单的 `Bookget PY+.lnk` 均存在；目标指向 `bookget-ui.exe`，工作目录和图标正确。
- 从桌面快捷方式启动后，默认 Chrome 的窗口标题变为 `bookget PY+ · 古籍数字资源下载 - Google Chrome`；本地服务 `/api/config` 返回默认保存目录 `C:\Users\renhua\Downloads\bookget`。
- 连点第二次快捷方式后进程未新增（原两个 PyInstaller 父子进程保持不变），仍只服务 8765。
- 点“退出界面服务”后 `/api/shutdown` 返回 200，端口约 1.5 秒关闭，Python UI 进程约 3 秒后全部退出。升级安装时安装器会先请求旧 UI 退出并等文件锁释放；曾在前一个构建上遇到端口关闭但进程尚未退完导致复制失败，已修复并用再次更新验证通过。
- Windows CLI selftest 与 Ubuntu CLI selftest 均通过。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
