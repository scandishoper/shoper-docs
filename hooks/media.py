"""Reserve image space and generate smaller previews for local article images."""

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import PurePosixPath
import re
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup
from mkdocs.exceptions import PluginError
from mkdocs.structure.files import File
from mkdocs.utils import get_relative_url
from PIL import Image, ImageOps, UnidentifiedImageError


@lru_cache(maxsize=96)
def variants(content: bytes):
    """Encode from the original bytes, never from another preview."""
    with Image.open(BytesIO(content)) as original:
        if getattr(original, "is_animated", False):
            return original.size, []
        image = ImageOps.exif_transpose(original)
        w, h = image.size
        previews = []
        if len(content) > 28_000:
            for width in sorted({min(w, 720), min(w, 1320)}):
                height = max(1, round(h * width / w))
                smaller = image.resize((width, height), Image.Resampling.LANCZOS) if width < w else image
                buffer = BytesIO()
                smaller.save(buffer, "WEBP", quality=88, method=4)
                data = buffer.getvalue()
                # The source is still available for zoom, saving and printing.
                if len(data) < len(content) * .9:
                    name = f"assets/preview/{sha256(data).hexdigest()[:16]}-{width}.webp"
                    previews.append((width, name, data))
        return (w, h), previews


def on_page_content(html: str, *, page, config, files) -> str:
    if "<img" not in html or page.meta.get("password") or page.meta.get("password_file"):
        return html

    def enhance(match):
        # Parse just the tag. Re-serializing the article can change code or math.
        img = BeautifulSoup(match.group(), "html.parser").img
        src = img.get("src", "")
        path = urlsplit(src)
        if path.scheme or path.netloc or not path.path:
            return match.group()
        name = unquote(urljoin("/" + page.url, path.path)).lstrip("/")
        if PurePosixPath(name).suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            return match.group()
        source = files.get_file_from_path(name)
        if not source:
            raise PluginError(f"{page.file.src_uri}: missing image {src}")
        try:
            (width, height), images = variants(source.content_bytes)
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise PluginError(f"{page.file.src_uri}: cannot read {src}: {exc}") from exc
        if "width" not in img.attrs and "height" not in img.attrs:
            img["width"], img["height"] = str(width), str(height)
        img.attrs.setdefault("loading", "lazy")
        img.attrs.setdefault("decoding", "async")
        if "srcset" not in img.attrs and images:
            candidates = []
            for size, output, data in images:
                if files.get_file_from_path(output) is None:
                    files.append(File.generated(config, output, content=data))
                candidates.append(f"{get_relative_url(output, page.url)} {size}w")
            if images[-1][0] < min(width, 1320):
                candidates.append(f"{src} {width}w")
            img["srcset"] = ", ".join(candidates)
            img["sizes"] = f"(max-width: 710px) calc(100vw - 40px), {min(width, 660)}px"
        return str(img)

    return re.sub(r'<img\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*>', enhance, html, flags=re.I)
