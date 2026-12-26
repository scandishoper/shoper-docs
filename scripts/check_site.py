"""Check the built public blog, without making network requests."""

from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup


OBSOLETE = {"blog.scandidreams.top", "blog.wustacm.org"}
# Only check rendered prose. Code, comments and TeX are separate languages.
UNRENDERED = re.compile(
    r"\*\*[^*\n]{1,160}\*\*|!?\[[^]\n]{1,120}\]\([^\s)]+\)|"
    r"(?m:^\s*(?:#{1,6}\s+\S|[|][-: |]{3,}[|]\s*$))|"
    r"\$\$|\$[^$\n]{1,200}\$|\\(?:\(|\[|(?:equiv|frac|sqrt|begin|pmod|gcd)\b)"
)


def inspect_prose(body, report):
    for element in body.find_all(["style", "script", "html", "head", "body"]):
        report(f"unexpected <{element.name}> in article body")
    for element in body.find_all(["pre", "code", "kbd", "samp", "textarea", "svg"]):
        element.decompose()
    for formula in body.find_all(class_="arithmatex"):
        text = formula.get_text().strip()
        if (text[:2], text[-2:]) not in {(r"\(", r"\)"), (r"\[", r"\]")} or len(text) <= 4:
            report(f"invalid math delimiters: {text[:70]}")
        formula.decompose()
    for string in body.stripped_strings:
        if UNRENDERED.search(string):
            report(f"unrendered markup: {string[:90]!r}")


def inspect_site(site: Path) -> tuple[list[str], Counter]:
    site = site.resolve()
    errors, links, ids = [], set(), {}
    counts = Counter()
    articles, descriptions, bodies = set(), {}, {}
    index = BeautifulSoup((site / "index.html").read_text("utf-8"), "html.parser")
    base = index.find("link", rel="canonical")["href"]
    root = urlsplit(base)
    if root.scheme != "https" or not root.hostname:
        errors.append(f"invalid site URL: {base}")

    for path in sorted(site.rglob("*.html")):
        name = path.relative_to(site).as_posix()
        url = urljoin(base, name.removesuffix("index.html"))
        counts["pages"] += 1

        def report(message):
            errors.append(f"{name}: {message}")

        doc = BeautifulSoup(path.read_text("utf-8"), "html.parser")
        tags = doc.find_all(True)
        id_counts = Counter(tag["id"] for tag in tags if tag.has_attr("id"))
        ids[name] = set(id_counts)
        for id_, count in id_counts.items():
            if count > 1:
                report(f"duplicate id #{id_}")
        if len(doc.find_all("h1")) != 1:
            report("expected a single h1")
        meta = {tag.get("property") or tag.get("name"): tag.get("content", "").strip()
                for tag in doc.find_all("meta")}
        canonical = doc.find("link", rel="canonical")
        excluded = "noindex" in meta.get("robots", "")
        article = doc.find(class_="paper-article-header")
        body = doc.find(class_="paper-body")
        for tag in tags:
            for attr in ("href", "src", "poster", "data-index"):
                if tag.has_attr(attr):
                    links.add((name, url, tag[attr]))
            if tag.has_attr("srcset") and not tag["srcset"].startswith("data:"):
                for item in tag["srcset"].split(","):
                    if item.strip():
                        links.add((name, url, item.split()[0]))

        if not excluded:
            if not canonical or not meta.get("description"):
                report("missing canonical URL or description")
            for field in ("og:title", "og:description", "og:type", "og:site_name", "og:image", "og:url"):
                if not meta.get(field):
                    report(f"missing {field}")
            if meta.get("og:description") != meta.get("description"):
                report("share and page descriptions differ")
            if canonical and meta.get("og:url") != canonical["href"]:
                report("share and canonical URLs differ")
            if meta.get("og:image"):
                links.add((name, url, meta["og:image"]))

        if article and not excluded:
            articles.add(name.removesuffix("index.html"))
            counts["posts"] += 1
            if not canonical or canonical["href"] != url or meta.get("og:type") != "article":
                report("incorrect article canonical or type")
            description = meta.get("description", "")
            other = descriptions.setdefault(description, name)
            if other != name:
                report(f"same article description as {other}")
            try:
                published = date.fromisoformat(meta.get("article:published_time", ""))
                if "article:modified_time" in meta and date.fromisoformat(meta["article:modified_time"]) < published:
                    report("modified date precedes publication")
            except ValueError:
                report("invalid article date")
            if body is None:
                report("missing article body")
            else:
                text = " ".join(body.stripped_strings)
                if len(text) > 90:
                    digest = sha256(text.encode()).digest()
                    same = bodies.setdefault(digest, name)
                    if same != name:
                        report(f"duplicate article content with {same}")

        has_math = bool(doc.find(class_="arithmatex"))
        if has_math:
            counts["math pages"] += 1
        if has_math != any("tex-mml-chtml.js" in tag.get("src", "") for tag in doc.find_all("script")):
            report("math renderer does not match formula content")
        if body:
            for img in body.find_all("img"):
                if "twemoji" in img.get("class", []):
                    continue
                counts["images"] += 1
                alt = img.get("alt", "").strip()
                if not alt or re.fullmatch(r"\d+|alt text|image|图片|截图", alt, re.I):
                    report(f"missing image description: {img.get('src')}")
                src = urlsplit(img.get("src", ""))
                if not src.path:
                    report("missing image URL")
                if not src.netloc and src.path.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")):
                    if not all(re.fullmatch(r"[1-9]\d*", img.get(key, "")) for key in ("width", "height")):
                        report(f"missing image dimensions: {src.path}")
            inspect_prose(body, report)
        doc.decompose()

    sitemap = ElementTree.parse(site / "sitemap.xml")
    locations = [loc.text for loc in sitemap.findall(".//{*}loc")]
    if len(locations) != len(set(locations)) or urljoin(base, "reading/") in locations:
        errors.append("sitemap.xml: repeated or local-only page")
    for location in locations:
        links.add(("sitemap.xml", base, location))
    search = json.loads((site / "search/search_index.json").read_text("utf-8"))["docs"]
    indexed = set()
    for row in search:
        href = row["location"]
        if "article" in row:
            indexed.add(href)
        if href == "reading/" or href.startswith("reading/#"):
            errors.append("search: local-only reading page in results")
        links.add(("search", base, href))
    for href in sorted(articles):
        if urljoin(base, href) not in locations:
            errors.append(f"{href}: missing from sitemap")
    counts["searchable posts"] = len(indexed)

    files = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    for page, url, href in sorted(links):
        target = urlsplit(urljoin(url, href.strip()))
        if target.hostname in OBSOLETE:
            errors.append(f"{page}: obsolete link to {href}")
        if target.scheme not in ("http", "https") or target.hostname != root.hostname:
            continue
        name = unquote(target.path.removeprefix(root.path))
        if not name or name.endswith("/"):
            name += "index.html"
        anchor = unquote(target.fragment)
        if name not in files:
            errors.append(f"{page}: broken link {href!r} → {name}")
        elif anchor and name in ids and anchor not in ids[name]:
            errors.append(f"{page}: missing anchor {href!r} in {name}")
        counts["local references"] += 1
    return errors, counts


if __name__ == "__main__":
    issues, totals = inspect_site(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
    print(", ".join(f"{n} {key}" for key, n in totals.items()))
    for issue in issues:
        print(issue, file=sys.stderr)
    if issues:
        sys.exit(f"{len(issues)} site check(s) failed")
