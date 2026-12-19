# Bookget Python版+ v0.5.2

补齐 e-rara `/content/zoom/{单页VLID}` 的离线关系解析。只使用用户提供的已保存
HTML/DOM 开发与测试，**没有访问真实站点**。

## 改动

- 新增 `bookget/adapters/iiif/erara_zoom.py`：用标准库 HTMLParser 读取隐藏
  `publicationID`（优先），找不到时使用唯一的 `/content/titleinfo/{VLID}`
  Title 标签链接；冲突、多个候选或没有关系时明确报错，不按页号猜整书。
- e-rara 的 zoom 入口先返回 `zoom:{单页ID}` 占位；通用 `ResourceManager` 增加
  可选异步 `resolve_book_id` 钩子，在创建任务和输出目录**之前**把整书 ID 解析
  出来。失败时不会产生以单页 ID 命名的半成品目录。
- 真实离线快照（`zoom-22444848.html` 与 `zoom-22444848-dom.html`）均解析到
  `publicationID=22444847`；现有 408 页 manifest 的第一个 canvas 恰为
  `.../i3f/v20/22444847/canvas/22444848`，仅作离线关系核对。
- 新测试覆盖真实 HTML/DOM、titleinfo 回退、冲突候选、无关系报错，以及本地
  假 IIIF 服务上的 zoom URL 全流程（先解析整书 ID，再下载、落盘、建目录）。

## 边界

- 本次只做离线解析与测试；用户明确说明材料交付不构成真实站点访问授权。
  没有对 e-rara 发请求，也没有改变 robots 判断。
- 真实站点上的 zoom 页面访问与 live 小样仍待另行授权。

## 验证

- Windows 全量测试：**841 passed, 1 skipped**；Ubuntu WSL：**840 passed, 2 skipped**；
  ruff 通过。
- 真实保存的原始 HTML 与渲染后 DOM 均解析到同一整书 ID；本地假 IIIF 服务上的
  zoom 入口测试验证了「先解析整书 ID，再创建任务/目录、下载与写目录」，没有
  生成以单页 ID 命名的目录。
- Windows 与 Ubuntu CLI 均重新打包并通过 selftest。

## 下载

- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`

详细规则见 [`doc/PYTHON_PLUS.md`](PYTHON_PLUS.md)。
