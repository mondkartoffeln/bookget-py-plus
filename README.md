# Bookget

古籍数字资源下载与管理工具，支持从 47 个数字图书馆网站下载古籍图片和文字资源（包括 IIIF 2.x / 3.0 manifest）。全异步架构，插件式适配器设计。

> **Python版+**：本分支固定在上游提交 `6459c34`。新增 e-rara 薄适配器（含从保存 HTML/DOM 验证的 zoom 单页→整书关系解析）、IIIF 自动卷级目录、可编辑的四列章级 TSV，以及带 canvas 页标签/多层书签/逐字节验证的原子无损 PDF。用法、校验规则与已知边界见 [doc/PYTHON_PLUS.md](doc/PYTHON_PLUS.md)。

## 下载普通文件（djvu / pdf / 图片）：`bookget fetch`

```bash
# Commons 文件名（不调被限流的 API 用 --no-api）
bookget fetch --commons "CADAL08000471 全上古三代秦漢三國六朝文 全上古三代文：卷一至卷五.djvu" -o out
# 一份清单（txt/tsv/jsonl，jsonl 可带 sha1/size 校验）
bookget fetch --list files.jsonl -o out
# 本机被 429/403 拦时，自动改用 GitHub Actions 的出口下载（需 gh 已登录或 GITHUB_TOKEN）
bookget fetch --list files.jsonl -o out --via auto
```
限速、遵守 Retry-After、断点续传、校验、逐条报告（`fetch_report.jsonl`）都内置。

在 Claude 会话里使用时，给目标仓 `.claude/settings.json` 一次性加 `{"permissions":{"allow":["Bash(bookget fetch:*)","Bash(gh api:*)"]}}`，`--via auto` 就不再被权限拦；详见 CLAUDE.md「取文件被拦怎么办」。DjVu 转图需另装 `djvulibre-bin`（`ddjvu`）。

## 支持的网站

共 **47** 个站点适配器（其中多数走 IIIF），覆盖 71 个域名。下表各列取自适配器代码里的能力声明；新增适配器后请同步更新。

部分站点会拦截数据中心 IP 或需要登录，实测可用情况见 [.claude/todo.md](.claude/todo.md) 的「不可用站点总表」。

### 中国大陆

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 中华古籍智慧化服务平台 | `guji.nlc.cn` | ✓ |  | ✓ |  |
| 中國國家圖書館·讀者雲門戶 | `read.nlc.cn` |  | ✓ |  |  |
| 识典古籍 | `shidianguji.com` | ✓ |  | ✓ | ✓ |
| 中国哲学书电子化计划 (CText) | `ctext.org` | ✓ |  | ✓ | ✓ |

### 日本

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 国立国会図書館 (NDL) | `dl.ndl.go.jp` | ✓ |  |  |  |
| 京都大学贵重资料数字档案馆 (Kyoto RMDA) | `rmda.kulib.kyoto-u.ac.jp` | ✓ |  |  |  |
| 東京国立博物館 (TNM) | `webarchives.tnm.jp` | ✓ |  |  |  |
| 国書データベース (NIJL Kokusho) | `kokusho.nijl.ac.jp` | ✓ |  |  |  |
| 庆应义塾大学数字典藏 (Keio) | `dcollections.lib.keio.ac.jp` | ✓ |  |  |  |
| 东洋文库 (Toyo Bunko / NII-DSR) | `dsr.nii.ac.jp` | ✓ |  |  |  |
| e国宝 (e-Museum) | `emuseum.nich.go.jp` | ✓ |  |  |  |
| 国立歴史民俗博物館 (khirin-a) | `khirin-a.rekihaku.ac.jp` | ✓ |  |  |  |
| 龍谷大學圖書館 (Ryukoku) | `da.library.ryukoku.ac.jp` | ✓ |  |  |  |
| 東京大学東洋文化研究所 漢籍善本 (U-Tokyo) | `shanben.ioc.u-tokyo.ac.jp` |  | ✓ |  |  |
| 庆应义塾大学斯道文庫 漢籍 (Keio Shido) | `db2.sido.keio.ac.jp` | ✓ |  |  |  |
| 関西大学 KU-ORCAS (Kansai) | `iiif.ku-orcas.kansai-u.ac.jp` | ✓ |  |  |  |
| 米沢市立図書館 デジタルライブラリー (Yonezawa) | `library.yonezawa.yamagata.jp` | ✓ |  |  |  |
| 早稲田大学図書館 古典籍 (Waseda) | `wul.waseda.ac.jp` | ✓ | ✓ |  |  |
| 刈谷市中央図書館 古典籍データベース (Kariya) | `kotenseki.city.kariya.lg.jp` | ✓ |  |  |  |

