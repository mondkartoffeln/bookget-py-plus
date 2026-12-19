# Bookget Python版+ v0.5.4

这版把图形版从“下载原图”补成一步归档，并补上默认保存位置设置、Python 配色图标和浏览器标签页图标。

## 图形版一步生成无损 PDF

- 识别书目后新增 **一键下载并合成 PDF**：使用与 `bookget download` 相同的可靠下载路径，下载全书原图并保存元数据/raw manifest/自动目录，然后调用无损 PDF builder。
- 默认使用 IIIF 自动目录（没有 structures 时自动逐页回退）；可以点“选择章级 TSV（可选）”上传四列 TSV，章级书签会叠加到自动目录之上，然后继续做页标签、图像字节和书签目标页验证。
- 任一张图片下载失败或 PDF 构建/验证失败时，任务返回失败，不会把半成品 PDF 当成功。章级 TSV 是人工资料，仍需要准备后才可在界面选择；自动目录本身无需输入。
- 可选 TSV 会在构建完成后清理临时文件。并发数/停止/删除等原有逐节点下载能力不受影响。

## 默认保存位置

- 左侧新增 **设置 → 默认保存位置**：输入绝对路径、点“保存默认位置”即可。路径会验证可写，写入 `%APPDATA%\bookget\config.json` 的 `storage.output_root`，下次启动仍然生效。
- `GUJI_OUTPUT_DIR` 环境变量仍具有最高优先级；设置该变量时设置页会锁定并提示。
- 新下载页的“保存到”只是本次任务覆盖，不会修改默认值。
- 从桌面快捷方式启动的 `bookget-ui.exe` 在未保存设置时仍默认使用 `%USERPROFILE%\Downloads\bookget`。

## 图标

- 桌面/开始菜单书图标和窗口图标改为 **Python 配色**：暖黄色圆角底 + 深蓝书本，和 Go版+ 的蓝底白书区分开。
- 浏览器标签页加入 favicon（PNG + ICO）；页面标题为 `bookget PY+ · 古籍数字资源下载`。

## 顺带修正

- 图形版默认保存路径设置加载改为读取用户配置；设置保存只改 `storage.output_root`，不会破坏配置文件中的其他键。

## 验证

- Windows 全量测试 **846 passed, 1 skipped**；Ubuntu WSL **845 passed, 2 skipped**；ruff 通过。覆盖设置接口持久化、拒绝相对路径、环境变量优先；GUI 一键下载 + 可选章级 TSV → PDF 的本地假 IIIF 端到端测试（断言章级书签目标和自动目录）。
- 前端 `tsc --noEmit` 与 Vite 生产构建通过。无头 Chrome 验证：设置页与“保存默认位置”按钮、TSV 文件选择（上传后显示文件名）、一键按钮、Mock 进度到 100%；favicon 有 PNG/ICO 链接，无 JS 错误。
- 实际从快捷方式启动 v0.5.4，`/api/config` 返回 `defaultOutputDir=C:\Users\renhua\Downloads\bookget`、`envOverride=false` 和配置路径。桌面图标/开始菜单/窗口图标使用新的 Python 黄蓝书本图标；侧边栏品牌图形也同步使用 Python 黄蓝配色。
- 实际再次运行 `BookgetPYPlus-Setup.exe` 从 v0.5.3 升级到 v0.5.4 成功；已安装 UI 与 `dist/bookget-ui.exe` 哈希一致，旧界面服务被安装器先关闭再替换。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
