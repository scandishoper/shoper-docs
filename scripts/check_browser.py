"""Exercise the public build on a narrow screen. No server or external services."""

import json
import mimetypes
import os
from pathlib import Path
import shutil
import sys
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright


def check(site: Path):
    site = site.resolve()
    origin = "https://blog.shoper.work"
    errors, requests = [], []
    types = {".js": "text/javascript", ".webp": "image/webp", ".svg": "image/svg+xml"}

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != urlsplit(origin).hostname:
            # The public site can use a CDN. CI keeps all data inside this build.
            return route.abort()
        requests.append(url.path)
        path = (site / unquote(url.path).lstrip("/")).resolve()
        if path.is_dir():
            path /= "index.html"
        if not path.is_relative_to(site) or not path.is_file():
            errors.append(f"missing local request {url.path}")
            return route.abort()
        mime = types.get(path.suffix) or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        route.fulfill(content_type=mime, body=path.read_bytes())

    search = json.loads((site / "search/search_index.json").read_text("utf-8"))
    posts = [row["location"] for row in search["docs"] if "article" in row]
    courses = [p.parent.relative_to(site).as_posix() + "/" for p in (site / "courses").glob("*/index.html")]
    assert posts, "no public articles in search"
    # Sample actual posts so renaming an article doesn't break this check.
    sizes = {path: (site / unquote(path) / "index.html").stat().st_size for path in posts}
    longest = max(posts, key=sizes.get)
    sample = {max((path for path in posts if path.split("/")[0] == section), key=sizes.get)
              for section in {path.split("/")[0] for path in posts}}
    with sync_playwright() as playwright:
        channel = os.getenv("BROWSER_CHANNEL") or ("chrome" if shutil.which("google-chrome") else None)
        browser = playwright.chromium.launch(channel=channel, headless=True)
        page = browser.new_page(viewport={"width": 320, "height": 740}, locale="zh-CN")
        page.route("**/*", serve)
        page.on("pageerror", lambda error: errors.append(f"{page.url}: {error}"))
        page.set_default_timeout(10000)

        def visit(path):
            page.goto(origin + "/" + path, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            width = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            assert width <= 1, f"{path}: overflows by {width}px"
            expect(page.locator("h1")).to_have_count(1)

        visit("")
        page.locator("[data-paper-search]").first.click()
        assert not any("search_index" in path for path in requests), "search index loaded before typing"
        query = page.locator("#paper-search input").first
        query.fill("CS 168")
        expect(page.locator("#paper-search ol a").first).to_be_visible()
        query.fill("C++")
        expect(page.locator("#paper-search ol a").first).to_be_visible()
        page.keyboard.press("Escape")
        assert sum("search_index" in path for path in requests) == 1

        for path in ["archive/", "topics/", "topics/cs/", "about/", "reading/", *courses, *sorted(sample)]:
            visit(path)

        visit(longest)
        mark = page.locator(".paper-bookmark")
        mark.click()
        expect(mark).to_have_attribute("aria-pressed", "true")
        page.evaluate("scrollTo(0, document.querySelector('.paper-body').offsetHeight * .4)")
        page.wait_for_function("""key => {
            const item = JSON.parse(localStorage.getItem("paper:reading:v1"))?.recent[key];
            return item?.percent > 0 && item.percent < 100;
        }""", arg=longest)
        visit("")
        page.locator(".paper-continue a").click()
        page.wait_for_url(origin + "/" + longest)
        page.wait_for_function("scrollY > 100")
        visit("reading/")
        page.locator("[data-view=saved]").click()
        expect(page.locator(".paper-shelf li")).to_have_count(1)
        page.locator("[data-remember]").uncheck()
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("[data-clear]").click()
        expect(page.locator(".paper-shelf li")).to_have_count(1)
        page.locator("[data-view=recent]").click()
        expect(page.locator(".paper-shelf li")).to_have_count(0)
        page.locator("[data-view=saved]").click()
        page.locator("[data-remove]").click()
        expect(page.locator(".paper-shelf li")).to_have_count(0)
        page.locator("[data-undo]").click()
        expect(page.locator(".paper-shelf li")).to_have_count(1)
        browser.close()
    assert not errors, "\n".join(errors)
    print(f"Mobile layout, search, progress and bookmarks passed ({len(courses)} courses, {len(sample)} sample posts).")


if __name__ == "__main__":
    check(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
