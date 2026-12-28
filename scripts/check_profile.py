"""Check the public profile's local assets and basic Markdown hygiene."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
ERRORS = []
assets = set()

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

def check_image(src, alt, width):
    path = local_target(src)
    if path is None:
        ERRORS.append(f"Image must be a local committed asset: {src}")
    elif not path.is_file() or not path.is_relative_to(ROOT / "assets" / "portfolio"):
        ERRORS.append(f"Unexpected image path: {src}")
    else:
        assets.add(path)
        signature = path.read_bytes()[:8]
        if not (signature.startswith(b"\xff\xd8\xff") or signature == b"\x89PNG\r\n\x1a\n"):
            ERRORS.append(f"Invalid JPEG/PNG signature: {src}")
    if not alt or not alt.strip():
        ERRORS.append(f"Missing image alternative text: {src}")
    if not width:
        ERRORS.append(f"Missing image width: {src}")

class ProfileParser(HTMLParser):
    def handle_starttag(self, tag, attrs):
        if tag not in {"p", "img", "br", "sub", "a"}:
            ERRORS.append(f"Unexpected HTML element: {tag}")
        data = dict(attrs)
        if any(key.startswith("on") or key == "style" for key in data):
            ERRORS.append(f"Unsupported HTML attributes: {tag}")
        if tag == "img":
            check_image(data.get("src", ""), data.get("alt"), data.get("width"))
        if tag == "a":
            local_target(data.get("href", ""))

def main():
    content = README.read_text(encoding="utf-8")
    parser = ProfileParser()
    parser.feed(content)
    parser.close()
    for match in re.finditer(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", content):
        image, alt, url = match.groups()
        if image:
            ERRORS.append("Use HTML img with alt and explicit width for profile imagery")
            check_image(url, alt, None)
        else:
            local_target(url)
    if "Rahul Chaudhari" not in content or "Robotics" not in content:
        ERRORS.append("Missing approved portfolio identity")
    if re.search(r"<!--\s*(?:START_SECTION|END_SECTION|WAKATIME|waka|activity)", content, re.I):
        ERRORS.append("Legacy auto-generated README markers found")
    if len(assets) < 3:
        ERRORS.append("Missing expected hero and two project evidence visuals")
    size = sum(item.stat().st_size for item in assets)
    if size > 500_000:
        ERRORS.append(f"Asset budget exceeded: {size} bytes")
    print(f"Checked {len(assets)} local images ({size:,} bytes total)")
    if ERRORS:
        print("\n".join("FAIL: " + error for error in ERRORS), file=sys.stderr)
        return 1
    print("PASS: Profile image references, signatures, labels and asset budget")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
