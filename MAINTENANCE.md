# Maintenance Guide（维护指南）

这个仓库的核心目标是**长期、低摩擦地沉淀高审美的科研视觉参考**，并在自己做论文 project page、画架构图、挑字体、剪 teaser 视频时，能快速检索并直接复用其中的设计细节。

---

## 1. 为什么采用当前结构？

| 方案 | 优点 | 长期维护痛点 |
| :--- | :--- | :--- |
| 纯手写 `README.md` | 前 10 条很快 | 链接一多格式容易乱；一条好作品往往同时在**网页布局 + 字体 + 配色 + 绘图**上都很出色，纯树状目录难以交叉检索 |
| Next.js / Notion / 数据库 | 展示效果花哨 | 录入和构建成本高，一忙起来就容易弃坑；迁移/离线查阅不便 |
| **当前方案：`data/collection.toml` 单一数据源 + 零依赖脚本自动生成** | **极低录入成本 + 结构化检索 + 零外部依赖** | 只需维护一个文本文件 |

**核心设计选择：**

1. **单一数据源（`data/collection.toml`）**：
   - 使用 Python 3.11+ 标准库内置的 `tomllib`，**零 `pip` / `npm` 依赖**，任何机器和 GitHub Actions 开箱即用。
   - 相比 YAML，TOML 不会被论文标题中高频出现的冒号（如 `MOD-ISP: ...`）破坏语法，且 Git diff 极其清晰。
2. **一处录入，多端同步**：
   - `README.md`：在 GitHub 仓库首页顶部直接展示 **Visual Wall 双栏视觉缩略图墙**，向下按分类展开详情，自带预览图、**SVG 可视化色板条**、**野外字体汇总表**和标签索引。
   - `docs/index.html`：零构建静态可视化画廊，支持点击大图预览/尝试内嵌实时浏览、**字体实时试打（Live Type Tester）**、全文搜索、分类/标签/字体筛选、点击复制 Hex 色板、深浅色切换（开启 GitHub Pages 即可在线浏览）。
3. **自动校验 + CI 自动构建**：
   - `scripts/build.py` 会自动检查重复 URL、重复 `id`、非法分类、错误 Hex 色值与日期格式。
   - 即使你在 GitHub 网页端或手机上直接修改 `data/collection.toml` 提交，GitHub Actions（`.github/workflows/build.yml`）也会自动重新生成 `README.md` 和 `docs/index.html`。

---

## 2. 日常录入流程

### 方式 A：终端一键添加（推荐）

```bash
python3 scripts/add.py https://example.github.io/ \
  -c project-pages \
  -t interactive-demo,editorial,light-theme \
  --venue "CVPR 2026" \
  --screenshot
```

脚本会自动：
1. 抓取网页 `<title>`、`<meta description>`、Google Fonts / `@font-face` 字体信息以及 GitHub / arXiv 链接；
2. 加上 `--screenshot` 时，自动调用本机无头 Chrome + `cwebp` 截取一张 1200px 宽的轻量 `.webp` 预览图保存到 `docs/assets/previews/<id>.webp`；
3. 生成规范化的 `[[items]]` 条目并追加到 `data/collection.toml`；
4. 自动运行 `python3 scripts/build.py` 生成 SVG 色板并更新 `README.md` 和 `docs/index.html`。

也可以随时单独补抓或刷新某个条目的截图：

```bash
python3 scripts/capture.py mod-isp                              # 重新截取网页预览
python3 scripts/capture.py my-item --image https://.../img.jpg  # 直接下载封面图并转 WebP
python3 scripts/capture.py --all-missing                        # 批量补齐缺少预览图的条目
```

之后你只需要补充 2–3 条 `highlights`（为什么觉得它好看）和关键配色 `palette`，再 `git commit && git push` 即可。

如果是纯本地资源或不想联网抓取，加上 `--no-fetch`：

```bash
python3 scripts/add.py https://fonts.google.com/specimen/IBM+Plex+Sans \
  -c typography --title "IBM Plex Sans + Mono" --no-fetch
```

### 方式 B：直接编辑 `data/collection.toml`

适合在 IDE 或 GitHub 网页端快速修改：

```toml
[[items]]
id = "short-slug"                          # 小写字母/数字/连字符，全局唯一
title = "Project or Resource Title"
category = "project-pages"                 # project-pages | figures | typography | videos | tools
url = "https://..."
paper = "https://arxiv.org/abs/..."        # 可选
repo = "https://github.com/..."            # 可选
video = "https://youtu.be/..."             # 可选
venue = "CVPR 2026"                        # 可选
authors = "Author A, Author B (Lab)"       # 可选
added = "2026-12-14"
tags = ["interactive-demo", "dark-theme"]
fonts = ["Inter", "JetBrains Mono"]        # 自动汇总到 README 的字体索引表
palette = ["#0B0C0E", "#E8EAED", "#2BB3A3"]
summary = "一句话总结这是什么工作/资源。"
highlights = [
  "具体写明 1–3 个可复用的设计点（布局、字体、配色、交互、图表风格）"
]
```

本地改完后运行：

```bash
python3 scripts/build.py
```

---

## 3. 长期保鲜的 4 条实用习惯

1. **避免变成“书签坟场”——每条必写 1–3 条 `highlights`**
   - 不要只丢一个 URL。记下**具体打动你的点**：例如“正文 46rem、demo 区域 50rem 的微宽对比”、“只用 3 个主色避免干扰照片色彩”、“网页架构图与论文原图共享色板”。未来自己做页面或画图时能直接对照复用。
2. **用少量统一的 Tags，避免碎片化**
   - 推荐常用标签：
     - 主题与风格：`light-theme`、`dark-theme`、`editorial`、`minimalist`、`design-tokens`、`storytelling`
     - 交互与技术：`interactive-demo`、`webgl`、`threejs`、`comparison-slider`、`try-your-own-photo`
     - 内容形式：`pipeline-diagram`、`teaser-video`、`motion-graphics`、`plot-palette`、`font-pairing`
   - 需要跨领域检索时，用 `fonts` 和 `tags` 关联，不必把同一项目重复放进多个分类。
3. **截图轻量化，视频只存外链**
   - 如想给某个条目配预览图，截一张首页/关键图压缩为 `.webp`（建议宽 ≤ 1200px，体积 `< 300 KB`），放到 `docs/assets/previews/<id>.webp`（文件名与条目的 `id` 一致）。
   - 重新运行 `python3 scripts/build.py` 后，脚本会**自动识别并嵌入**到 `README.md` 和 `docs/index.html`。
   - **不要**直接提交原始 `.mp4`、`.mov` 或几 MB 的无损 `.png`，防止 Git 仓库体积膨胀。
4. **开启 GitHub Pages，把仓库变成私人视觉灵感库**
   - 打开 GitHub 仓库 → **Settings → Pages**
   - **Build and deployment → Source**：选择 `Deploy from a branch`
   - **Branch**：选择 `main` 和 `/docs`，保存即可在线访问可视化卡片页。
