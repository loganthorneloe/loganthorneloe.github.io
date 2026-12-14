#!/usr/bin/env python3
"""Build the personal homepage and Now page using only Python's standard library."""

import argparse
from brand import build_brand
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
import re
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
FEED_URL = "https://www.aiforswes.com/feed"
SITE_URL = "https://thorneloe.ai"
POST_COUNT = 5
COVERS_DIR = "static/article-covers"


def fetch(url):
    request = Request(url, headers={"User-Agent": "LoganThorneloeSite/1.0"})
    with urlopen(request, timeout=20) as response:
        return response.read()


def image_extension(url, payload=b""):
    if payload.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP":
        return ".webp"
    if payload.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix in {".gif", ".png", ".webp", ".jpg", ".jpeg"}:
        return ".jpg" if suffix == ".jpeg" else suffix
    return ".jpg"


def extract_first_gif_frame(data):
    """Return a single-frame static GIF when data is an animated GIF, else None."""
    if len(data) < 13 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    pos = 13
    packed = data[10]
    if packed & 0x80:
        pos += 3 * (1 << ((packed & 0x07) + 1))
    header = data[:pos]

    def skip_subblocks(index):
        while index < len(data):
            size = data[index]
            index += 1
            if size == 0:
                return index
            index += size
        return index

    first_frame = None
    pending_gce = b""
    frames = 0
    while pos < len(data):
        marker = data[pos]
        if marker == 0x3B:
            break
        if marker == 0x21:
            start = pos
            label = data[pos + 1] if pos + 1 < len(data) else 0
            pos = skip_subblocks(pos + 2)
            if label == 0xF9 and first_frame is None:
                pending_gce = data[start:pos]
        elif marker == 0x2C:
            start = pos
            if pos + 10 > len(data):
                break
            img_packed = data[pos + 9]
            pos += 10
            if img_packed & 0x80:
                pos += 3 * (1 << ((img_packed & 0x07) + 1))
            pos += 1
            pos = skip_subblocks(pos)
            frames += 1
            if first_frame is None:
                first_frame = header + pending_gce + data[start:pos] + b"\x3B"
            elif frames >= 2:
                return first_frame
        else:
            break
    return None


def ensure_static_cover(root, local_image):
    """Create a sibling static first-frame GIF for reduced-motion users when animated."""
    if not local_image or not local_image.endswith(".gif"):
        return None
    source_path = root / local_image.lstrip("/")
    if not source_path.is_file():
        return None
    static_name = f"{source_path.stem}-static.gif"
    static_path = source_path.with_name(static_name)
    static_bytes = extract_first_gif_frame(source_path.read_bytes())
    if not static_bytes:
        if static_path.is_file():
            static_path.unlink()
        return None
    if not static_path.is_file() or static_path.read_bytes() != static_bytes:
        static_path.write_bytes(static_bytes)
    return f"/{COVERS_DIR}/{static_name}"


def cover_slug(post):
    path = urlparse(post["link"]).path.strip("/")
    raw = path.split("/")[-1] if path else post["title"]
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.lower()).strip("-")
    return slug or hashlib.sha256(post["link"].encode()).hexdigest()[:12]


CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}encoded"


def clean_text(raw):
    text = html.unescape(re.sub(r"<[^>]+>", "", raw or ""))
    return re.sub(r"\s+", " ", text).strip()


def truncate_excerpt(text, limit=160):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-—–")
    return f"{cut}…"


def extract_excerpt(item):
    desc = clean_text(item.findtext("description", ""))
    if desc:
        return truncate_excerpt(desc)
    encoded = item.findtext(CONTENT_NS, "")
    for match in re.findall(r"<p[^>]*>(.*?)</p>", encoded, flags=re.S | re.I):
        text = clean_text(match)
        if not text:
            continue
        if len(text) < 30 and re.match(r"^(hi|hello|hey)\b.*!$", text, flags=re.I):
            continue
        return truncate_excerpt(text)
    return ""


