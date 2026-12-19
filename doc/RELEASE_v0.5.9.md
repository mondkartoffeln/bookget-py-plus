# Bookget Python版+ v0.5.9

按用户反馈收缩新下载页，并分开“书名”和“文件夹名”：

- 删除书目卡下方的**逐节点下载（高级）面板**（进度百分比、并行数、下载选中/全部下载/删除、卷册树、状态胶囊），界面不再出现红框区域。底层的发现、逐节点下载/删除 API 仍保留以兼容旧调用，但图形版不再展示。
- **下载任务**面板移到识别结果与“一步生成归档 PDF”卡片的下面；操作顺序变为：粘贴地址 → 识别 → 查看书目和保存目录 → 一键下载/生成 PDF → 查看任务进度。
- 在“书名（可选）”旁边新增**“文件夹名（可选）”**，使用 Go版+ 同款 `.name-field` 输入框（同样的图标、尺寸、圆角、字体和位置样式）。
  - “书名（可选）”：自定义显示书名，作为 PDF 文件名中段的首选；识别后任务/书目卡显示该书名。
  - “文件夹名（可选）”：自定义这本书的实际目录名；留空时用书名，再留空用原始题名。
- PDF 命名保持 `年份.书名或文件夹名.主标题.pdf`；例如只填“书名=阿方索天体运动表”时仍为 `1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf`。

## 验证

- 前端 `tsc --noEmit`、Vite 构建通过。
- 新增/更新测试：独立书名与文件夹名分别生效、PDF 文件名优先使用自定义书名、书名默认影响文件夹、书库与一键 PDF 集成测试保持通过。
- Windows 全量测试 **859 passed, 1 skipped**；Ubuntu WSL **858 passed, 2 skipped**；ruff 通过。
- 无头 Chrome：两个 `.name-field` 输入框均存在且样式一致（高度 37px、圆角 10px、同底色/字号）；识别后 `.bdm-manifest-container` 和树节点数量为 0，旧“下载选中/全部下载/删除”不再出现；任务区位于书目卡底部之下（`taskAfterManifest=true`），一键下载进行中的任务卡正常出现，无 JS 错误。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
