"""Build the blog's navigation and reading indexes directly from Markdown files.

Only the six content directories below are editorial categories. A new Markdown
file anywhere beneath one of them is a post; an ``index.md`` is a landing page.
The source path remains the URL, so existing links and URL-based comments survive.
No generated Markdown is written back into ``docs``.
"""

from __future__ import annotations

from datetime import date, datetime
from itertools import groupby, islice
from html import escape, unescape
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
from typing import Any
from urllib.parse import urljoin, urlsplit

from markupsafe import escape as escape_attribute
from mkdocs.plugins import event_priority
from mkdocs.structure.files import File, Files, InclusionLevel
from mkdocs.utils.meta import get_data


TOPICS = (
    ("algorithms", "算法与题解", "从基础算法到比赛题解，记下思路与实现。"),
    ("cs", "CS 自学", "系统、网络、C++ 和数据库的自学笔记。"),
    ("technology", "技术实践", "从搭博客到写 CMake，记录折腾工具的过程。"),
    ("life", "随笔与看法", "大学生活的片段，还有写给自己的周记。"),
)

CATEGORIES = (
    ("algo", "算法笔记", "algorithms"),
    ("solutions", "题解", "algorithms"),
    ("csdiy", "CS 自学", "cs"),
    ("technology", "技术实践", "technology"),
    ("views", "看法", "life"),
    ("blog", "生活随笔", "life"),
)

PAGE_DESCRIPTIONS = {
    "topics.md": "按专题找文章，从算法与题解、CS 自学、技术实践和生活随笔进入各个系列。",
    "archive.md": "按时间翻阅 shoper 的全部文章，可以按年份、月份和专题缩小范围。",
    "algo/index.md": "算法笔记，从基础算法、数据结构到图论、数论和动态规划。",
    "solutions/index.md": "比赛和练习中的题解，记录读题、推导、实现和复盘的过程。",
    "views/index.md": "我对大学生活、学习选择和参加竞赛的一些想法。",
    "blog/index.md": "周记和日常随笔，记下在学校里经历的小事和当时的心情。",
}

# Paths and learning order are editorial choices, independent of post dates.
# Unlisted series get a stable, category-scoped fragment automatically.
SERIES_IDS = {
    "algo": {
        "基础算法": "fundamentals",
        "数据结构": "data-structures",
        "数论": "number-theory",
        "图论": "graphs",
        "动态规划": "dynamic-programming",
    },
    "csdiy": {
        "CSAPP": "csapp",
        "CS 168": "cs168",
        "CS106L": "cs106l",
        "CMU 15-445": "cmu-15-445",
    },
    "blog": {"学期与杂谈": "reflections", "周记": "weekly"},
}

# Resolve old bookmarks against the last published order, even after a new
# series appears. The category indexes did not all use the same numbering.
LEGACY_FRAGMENTS = {
    "algorithms": ("data-structures", "number-theory", "solutions", "fundamentals", "graphs", "dynamic-programming"),
    "algo": ("data-structures", "number-theory", "fundamentals", "graphs", "dynamic-programming"),
    "solutions": ("solutions",),
    "cs": ("csapp", "cs168", "cmu-15-445", "cs106l"),
    "technology": ("technology",),
    "life": ("views", "reflections", "weekly"),
    "views": ("views",),
    "blog": ("reflections", "weekly"),
}

# Category indexes that already cover an entire topic have one public home.
ALIASES = {"csdiy": "cs", "technology": "technology"}


# A one-time migration of the old hand-maintained navigation. This never needs
# extending: new posts can declare `series`/`order`, or live in a series folder.
LEGACY_SERIES = {
    "algo": {
        "基础算法": ("p2", "p1", "p5", "p16", "p11", "p9", "p14", "p6"),
        "动态规划": ("p13",),
        "数据结构": ("p12", "p4", "p8", "p3", "p56", "p61"),
        "数论": ("p10", "p15", "p57", "p58", "p59"),
        "图论": ("p7",),
    },
    "csdiy": {
        "CSAPP": ("p34", "p55", "p66"),
        "CS106L": ("p54", "p60"),
        "CMU 15-445": ("p62",),
    },
    "blog": {
        "学期与杂谈": ("p28", "p30", "p31", "p33", "p29", "p32", "p65"),
        "周记": ("p18", "p21", "p22", "p23", "p24", "p25", "p26", "p27", "p19", "p20"),
    },
}

