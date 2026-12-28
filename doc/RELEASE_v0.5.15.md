# Bookget Python版+ v0.5.15

修复 KU-ORCAS（関西大学）直接贴 IIIF 清单地址时，识别报 HTTP 500：

`KU-ORCAS 地址里取不到条目 id: https://www.iiif.ku-orcas.kansai-u.ac.jp/iiif/hakuen_bunko/002434709/manifest.json`

## 原因

- KU-ORCAS 适配器按域名接管站点内所有 URL，优先级高于通用 IIIF；但它的 `extract_book_id` 只匹配旧的 `/books/{id}` 与 `/iiif/books/{id}/manifest.json`。
- 泊園文庫的实际清单路径是 `/iiif/hakuen_bunko/{id}/manifest.json`（中间多了馆藏段），于是一张有效清单被专属适配器接管后，取不出条目号而报 HTTP 500。
- 这条书目也不能继续用旧的 `/iiif/books/{id}/manifest.json` 去拼：实测返回 404。必须保留用户给的真实清单 URL。

## 修复

- `KansaiOrcasAdapter` 支持任意 `/iiif/<馆藏>/<id>/manifest.json` 形式，取 `manifest` 前一段为条目号（如 `hakuen_bunko/002434709` → `002434709`）。
- 记录并复用用户实际提供的清单 URL（`get_manifest_url` 优先返回它），不再用旧模板重建；同时支持 URL 查询串里的 `manifest=`。
- `extract_book_id` 的报错提示补充了新的清单地址形式。
- 仍保留旧的 `/books/{id}`、`/iiif/books/{id}/manifest.json` 路径。

## 验证

- 新增 KU-ORCAS 清单路径、真实 URL 复用、viewer 查询串测试；`tests/test_kansai_orcas.py` 全通过。
- 用截图中的 URL 实取 metadata：`source_id=002434709`、标题《御纂周易折中》、清单 URL 保持原样。
- 同一 URL 实取图片列表 87 页；用项目 ImageDownloader 下载第一页成功，落盘 215,303 字节；TaskManager.discover 成功写出 manifest.json / metadata.json。
- 用真实 URL 跑完整“识别 → 一键下载并合成 PDF”：任务 `completed`，87 张图片全部落盘，生成 `御纂周易折中.pdf`（31,201,899 字节）；测试目录随后清理。
- 注意：截图里的任务卡《永樂大典 卷665-666》0%“已取消”是旧任务；这条 URL 的清单 label 实际是《御纂周易折中》。要下《永樂大典》需要对应的清单地址。
- Windows 全量测试 **866 passed, 1 skipped**；Ubuntu WSL **865 passed, 2 skipped**；ruff、`tsc --noEmit`、Vite 构建通过。
- 已安装 v0.5.15，UI/CLI 哈希与构建产物一致；`/api/config` 返回 `version 0.5.15`。通过**已安装服务**的 `/api/discover` 提交截图 URL 得到 200，返回 `book_id=002434709`、标题《御纂周易折中》（用临时目录，验收后已删）。
