# Bookget Python版+ v0.5.1

在 v0.5.0 上补齐目录解析汇总与可选的逐页书签，并把结构保存改为通用 IIIF 逻辑。

## 改动

- `structure.json` 增加 `summary` 计数：`retained`、`filtered`、`bad_refs`、
  `issues`。金样《天球运行论》为 `retained=13, filtered=1, bad_refs=0`。
- 语义目录默认只显示卷/章树；新增 `--page-bookmarks`（`download --pdf` 与
  `pdf` 均支持）可同时保留逐页书签，排在语义目录之后。没有结构时的自动
  逐页回退不受影响。
- 保存 `structure.json` 改为识别任意 IIIF raw manifest，不再用
  “站点名是 erara” 的分支；目录解析/写入核心保持通用。
- 新增离线测试：多层 Range、子范围共用 Canvas、循环 Range、包含汇总计数的
  TSV 往返、逐页书签开关。

## 验证

- Windows 全量测试：**826 passed, 1 skipped**；Ubuntu WSL：**825 passed, 2 skipped**；
  ruff 通过。金样 408 页回归与 13/131 节点计数仍以同一份 fixtures 验证。

## 下载

- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`

详细使用规则见 [`doc/PYTHON_PLUS.md`](PYTHON_PLUS.md)。