_LEGACY = {
    f"{category}/{stem}.md": (series, position)
    for category, groups in LEGACY_SERIES.items()
    for series, stems in groups.items()
    for position, stem in enumerate(stems, 1)
}

# Replaced on every on_files call, including live-reload builds after deletion.
_posts: list[dict[str, Any]] = []
_topics: list[dict[str, Any]] = []
_categories: list[dict[str, Any]] = []
_archives: list[dict[str, Any]] = []
_post_by_source: dict[str, dict[str, Any]] = {}
_landing_by_source: dict[str, dict[str, Any]] = {}


def parse_date(value: Any) -> date | None:
    """Accept YAML dates, datetimes, dotted dates, and non-zero-padded dates."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    value = value.strip()
    match = re.fullmatch(r"(\d{4})[.-](\d{1,2})[.-](\d{1,2})", value)
    if match:
        try:
            return date(*(int(part) for part in match.groups()))
        except ValueError:
            return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _is_draft(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.strip().lower() == "true")


def _first_heading(markdown: str) -> str | None:
    """Find a real ATX H1, ignoring fenced examples and HTML comments."""
    markdown = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    fence = None
    fence_size = 0
    for line in markdown.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            run = marker.group(1)
            if fence is None:
                fence, fence_size = run[0], len(run)
            elif run[0] == fence and len(run) >= fence_size:
                fence = None
            continue
        if fence is not None:
            continue
        heading = re.match(r"^ {0,3}#[ \t]+(.+?)\s*$", line)
        if heading:
            title = re.sub(r"\s+#+\s*$", "", heading.group(1))
            title = re.sub(r"\s*\{[^{}]*\}\s*$", "", title)
            title = re.sub(r"!?\[([^]]+)\]\([^)]*\)", r"\1", title)
            return title.strip("`*_ ") or None
    return None


def _git_creation_date(file: File, docs_dir: Path) -> date | None:
    """Follow renames to the oldest commit; untracked/staged files have no log."""
    # A WSL checkout accessed through Windows can have a different owner. Trust
    # only this checkout for this command, without changing global Git settings.
    repository = next((path for path in (docs_dir, *docs_dir.parents) if (path / ".git").exists()), None)
    if repository is None:
        return None
    try:
        result = subprocess.run(
            [
                "git", "-c", f"safe.directory={repository.as_posix()}",
                "-C", str(docs_dir), "log", "--follow", "--format=%aI",
                "--", file.src_uri,
            ],
            check=False, capture_output=True, text=True, encoding="utf-8", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    dates = [parse_date(line) for line in result.stdout.splitlines()]
    return next((value for value in reversed(dates) if value is not None), None)


def _post_date(metadata: dict, file: File, docs_dir: Path) -> date:
    explicit = parse_date(metadata.get("date"))
    if explicit is not None:
        return explicit
    historical = _git_creation_date(file, docs_dir)
    if historical is not None:
        return historical
    # This is primarily for new, untracked files. CI must fetch full Git history
    # so previously published undated posts keep their original publication day.
    return datetime.fromtimestamp(Path(file.abs_src_path).stat().st_mtime).date()


def _order(value: Any) -> int | float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def _series_info(metadata: dict, source: str) -> tuple[str, int | float | None]:
    old_series, old_order = _LEGACY.get(source, ("", None))
    path = PurePosixPath(source)
    folder_series = path.parent.name if len(path.parts) > 2 else ""
    series = str(metadata.get("series") or "").strip() if "series" in metadata else old_series or folder_series
    order = _order(metadata.get("order")) if "order" in metadata else (old_order if series == old_series else None)
    return series, order


def _series_sort(post: dict) -> tuple:
    return (post["order"] if post["order"] is not None else math.inf, post["date"], post["source"])


def _series_id(category: str, series: str) -> str:
    if not series:
        return category
    known = SERIES_IDS.get(category, {})
    if series in known:
        return known[series]
    # Keep Unicode words readable and escape punctuation without conflating
    # different names such as "C++", "C#" and "C".
    slug = re.sub(r"[^\w-]|_", lambda match: f"_{ord(match[0]):x}_", series)
    return f"{category}-{slug}"


def _groups(posts: list[dict]) -> list[dict]:
    """Group one category by series, preserving newest-first for standalone posts."""
    if not posts:
        return []
    series_order = list(SERIES_IDS.get(posts[0]["category_id"], {}))
    groups: dict[str, list[dict]] = {}
    for post in posts:
        groups.setdefault(post["series"], []).append(post)
    names = [name for name in series_order if name in groups]
    names.extend(sorted(set(groups) - set(names) - {""}))
    if "" in groups:
        names.append("")
    return [
        {
            "id": groups[name][0]["group_id"],
            "title": name or groups[name][0]["category"],
            "is_series": bool(name),
            "course_url": groups[name][0].get("course_url"),
            "posts": sorted(groups[name], key=_series_sort) if name else groups[name],
        }
        for name in names
    ]


def _mark_editions(posts: list[dict]) -> None:
    # Group only same-day, same-title posts. Never merge their URLs, comments
    # or search records. Avoid storing whole posts inside other posts.
    for _, items in groupby(posts, key=lambda post: (post["date"], post["title"])):
        matches = list(items)
        if len(matches) < 2:
            continue
        editions = [
            {"url": item["url"], "label": item["edition"] or item["category"] + "版"}
            for item in matches
        ]
        for item, edition in zip(matches, editions):
            item["editions"] = editions
            item["list_title"] = f"{item['title']} · {edition['label']}"


def _generated_page(files: Files, config, source: str, title: str, template: str) -> File:
    existing = files.get_file_from_path(source)
    if existing is not None:
        return existing
    file = File.generated(
        config, source,
        content=f"---\ntitle: {title}\ntemplate: {template}\nsearch:\n  exclude: true\n---\n",
    )
    files.append(file)
    return file


@event_priority(100)
def on_files(files: Files, *, config) -> Files:
    """Discover posts, remove drafts, and build all derived navigation data."""
    global _posts, _topics, _categories, _archives, _post_by_source, _landing_by_source
    _posts, _topics, _categories, _archives = [], [], [], []
    _post_by_source, _landing_by_source = {}, {}
    docs_dir = Path(config["docs_dir"])
    category_definitions = {key: (title, topic_id) for key, title, topic_id in CATEGORIES}
    topic_definitions = {key: (title, description) for key, title, description in TOPICS}
    sources: list[tuple[File, str, dict]] = []

    for file in list(files.documentation_pages()):
        markdown, metadata = get_data(file.content_string)
        if _is_draft(metadata.get("draft")):
            files.remove(file)
            continue
        sources.append((file, markdown, metadata))

    _generated_page(files, config, "topics.md", "专题", "topics.html")
    _generated_page(files, config, "archive.md", "归档", "archive.html")
    topic_files = {
        key: _generated_page(files, config, f"topics/{key}.md", title, "topic.html")
        for key, title, _ in TOPICS
    }
    category_files = {
        key: _generated_page(files, config, f"{key}/index.md", title, "topic.html")
        for key, title, _ in CATEGORIES
    }

    category_urls = {
        key: topic_files[ALIASES[key]].url if key in ALIASES else file.url
        for key, file in category_files.items()
    }

    for file, markdown, metadata in sources:
        path = PurePosixPath(file.src_uri)
        category_id = path.parts[0]
        if category_id not in category_definitions or path.name.lower() == "index.md":
            continue
        category_title, topic_id = category_definitions[category_id]
        topic_title, _ = topic_definitions[topic_id]
        published = _post_date(metadata, file, docs_dir)
        # Only an explicit editorial date counts. A migration or style edit
        # changes Git timestamps without refreshing the article's advice.
        updated = parse_date(metadata.get("updated"))
        if "updated" in metadata and (not updated or updated < published):
            raise ValueError(f"{file.src_uri}: updated must be a date on or after publication")
        series, order = _series_info(metadata, file.src_uri)
        title = str(metadata.get("title") or "").strip() or _first_heading(markdown) or path.stem
        text = re.sub(r"```.*?```|~~~.*?~~~", "", markdown, flags=re.S)
        reading_minutes = max(1, math.ceil(len(re.findall(r"[\u3400-\u9fff]", text)) / 400 + len(re.findall(r"\b[A-Za-z]+\b", text)) / 200))
        languages = set(re.findall(r"(?im)^\s*(?:`{3,}|~{3,})[ \t]*([a-z][\w+#.-]*)", markdown))
        group_id = _series_id(category_id, series)
        category_url = category_urls[category_id]
        course = files.get_file_from_path(f"courses/{group_id}.md") if category_id == "csdiy" and series else None
        series_url = f"{topic_files[topic_id].url}#{group_id}" if series else category_url
        subtitle = str(metadata.get("subtitle") or "").strip()
        post = {
            "title": title,
            "subtitle": subtitle,
            "list_title": f"{title} · {subtitle}" if subtitle else title,
            "edition": str(metadata.get("edition") or "").strip(),
            "url": file.url,
            "source": file.src_uri,
            "date": published.isoformat(),
            "updated": updated.isoformat() if updated else None,
            "date_display": f"{published.year}年{published.month}月{published.day}日",
            "date_short": published.strftime("%m.%d"),
            "year": published.year,
            "category": category_title,
            "category_id": category_id,
            "category_url": category_url,
            "group_id": group_id,
            "series_url": course.url if course else series_url,
            "course_url": course.url if course else None,
            "topic": topic_title,
            "topic_id": topic_id,
            "topic_url": topic_files[topic_id].url,
            "summary": str(metadata.get("summary") or "").strip(),
            "review": str(metadata.get("review") or "").strip(),
            "protected": bool(metadata.get("password") or metadata.get("password_file")),
            "series": series,
            "order": order,
            "reading_minutes": reading_minutes,
            "languages": sorted(languages - {"text", "plain", "plaintext"}),
        }
        _posts.append(post)

    # Stable alphabetical/source tie-breakers make same-day builds reproducible.
    _posts.sort(key=lambda post: (post["title"], post["source"]))
    _posts.sort(key=lambda post: post["date"], reverse=True)
    _mark_editions(_posts)
    _post_by_source = {post["source"]: post for post in _posts}

    for key, title, topic_id in CATEGORIES:
        posts = [post for post in _posts if post["category_id"] == key]
        category = {
            "id": key, "title": title, "description": topic_definitions[topic_id][1],
            "url": category_urls[key],
            "parent_url": topic_files[topic_id].url, "parent_title": topic_definitions[topic_id][0],
            "redirect_url": category_urls[key] if key in ALIASES else None,
            "posts": posts, "groups": _groups(posts),
            "count": len(posts), "topic_id": topic_id,
        }
        _categories.append(category)
        _landing_by_source[f"{key}/index.md"] = category

    for key, title, description in TOPICS:
        posts = [post for post in _posts if post["topic_id"] == key]
        categories = [category for category in _categories if category["topic_id"] == key]
        topic = {
            "id": key, "title": title, "description": description,
            "url": topic_files[key].url, "posts": posts, "count": len(posts),
            "categories": categories,
            "groups": [group for category in categories for group in category["groups"]],
        }
        _topics.append(topic)
        _landing_by_source[f"topics/{key}.md"] = topic

    # A nested folder's optional index is also an automatic landing page.
    for file, _, metadata in sources:
        path = PurePosixPath(file.src_uri)
        if len(path.parts) <= 2 or path.parts[0] not in category_definitions or path.name.lower() != "index.md":
            continue
        prefix = str(path.parent) + "/"
        posts = [post for post in _posts if post["source"].startswith(prefix)]
        _landing_by_source[file.src_uri] = {
            "id": str(path.parent), "title": str(metadata.get("title") or path.parent.name),
            "description": str(metadata.get("description") or ""),
            "url": file.url, "posts": posts, "groups": _groups(posts), "count": len(posts),
        }

    for landing in _landing_by_source.values():
        key = landing["id"]
        fragments = LEGACY_FRAGMENTS.get(ALIASES.get(key, key), ())
        landing["legacy_fragments"] = {slug: i for i, slug in enumerate(fragments, 1)}

    for year in sorted({post["year"] for post in _posts}, reverse=True):
        _archives.append({"year": year, "posts": [post for post in _posts if post["year"] == year]})

    # Four top-level destinations; descendants still get proper MkDocs Pages,
    # breadcrumbs and URL resolution even though the front end has no sidebar.
    topic_nav = [{"专题": "topics.md"}]
    for topic in _topics:
        children = [{topic["title"]: f"topics/{topic['id']}.md"}]
        for category in topic["categories"]:
            category_children = [{category["title"]: f"{category['id']}/index.md"}]
            category_children.extend({post["title"]: post["source"]} for post in category["posts"])
            children.append({category["title"]: category_children})
        topic_nav.append({topic["title"]: children})
    config["nav"] = [{"文章": "index.md"}, {"专题": topic_nav}, {"归档": "archive.md"}]
    if files.get_file_from_path("about.md") is not None:
        config["nav"].append({"关于": "about.md"})

    managed = set(_post_by_source) | {"index.md", "about.md", "archive.md", "topics.md"}
    managed.update(f"{key}/index.md" for key, _, _ in CATEGORIES)
    managed.update(f"topics/{key}.md" for key, _, _ in TOPICS)
    for file in files.documentation_pages():
        if file.src_uri not in managed:
            file.inclusion = InclusionLevel.NOT_IN_NAV
    return files


@event_priority(100)
def on_page_markdown(markdown: str, *, page, config, files) -> str:
    post = _post_by_source.get(page.file.src_uri)
    landing = _landing_by_source.get(page.file.src_uri)
    if post:
        page.meta["title"] = post["title"]
        page.meta["date"] = post["date"]
    elif landing:
        page.meta["template"] = "topic.html"
        page.meta["title"] = landing["title"]
        page.meta["description"] = PAGE_DESCRIPTIONS.get(page.file.src_uri, landing["description"])
        page.meta["comments"] = False
        page.meta["search"] = {"exclude": True}
        if landing.get("redirect_url") and config.get("site_url"):
            page.canonical_url = urljoin(config["site_url"], landing["redirect_url"])
    return markdown


def on_page_content(html: str, *, page, config, files) -> str:
    """Keep the visible friend list and its searchable headings in sync."""
    if not page.meta.get("friends"):
        return html
    friends = []
    for item in page.meta["friends"]:
        url = urlsplit(item["url"])
        if url.scheme not in ("https", "http") or not url.hostname:
            raise ValueError(f"{page.file.src_uri}: expected an absolute friend URL")
        friends.append({**item, "domain": url.hostname})
    template = config.theme.get_env().get_template("partials/friends.html")
    return html + template.render(friends=friends)


def on_template_context(context: dict, *, template_name, config):
    if template_name == "404.html":
        # Only offer known, still published destinations on the current site.
        mapping = Path(config["docs_dir"]).parent / "data/legacy-comment-paths.json"
        if mapping.is_file():
            paths = json.loads(mapping.read_text(encoding="utf-8"))
            context["legacy_destinations"] = {
                path: _post_by_source[source] for path, source in paths.items()
                if source in _post_by_source
            }
    if template_name == "sitemap.xml":
        context["pages"] = [
            file for file in context["pages"]
            if file.src_uri != "reading.md" and not _landing_by_source.get(file.src_uri, {}).get("redirect_url")
        ]
    return context


def _heading_phrases(text: str) -> list[str]:
    """Give narrow screens a natural break without changing the title or URL."""
    if not text:
        return []
    parts = re.split(r"(?<=[，？])(?=.)|(?=（.+）$)", text, maxsplit=1)
    if len(parts) == 1 and text.startswith("从"):
        parts = re.split("(?=到)", text, maxsplit=1)
    return parts


def _reading_view(page, post: dict) -> dict:
    """Use one title and one outline. Do not regenerate any Markdown IDs."""
    body = page.content
    outline = list(page.toc)
    title_id = None
    leading = re.match(r"^\s*<h([1-6])\b[^>]*>.*?</h\1>", body, re.S)
    if leading and outline:
        first = outline[0]
        # Some early posts start with a repeated title written as an H2.
        if first.level == 1 or unescape(first.title).strip() == post["title"]:
            title_id = first.id
            outline = list(first.children) + outline[1:]
            body = body[leading.end():]

    # A legacy note can jump from H2 to H4, or use several H1s. Map its
    # rendered headings onto the actual nesting in Markdown's table of contents.
    levels = {}

    def collect(items, depth):
        for item in items:
            if item.level != depth:
                levels[item.id] = depth
            collect(item.children, min(depth + 1, 6))

    collect(outline, 2)
    if levels:
        def normalize(match):
            level, attributes, anchor, content = match.groups()
            rank = levels.get(unescape(anchor), level)
            return f"<h{rank}{attributes}>{content}</h{rank}>"

        body = re.sub(r'<h([1-6])(\b[^>]*?\bid="([^"]*)"[^>]*)>(.*?)</h\1>', normalize, body, flags=re.S)

    # Count rendered examples, not fence markers (nested fences, both fence
    # styles, and snippets included by extensions all work the same way).
    blocks = re.findall(r"<pre\b[^>]*>(.*?)</pre>", body, re.S)
    lines = sum(len(unescape(re.sub(r"<[^>]+>", "", block)).splitlines()) for block in blocks)
    title = post["title"]
    subtitle = post["subtitle"]
    if not subtitle and "｜" in title:
        title, subtitle = title.split("｜", 1)
    return {
        "body": body, "title_id": title_id,
        "title": _heading_phrases(title), "subtitle": _heading_phrases(subtitle),
        "outline": outline, "sections": len(outline),
        "blocks": len(blocks), "lines": lines,
        "dockable": post["topic_id"] != "life" and (len(outline) >= 3 or any(item.children for item in outline)),
    }


def _plain_text(fragment: str) -> str:
    """Discard formatting, without joining words split by block-level tags."""
    fragment = re.sub(r"</?(?:p|li|[ou]l|div|pre|td|th|tr|br|blockquote|h[1-6])\b[^>]*>", " ", fragment, flags=re.I)
    text = unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\u200b", "")
    return " ".join(text.split())


def _description(page, post: dict | None, config) -> str:
    """Descriptions are independent of the optional lead paragraph."""
    meta = page.meta
    if post and post["protected"]:
        return post["list_title"]
    rss = meta.get("rss")
    for value in (meta.get("description"), meta.get("summary"),
                  rss.get("feed_description") if isinstance(rss, dict) else None):
        if value and str(value).strip():
            return " ".join(str(value).split())
    if not post:
        return PAGE_DESCRIPTIONS.get(page.file.src_uri) or config.get("site_description") or page.title or config["site_name"]

    # Skip examples and formula source, even in a post that opens with code.
    content = re.sub(r"<(pre|script|style|table|svg)\b[^>]*>.*?</\1>", "", page.content, flags=re.S | re.I)
    content = re.sub(r'<(span|div) class="arithmatex">.*?</\1>', "", content, flags=re.S)
    paragraphs = (_plain_text(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", content, re.S))
    excerpt = " ".join(islice((p for p in paragraphs if len(p) > 8), 4))
    if len(excerpt) < 22:
        headings = re.findall(r"<h[2-6]\b[^>]*>(.*?)</h[2-6]>", content, re.S)
        topics = "、".join(_plain_text(h).rstrip("¶") for h in headings[:4])
        excerpt = " · ".join(filter(None, [post["list_title"], topics or excerpt or post["category"]]))
    if len(excerpt) <= 126:
        return excerpt
    endings = list(re.finditer(r"[。？！…]", excerpt[:126]))
    if endings and endings[-1].end() >= 40:
        return excerpt[:endings[-1].end()]
    return excerpt[:120].rstrip(" ，。、,") + "…"


def on_page_context(context: dict, *, page, config, nav) -> dict:
    post = _post_by_source.get(page.file.src_uri)
    description = _description(page, post, config)
    # Material renders the description attribute without its own escape filter.
    page.meta["description"] = escape_attribute(description)
    context["paper_description"] = description
    context["has_math"] = 'class="arithmatex"' in page.content
    if page.meta.get("template") == "course.html":
        groups = _landing_by_source["topics/cs.md"]["groups"]
        courses = [group for group in groups if group["course_url"]]
        course = next((group for group in courses if group["course_url"] == page.url), None)
        if not course:
            raise ValueError(f"{page.file.src_uri}: no published notes match this course ID")
        context.update(course=course, courses=courses)
    if page.is_homepage:
        # Two posts can share both a headline and a publication date. Keep
        # their distinct links together on the short home index only.
        rows = groupby(_posts, key=lambda item: (item["date"], item["title"]))
        context["home_posts"] = [next(items) for _, items in islice(rows, 12)]
    series_posts: list[dict] = []
    previous = following = series_position = None
    if post:
        if post["series"]:
            series_posts = sorted(
                [candidate for candidate in _posts if candidate["category_id"] == post["category_id"] and candidate["series"] == post["series"]],
                key=_series_sort,
            )
        siblings = series_posts or [candidate for candidate in _posts if candidate["category_id"] == post["category_id"]]
        position = siblings.index(post)
        if series_posts:
            series_position = position + 1
        previous = siblings[position - 1] if position > 0 else None
        following = siblings[position + 1] if position + 1 < len(siblings) else None
    context.update(
        blog_posts=_posts,
        blog_topics=_topics,
        blog_categories=_categories,
        blog_archives=_archives,
        blog_post=post,
        reading=_reading_view(page, post) if post else None,
        blog_topic=_landing_by_source.get(page.file.src_uri),
        blog_series_posts=series_posts,
        blog_series_position=series_position,
        blog_prev=previous,
        blog_next=following,
        posts_count=len(_posts),
    )
    return context


@event_priority(-100)
def on_post_build(*, config):
    """Annotate only the pages Material actually wrote to its public index."""
    path = Path(config["site_dir"]) / "search" / "search_index.json"
    if "material/search" not in config.plugins or not path.is_file():
        return
    index = json.loads(path.read_text(encoding="utf-8"))
    posts = {post["url"]: post for post in _posts}
    for entry in index["docs"]:
        # One record per page, followed by its individual section anchors.
        # Never append content from drafts or pages excluded from search.
        # Keep searchable code and punctuation, discard only formatting.
        # Material consumes escaped HTML, including literal C++ angle brackets.
        entry["text"] = escape(_plain_text(entry.get("text", "")), quote=False)
        post = posts.get(entry["location"])
        if post:
            entry["article"] = {
                key: post[key] for key in ("date", "series", "category", "topic", "languages")
            }
            entry["article"]["title"] = post["list_title"]
    path.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