### 港台

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 臺灣國家圖書館 (NCL Taiwan, rbook.ncl.edu.tw) | `rbook.ncl.edu.tw` | ✓ |  |  |  |
| 臺灣故宮博物院 Open Data (NPM Taipei) | `digitalarchive.npm.gov.tw` | ✓ | ✓ |  | ✓ |
| 漢籍全文資料庫 (Hanchi) | `hanchi.ihp.sinica.edu.tw` |  |  | ✓ |  |
| 臺灣華文電子書庫 | `taiwanebook.ncl.edu.tw` | ✓ | ✓ |  |  |
| 香港大学数字图书馆 (HKU) | `digitalrepository.lib.hku.hk` | ✓ |  |  |  |
| 香港科技大学图书馆 (HKUST)（⚠️ 站点已迁移，暂不可用） | `lbezone.hkust.edu.hk` | ✓ |  |  |  |

### 欧美图书馆

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 哈佛大学图书馆 (Harvard) | `curiosity.lib.harvard.edu` | ✓ |  |  |  |
| 普林斯顿大学图书馆 (Princeton) | `dpul.princeton.edu` | ✓ |  |  |  |
| 斯坦福大学图书馆 (Stanford) | `searchworks.stanford.edu` | ✓ |  |  |  |
| 柏克莱加州大学东亚图书馆 (Berkeley) | `digicoll.lib.berkeley.edu` | ✓ |  |  |  |
| 美国国会图书馆 (Library of Congress) | `loc.gov` | ✓ |  |  |  |
| 牛津大学博德利图书馆 (Bodleian) | `digital.bodleian.ox.ac.uk` | ✓ |  |  |  |
| 剑桥大学数字图书馆 (CUDL) | `cudl.lib.cam.ac.uk` | ✓ |  |  |  |
| 梵蒂冈宗座图书馆 (DigiVatlib) | `digi.vatlib.it` | ✓ |  |  |  |
| 大英图书馆 (British Library) | `iiif.bl.uk` `bl.digirati.io` | ✓ |  |  |  |
| 法国国家图书馆 (BnF Gallica) | `gallica.bnf.fr` | ✓ |  |  |  |
| 柏林国立图书馆 (Staatsbibliothek zu Berlin) | `digital.staatsbibliothek-berlin.de` | ✓ |  |  |  |
| 巴伐利亚州立图书馆 (BSB) | `digitale-sammlungen.de` | ✓ |  |  |  |
| 瑞士 e-rara | `e-rara.ch` | ✓ | ✓ |  |  |
| 奥地利国家图书馆 (ONB) | `viewer.onb.ac.at` | ✓ |  |  |  |
| 史密森尼学会 (Smithsonian) | `ids.si.edu` | ✓ |  |  |  |

### 国际项目

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 国际敦煌项目 (IDP) | `idp.bl.uk` `idp.bnf.fr` `idp.bbaw.de` `idp.nlc.cn` `idp.korea.ac.kr` `idp.afc.ryukoku.ac.jp` `idp.orientalstudies.ru` | ✓ |  |  |  |

### 俄罗斯

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 俄罗斯国立图书馆 (RSL) | `viewer.rsl.ru` | ✓ |  |  |  |

### 东南亚

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 喃遺産保存会 汉喃古籍 (Nom Foundation) | `lib.nomfoundation.org` | ✓ |  |  |  |

### 通用

| 网站 | 域名 | 图片 | PDF | 文字 | 搜索 |
|------|------|:----:|:---:|:----:|:----:|
| 维基共享资源 | `commons.wikimedia.org` | ✓ |  |  | ✓ |
| 维基文库 | `zh.wikisource.org` |  |  | ✓ | ✓ |
| Internet Archive | `archive.org` | ✓ | ✓ |  |  |
| Generic IIIF | 任意 IIIF Manifest URL | ✓ |  |  |  |
## 安装

