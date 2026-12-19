# Python版+：e-rara 到带目录的无损 PDF

Python版+ 是 `open-guji/bookget-py` 的一个独立分支，固定在上游提交
`6459c34553aba48e11bcea0fc03e2812f8ab12c1`。它不承担 Go版+ 的多站点
下载功能，也不修改 Go 仓库。

这一版把 e-rara 的 IIIF 清单变成可离线重建的本地书：

```
馆藏页 / 单书 ID / manifest URL
  → 官方 IIIF manifest（原样保存 raw.erara.json）
  → 规范书页与原尺寸 JPEG（.part 校验后才改最终 .jpg）
  → 自动目录 structure.json
  → 可选人工章级 TSV
  → 无损 PDF（JPEG 原字节嵌入 + 任意深度书签 + Canvas 页标签）
```

不做 OCR，不改写原图，不生成仿排版的目录页，也不凭书名或文件名编造章节。

## 安装与运行

### 开发环境（Windows PowerShell）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,pdf]"
.\.venv\Scripts\python.exe -m bookget --help
```

Linux 把 `.venv\Scripts\python.exe` 换成 `.venv/bin/python` 即可。主下载依赖
只需要 `aiohttp`、`requests`、`opencc`；做 PDF 组装与验证需要 `[pdf]` 里的
Pillow 和 PyMuPDF。没有 Pillow 时 JPEG 校验仍做 SOI/SOF/SOS/EOI 结构检查。

### 从馆藏页到归档 PDF

```powershell
bookget download "https://www.e-rara.ch/id/22444847" --output .\e-rara-22444847 --pdf
```

下载目录里会得到：

```
images/0001.jpg … 0408.jpg   原尺寸 JPEG，成功后才出现这个文件名
raw.erara.json               服务器清单原样
structure.json               自动目录（含 Canvas 标签与解析记录）
metadata.json                已识别的德语元数据
pdf/<书名>.pdf               只有当图像全部通过校验时才会生成
```

也支持直接给 `/i3f/v20/{VLID}/manifest` 或 `.json`，以及带查询参数的清单
URL；v2/v3 清单都可解析。现代馆藏页支持 `/{set}/id/{VLID}` 和 `/id/{VLID}`，
旧 titleinfo 页在数字整体书 ID 时可用。

`/content/zoom/{单页VLID}` 也可作为入口。适配器会先读取该 zoom 页，在其
HTML/DOM 的隐藏 `publicationID` 或 Title 标签的 `/content/titleinfo/{VLID}`
关系里解析整书 ID，然后在创建任务和输出目录前用它替换掉 `zoom:` 占位编号。
实测离线样本（单页 `22444848`）同时给出 `publicationID=22444847` 和
`titleinfo/22444847`，现有 manifest 的第一个 Canvas 也为
`/i3f/v20/22444847/canvas/22444848`。不按页号加减推算；页面没有关系、关系
冲突或只有一个无法确认的链接时，明确报错“未能确认整书”。

### 自动目录（完全离线）

```powershell
bookget outline .\e-rara-22444847
bookget outline .\e-rara-22444847 --tsv > 目录.tsv
```

IIIF Presentation 2/3 的 `structures` / Range 共用一套内部 `OutlineNode`。
目录锚点是 **1 开始的 Canvas 序号**，不是 PDF 页码。规则：

- 取每个 Range 自己与子 Range 的最早 Canvas；
- `viewingHint=top`、与书名同名、包住全书且无直接页的单一容器，或包住全书
  且没有直接页的常见目录封装（如 Table of Contents）只作为容器，不输出为
  一级目录。判断同时看覆盖范围与层级，不只是看“Table of Contents”这个词；
- 坏引用、重复引用、循环、空标题、空壳节点写入 `structure.json` 的
  `issues`，不崩溃，也不编造章节；
- `structure.json.summary` 记录 `retained`（保留节点）、`filtered`（作为整书
  容器展开掉的空壳）、`bad_refs`（坏引用/循环/重复引用相关）和 `issues`
  总条数；金样《天球运行论》是 `retained=13, filtered=1, bad_refs=0`；
- 完全没有有效结构时退回“每个 Canvas 一条逐页书签”，`structure.json` 的
  `source` 为 `page`。

## 章级目录：可检查的四列 TSV

```powershell
bookget outline .\e-rara-22444847 --tsv > 目录.tsv
# 人工在表格里补章级行（保持表头 id parent title start_canvas）
bookget pdf .\e-rara-22444847 --outline-tsv 目录.tsv
```

`id` 是稳定节点 ID，`parent` 指向父节点（顶级留空），`title` 是书签文字，
`start_canvas` 是起始 Canvas。导出自带目录时，`id` 取自 manifest 的 Range
标识。`start_canvas` 优先写清单中的叶标签（如 `1r`）；同书内标签重复时
必须写 `canvas:12`（从 1 开始）。**不要写 PDF 页码**：以后前面多一页，页码
会全变；锚在 Canvas 上，最后组 PDF 时才换算。

TSV 会严格校验：表头正好四列、重名 ID、空标题、父节点不存在、父子循环、
空指针或找不到的 Canvas、重复标签未消歧，都报出具体行号并拒绝出 PDF。
同一文件重复导出结果一致。导出的自动 13 项目录再读回仍得到同样的标题、
ID 与 Canvas 起点。

`download --pdf --outline-tsv 目录.tsv` 与先 download、再 `pdf --outline-tsv`
走同一条 PDF 路径。

有语义目录时默认不显示逐页条目，避免每页一条淹没卷章树。需要时加
`--page-bookmarks`（`download --pdf` 和 `pdf` 都支持），逐页条目会排在
语义目录之后。没有语义结构时仍自动逐页回退，不受这个开关影响。

## 原图可靠性与 PDF 验证

- 每页先写同目录的 `.part`，JPEG 通过结构检查（Pillow 已安装时再完整解码）
  后才 `replace` 为最终 `0001.jpg`。
- 失败不会把半张图当完成。重跑时校验已有最终图：大而损坏的文件也会重下。
- 生成 PDF 时每次先写 `*.building` 临时文件；验证通过才 `os.replace` 到
  最终路径，失败不覆盖旧成品。
- 原生 PDF 写入器不重编码 JPEG。书签支持至少三层嵌套，`/Count` 统计所有
  后代节点；页标签来自真实 Canvas 标签。
- PyMuPDF 验证：总页数、图像数、图像顺序和逐字节一致、无空白坏页、PDF
  标题、页标签、书签层级/文字/目标页。书签目标不仅数条数，还核对它确实
  指向对应页。

## 金样回归

离线夹具在 `tests/fixtures/erara_copernicus_*`（来自现有《天球运行论》金样，
不包含 408 张大图）：

- 408 个 Canvas，自动目录 **13 项**，起点与金样
  `Vorderdeckel=1 … Liber primus=17 … [Impressum.]=407` 逐项一致；
- 章级 TSV 是 13 个自动节点 + 131 个章级节点，六个 `Liber` 卷下分别
  14 / 14 / 26 / 32 / 36 / 9 条；
- 用真实 408 张原图重建 408 页 PDF 时，131 章映射中的
  **卷一第十章 → PDF 第 30 页**、**卷五第十四章 → PDF 第 323 页**仍成立。
  每个锚点页的图像字节与 `images/0030.jpg`、`images/0323.jpg` 一致；
- 自动目录没有 `structures` 时逐页回退，不造章。

## 已知边界与站点访问

- `https://www.e-rara.ch/robots.txt` 当前为 `User-agent: * / Disallow: /`
  （只对部分搜索抓取器单独放行）。因此本轮只做本地假 IIIF 服务的离线测试，
  没有自动爬取 e-rara，也不保证真实站点的当前入口/许可。
