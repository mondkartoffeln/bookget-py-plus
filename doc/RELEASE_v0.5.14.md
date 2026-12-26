# Bookget Python版+ v0.5.14

修复在 PDF-only 站点点“一键下载并合成 PDF”必然失败并报
`no image files in ...\images` 的问题（实测链接为 `read.nlc.cn` 读者云门户）。

## 原因

- 读者云适配器声明 `supports_images=False, supports_pdf=True`，`get_image_list()` 返回的是一个 `ResourceType.PDF` 占位资源；真正的整本 PDF 要由该适配器的 `download_node()` 用短期 token 下载。
- 旧的一键归档不管站点能力，一律调用按图片设计的 `ResourceManager.download`，把 PDF 占位资源交给图片下载器，`images/` 里没有可合成 JPG/PNG；随后 `build_book_pdf` 正确报错 `no image files in ...\images`。任务卡上的 100% 只是那个占位资源处理完了，并不是真的下载到 PDF。
- 同时界面把来源能力标签写死为“图片”，对 PDF-only 站点显示错误。

## 修复

- TaskManager 在 `build_pdf` 分支先判断适配器能力：PDF-only（`supports_pdf` 且不支持图片）不再走 `ResourceManager.download` / `build_book_pdf`，改走已有的增量节点下载路径，由 `nlc_read.download_node()`（以及 `utokyo_shanben` 等同类适配器）下载原站整本 PDF。
- `DownloadDashboard` 按 `siteInfo` 显示 `图片 / PDF / 文字` 真实标签，不再无条件显示“图片”。
- 对 PDF-only 站点，一键区域标题改为“下载原站 PDF”，按钮改为“一键下载原站 PDF”，说明不会重编码，并隐藏不适用的章级 TSV 选择；图片型站点的原“一键下载并合成 PDF”流程保持不变。
- 修复会保留用户已有的书库目录和失败任务记录，不需要重下已有文件。

## 验证

- 用截图中的 NLC 读者云 URL 断言 `_is_pdf_only_site()` 为真；PDF-only 任务测试确认只调用 `download_incremental`、不调用图片下载/合成；原有 e-rara 一键合成 PDF 测试继续通过。
- 前端源码断言真实能力标签和 PDF-only 文案；`tsc --noEmit`、Vite 构建通过。
- Windows 全量测试 **864 passed, 1 skipped**；Ubuntu WSL **863 passed, 2 skipped**；ruff 通过。
- 安装版 v0.5.14 的 `/api/sites/check` 对截图 URL 返回 `nlc_read`、`supports_images=false`、`supports_pdf=true`；安装的 UI/CLI 与构建产物 SHA-256 一致，`/api/config` 返回 `version 0.5.14`。

## 使用说明

- 该链接现在识别后会显示“PDF”能力标签和“一键下载原站 PDF”按钮；点击走原站 PDF 下载，不再尝试合成 `images/`。
- 如需重试截图里已经失败的任务，升级后重新识别同一地址，再点新的“一键下载原站 PDF”按钮。
- 这是原站 PDF 下载，不会生成/改写书签、页标签，也不接受章级 TSV。