### 方式一：Windows 图形版（推荐，一键安装）

前往 [Python版+ Releases](https://github.com/mondkartoffeln/bookget-py-plus/releases) 下载 `BookgetPYPlus-Setup.exe`，双击安装，不需要安装 Python：

1. 安装到当前用户的 `%LOCALAPPDATA%\Programs\BookgetPYPlus`，不用管理员权限。
2. 自动在桌面和开始菜单创建 **Bookget PY+** 快捷方式。双击快捷方式会启动本地界面并自动用默认浏览器打开 `http://127.0.0.1:8765/`。
3. 需要放到任务栏时，右键桌面上的「Bookget PY+」快捷方式，选择“固定到任务栏”。Windows 不允许安装器静默代固定。
4. 设置页有“退出界面服务”。它只停止本机服务，不删除已下载的文件；之后再点任务栏或桌面的快捷方式会重新启动服务，原来打开的界面页面会自动恢复，不需要刷新或新开标签页。

Windows 图形版默认保存到 `%USERPROFILE%\Downloads\bookget`；可在界面左侧 **设置 → 默认下载目录** 修改，或用“浏览…”打开和 Go版+ 同风格的目录选择窗口（快速位置、上一级、新建文件夹、选择此文件夹）。修改会保存到 `%APPDATA%\bookget\config.json`，下次启动仍然生效。如设置了 `GUJI_OUTPUT_DIR` 则以环境变量为准。左侧“当前书库”卡片显示目录名和路径；点击进入“我的书库”。

其他成品：

| 文件 | 说明 |
|------|------|
| `bookget-ui-windows.exe` | Windows 图形界面（不安装，直接双击使用；仍推荐用 Setup 获取快捷方式） |
| `bookget-cli-windows.exe` | Windows 命令行工具 |
| `bookget-cli-linux` | Ubuntu 命令行工具 |

下载后可先跑一次自检，确认这份可执行文件依赖齐全：

```bash
bookget-cli selftest
```

> **注意：识典古籍需要额外安装浏览器内核。** 可执行文件里不包含 Playwright/Chromium
> （体积过大），所以用它下载识典古籍会提示缺少浏览器。需要下载识典的，
> 请改用下面的 pip 方式并执行 `playwright install chromium`。其余站点
> 不受影响，可执行文件可直接使用。

Ubuntu 首次运行如无执行权限：`chmod +x bookget-cli-linux`。

### 方式二：从本分支源码安装

需要 Python 3.10 或更高版本。本分支不发布到 PyPI，请克隆本仓库后在仓库根目录执行：

```bash
pip install -e ".[dev,pdf]"
```

如需下载**识典古籍**（需要浏览器自动化绕过反爬）：

```bash
pip install "bookget[browser]"
playwright install chromium
```

## 使用方法

### 图形界面（bookget-ui）

双击桌面上的 **Bookget PY+**（或直接运行 `bookget-ui.exe` / `bookget-ui-windows.exe`），会自动打开默认浏览器。窗口只监听 `127.0.0.1` 的 8765 端口，不上传数据。

- 「新下载」页：贴入馆藏地址 / IIIF 清单 / e-rara zoom 页 → **识别这本书** → 核对书目和实际保存路径 → **一键下载并合成 PDF**；下载任务面板位于识别与 PDF 区域下方。识别前可分别填写“书名（可选）”和“文件夹名（可选）”，两者使用相同的输入框样式。每本书/套书会在下载根目录下获得独立文件夹：默认用文件夹名（未填时用书名或原题名），非法字符按下划线替换，Windows 保留名加 `_`，最长 120 字符，重名自动加 `-02`、`-03`；同一本书再次识别会复用原文件夹，规则与 Go版+ 相同。
- **一步生成归档 PDF**：识别后点“一键下载并合成 PDF”，自动下载全书原图 → 保存 e-rara raw manifest/自动目录 → 生成书签、页面标签并校验无损 PDF。可选附加章级 TSV；不选时使用 IIIF 自动卷级目录，选了则用 TSV 的章级书签。章级 TSV 不能凭空自动生成，需要人工准备后在这里选择。**PDF-only 站点**（例如 read.nlc.cn 读者云门户、东京大学汉籍善本）不提供逐页图片，识别后栏位会显示“下载原站 PDF”，点“一键下载原站 PDF”走站点自己的整本 PDF 下载，不会进入图片无损合成流程；来源能力标签按实际显示 PDF / 图片 / 文字。
- **归档 PDF 文件名**：默认 `年份.书名或文件夹名.主标题.pdf`，例如 `1483.阿方索天体运动表.Alfontii regis castelle illustrissimi caelestium motuum tabule.pdf`。年份来自 metadata 的 `date`（优先 `date_normalized`）；第二段优先用“书名（可选）”，未填时用文件夹名；第三段是原始题名在第一个冒号以前的主标题，自动舍弃长副标题。名字相同时自动去重；总名（不含 .pdf）超过 180 个 UTF-8 字节时在词边界截断并加 `…`。如需自定义，可设环境变量 `GUJI_PDF_NAME_TEMPLATE`，字段有 `{year}`、`{name}`、`{title}`、`{full_title}`、`{id}`、`{site}`（例如 `{year}_{name}`）。
- 「我的书库」页：和 Go版+ 一样展示默认下载目录下的书文件夹/图片/PDF，包含“已收纳”“占用空间”“所在目录”统计、最近更新排序的书卡；卡片按类型显示大图标（文件夹用文件夹图标、PDF 用 PDF 图标、图片用图片图标、其他用文件图标），点击文件卡片的任意位置直接用默认应用/PDF 阅读器打开文件；点击文件夹卡片任意位置用系统文件管理器打开文件夹，并在 Windows 上把对应的资源管理器窗口恢复并置于前台。“打开下载目录”调用系统文件管理器。左侧“当前书库”卡片显示目录名和完整路径，可一键进入书库；旁边的铅笔按钮进入设置改默认目录。
- 「设置」页：查看、浏览并保存默认下载目录；`GUJI_OUTPUT_DIR` 环境变量优先，设置页会明确提示。目录选择窗口与 Go版+ 一致，支持“此电脑/个人目录/下载/桌面/文档”快速位置、面包屑与“上一级”、新建文件夹和“选择此文件夹”。
- 「搜索书目」功能保留为“我的书库 → 搜索馆藏”：在接入搜索的馆藏目录里按关键词搜索，或按书名 + 作者精确匹配；点「下载这本」把链接带到下载页。
- 界面直接使用 Go版+ 的 `app.css` 与 DOM 结构（除了左上角品牌图标改用 GitLab 橙红配色的书本、徽标改为 PY+）：白色主画布、浅灰侧栏、蓝紫强调色、同款 Hero/输入框/任务卡/书库卡片/设置页/目录窗口。左侧栏为“新下载”“下载任务”“我的书库”“设置”和“当前书库”目录卡片；已按委托删除多余副标题、说明文字与命名规则提示。
- 无损 PDF 合成和可选章级 TSV 已经接入图形版；CLI 的 `bookget download --pdf`、`bookget pdf`、`bookget outline` 仍然保留，适合批处理和精确指定引擎/页码范围等高级用法。

或通过命令行启动：

```bash
bookget serve
```

### 交互模式（bookget-cli）

直接运行 `bookget`（或双击 `bookget-cli`），按提示逐步操作：

```
=======================================================
  bookget — 古籍下载工具
=======================================================

请输入书目 URL（输入 q 退出）: https://www.shidianguji.com/book/v3/1001
  ✓ 已识别站点：识典古籍
下载目录 [C:\Users\xxx\Downloads\bookget]:
并行数量 [3]:

正在探索书目结构……
  标题：周易
  节点：12  已完成：0

开始下载所有节点？[Y/n]:
```

下载完成后自动回到输入界面，可继续下载其他古籍。按 `q` 或 `Ctrl+C` 退出。

### 命令行模式

#### 下载古籍

```bash
# 基本下载
bookget download "URL" -o ./output

# 增量下载（支持断点续传）
bookget download "URL" -o ./output --incremental --concurrency 3

# 只下载图片，不下载文字
bookget download "URL" -o ./output --no-text

# 只下载文字
bookget download "URL" -o ./output --no-images

# 下载后合成归档 PDF（图片原样嵌入 + 元数据/书签/附件/资料表），或对已下载目录执行 bookget pdf
bookget download "URL" -o ./output --pdf
bookget pdf ./output/P1528 --engine latex        # LuaLaTeX 排版资料表（需 TeX Live）

# 故宫 Open Data：整冊/整卷（所有开页记录）作为一件作品下载
bookget download "https://digitalarchive.npm.gov.tw/opendata/Pub/Detail?id=16797&dep=P" -o ./npm --album --pdf
```

归档 PDF 的完整用法（安装 TeX Live、整类批量、文件命名、校验、上传维基共享资源前的注意事项）见 [doc/ARCHIVAL_PDF.md](doc/ARCHIVAL_PDF.md)。

#### 批量下载

一次下载多本。每本各自存进 `-o` 目录下以书籍 ID 命名的子目录；
其中一本失败不会中断整批，末尾打印汇总。

```bash
# 直接给多个 URL
bookget download "URL1" "URL2" "URL3" -o ./output

# 从文件读取，每行一个 URL（# 开头为注释）
bookget download --url-file urls.txt -o ./output

# 失败的 URL 会写进 <输出目录>/failed_urls.txt，可直接重跑
bookget download --retry-failed ./output/failed_urls.txt -o ./output
```

`urls.txt` 形如：

```text
# 论语
https://ctext.org/analects
https://www.shidianguji.com/zh/book/SBCK001
```

整批有失败时进程退出码为 `1`，方便脚本判断。

#### 结构发现与分步下载

```bash
# 发现书目结构（不下载）
bookget discover "URL" -o ./output

# 展开某个节点
bookget expand "URL" -o ./output --node NODE_ID
```

#### 搜索与匹配

```bash
# 在指定站点搜索书名（支持搜索的站：ctext / shidianguji / wikisource / wikimedia_commons / npm_taipei）
bookget search ctext "周易"

# 精确匹配书名和作者
bookget match shidianguji "周易" --authors "孔颖达"
```

#### 其他命令

```bash
# 获取书籍元数据
bookget metadata "URL"

# 查看所有支持的网站
bookget sites --list

# 检查某个网址是否支持
bookget sites --check "URL"

# 自检：确认依赖齐全
bookget selftest

# 上传到 Internet Archive（需 pip install "bookget[ia]"）
bookget upload IDENTIFIER file1.pdf --metadata-file meta.json --dry-run
bookget ia-check IDENTIFIER
```

完整命令说明见 [doc/CLI_COMMANDS.md](doc/CLI_COMMANDS.md)。

### 常用选项

| 选项 | 说明 |
|------|------|
| `-o, --output DIR` | 下载保存目录 |
| `--incremental` | 增量下载，支持断点续传 |
| `--concurrency N` | 同时下载数量（默认 1） |
| `--no-images` | 跳过图片 |
| `--no-text` | 跳过文字 |
| `--section NODE_ID` | 只下载指定章节 |
| `--json` | 以 JSON 格式输出结果 |
| `-q, --quiet` | 安静模式，减少输出 |

## 配置

可通过环境变量调整默认行为：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `GUJI_OUTPUT_DIR` | 下载目录 | `./downloads` |
| `GUJI_CONCURRENT_DOWNLOADS` | 同时下载数量 | `4` |
| `GUJI_DEBUG` | 调试模式 | `false` |

也可以用配置文件：

```bash
bookget --config config.json download "URL"
```

## 从源码构建

如果你想自行构建可执行文件：

```bash
# 克隆仓库
git clone https://github.com/open-guji/bookget-py.git
cd bookget-py

# 安装依赖
pip install -e ".[dev]"
pip install pyinstaller

# 安装前端依赖
cd ui && npm install && cd ..

# 构建两个可执行文件
python packaging/build.py

# 或只构建其中一个
python packaging/build.py cli   # 只构建 bookget-cli
python packaging/build.py ui    # 只构建 bookget-ui（会自动构建前端）
python packaging/build.py setup # 前置：已有 dist/bookget-ui.exe 与 bookget-cli.exe；构建 Windows 安装器
```

构建产物在 `dist/` 目录下。

## 附带数据

- [`data/续修四库全书/`](data/续修四库全书/)：《續修四庫全書》总目录解析结果（5,580 条 JSON/CSV）与解析脚本；来源与著作权说明见其 README（源 PDF/txt 不在本仓）。

## 许可证

[Apache License 2.0](LICENSE)