def parse_posts(xml):
    posts = []
    seen = set()
    for item in ET.fromstring(xml).findall("./channel/item"):
        link = item.findtext("link", "").strip()
        title = html.unescape(item.findtext("title", "")).strip()
        url = urlparse(link)
        if (not title or url.scheme != "https"
                or url.hostname not in {"aiforswes.com", "www.aiforswes.com"}
                or not url.path.startswith("/p/") or link in seen):
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", "")).date()
        except (TypeError, ValueError, OverflowError):
            continue
        enclosure = item.find("enclosure")
        image = enclosure.get("url", "") if enclosure is not None else ""
        if urlparse(image).scheme != "https":
            image = ""
        posts.append({
            "title": title,
            "link": link,
            "date": date.isoformat(),
            "image_url": image,
            "excerpt": extract_excerpt(item),
        })
        seen.add(link)
    return sorted(posts, key=lambda p: p["date"], reverse=True)[:POST_COUNT]


def load_posts(root, offline=False):
    cache_path = root / "data/latest-articles.json"
    cached = json.loads(cache_path.read_text()) if cache_path.exists() else []
    if offline:
        if not cached:
            raise ValueError("No cached articles available for an offline build")
        return cached[:POST_COUNT]
    try:
        posts = parse_posts(fetch(FEED_URL))
        if len(posts) < POST_COUNT:
            raise ValueError(f"Feed did not contain {POST_COUNT} valid articles")
    except Exception as error:
        if not cached:
            raise
        print(f"Using cached articles: {error}")
        return cached[:POST_COUNT]
    covers_dir = root / COVERS_DIR
    covers_dir.mkdir(parents=True, exist_ok=True)
    cached_by_url = {
        item["image_url"]: item["local_image"]
        for item in cached
        if item.get("image_url") and item.get("local_image", "").startswith(f"/{COVERS_DIR}/")
    }
    kept_files = set()
    for post in posts:
        image_url = post["image_url"]
        if not image_url:
            continue
        existing = cached_by_url.get(image_url)
        if existing and (root / existing.lstrip("/")).is_file():
            post["local_image"] = existing
            kept_files.add(Path(existing).name)
            continue
        try:
            payload = fetch(image_url)
            filename = f"{cover_slug(post)}{image_extension(image_url, payload)}"
            (covers_dir / filename).write_bytes(payload)
            post["local_image"] = f"/{COVERS_DIR}/{filename}"
            kept_files.add(filename)
        except Exception as error:
            print(f"Using remote article cover for {post['title']}: {error}")
    for post in posts:
        static_image = ensure_static_cover(root, post.get("local_image"))
        if static_image:
            post["static_image"] = static_image
            kept_files.add(Path(static_image).name)
    for stale in covers_dir.iterdir():
        if stale.is_file() and stale.name not in kept_files:
            stale.unlink()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n")
    return posts


def render_articles(posts, root=None):
    cards = []
    for post in posts[:POST_COUNT]:
        date = dt.date.fromisoformat(post["date"])
        image = ""
        source = post.get("local_image") or post.get("image_url")
        static_source = post.get("static_image")
        if not static_source and root is not None:
            static_source = ensure_static_cover(root, post.get("local_image"))
        if source:
            img_tag = (f'<img class="article-image lb-media-cover" src="{html.escape(source, quote=True)}" '
                       'alt="" loading="lazy" decoding="async" width="1280" height="720">')
            if static_source:
                image = (f'<picture><source srcset="{html.escape(static_source, quote=True)}" '
                         f'media="(prefers-reduced-motion: reduce)">{img_tag}</picture>')
            else:
                image = img_tag
        excerpt = post.get("excerpt", "").strip()
        excerpt_html = f'<p class="article-excerpt lb-media-desc">{html.escape(excerpt)}</p>' if excerpt else ""
        cards.append(
            f'<li><a class="article-link lb-media-item" href="{html.escape(post["link"], quote=True)}">'
            f'{image}<div class="lb-media-body">'
            f'<span class="lb-media-meta"><span class="lb-px" aria-hidden="true"></span>'
            f'<time class="lb-meta" datetime="{date.isoformat()}">'
            f'{date:%b} {date.day}, {date.year}</time></span>'
            f'<h3 class="lb-media-title">{html.escape(post["title"])}</h3>'
            f'{excerpt_html}</div></a></li>'
        )
    return "\n".join(cards)


