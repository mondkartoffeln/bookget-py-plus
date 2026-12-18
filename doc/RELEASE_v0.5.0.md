# Bookget Python版+ v0.5.0

基于 `open-guji/bookget-py` 固定提交 `6459c34` 的独立分支。本版聚焦 e-rara：
馆藏页 / IIIF 清单 → 原尺寸 JPEG → 自动卷级目录 → 可选章级 TSV → 无损归档 PDF。

## 主要变化

- 新增 e-rara 薄适配器：`/{set}/id/{VLID}`、`/id/{VLID}`、`/content/titleinfo/{VLID}`、
  IIIF `/i3f/v20/.../manifest(.json)`；德语元数据映射并保留完整 raw manifest。
- 新增通用 IIIF 结构解析：Presentation v2/v3，Canvas 用 1 起始序号锚定；去掉整书
  容器空壳；坏引用、循环、重复引用、空壳、空标题都记录进 `structure.json`；没有
  结构时逐页回退，不造章。
- 新增 `bookget outline <书目录> [--tsv]` 和四列目录 TSV（`id parent title start_canvas`）；
  严格校验重复/缺父/循环/未知标签/越界，失败报行号。
- PDF 支持任意深度书签与真实 Canvas 页标签；`--outline-tsv` 可同时用于
  `download --pdf` 和 `pdf` 命令。生成先写 `*.building`，验证通过才替换正式文件。
- PyMuPDF 验证新增：书签层级/文字/目标页、页面标签、PDF 标题，仍然逐页核对图像
  字节完全一致；修复 Windows 校验后临时文件被占用的问题。
- e-rara 每页写 `.part`，完整 JPEG 解码或 SOI/SOF/SOS/EOI 结构检查通过才改正式名；
  已有大而损坏的图会重新下载，不再只看文件大小。
- 打包后的 Windows 与 Ubuntu CLI 均包含新模块和新命令。

## 验证摘要

- Windows：`823 passed, 1 skipped`；ruff 通过。
- Ubuntu WSL：`822 passed, 2 skipped`（平台差异）；ruff 通过。
- 用《天球运行论》真实 408 张原图和 131 章映射重建 408 页 PDF：
  - 自动目录 13 项，与金样叶子起点逐项一致；
  - 章级目录共 144 个节点（13 个卷/前导 + 131 章），六个 `Liber` 下
    14 / 14 / 26 / 32 / 36 / 9；
  - `卷一 第十章｜7v` → PDF 第 30 页、`卷五 第十四章｜154r` → 第 323 页，
    PyMuPDF 核对目标页图像与对应源 JPEG 字节一致。
- 打包后的 Windows EXE 与 Ubuntu ELF 均实测 `outline --tsv`、`pdf --outline-tsv`
  并经 PyMuPDF 验证通过；两者 selftest 均为 PASS。

## 已知边界

- `www.e-rara.ch/robots.txt` 当前对 `User-agent: *` 为 `Disallow: /`，本版没有
  自动爬取 e-rara 或 live 测试；只有本地假 IIIF 服务的离线端到端测试。
- `/content/zoom/...` 单页地址的整书关系解析尚未实现，会明确报错并提示改用
  馆藏页或 manifest URL。
- 本版只提供 Windows / Ubuntu 的命令行可执行文件，不包含上游 GUI。

## 校验

附件附带 `SHA256SUMS.txt`。详细规则、目录 TSV 教程和验证方法见
[`doc/PYTHON_PLUS.md`](PYTHON_PLUS.md)。
