# shoper 的极简博客

沿用 MkDocs Material 和 Jinja。首页是一张按日期排列的文章索引。文章正文保持居中，宽屏技术笔记可在右侧显示目录。

## 视觉规范

| 项目 | 约定 |
| --- | --- |
| 浅色 | 纸面 `#fff`、文字 `#242422`、辅助文字 `#696c68`、“新”字 `#b03e19`、搜索高亮底色基于 `#db542a` |
| 深色 | 纸面 `#191918`、文字 `#eeece7`、辅助文字 `#aaaeab`、最新标记 `#ff8058` |
| 字体 | 主标题和随笔用本机宋体或衬线字体，技术正文与操作项用系统无衬线字体，日期和代码用等宽字体 |
| 版心 | 首页和归档最宽 650px，阅读最宽 660px。窄屏通常保留 24px 两侧边距 |
| 列表 | 桌面标题 22px，手机 18px。宽屏年份在左侧页边，窄屏年份在列表上方 |
| 正文 | 随笔与看法默认 19px，技术笔记默认 18px，行高约两倍字号。手机约 17px 和 16px |
| 代码 | 至少 14px，保留程序缩进。长行在块内横向滚动，可切换换行或展开阅读 |
| 交互 | 原生链接与折叠目录，保留键盘焦点。阅读设置保存在当前浏览器中，支持减少动态效果 |

## 页面和维护入口

- 首页的简介在 `docs/index.md`，签名在 `docs/assets/shoper.svg`。首页展示最近 12 行，同日同名文章合并显示并保留各自链接。归档逐篇列出。
- 首页首行的“新”按北京时间显示 7 天。标题、日期和行内留白指向文章，技术笔记右侧的课程或分类可独立点击。窄屏下副标题单独换行。
- 页首提供专题、归档、关于、搜索和配色切换。小屏文章页把前三项收进“导航”，并保留搜索、目录和阅读设置。
- 专题分开列出分类和系列。`hooks/blog.py` 中的 `SERIES_IDS` 决定系列顺序与短地址，`LEGACY_FRAGMENTS` 保留旧编号锚点，新增文章无需更新编号。`ALIASES` 中的分类首页保留无脚本列表，启用脚本时转至规范网址并保留查询和锚点。
- 归档在本地筛选已生成的列表，使用 `year`、`month`、`topic`、`keyword` 记录选择。关闭脚本时仍能按年跳转并阅读全文列表。
- 首页和列表使用 `overrides/home.html`、`overrides/archive.html`、`overrides/partials/paper-list.html`。专题模板为 `overrides/topics.html` 和 `overrides/topic.html`。
- `hooks/blog.py` 根据原始目录的嵌套关系整理标题层级，保留原锚点。`overrides/main.html` 输出唯一的一级标题、篇序入口和正文。有代码的文章显示主要章节数、代码块数和代码行数，纯文字文章显示预计阅读时间。
- `overrides/partials/reading-tools.html` 使用同一份目录和系列列表。在至少 1280 × 560 像素的视口中，包含子标题或至少三个主要章节的技术笔记可使用右侧目录。关闭脚本后仍能打开原生目录，浏览所有小节及系列文章。
- 右上角的 Aa 管理字号、字体、程序换行和长代码折叠。调整时优先保持当前小节或行的位置。系列文章按章节顺序跳转，普通文章在同分类内按时间跳转。原网址、历史评论和按需加载的 Giscus 保持不变。
- 视觉规范集中在 `docs/stylesheets/paper.css`。`docs/javascripts/reader.js` 处理目录、代码、表格和阅读偏好，只在文章或含代码块的页面引入。`docs/javascripts/paper.js` 保留公共交互及 Material 复制目标的修正。
- 搜索弹窗在 `overrides/partials/search.html`，交互与匹配逻辑在 `docs/javascripts/search.js`。使用 MkDocs 生成的公开索引，`hooks/blog.py` 为每篇已收录的文章补充日期、专题、系列和代码语言。中文按完整词组搜索，课程编号允许省略空格。

## 课程与本地阅读记录

- 课程主页由 `overrides/course.html` 渲染。课程简介、资料链接和有序笔记列表共用单栏版心。每一项包含文章标题、可选的复习问题、日期和本地进度。原有的专题分组与旧锚点继续可用。
- `docs/javascripts/library.js` 在首页、课程页、文章和“我的阅读”按需加载。阅读记录、收藏和暂停状态保存在本站的 `paper:reading:v1`。保存章节锚点、段落序号和段内相对位置，正文末尾之后的翻页导航和留言不计入进度。
- `overrides/reading.html` 用本次构建的公开文章目录匹配本地记录。只链接到当前仍在公开目录里的文章。它不进入搜索索引和站点地图。
- `hooks/media.py` 处理正文的本地位图。仅在文件体积有明显节省时生成缩略图，原图保留为后备地址。`docs/javascripts/gallery.js` 提供可用键盘操作的大图查看器。

## 历史内容与站点入口

- `overrides/main.html` 在文章日期下方显示可选的 `updated` 和 `notice`。`hooks/blog.py` 只接受明确填写的修订日期，排版和迁移不更新此日期。
- `overrides/partials/friends.html` 在生成正文时渲染友链，便于 Material 同时索引旧锚点、名称、域名和简介。暂停的链接仍显示为文字。
- `overrides/partials/comments.html` 提供当前讨论入口。`docs/javascripts/paper.js` 等待 Giscus 内嵌页面回复后才切换为已加载，失败时保留重试和 GitHub 入口。`overrides/partials/legacy-comments.html` 保留静态回复树。带旧评论锚点的地址会自动展开对应存档。
- `overrides/partials/paper-footer.html` 将页脚分成站内导航、交流与订阅两组，窄屏每组各占一行。`docs/javascripts/privacy.js` 沿用 Material 的 `__consent` 存储键，单独控制访问统计。原生对话框可用 Esc 关闭。
- `overrides/404.html` 引用与全站相同的搜索入口和公开索引。`data/legacy-comment-paths.json` 中仍能对应到公开文章的地址会显示新链接。没有脚本时，首页、专题和归档仍可访问。

## 发布与缓存

`hooks/assets.py` 为本地 CSS 和 JavaScript 生成带内容哈希的文件名，避免 CDN 返回上个版本的资源。MkDocs 与 Material 版本由 `requirements.txt` 固定。

`overrides/partials/share.html` 为可索引页面生成分享信息。文章修改日期只使用作者明确设置的 `updated`。首页和文章共用一张 1200 × 630 的签名图。公式渲染库仅在含有数学标记时加载，搜索在输入查询时才请求索引。

正式构建后运行 `scripts/check_site.py` 和 `scripts/check_browser.py`。浏览器检查在本地读取构建文件，屏蔽第三方请求。改动阅读器时还要检查桌面、深色模式、目录、阅读设置、公式排版和代码复制。