- 单页 `/content/zoom/...` 的关系解析对**本地保存的 HTML/DOM** 已实现并测试
  （`tests/test_erara_zoom.py`，夹具来自 `zoom-22444848.html` 和
  `zoom-22444848-dom.html`）。未来让 live 请求这个页面仍需另行明确授权；
  本次材料只作离线开发，不构成真实站点访问许可。HTML 没有关系时绝不猜编号。
- e-rara 元数据覆盖 Titel、Autor/Beteiligte、Impressum、Umfang、
  Besitzende Institution、DOI、Online seit、Sprache、Rechte 等德语字段；
  未知字段原样保留在 raw manifest，并在 notes 保留 `label: value`。
- 这一模块是 CLI 工作流；上游的图形界面不在 Python版+ 这一版范围内。

## 离线测试

```powershell
.\.venv\Scripts\ruff.exe check bookget tests/test_outline.py tests/test_pdf_outline.py tests/test_erara.py
.\.venv\Scripts\python.exe -m pytest -q
```

全部测试默认 `-m 'not live'`，不访问 e-rara。`tests/test_erara.py` 用本地
aiohttp 假 IIIF 服务跑完整下载、raw/structure 落盘、原图 URL、损坏图重下和
坏 JPEG 不落正式文件；其中 zoom 入口测试也由本地假服务提供保存的 HTML。
`tests/test_erara_zoom.py` 直接读取真实保存的原始 HTML 与渲染后 DOM，核对
`publicationID`/titleinfo 关系、冲突时不猜、以及与 408 页 manifest 第一个
Canvas 的对应关系。
