"""Exercise publishing through MkDocs, using disposable Markdown fixtures.

Run with ``python -m unittest discover -s tests -v`` after installing the
project's requirements. These tests never create or alter real blog articles.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from html.parser import HTMLParser
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urljoin, urlsplit

import yaml
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]


class PostLinks(HTMLParser):
    """Read links from one component, excluding unrelated page navigation."""

    def __init__(self, html: str, page_url: str, container_class="paper-post-row"):
        super().__init__()
        self.page_url = page_url
        self.container_class = container_class
        self.links: list[str] = []
        self.fragments: list[str] = []
        self.titles: dict[str, str] = {}
        self.anchor: tuple[str, list[str]] | None = None
        self.stack: list[tuple[str, bool]] = []
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        in_row = any(is_row for _, is_row in self.stack)
        is_row = self.container_class in attrs.get("class", "").split()
        if tag == "a" and in_row and "href" in attrs:
            target = urlsplit(urljoin(self.page_url, attrs["href"]))
            path = target.path
            if target.fragment:
                self.fragments.append(unquote(target.fragment))
            path = unquote(path).lstrip("/")
            self.links.append(path)
            self.anchor = (path, [])
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img",
                       "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, is_row))

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor:
            path, text = self.anchor
            self.titles[path] = " ".join("".join(text).split())
            self.anchor = None
        for position in range(len(self.stack) - 1, -1, -1):
            if self.stack[position][0] == tag:
                del self.stack[position:]
                return

    def handle_data(self, data):
        if self.anchor:
            self.anchor[1].append(data)


class AutomaticPublishingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="shoper-blog-test-")
        self.addCleanup(self.temporary.cleanup)
        self.project = Path(self.temporary.name)
        self.docs = self.project / "docs"
        self.site = self.project / "site"
        self.docs.mkdir()
        (self.project / "hooks").mkdir()
        shutil.copy2(ROOT / "hooks" / "blog.py", self.project / "hooks" / "blog.py")
        self.write("index.md", "---\ntemplate: home.html\n---\n# Test blog\n")
        configuration = {
            "site_name": "Publishing test",
            "site_url": "https://example.test/",
            "docs_dir": "docs",
            "site_dir": "site",
            "theme": {
                "name": "material",
                "custom_dir": str(ROOT / "overrides"),
                "language": "zh",
            },
            "markdown_extensions": ["pymdownx.superfences"],
            "plugins": [{"search": {"lang": "en"}}],
            "hooks": ["hooks/blog.py"],
            "nav": [
                {"Home": "index.md"},
                {"Archive": "archive.md"},
                {"Topics": "topics.md"},
            ],
        }
        self.config_path = self.project / "mkdocs.yml"
        self.config_path.write_text(
            yaml.safe_dump(configuration, allow_unicode=True), encoding="utf-8"
        )

    def write(self, relative_path: str, content: str) -> Path:
        path = self.docs / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def build(self, expected_error=None):
        result = subprocess.run(
            [sys.executable, "-m", "mkdocs", "build", "--strict",
             "--config-file", str(self.config_path)],
            cwd=self.project,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "CI": "false", "PYTHONUTF8": "1"},
            timeout=90,
        )
        if expected_error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected_error, result.stdout + result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def html(self, url: str) -> str:
        return (self.site / url / "index.html").read_text(encoding="utf-8")

    def links(self, url: str, container_class="paper-post-row") -> list[str]:
        return PostLinks(self.html(url), "https://example.test/" + url, container_class).links

    def titles(self, url: str) -> dict[str, str]:
        return PostLinks(self.html(url), "https://example.test/" + url).titles

    def search_locations(self) -> set[str]:
        search = json.loads((self.site / "search/search_index.json").read_text("utf-8"))
        return {unquote(item["location"].split("#", 1)[0]) for item in search["docs"]}

    def test_new_markdown_is_discovered_without_editing_navigation(self):
        original_config = self.config_path.read_bytes()
        articles = [
            ("algo/p1.md", "algorithms", "Original article"),
            ("solutions/contest/任意新题解.md", "algorithms", "嵌套题解"),
            ("csdiy/course/chapter-one.md", "cs", "Nested course note"),
            ("technology/arbitrary-name.md", "technology", "Technical article"),
            ("views/a-new-view.md", "life", "New view"),
            ("blog/diary/new-diary.md", "life", "Nested diary"),
        ]
        for number, (path, _, title) in enumerate(articles, start=1):
            self.write(path, f"---\ntitle: {title}\ndate: 2099-01-{number:02}\n---\nBody.\n")

        self.build()
        self.assertEqual(self.config_path.read_bytes(), original_config)
        locations = self.search_locations()
        for path, topic, title in articles:
            with self.subTest(path=path):
                url = path.removesuffix(".md") + "/"
                category = path.split("/", 1)[0]
                self.assertIn(url, self.links(""))
                self.assertIn(url, self.links("archive/"))
                self.assertIn(url, self.links(f"topics/{topic}/"))
                self.assertIn(url, self.links(category + "/"))
                self.assertIn(url, locations)
                self.assertIn(title, self.html(url))
        # The existing path, including the old pN slug, remains the published URL.
        self.assertTrue((self.site / "algo/p1/index.html").is_file())

    def test_search_metadata_is_public_and_attached_once_per_article(self):
        self.write(
            "csdiy/net.md",
            "---\ntitle: 路由笔记\nseries: CS 168\ndate: 2026-12-13\n---\n"
            "## 分组转发\n\n```c++\nint main() {}\n```\n\n## IPv4\n\n首部。\n",
        )
        self.write(
            "blog/excluded.md",
            "---\ntitle: Excluded from results\nsearch:\n  exclude: true\n---\nExcluded.\n",
        )
        self.build()
        docs = json.loads((self.site / "search/search_index.json").read_text("utf-8"))["docs"]
        posts = [item for item in docs if "article" in item]
        self.assertEqual([item["location"] for item in posts], ["csdiy/net/"])
        self.assertEqual(posts[0]["article"], {
            "title": "路由笔记", "series": "CS 168", "date": "2026-12-13",
            "category": "CS 自学", "topic": "CS 自学", "languages": ["c++"],
        })
        self.assertIn("csdiy/net/#ipv4", {item["location"] for item in docs})
        self.assertNotIn("blog/excluded/", self.search_locations())
        for path in ("", "csdiy/net/"):
            self.assertIn('id="paper-search"', self.html(path))
            self.assertIn('aria-controls="paper-search"', self.html(path))

    def test_history_note_and_update_preserve_publication_order(self):
        self.write(
            "technology/older.md",
            "---\ntitle: Older\ndate: 2025-01-01\nupdated: 2026-04-08\n"
            "notice:\n  label: 旧版配置\n  text: 'Use <new> & check.'\n"
            "  url: https://example.org/current/\n  link: 当前说明\n---\n原文。\n",
        )
        self.write("technology/newer.md", "---\ndate: 2025-03-01\n---\n# Newer\n")
        self.build()
        post = self.html("technology/older/")
        self.assertIn('<time datetime="2025-01-01">', post)
        self.assertIn('更新于 <time datetime="2026-04-08">', post)
        self.assertIn("旧版配置</strong>Use &lt;new&gt; &amp; check.", post)
        self.assertIn('href="https://example.org/current/">当前说明</a>', post)
        self.assertLess(post.index("paper-notice"), post.index("原文。"))
        self.assertNotIn("paper-notice", self.html("technology/newer/"))
        self.assertEqual(self.links("archive/"), ["technology/newer/", "technology/older/"])

    def test_invalid_update_is_not_published(self):
        for updated in ("2025-02-30", "2024-12-31"):
            with self.subTest(updated=updated):
                self.write(
                    "blog/entry.md",
                    f"---\ndate: 2025-01-01\nupdated: '{updated}'\n---\n# Entry\n",
                )
                self.build(expected_error="blog/entry.md: updated must be a date")

    def test_friend_links_keep_bookmarks_and_searchable_names(self):
        self.write(
            "link/index.md",
            "---\ncomments: true\nfriends:\n"
            "  - {id: old, name: 'A & B', url: 'https://example.org/blog/', description: 'C++'}\n"
            "  - {id: paused, name: Archived, url: 'https://old.example.org/', "
            "description: '旧友', paused: true}\n---\n# 友链\n",
        )
        self.build()
        page = self.html("link/")
        self.assertEqual(page.count('href="https://example.org/blog/"'), 1)
        self.assertIn('id="old">A &amp; B</h2>', page)
        self.assertIn("<small>example.org</small>", page)
        self.assertIn('id="paused">Archived</h2>', page)
        self.assertNotIn('href="https://old.example.org/', page)
        self.assertLess(page.index("paper-friends"), page.index("交换友链"))
        docs = json.loads((self.site / "search/search_index.json").read_text("utf-8"))["docs"]
        indexed = {item["location"] for item in docs}
        self.assertTrue({"link/#old", "link/#paused"} <= indexed)

    def test_discussion_precedes_read_only_archive_and_preserves_replies(self):
        shutil.copy2(ROOT / "hooks/comments.py", self.project / "hooks/comments.py")
        config = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        config["hooks"].append("hooks/comments.py")
        self.config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
        self.write("comments.md", "---\ncomments: true\nguestbook: true\n---\n# 留言板\n")
        self.write("legacy-comments.md", "---\ncomments: false\nlegacy_archive: true\n---\n# 存档\n")
        self.write("blog/closed.md", "---\ncomments: false\n---\n# Closed\n")
        data = self.project / "data"
        data.mkdir()
        item = {
            "source": "comments.md", "original_path": "/comments/", "author": "<reader>",
            "body": "Archived fixture only", "created_at": "2025-03-12T01:20:00Z",
        }
        comments = [
            dict(item, id="first"),
            dict(item, id="reply", parent_id="first"),
            dict(item, id="lost", source="legacy-comments.md", original_path="/2025/08/01/p0/"),
            dict(item, id="closed", source="blog/closed.md", original_path="/2025/03/12/closed/"),
        ]
        (data / "legacy-comments.json").write_text(
            json.dumps({"version": 1, "comments": comments}), encoding="utf-8"
        )
        self.build()
        board = self.html("comments/")
        self.assertLess(board.index("GitHub 账号"), board.index("data-load-discussion"))
        self.assertLess(board.index('id="current-discussion"'), board.index('id="legacy-comments"'))
        self.assertIn('href="#legacy-comments">另有 2 条旧站留言', board)
        self.assertIn('<details class="paper-legacy-comments" id="legacy-comments">', board)
        self.assertIn("回复 &lt;reader&gt;", board)
        self.assertEqual(board.count('id="legacy-comment-reply"'), 1)
        self.assertNotIn("giscus.app/client.js", board)
        archive = self.html("legacy-comments/")
        self.assertIn("原文已下线", archive)
        self.assertIn('id="legacy-comment-lost"', archive)
        self.assertNotIn("标题待确认", archive)
        self.assertNotIn("data-load-discussion", archive)
        closed = self.html("blog/closed/")
        self.assertNotIn("data-load-discussion", closed)
        self.assertIn('id="legacy-comment-closed"', closed)
        index = (self.site / "search/search_index.json").read_text(encoding="utf-8")
        self.assertNotIn("Archived fixture only", index)

    def test_404_only_suggests_mapped_public_articles(self):
        self.write("blog/active.md", "# Active post\n")
        self.write("blog/draft.md", "---\ndraft: true\n---\n# Private\n")
        self.write("legacy-comments.md", "# Old comments\n")
        data = self.project / "data"
        data.mkdir()
        paths = {
            "/2025/旧文/": "blog/active.md", "/draft/": "blog/draft.md",
            "/removed/": "blog/missing.md", "/offline/": "legacy-comments.md",
        }
        (data / "legacy-comment-paths.json").write_text(json.dumps(paths), encoding="utf-8")
        self.build()
        page = (self.site / "404.html").read_text(encoding="utf-8")
        self.assertIn("paper-recovery-search", page)
        self.assertEqual(page.count("data-old-path="), 1)
        self.assertIn('href="/blog/active/" data-old-path="/2025/旧文/"', page)
        for url in ("/archive/", "/topics/"):
            self.assertIn(f'href="{url}"', page)
        self.assertNotIn("data-old-path=", self.html("blog/active/"))

    def test_footer_has_one_opt_in_and_no_automatic_analytics_loader(self):
        config = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        config["extra"] = {"analytics": {"provider": "google", "property": "G-TEST"}}
        self.config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
        self.build()
        for path in ("", "archive/", "topics/"):
            page = self.html(path)
            self.assertEqual(page.count('id="__consent"'), 1)
            self.assertIn('<dialog id="__consent"', page)
            self.assertIn('data-analytics-choice="no"', page)
            self.assertIn('data-analytics-choice="yes"', page)
            self.assertNotIn('name="github"', page)
            # Material hides its own consent banner on unrelated hash changes.
            self.assertNotIn('data-md-component="consent"', page)
            self.assertEqual(page.count('id="__settings"'), 1)
            self.assertIn('data-property="G-TEST"', page)
            self.assertEqual(page.count("__md_analytics()"), 1)  # provider definition
            self.assertIn('aria-label="站内导航"', page)
            self.assertIn('aria-label="交流与订阅"', page)

    def test_skip_link_targets_the_visible_category_heading(self):
        self.write("csdiy/index.md", "# Old heading\n")
        self.build()
        category = self.html("csdiy/")
        self.assertIn('href="#old-heading" class="md-skip"', category)
        self.assertIn('<h1 id="old-heading" tabindex="-1">CS 自学</h1>', category)

    def test_short_home_index_keeps_both_editions_and_full_archive(self):
        for folder in ("blog", "views"):
            self.write(f"{folder}/essay.md", "---\ntitle: Two views\ndate: 2026-04-10\n---\n")
        for day in range(1, 13):
            self.write(f"algo/{day}.md", f"---\ntitle: Post {day}\ndate: 2025-10-{day:02}\n---\n")
        self.build()
        home = self.html("")
        self.assertEqual(home.count('class="paper-post-row"'), 12)
        self.assertEqual(home.count('class="paper-latest"'), 1)
        self.assertLess(home.index('id="year-2026"'), home.index('id="year-2025"'))
        self.assertEqual(self.links("", "paper-editions"), ["blog/essay/", "views/essay/"])
        self.assertNotIn("algo/1/", self.links(""))
        self.assertEqual(len(self.links("archive/")), 14)
        self.assertIn("algo/1/", self.links("archive/"))

    def test_topic_order_and_old_bookmarks_do_not_follow_dates(self):
        for index, series in enumerate(("基础算法", "数据结构", "数论", "图论", "动态规划"), 1):
            self.write(
                f"algo/note-{index}.md",
                f"---\ntitle: Note {index}\nseries: {series}\ndate: 2026-01-0{index}\n---\n",
            )
        self.write("solutions/contest.md", "# 比赛题解\n")
        self.write("views/essay.md", "# 我的看法\n")
        self.write("blog/diary.md", "---\nseries: 周记\n---\n# 这周\n")
        self.build()
        expected = ["fundamentals", "data-structures", "number-theory", "graphs", "dynamic-programming"]
        algorithms = self.html("topics/algorithms/")
        self.assertEqual(self.links("topics/algorithms/"),
                         [f"algo/note-{i}/" for i in range(1, 6)] + ["solutions/contest/"])
        self.assertNotIn("其他文章", algorithms + self.html("topics/life/"))
        self.assertIn('id="solutions"', algorithms)
        self.assertIn('id="views"', self.html("topics/life/"))
        self.assertNotIn('href="#group-', algorithms)
        self.assertNotIn('#group-', self.html("topics/"))
        for page, number in (("topics/algorithms/", 4), ("algo/", 3)):
            directory = PostLinks(self.html(page), "https://example.test/" + page, "paper-directory")
            self.assertEqual(directory.fragments, expected)
            section = self.html(page).split('id="fundamentals"', 1)[1].split("</section>", 1)[0]
            self.assertIn(f'id="group-{number}"', section)
            self.assertIn(f'id="group-title-{number}"', section)

    def test_article_descriptions_sharing_and_math_loading(self):
        config = yaml.safe_load(self.config_path.read_text("utf-8"))
        config["markdown_extensions"].append({"pymdownx.arithmatex": {"generic": True}})
        config["extra"] = {"math_script_url": "math.js", "share_image": "cover.png"}
        self.config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
        self.write("algo/plain.md", "---\ntitle: 'C++ & 流'\ndate: 2026-01-10\nupdated: 2026-01-14\n"
                   "description: '显式摘要含有 \"引号\"、<vector> 和 & 字符。'\nsummary: 正文导语\n---\n文章内容。\n")
        self.write("algo/eq.md", "---\ntitle: 公式\ndate: 2026-01-11\nrss:\n"
                   "  feed_description: 沿用已有的订阅摘要。\n---\n\n$x+1$\n")
        self.write("blog/prose.md", "---\ntitle: 从正文提取\n---\n\n"
                   "```text\n不要把这个代码块变成摘要\n```\n\n"
                   "这是一篇略长一点的文章，应该从**第一段正文**提取可供分享的摘要。\n")
        self.build()
        plain = BeautifulSoup(self.html("algo/plain"), "html.parser")
        meta = {el.get("name") or el.get("property"): el.get("content") for el in plain.find_all("meta")}
        self.assertEqual(meta["description"], '显式摘要含有 "引号"、<vector> 和 & 字符。')
        self.assertEqual(meta["description"], meta["og:description"])
        self.assertEqual(meta["og:title"], "C++ & 流")
        self.assertEqual(meta["og:image"], "https://example.test/cover.png")
        self.assertEqual(meta["article:published_time"], "2026-01-10")
        self.assertEqual(meta["article:modified_time"], "2026-01-14")
        self.assertEqual(plain.select_one(".paper-lead").get_text(), "正文导语")
        self.assertNotIn("tex-mml-chtml.js", str(plain))
        formula = self.html("algo/eq")
        self.assertIn('content="沿用已有的订阅摘要。"', formula)
        self.assertIn("tex-mml-chtml.js", formula)
        self.assertNotIn("article:modified_time", formula)
        prose = BeautifulSoup(self.html("blog/prose"), "html.parser")
        self.assertIn("第一段正文", prose.select_one("meta[name=description]")["content"])
        self.assertNotIn("代码块", prose.select_one("meta[name=description]")["content"])
        self.assertIsNone(prose.select_one(".paper-lead"))

    def test_course_page_and_local_catalog_follow_published_posts(self):
        config = yaml.safe_load(self.config_path.read_text("utf-8"))
        config["extra"] = {"library_script_url": "library.js"}
        self.config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
        self.write("courses/cs168.md", "---\ntitle: 网络\ntemplate: course.html\n---\n# 网络\n")
        self.write("reading.md", "---\ntitle: 我的阅读\ntemplate: reading.html\nnoindex: true\n"
                   "search:\n  exclude: true\n---\n")
        self.write("csdiy/z.md", "---\ntitle: 转发\nseries: CS 168\norder: 1\nreview: 选哪一跳？\n---\n")
        self.write("csdiy/a.md", "---\ntitle: 路由\nseries: CS 168\norder: 2\n---\n")
        self.write("csdiy/b.md", "---\ntitle: 未发布\nseries: CS 168\ndraft: true\n---\n")
        self.build()
        course = BeautifulSoup(self.html("courses/cs168"), "html.parser")
        self.assertEqual([row["data-entry"] for row in course.select("li[data-entry]")],
                         ["csdiy/z/", "csdiy/a/"])
        self.assertIn("选哪一跳？", course.get_text())
        self.assertIn('id="cs168"', self.html("topics/cs"))
        self.assertIn('href="../../courses/cs168/"', self.html("csdiy/z"))
        self.assertIn('data-article-key="csdiy/z/"', self.html("csdiy/z"))
        shelf = self.html("reading")
        self.assertIn('content="noindex,follow"', shelf)
        self.assertIn('data-entry="csdiy/z/"', shelf)
        self.assertNotIn("未发布", shelf)
        self.assertNotIn("reading/", self.search_locations())
        self.assertNotIn("/reading/", (self.site / "sitemap.xml").read_text("utf-8"))

    def test_course_links_preserve_aliases_and_series_position(self):
        self.write("csdiy/index.md", "# Original CS\n")
        self.write("csdiy/net.md", "---\ntitle: 转发\nseries: CS 168\norder: 1\n---\n")
        self.write("csdiy/route.md", "---\ntitle: 路由\nseries: CS 168\norder: 2\n---\n")
        self.write("csdiy/other.md", "---\ntitle: 另一门课\nseries: CS106L\n---\n")
        self.write("technology/tools.md", "# 工具\n")
        self.build()
        sitemap = (self.site / "sitemap.xml").read_text("utf-8")
        for old, canonical in (("csdiy/", "topics/cs/"), ("technology/", "topics/technology/")):
            source = self.html(old)
            self.assertIn(f'href="https://example.test/{canonical}"', source)
            self.assertIn("location.replace(", source)
            self.assertIn("target.hash = location.hash", source)
            self.assertIn("target.search = location.search", source)
            self.assertEqual(self.links(old), self.links(canonical))
            self.assertNotIn(f"<loc>https://example.test/{old}</loc>", sitemap)
            self.assertEqual(sitemap.count(f"<loc>https://example.test/{canonical}</loc>"), 1)
        self.assertIn('id="cs168"', self.html("topics/cs/"))
        self.assertIn('id="group-2"', self.html("topics/cs/"))
        self.assertIn('href="cs/#cs168"', self.html("topics/"))
        page = self.html("csdiy/net/")
        self.assertIn('href="../../topics/cs/#cs168"', page)
        self.assertIn("系列第 1 / 2 篇", page)
        self.assertIn("系列第 2 / 2 篇", self.html("csdiy/route/"))
        for path in ("", "archive/", "topics/", "csdiy/net/"):
            self.assertTrue({"topics/", "archive/", "about/"}.issubset(self.links(path, "paper-nav")))
        self.assertEqual(page.count("data-paper-search>"), 2)

    def test_subtitles_editions_and_filter_data_use_the_same_public_posts(self):
        self.write("csdiy/cpu.md", "---\ntitle: Chapter 4\nsubtitle: Y86-64\nseries: CSAPP\ndate: 2026-05-04\n---\n处理器。\n")
        self.write("csdiy/hidden.md", "---\ntitle: Hidden\nsubtitle: Secret\ndraft: true\n---\n")
        for folder, label in (("blog", "含前言"), ("views", "看法版")):
            self.write(f"{folder}/essay.md", f"---\ntitle: 同名\nedition: {label}\ndate: 2025-05-05\n---\n正文。\n")
        self.build()
        archive = self.html("archive/")
        self.assertIn('data-topic="cs" data-series="CSAPP"', archive)
        self.assertIn('data-year-count>2 篇', archive)
        self.assertIn('data-year-count>1 篇', archive)
        for name in ("keyword", "topic", "year", "month"):
            self.assertIn(f'name="{name}"', archive)
        self.assertNotIn("Secret", archive)
        self.assertIn("Y86-64", self.html(""))
        self.assertIn("Y86-64", self.html("topics/cs/"))
        self.assertEqual(self.links("blog/essay/", "paper-versions"), ["views/essay/"])
        self.assertEqual(self.links("views/essay/", "paper-versions"), ["blog/essay/"])
        index = json.loads((self.site / "search/search_index.json").read_text("utf-8"))
        titles = {entry["location"]: entry["article"]["title"] for entry in index["docs"] if "article" in entry}
        self.assertEqual(titles, {
            "csdiy/cpu/": "Chapter 4 · Y86-64", "blog/essay/": "同名 · 含前言", "views/essay/": "同名 · 看法版",
        })
        self.assertEqual(self.titles("archive/"), titles)

    def test_dates_sort_chronologically_and_plain_markdown_has_fallbacks(self):
        self.write("algo/dotted-date.md", "---\ntitle: Dotted date\ndate: 2026.10.2\n---\nBody.\n")
        self.write("algo/iso-date.md", "---\ntitle: ISO date\ndate: 2026-09-30\n---\nBody.\n")
        heading = self.write("algo/heading.md", "```markdown\n# Example, not the title\n```\n\n# Title from heading\n\nBody.\n")
        filename = self.write("algo/filename.md", "No heading or metadata here.\n")
        fallback = datetime(2001, 2, 3, 12, tzinfo=timezone.utc).timestamp()
        os.utime(heading, (fallback, fallback))
        os.utime(filename, (fallback, fallback))

        self.build()
        for listing in ("", "archive/", "topics/algorithms/", "algo/"):
            links = self.links(listing)
            self.assertLess(links.index("algo/dotted-date/"), links.index("algo/iso-date/"))
            self.assertLess(links.index("algo/iso-date/"), links.index("algo/heading/"))
        self.assertIn("Title from heading", self.html("algo/heading/"))
        titles = self.titles("archive/")
        self.assertEqual(titles["algo/heading/"], "Title from heading")
        self.assertEqual(titles["algo/filename/"], "filename")
        self.assertIn('datetime="2001-02-03"', self.html("algo/heading/"))
        self.assertIn('datetime="2001-02-03"', self.html("algo/filename/"))
        before = self.links("archive/")
        self.build()
        self.assertEqual(self.links("archive/"), before)
        self.assertIn('datetime="2001-02-03"', self.html("algo/heading/"))

    @unittest.skipUnless(shutil.which("git"), "Git is needed to check publication history")
    def test_undated_post_keeps_original_git_date_after_rename_and_checkout(self):
        self.write("algo/first-name.md", "# A historical article\n\nBody.\n")

        def git(*arguments, timestamp="2002-03-04T12:00:00+00:00"):
            result = subprocess.run(
                ["git", "-c", "user.name=Blog integration test",
                 "-c", "user.email=blog-test@example.test", "-c", "commit.gpgsign=false",
                 "-c", f"core.hooksPath={self.project / 'no-hooks'}", *arguments],
                cwd=self.project,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "GIT_AUTHOR_DATE": timestamp, "GIT_COMMITTER_DATE": timestamp},
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        git("init", "--quiet")
        git("add", "docs/algo/first-name.md")
        git("commit", "--quiet", "-m", "Initial publication")
        git("mv", "docs/algo/first-name.md", "docs/algo/renamed.md")
        git("commit", "--quiet", "-m", "Rename the article", timestamp="2005-06-07T12:00:00+00:00")
        checkout_time = datetime(2099, 1, 1, 12, tzinfo=timezone.utc).timestamp()
        os.utime(self.docs / "algo/renamed.md", (checkout_time, checkout_time))

        self.build()
        self.assertIn('datetime="2002-03-04"', self.html("algo/renamed/"))
        self.assertNotIn('datetime="2099-01-01"', self.html("algo/renamed/"))

    def test_drafts_and_removed_or_renamed_articles_leave_no_published_remnants(self):
        for slug in ("rename-me", "delete-me", "make-draft"):
            self.write(f"technology/{slug}.md", f"---\ntitle: {slug}\ndate: 2026-03-04\n---\nBody.\n")
        self.write("technology/never-publish.md", "---\ntitle: Secret draft\ndraft: true\n---\nPrivate draft body.\n")
        self.build()
        self.assertFalse((self.site / "technology/never-publish/index.html").exists())
        self.assertNotIn("technology/never-publish/", self.search_locations())
        self.assertNotIn("Secret draft", self.html("archive/"))
        search_json = (self.site / "search/search_index.json").read_text("utf-8")
        self.assertNotIn("Secret draft", search_json)
        self.assertNotIn("Private draft body", search_json)

        (self.docs / "technology/rename-me.md").rename(self.docs / "technology/renamed.md")
        (self.docs / "technology/delete-me.md").unlink()
        self.write("technology/make-draft.md", "---\ntitle: Previously public\ndraft: true\n---\nBody.\n")
        self.build()

        locations = self.search_locations()
        for stale in ("rename-me", "delete-me", "make-draft", "never-publish"):
            with self.subTest(stale=stale):
                url = f"technology/{stale}/"
                self.assertFalse((self.site / url / "index.html").exists())
                self.assertNotIn(url, locations)
                for listing in ("", "archive/", "topics/technology/", "technology/"):
                    self.assertNotIn(url, self.links(listing))
        self.assertIn("technology/renamed/", locations)
        self.assertIn("technology/renamed/", self.links("topics/technology/"))

    def test_series_order_and_previous_next_follow_chapters_instead_of_dates(self):
        chapters = ["csdiy/course/first/", "csdiy/course/second/", "csdiy/course/third/"]
        for order, (slug, day) in enumerate((("first", 3), ("second", 1), ("third", 2)), start=1):
            self.write(
                f"csdiy/course/{slug}.md",
                f"---\ntitle: Chapter {order}\ndate: 2026-01-{day:02}\nseries: Course\norder: {order}\n---\nBody.\n",
            )
        self.write("csdiy/other.md", "---\ntitle: Another series\ndate: 2099-01-01\nseries: Different course\n---\nBody.\n")
        self.build()

        for listing in ("topics/cs/", "csdiy/"):
            self.assertEqual([url for url in self.links(listing) if url in chapters], chapters)
        for chapter in chapters:
            self.assertEqual(self.links(chapter, "paper-series__list"), chapters)
        self.assertEqual(self.links(chapters[0], "paper-pagination"), [chapters[1]])
        self.assertEqual(self.links(chapters[1], "paper-pagination"), [chapters[0], chapters[2]])
        self.assertEqual(self.links(chapters[2], "paper-pagination"), [chapters[1]])
        middle = self.html(chapters[1])
        self.assertIn("上一章 · Course", middle)
        self.assertIn("下一章 · Course", middle)
        self.assertIn('class="paper-series-open"', middle)
        self.assertIn("系列第 2 / 3 篇", middle)
        self.assertNotIn('aria-controls="paper-sections"', middle)

    def test_single_section_keeps_nested_outline_and_original_heading_anchors(self):
        long_heading = "A deeper subsection with a long descriptive title that should remain complete"
        self.write(
            "csdiy/course/outline.md",
            "---\ntitle: Metadata article title\nseries: Course\ndate: 2026-03-04\n---\n"
            "# Original heading\n\nIntro.\n\n## Only section\n\nText.\n\n"
            f"### {long_heading}\n\nText.\n\n#### Deep detail\n\nText.\n",
        )
        self.build()
        html = self.html("csdiy/course/outline/")
        expected = ["only-section", long_heading.lower().replace(" ", "-"), "deep-detail"]
        # One native disclosure serves all screen sizes, including articles
        # with just one top-level section. Each anchor occurs exactly once.
        self.assertIn('<details class="paper-toc"', html)
        self.assertIn('<summary aria-label="目录">', html)
        outlines = PostLinks(html, "https://example.test/csdiy/course/outline/", "paper-toc-list")
        self.assertEqual(outlines.fragments, expected)
        for anchor in ["original-heading", *expected]:
            self.assertEqual(html.count(f'id="{anchor}"'), 1)
        self.assertEqual(html.count(f'>{long_heading}</a>'), 1)
        self.assertIn("第 1 / 1 篇", html)
        self.assertIn("data-dockable", html)
        self.assertIn('aria-controls="paper-sections"', html)
        self.assertIn('aria-controls="paper-series"', html)
        self.assertEqual(html.count('id="paper-sections"'), 1)
        self.assertEqual(html.count('id="paper-series"'), 1)
        self.assertEqual(self.links("csdiy/course/outline/", "paper-series__list"), ["csdiy/course/outline/"])

    def test_repeated_titles_and_skipped_ranks_keep_original_fragments(self):
        self.write(
            "csdiy/legacy.md",
            "---\ntitle: Old note\ndate: 2024-01-10\n---\n"
            "## Old note\n\nOpening paragraph.\n\n#### One\n\n###### Two\n\n"
            "# Appendix\n\n## Three\n\nClosing paragraph.\n",
        )
        self.build()
        html = self.html("csdiy/legacy/")
        self.assertEqual(html.count("<h1"), 1)
        self.assertIn('<h1 id="old-note">Old note</h1>', html)
        for rank, identifier in ((2, "one"), (3, "two"), (2, "appendix"), (3, "three")):
            self.assertIn(f'<h{rank} id="{identifier}">', html)
            self.assertEqual(html.count(f'id="{identifier}"'), 1)
        outline = PostLinks(html, "https://example.test/csdiy/legacy/", "paper-toc-list")
        self.assertEqual(outline.fragments, ["one", "two", "appendix", "three"])
        self.assertIn("Opening paragraph.", html)
        self.assertIn("Closing paragraph.", html)

    def test_rendered_examples_replace_reading_time_and_include_blank_lines(self):
        self.write(
            "technology/examples.md",
            "---\ntitle: Build tools\nsubtitle: C++ and CMake\ndate: 2024-01-11\n---\n"
            "## Compilation\n\n~~~cpp\n" + "int n = 1 < 2;\n" * 37 +
            "~~~\n\n## Output\n\n~~~text\nA\n\nB\n~~~\n",
        )
        self.write("technology/intro.md", "---\ntitle: Intro\ndate: 2024-01-10\n---\nBody.\n")
        self.build()
        page = self.html("technology/examples/")
        self.assertIn('<span class="paper-heading-detail">C++ and CMake</span>', page)
        self.assertIn("<title>Build tools · C++ and CMake · Publishing test</title>", page)
        self.assertIn("2 节", page)
        self.assertIn("2 个代码块", page)
        self.assertIn("共 40 行", page)
        self.assertNotIn(" 分钟", page)
        self.assertIn('name="wrap"', page)
        self.assertIn('name="fold" checked', page)
        self.assertIn('name="face" value="sans" checked', page)
        self.assertIn("较早文章", page)
        self.assertNotIn("较新文章", page)
        self.assertIn("较新文章", self.html("technology/intro/"))

    def test_mobile_phrase_breaks_preserve_the_full_plain_text_title(self):
        title = "路由详解｜一条链路断了，为什么出口也换了？"
        self.write("csdiy/routing.md", f"---\ntitle: {title}\ndate: 2024-01-10\n---\nBody.\n")
        self.build()
        html = self.html("csdiy/routing/")
        self.assertIn(f"<title>{title} · Publishing test</title>", html)
        self.assertIn('<span class="paper-phrase">一条链路断了，</span>', html)
        self.assertIn('<span class="paper-phrase">为什么出口也换了？</span>', html)
        self.assertEqual(self.titles("csdiy/")["csdiy/routing/"], title)

    def test_essay_keeps_a_single_column_and_plain_text_controls(self):
        self.write(
            "blog/essay.md", "---\ntitle: A walk｜Spring\ndate: 2024-01-10\n---\n"
            "## Morning\n\n### Park\n\n## Noon\n\n## Evening\n\nBack home.\n",
        )
        self.build()
        html = self.html("blog/essay/")
        self.assertIn("paper-article--essay", html)
        self.assertIn('A walk<span class="paper-heading-detail">Spring</span>', html)
        self.assertIn('name="face" value="serif" checked', html)
        self.assertIn(" 分钟", html)
        self.assertNotIn("data-dockable", html)
        self.assertNotIn('name="wrap"', html)
        self.assertNotIn('name="fold"', html)

    def test_enabled_encryption_does_not_expose_body_in_lists_or_search(self):
        configuration = yaml.safe_load(self.config_path.read_text("utf-8"))
        configuration["plugins"].append({"encryptcontent": {
            "enabled": True,
            "global_password": "",
            "search_index": "encrypted",
        }})
        self.config_path.write_text(yaml.safe_dump(configuration), encoding="utf-8")
        body_marker = "PRIVATE_BODY_SENTINEL_847291"
        self.write(
            "technology/protected.md",
            "---\ntitle: Protected fixture\ndate: 2026-03-04\n"
            "password: temporary-fixture-password-9vHaZ7!\n---\n"
            f"{body_marker}\n",
        )
        self.build()

        # Only the explicitly enabled encryption mode is covered. A password
        # field alone does not enable this optional MkDocs plugin.
        self.assertTrue((self.site / "technology/protected/index.html").exists())
        self.assertIn("Protected fixture", self.html("archive/"))
        for html_file in self.site.rglob("*.html"):
            self.assertNotIn(body_marker, html_file.read_text("utf-8"), str(html_file))
        self.assertNotIn(body_marker, (self.site / "search/search_index.json").read_text("utf-8"))
        self.assertNotIn("technology/protected/", self.search_locations())


class DateParsingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("blog_under_test", ROOT / "hooks/blog.py")
        cls.hook = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.hook
        spec.loader.exec_module(cls.hook)

    def test_new_series_fragments_keep_distinct_names_and_categories(self):
        slug = self.hook._series_id
        self.assertEqual(slug("csdiy", "CS 168"), "cs168")
        names = ["C++", "C#", "C", "C_2b__2b_", "课 程", "课程", "测试/名称", 'a#%"?']
        fragments = [slug("csdiy", name) for name in names]
        self.assertEqual(len(set(fragments)), len(names))
        for fragment in fragments:
            self.assertRegex(fragment, r"^[\w-]+$")
        self.assertNotEqual(slug("views", "随笔"), slug("blog", "随笔"))

    def test_supported_dates_and_invalid_values(self):
        for value in ("2026.3.4", "2026-03-04", date(2026, 3, 4),
                      datetime(2026, 3, 4, 12, 30)):
            with self.subTest(value=value):
                self.assertEqual(self.hook.parse_date(value), date(2026, 3, 4))
        for value in (None, "", "not a date", "2026.2.30", "2026-13-01"):
            with self.subTest(value=value):
                self.assertIsNone(self.hook.parse_date(value))


if __name__ == "__main__":
    unittest.main()
