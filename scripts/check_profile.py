"""Validate REDLINE V3 local static/animated profile assets without dependencies."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
ASSET_ROOT = ROOT / "assets" / "redline-v3"
ERRORS = []
assets = set()
MOTION = ("hero", "target-tracking", "otto-control", "telemetry", "activity")
EXPECTED = {ASSET_ROOT / f"{name}{suffix}.{extension}"
            for name in MOTION for suffix in ("", "-light")
            for extension in ("gif", "png")}
EXPECTED |= {ASSET_ROOT / f"stack{suffix}.png" for suffix in ("", "-light")}

def local_target(value):
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return None
    if not parsed.path:
        return None
    path = (ROOT / unquote(parsed.path)).resolve()
    if not path.is_relative_to(ROOT) or not path.exists():
        ERRORS.append(f"Invalid local reference: {value}")
        return None
    return path

def check_image(src):
    path = local_target(src)
    if path is None or not path.is_file() or not path.is_relative_to(ASSET_ROOT):
        ERRORS.append(f"Image must be a local REDLINE asset: {src}")
        return
    assets.add(path)
    header = path.read_bytes()[:24]
    if path.suffix == ".gif" and header[:6] in {b"GIF87a", b"GIF89a"}:
        width, height = struct.unpack("<HH", header[6:10])
    elif path.suffix == ".png" and header[:8] == b"\x89PNG\r\n\x1a\n":
        width, height = struct.unpack(">II", header[16:24])
    else:
        ERRORS.append(f"Invalid GIF/PNG signature: {src}")
        return
    if width != 1200 or not 0 < height <= 1200:
        ERRORS.append(f"Unexpected image dimensions: {src} ({width} x {height})")

class ProfileParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.picture = None
        self.picture_count = 0

    def handle_starttag(self, tag, attrs):
        if tag not in {"p", "img", "br", "sub", "a", "picture", "source"}:
            ERRORS.append(f"Unexpected HTML element: {tag}")
        data = dict(attrs)
        if any(k.startswith("on") or k == "style" for k in data):
            ERRORS.append(f"Unsupported HTML attributes: {tag}")
        if tag == "picture":
            if self.picture is not None:
                ERRORS.append("Nested picture element")
            self.picture = {"sources": {}, "fallback": None}
        elif tag == "source":
            src, media = data.get("srcset", ""), data.get("media", "")
            if self.picture is None or media not in {"(prefers-color-scheme: dark)", "(prefers-color-scheme: light)"}:
                ERRORS.append(f"Invalid theme source: {media}")
            elif media in self.picture["sources"]:
                ERRORS.append(f"Duplicate theme source: {media}")
            else:
                self.picture["sources"][media] = src
            check_image(src)
        elif tag == "img":
            src = data.get("src", "")
            check_image(src)
            if not data.get("alt", "").strip():
                ERRORS.append(f"Missing alt text: {src}")
            if self.picture is None:
                ERRORS.append(f"Image outside theme-aware picture: {src}")
            else:
                self.picture["fallback"] = src
        elif tag == "a":
            local_target(data.get("href", ""))

    def handle_endtag(self, tag):
        if tag != "picture":
            return
        if self.picture is None:
            ERRORS.append("Unexpected picture end")
            return
        sources = self.picture["sources"]
        dark = sources.get("(prefers-color-scheme: dark)", "")
        light = sources.get("(prefers-color-scheme: light)", "")
        if not dark or not light or self.picture["fallback"] != dark:
            ERRORS.append("Picture must have light/dark sources and dark fallback")
        elif light != dark.rsplit(".", 1)[0] + "-light." + dark.rsplit(".", 1)[1]:
            ERRORS.append(f"Mismatched theme images: {dark} / {light}")
        self.picture_count += 1
        self.picture = None

def main():
    content = README.read_text(encoding="utf-8")
    parser = ProfileParser()
    parser.feed(content)
    parser.close()
    if parser.picture is not None or parser.picture_count != 6:
        ERRORS.append("Expected six complete theme-aware pictures")
    for match in re.finditer(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", content):
        image, alt, url = match.groups()
        if image:
            ERRORS.append("Use picture HTML with alt and theme sources")
        else:
            local_target(url)
    if "Rahul Chaudhari" not in content or "Robotics" not in content:
        ERRORS.append("Missing approved portfolio identity")
    if re.search(r"<!--\s*(?:START_SECTION|END_SECTION|WAKATIME|waka|activity)", content, re.I):
        ERRORS.append("Legacy auto-generated README markers found")
    for path in sorted(EXPECTED):
        check_image(str(path.relative_to(ROOT)))
    if assets != EXPECTED:
        ERRORS.append("Missing or unexpected generated assets")
    size = sum(p.stat().st_size for p in assets)
    if size > 12_000_000:
        ERRORS.append(f"Generated asset budget exceeded: {size:,} bytes")
    print(f"Checked {len(assets)} local images ({size:,} bytes total)")
    if ERRORS:
        print("\n".join("FAIL: " + e for e in ERRORS), file=sys.stderr)
        return 1
    print("PASS: theme-aware REDLINE images, signatures, dimensions, links and asset budget")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
