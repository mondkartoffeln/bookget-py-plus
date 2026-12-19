# Bookget Python版+ v0.5.7

图形版一键合并的 PDF，改用更适合拉丁古籍的书名命名：

`年份.文件夹名.主标题.pdf`

例如用户给出的这本实际生成：

`1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf`

## 规则

- 年份：`metadata.json` 的 `date_normalized`，缺失时从 `date` 取第一个四位公元年份（e-rara 的 Impressum 1483 已能识别）。
- 文件夹名：该书实际保存文件夹名（在“文件夹名（可选）”填写中文短名即进入这一段；不填则用书名清洗后的文件夹名）。
- 主标题：`metadata.json` 的原始 `title`，在第一个 `:`/`：` 前截出主标题，自动丢掉超长副标题；空白归一化。
- 去掉与文件夹名相同的标题段，避免 `中文短名.中文短名`；缺少年份时不产生多余的前导点。
- 总文件名（不含 `.pdf`）最多 180 个 UTF-8 字节；超长时在词边界截断并添加 `…`（先截掉的通常是拉丁副标题/长尾标题）。
- 非法 Windows 文件名字符替换为 `_`，结尾的点和空格去掉。
- 合并、无损校验、章级 TSV、书签和页标签逻辑不变。
- 高级覆盖：`GUJI_PDF_NAME_TEMPLATE` 环境变量可自定义输出样式，可用字段 `{year}`、`{name}`、`{title}`、`{full_title}`、`{id}`、`{site}`；默认 `{year}.{name}.{title}`。

## 验证

- 新测试直接使用阿方索完整 metadata 断言输出文件名正是用户给出的形式。
- 长标题测试确认截断在词边界、带省略号、≤180 UTF-8 字节。
- GUI 一键 PDF 的假 e-rara 集成测试断言 PDF 实际路径为 `1543.oneclick.Testbuch.pdf`（假书 title 的冒号副标题被去掉，年份从 Impressum 取得）。
- Windows 全量测试 **856 passed, 1 skipped**；Ubuntu WSL **855 passed, 2 skipped**；ruff 通过。

## 下载

- `BookgetPYPlus-Setup.exe`
- `bookget-ui-windows.exe`
- `bookget-cli-windows.exe`
- `bookget-cli-linux`
- `SHA256SUMS.txt`
