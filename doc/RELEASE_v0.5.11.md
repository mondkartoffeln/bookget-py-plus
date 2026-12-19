# Bookget Python版+ v0.5.11

书库卡片交互与类型图标：

- 书库卡片封面按类型显示图标，不再显示文件名首字：
  - 文件夹 → 文件夹图标；
  - PDF → 带折角和“PDF”字样的文件图标；
  - jpg/jpeg/png/gif/tif/tiff/webp → 图片图标；
  - 其他 → 通用文件图标。
- 文件卡片的整张卡片都可点击（包括封面、标题、空白区和底部入口），直接交给系统默认应用打开；PDF 走默认 PDF 阅读器。整卡同时支持键盘 Enter/Space 和 `aria-label`。
- 文件夹卡片仍整卡点击打开文件夹。点击中的卡片显示 `is-opening` 状态，避免重复触发。
- 书卡类型标签同步显示“文件夹 / PDF / 图片 / 文件”。

## 验证

- 前端 `tsc --noEmit`、Vite 生产构建通过。
- 无头浏览器检查：文件夹卡为大文件夹图标；PDF 卡为折角文档 + `PDF` 字样；JPG/WEBP 卡为图片图标；点击文件卡片的标题、封面、元数据区都发出了对应 `/api/library/open` 请求（`{"name":"阿方索书.pdf"}` / `{"name":"古籍书影.jpg"}`），点击文件夹卡片封面也发出文件夹请求，无 JS 错误。
- Windows 全量测试 **860 passed, 1 skipped**；Ubuntu WSL **859 passed, 2 skipped**；ruff 通过。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
