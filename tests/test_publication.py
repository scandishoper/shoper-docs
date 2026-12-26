"""Exercise both successful and rejected publication inputs."""

from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from bs4 import BeautifulSoup
from PIL import Image

from hooks.media import variants
from scripts.check_site import inspect_prose, inspect_site


class MediaTests(unittest.TestCase):
    def test_preview_widths_and_original_are_independent(self):
        output = BytesIO()
        # Uncompressed PNG is intentional so this is independent of codec versions.
        Image.new("RGB", (1560, 780), "navy").save(output, "PNG", compress_level=0)
        source = output.getvalue()
        dimensions, previews = variants(source)
        self.assertEqual(dimensions, (1560, 780))
        self.assertEqual([width for width, _, _ in previews], [720, 1320])
        for width, name, data in previews:
            self.assertRegex(name, rf"^assets/preview/[0-9a-f]{{16}}-{width}\.webp$")
            self.assertLess(len(data), len(source))
            with Image.open(BytesIO(data)) as preview:
                self.assertEqual(preview.size, (width, width // 2))
        self.assertEqual(source, output.getvalue())

    def test_animated_images_are_not_flattened(self):
        output = BytesIO()
        frames = [Image.new("RGB", (32, 18), color) for color in ("blue", "yellow")]
        frames[0].save(output, "GIF", save_all=True, append_images=frames[1:])
        self.assertEqual(variants(output.getvalue()), ((32, 18), []))


class PreflightTests(unittest.TestCase):
    def test_literal_examples_do_not_look_like_markdown_errors(self):
        doc = BeautifulSoup(
            '<div><pre><code>**bold**</code></pre><code>$$x$$</code>'
            r'<span class="arithmatex">\(x+1\)</span><p>正常的段落</p></div>', "html.parser")
        problems = []
        inspect_prose(doc.div, problems.append)
        self.assertEqual(problems, [])
        bad = BeautifulSoup(
            '<div><style>body { margin: 0 }</style><p>一段**加粗**文字</p>'
            '<p>$ a $</p><span class="arithmatex">x</span></div>', "html.parser")
        inspect_prose(bad.div, problems.append)
        self.assertEqual(len(problems), 4)

    def test_preflight_follows_fragments_and_responsive_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "search").mkdir()
            (site / "search/search_index.json").write_text('{"docs": []}', "utf-8")
            (site / "sitemap.xml").write_text("<urlset/>", "utf-8")
            (site / "original.png").touch()
            home = site / "index.html"
            page = ('<meta name="robots" content="noindex"><link rel="canonical" href="https://example.com/">'
                    '<h1 id="提问">Test</h1><a href="#%E6%8F%90%E9%97%AE"></a>'
                    '<div class="paper-body"><img src="original.png" width="1" height="1" alt="流程图"></div>')
            home.write_text(page, "utf-8")
            self.assertEqual(inspect_site(site)[0], [])
            home.write_text(page.replace('alt="流程图"', 'alt="111" srcset="missing.webp 720w"')
                            + '<h1>Bad</h1><a href="#deleted"></a><a href="https://blog.scandidreams.top/"></a>', "utf-8")
            errors = "\n".join(inspect_site(site)[0])
            for fragment in ("image description", "missing.webp", "single h1", "#deleted", "obsolete link"):
                self.assertIn(fragment, errors)
