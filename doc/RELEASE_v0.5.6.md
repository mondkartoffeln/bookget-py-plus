# Bookget Python版+ v0.5.6

小幅样式更新：

- 侧边栏的品牌书本图形也改为 GitLab 橙色系（`#FCA326 → #FC6D26 → #E24329`，奶白书本），与应用图标/favicon 统一。`bookget` 文字和 `PY+` 徽标保持不变。
- README 补充说明书目卡下方的“逐节点下载（高级）”面板：它用于手动选择卷册/节点下载原图或文字，以及删除本地已下载/已发现节点；它不是“一键下载并合成 PDF”。

没有功能行为变化。

## 验证

- 无头 Chrome 检查侧栏 `.brand-mark` 计算样式为 `#FCA326 → #FC6D26 → #E24329` 的 145° 渐变、书本颜色 `#FFF7ED`，`bookget` 文字和 `PY+` 徽标保持原样。
- 前端 `tsc --noEmit` 与 Vite 构建通过。Windows 安装版重建并实际升级安装，`/api/config` 读取到用户共享配置中的最新默认目录（`envOverride=false`）；已安装 UI 与 `dist/bookget-ui.exe` 哈希一致。
- 余下功能与 v0.5.5 相同：Windows 852 passed / 1 skipped、Ubuntu WSL 851 passed / 2 skipped 的测试基线不变。
