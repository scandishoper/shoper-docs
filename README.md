# shoper 的博客

使用 MkDocs Material 构建，以阅读为中心的个人博客。

## 写一篇文章

在下列目录或其子目录中新增一个 `.md` 文件即可。构建时会自动把文章加入对应专题、首页最新文章和文章归档，**无需修改 `mkdocs.yml` 或手工维护目录列表**。

| 存放目录 | 所属专题 |
| --- | --- |
| `docs/algo/`、`docs/solutions/` | 算法与题解 |
| `docs/csdiy/` | CS 自学 |
| `docs/technology/` | 技术实践 |
| `docs/views/`、`docs/blog/` | 随笔与看法 |

例如新增 `docs/technology/my-new-post.md`，最少只需写：

```markdown
# 我的新文章

从这里开始写正文。
```

文件名可以自由选择，不必延续 `p68.md` 这样的编号。也可以放在 `docs/technology/linux/my-new-post.md` 等子目录中；图片继续使用相对路径引用。各级目录中的 `index.md` 保留给目录页，不作为文章收录。

推荐在文章开头填写发布日期，其他信息按需补充：

```markdown
---
title: 我的新文章
date: 2026-10-14
summary: 一句话介绍这篇文章，按需填写。
---

# 我的新文章

从这里开始写正文。
```

- 省略 `title` 时，依次取正文第一个一级标题或文件名。正文开头的一级标题会合并到页头，原有锚点保留。建议正文从 `##` 开始，依次使用 `###` 和 `####`。
- 用 `subtitle` 补一行副标题。比如给 `CSAPP 第四章` 配上 `subtitle: Y86-64 处理器体系结构`。首页、专题、搜索和文章页都会显示这两部分。已有的 `主标题｜副标题` 写法在阅读页也会分行。
- `date` 可省略：先取文件在 Git 中首次提交的日期，没有提交记录时取文件修改日期。建议显式填写 `YYYY-MM-DD`，固定发布日期；旧文章的日期格式仍兼容。
- `summary` 是可选的正文导语。只想给网页和分享卡片写摘要时，用 `description`。网页摘要依次选用 `description`、`summary`、`rss.feed_description`，都没有时从正文提取，跳过代码块、公式和表格。
- `review` 可填写一句适合复习时自问的问题。只有对应的课程主页会展示这句话。
- `draft: true` 标记草稿：不会生成文章页面，也不会进入首页、专题、归档或搜索。发布时删除此项或改为 `false`。
- 文章默认开启评论；需要关闭时填写 `comments: false`，也可显式写 `comments: true`。
- 系列文章可填写 `series: CSAPP`，再通过数字 `order: 2` 指定系列中的顺序。数字越小越靠前；没有 `order` 的文章排在其后，按日期从早到晚排列。普通文章无需填写。

旧文章沿用原有系列。新文章放入子目录但未填写 `series` 时，默认以最后一级父目录名作为系列，例如 `docs/technology/linux/my-new-post.md` 属于 `linux` 系列；显式填写 `series` 可以覆盖它。

同一天发布的同名文章可用 `edition` 区分，例如 `edition: 随笔版（含前言）`。未指定时使用分类名标识版本。首页合并成一行，归档、专题、搜索分别保留每个版本。文章之间可以互相切换，评论按原网址独立保存。

## 维护文章和友链

技术笔记、招生信息或仍在整理的文章，可在原有的 YAML 文件头内补充下列字段。历史随笔可以保持原样。

~~~yaml
updated: 2025-04-08
notice:
  label: 旧站教程
  text: 本文写于 2025 年，记录的是当时使用 Hexo 的步骤。本站现已改用 MkDocs。
  url: https://github.com/scandishoper/shoper-docs#readme
  link: 查看本站搭建说明
~~~

