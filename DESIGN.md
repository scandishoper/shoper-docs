# shoper 的极简博客

沿用 MkDocs Material 和 Jinja。首页是一张按日期排列的文章索引。阅读页使用单栏，工具集中在右上角。

## 视觉规范

| 项目 | 约定 |
| --- | --- |
| 浅色 | 纸面 `#fff`、文字 `#242422`、辅助文字 `#696c68`、“新”字 `#b03e19`、搜索高亮底色基于 `#db542a` |
| 深色 | 纸面 `#191918`、文字 `#eeece7`、辅助文字 `#aaaeab`、最新标记 `#ff8058` |
| 字体 | 标题和文章默认用本机宋体或衬线字体，操作项用系统无衬线，日期和代码用等宽字体 |
| 版心 | 首页和归档最宽 650px，阅读最宽 660px。窄屏通常保留 24px 两侧边距 |
| 列表 | 桌面标题 22px，手机 18px。宽屏年份在左侧页边，窄屏年份在列表上方 |
| 正文 | 随笔与看法默认 19px，技术笔记默认 18px，行高约两倍字号。手机约 17px 和 16px |
| 代码 | 至少 14px，背景随主题变化，圆角 3px。长行在代码块内横向滚动 |
| 交互 | 原生链接与折叠目录，保留键盘焦点。阅读设置保存在当前浏览器中，支持减少动态效果 |

## 页面和维护入口

- 首页的简介在 `docs/index.md`，签名在 `docs/assets/shoper.svg`。首页展示最近 12 行，同日同名文章合并显示并保留各自链接。归档逐篇列出。
- 首页首行的“新”按北京时间显示 7 天。标题、日期和行内留白指向文章，技术笔记右侧的课程或分类可独立点击。窄屏下副标题单独换行。
- 页首提供专题、归档、关于、搜索和配色切换。小屏文章页把前三项收进“导航”，并保留搜索、目录和阅读设置。
- 专题分开列出分类和系列。`hooks/blog.py` 中的 `SERIES_IDS` 决定系列顺序与短地址，`LEGACY_FRAGMENTS` 保留旧编号锚点，新增文章无需更新编号。`ALIASES` 中的分类首页保留无脚本列表，启用脚本时转至规范网址并保留查询和锚点。
- 归档在本地筛选已生成的列表，使用 `year`、`month`、`topic`、`keyword` 记录选择。关闭脚本时仍能按年跳转并阅读全文列表。
- 首页和列表使用 `overrides/home.html`、`overrides/archive.html`、`overrides/partials/paper-list.html`。专题模板为 `overrides/topics.html` 和 `overrides/topic.html`。
- 阅读页保留原始标题锚点、正文、元数据、上一篇和下一篇、历史评论及按需加载的 Giscus。目录与系列导航共用 `overrides/partials/reading-tools.html`，正文见 `overrides/main.html`。
- 右上角的 Aa 可调节正文的字体与字号。文章标题上方显示所属专题、分类和系列，日期旁显示多篇系列的篇序。阅读页脚保留搜索入口，关闭搜索时焦点回到打开它的位置。
- 视觉规范集中在 `docs/stylesheets/paper.css`，阅读设置、目录定位和代码复制增强在 `docs/javascripts/paper.js`。
- 搜索弹窗在 `overrides/partials/search.html`，交互与匹配逻辑在 `docs/javascripts/search.js`。使用 MkDocs 生成的公开索引，`hooks/blog.py` 为每篇已收录的文章补充日期、专题、系列和代码语言。中文按完整词组搜索，课程编号允许省略空格。

## 发布与缓存

`hooks/assets.py` 为本地 CSS 和 JavaScript 生成带内容哈希的文件名，避免 CDN 返回上个版本的资源。MkDocs 与 Material 版本由 `requirements.txt` 固定。

发布前运行单元测试与严格构建，检查桌面、手机、深色模式、搜索、目录、阅读设置和代码复制。