def build(root=ROOT, offline=False, prebuilt_brand=False):
    if not prebuilt_brand:
        build_brand(root)
    posts = load_posts(root, offline)
    base = (root / "templates/base.html").read_text()
    versions = {name: hashlib.sha256((root / "static" / filename).read_bytes()).hexdigest()[:12]
                for name, filename in [("styles_version", "styles.css"), ("script_version", "app.js"),
                                       ("tokens_version", "vendor/logan-brand/tokens.css"),
                                       ("fonts_version", "vendor/logan-brand/fonts.css"),
                                       ("brand_version", "vendor/logan-brand/brand.css"),
                                       ("planet_light_version", "hero-planet-light.png"),
                                       ("planet_dark_version", "hero-planet-dark.png"),
                                       ("newsletter_light_version", "newsletter-logo-light.svg"),
                                       ("newsletter_dark_version", "newsletter-logo-dark.svg")]}
    logos_hash = hashlib.sha256()
    logos_dir = root / "static/logos"
    if logos_dir.is_dir():
        for logo_path in sorted(logos_dir.iterdir()):
            if logo_path.is_file():
                logos_hash.update(logo_path.name.encode())
                logos_hash.update(logo_path.read_bytes())
    versions["logos_version"] = logos_hash.hexdigest()[:12]
    icons_hash = hashlib.sha256()
    icons_dir = root / "static/project-icons"
    if icons_dir.is_dir():
        for icon_path in sorted(icons_dir.glob("*.svg")):
            icons_hash.update(icon_path.name.encode())
            icons_hash.update(icon_path.read_bytes())
    versions["project_icons_version"] = icons_hash.hexdigest()[:12]
    pages = [
        ("home.html", "index.html", "Logan Thorneloe — Work, writing & projects", "/",
         "I build AI systems, write AI for Software Engineers, and build other projects on the side."),
        ("now.html", "now/index.html", "Now — Logan Thorneloe", "/now/",
         "What Logan Thorneloe is working on, his experience, and what he believes."),
    ]
    for template, destination, title, route, description in pages:
        content = (root / "templates" / template).read_text().replace("{{ articles }}", render_articles(posts, root=root))
        values = {"title": html.escape(title), "description": html.escape(description, quote=True),
                  "canonical": SITE_URL + route,
                  "nav_now_current": ' aria-current="page"' if route == "/now/" else "",
                  **versions}
        page = base.replace("{{ content }}", content)
        for key, value in values.items():
            page = page.replace("{{ " + key + " }}", value)
        target = root / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page)
        print(f"Built {destination}")
    # Preserve old inbound links without retaining the superseded frontends.
    for old, target, label in [("projects.html", "/#projects", "projects"),
                               ("articles.html", "/#writing", "writing"),
                               ("about/index.html", "/now/", "Now")]:
        destination = root / old
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            '<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0;url={target}">'
            f'<link rel="canonical" href="{SITE_URL}{target}">'
            f'<title>Logan Thorneloe — {label.title()}</title></head>'
            f'<body><a href="{target}">Continue to {label}</a></body></html>\n'
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Build from the committed article cache")
    parser.add_argument("--prebuilt-brand", action="store_true",
                        help="Use committed brand assets for newsletter-only CI builds")
    args = parser.parse_args()
    build(offline=args.offline, prebuilt_brand=args.prebuilt_brand)