- `updated` 和 `notice` 相互独立。只有能确认正文补充或修订时间时才填写 `updated`。该日期不能早于发布日期，也不会改变文章在归档中的顺序。
- `notice` 用 `label` 和 `text` 写明适用的版本、年份或尚未完成的内容。可选的 `url` 和 `link` 一起填写。提示紧跟文章信息，不进入原文目录。
- 关于页的介绍和推荐文章在 `docs/about.md`。友链数据在 `docs/link/index.md` 的 `friends` 列表中。每一项包括唯一且稳定的 `id`、`name`、含协议的完整 `url` 和 `description`。名称、域名和简介可被站内搜索命中。
- 链接暂时不可确认时，设置 `paused: true` 保留名称、域名和历史锚点，核对后删掉此字段即可恢复点击。

## 查找文章

- 首页和归档按发布日期排列。首页展示最近 12 行，最新一篇在发布日起的 7 天内显示“新”，按北京时间计算。
- 归档可以组合筛选年份、月份、专题和标题或系列关键词。选定年份后可选择当年有文章的月份。筛选条件保存在网址里，例如 [2026 年的 CS 168 笔记](https://blog.shoper.work/archive/?year=2026&topic=cs&keyword=CS168)。要搜索正文，请用页首的放大镜。
- 专题按知识顺序排列。分享系列时可以直接复制分组标题的链接，例如 [CS 168](https://blog.shoper.work/courses/cs168/) 和 [数据结构](https://blog.shoper.work/topics/algorithms/#data-structures)。新系列自动获得链接，展示顺序和自定义短地址在 `hooks/blog.py` 的 `SERIES_IDS` 中维护。
- 已有文章的文件位置、网址和评论保持不变。旧分类首页 `/csdiy/` 和 `/technology/` 会转到对应专题。后续若移动或重命名文章，网址会随之变化。

## 维护课程和插图

- [CS 自学](https://blog.shoper.work/topics/cs/) 保留原来的分类和章节锚点。四门课的介绍与资料在 `docs/courses/` 下。课程文件的名称与 `SERIES_IDS["csdiy"]` 中的短地址一致，模板为 `course.html`。
- 增加章节时，在 `docs/csdiy/` 下照常写文章，填写已有的 `series` 和学习顺序 `order` 即可。课程主页、目录和前后篇共用这个顺序。没有主页的新系列仍会指向专题里的分组。
- 图文教程优先用 Markdown 的相对路径引用本站原图，把关键信息写在方括号中。构建后会自动设置图片宽高和延迟加载。大小合适的图片还会生成 WebP 预览。点击无外链的插图可查看原图，用左右方向键切换，按 Esc 返回。
- 段内公式用 `$...$`，独立公式的两行 `$$` 各占一行。列表中的独立公式和上下两行分隔符一起缩进四个空格。

## 阅读长笔记

- 打开“目录”可逐节展开，也可以一次展开或收起所有子目录。目录达到 10 项后可以查找小节，按 Enter 跳到首个匹配项，按 Esc 清空关键词。文章标题上方的篇序可以直接打开系列列表。
- 阅读设置在页首的 Aa 中。字号和字体会保存在当前浏览器，点击“恢复默认设置”可以同时重置字体、字号和代码偏好。随笔默认宋体，技术笔记默认黑体。
- 代码围栏尽量标注实际语言。编译命令用 `bash`，构建脚本用 `cmake`，C++ 用 `cpp`，GNU 汇编用 `gas`，普通输出用 `text`。超过 36 行的代码默认显示约 14 行预览，仍可复制整段。各代码块可以单独切换换行或展开阅读。
- 宽表格在表格区域内左右滑动，长表格在表内上下滚动时保留表头。文章内跳转和分享仍使用原小节的链接。
- 用标题下方的书签收藏文章。在首页、归档或阅读设置里打开[我的阅读](https://blog.shoper.work/reading/)，可以续读、移除单条记录、撤销移除，或者暂停记录。清空阅读记录会保留收藏。
- 进度按正文位置估算，翻到文末即算读完。打开普通文章链接时可选择是否恢复进度，点击续读链接会直接定位。目录和搜索结果优先定位到你指定的章节。
- 记录只保存在当前浏览器的本站存储中，不会跨浏览器或跨设备同步。清除浏览器站点数据会同时清除收藏和进度。禁用脚本或存储时仍可浏览正文。

## 本地预览

在仓库根目录执行。Ubuntu / WSL：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m mkdocs serve
```

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m mkdocs serve
```

打开终端提示的本地地址（默认 `http://127.0.0.1:8000`）。保存文章后预览会自动重新构建。

## 检查与发布

日常预览只需安装 `requirements.txt`。下面的发布检查还需要 Playwright 和 Chrome。没有安装 Chrome 时可先运行 `python -m playwright install chromium`，Windows 也可以用 `$env:BROWSER_CHANNEL = "msedge"` 选择 Edge。

```bash
python -m pip install "playwright>=1.48,<2"
python -m unittest discover -s tests
CI=true python -m mkdocs build --strict
python scripts/check_site.py
python scripts/check_browser.py
```

PowerShell 下先执行 `$env:CI = "true"`，再执行 `python -m mkdocs build --strict`。正式构建使用 Git 历史生成日期，新增的 Markdown 文件需先有本地提交。无需推送即可在本机检查。

推送到 `main` 后，GitHub Actions 在发布前检查生成的网页、站内链接、锚点、图片、重复文章、分享信息和常见的公式或 Markdown 标记残留。随后在 320 像素宽的浏览器中实测主要页面、各类长文、搜索、收藏和续读。检查通过后，直接用 MkDocs 的发布依赖 `ghp-import` 发布已验证的 `site/`。外部资源不参与自动检查，新加的外链和复杂公式仍需人工确认。

自动索引逻辑位于 `hooks/blog.py`，在构建过程中扫描文章并生成列表，无需把生成的列表复制回 Markdown。日常写文章只需维护文章本身。

## 旧站评论

旧站 Valine 的 28 条评论（含 9 条回复）已保存为静态历史评论，新留言继续使用 Giscus。留言板、友链和文章先显示当前讨论的入口，选择展开后才会加载 Giscus。阅读无需登录，发表和回复需要 GitHub 账号。旧留言单独计数，默认折叠，只供查阅。即使禁用脚本，仍可打开存档并通过链接访问 GitHub 讨论区。

- 18 条评论对应 10 篇现有文章；留言板 6 条、友链 1 条。
- 另外 3 条的原文尚未在当前站找到，放在「旧站评论存档」页。旧域名已过期，页面只展示来源标题，原链接保留在迁移数据中。没有猜测它们属于哪篇新文章。
- 原文、昵称、`createdAt`、`insertedAt` 及回复 ID 保留在 `data/legacy-comments.json`。页面沿用 Valine 的 `insertedAt`（保存为 `published_at`），转换为北京时间显示；原始 ISO 时间不改写。
- 邮箱、IP、浏览器信息、ACL 和系统表不进入导入结果。评论 Markdown 经过 HTML 清洗后渲染。
- 三种旧表情使用原表情图片地址；如果图片服务不可用，替代文字仍保留原短码。

原始 LeanCloud 导出文件应放在项目外。之后如需导入更新的导出，在项目根目录运行：

```bash
python scripts/import_legacy_comments.py /path/outside/repository/export.tar.gz
python -m unittest discover -s tests
python -m mkdocs build --strict
```

导入器只读取压缩包中的 `Comment.*.jsonl`，不会解包或读取账户等系统表；也支持单独的 Comment JSON/JSONL 文件。先验证全部记录，再完整替换公开数据文件，重复导入不会追加重复评论。未知旧路径会报错，需先核对并更新 `data/legacy-comment-paths.json`。

映射还用于 404 页的旧地址提示。只有明确对应到已发布文章的路径才显示新链接，不自动跳转。移动承载旧评论的 Markdown 文件时，应同步更新映射并重新导入。日常新增文章和新评论无需修改映射。

## 访问统计与隐私

首次访问时可以在页脚允许或拒绝 Google Analytics 统计。只有明确允许后才加载统计脚本。选择保存在当前浏览器，兼容旧版的允许或拒绝记录。可通过页脚的“隐私偏好”或 [设置链接](https://blog.shoper.work/#__consent) 修改。直接关闭或按 Esc 会放弃尚未保存的修改。Giscus 的加载独立于访问统计。
