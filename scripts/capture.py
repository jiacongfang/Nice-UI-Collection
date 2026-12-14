#!/usr/bin/env python3
"""Capture crisp WebP preview screenshots into assets/previews/<id>.webp.

Uses local Chrome/Chromium headless + sips/cwebp (zero Python third-party deps).
Supports:
  - Webpage URLs:   python3 scripts/capture.py mod-isp https://modisp.github.io/
  - Local HTML:     python3 scripts/capture.py optima file:///path/to/specimen.html
  - Direct images:  python3 scripts/capture.py my-item --image https://.../cover.jpg
  - All missing:    python3 scripts/capture.py --all-missing
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "collection.toml"
PREVIEWS_DIR = ROOT / "docs" / "assets" / "previews"
BUILD_SCRIPT = ROOT / "scripts" / "build.py"

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
]


def find_chrome() -> str:
    for path in CHROME_CANDIDATES:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    raise SystemExit("Error: No Chrome/Chromium binary found for headless screenshot capture.")


def convert_to_webp(src: Path, dst: Path, width: int = 1200, quality: int = 84) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cwebp = shutil.which("cwebp")
    if cwebp:
        cmd = [cwebp, "-quiet", "-q", str(quality), "-resize", str(width), "0", str(src), "-o", str(dst)]
        subprocess.run(cmd, check=True)
        return

    # Fallback: keep PNG resized via macOS sips
    sips = shutil.which("sips")
    fallback_dst = dst.with_suffix(".png")
    shutil.copy2(src, fallback_dst)
    if sips:
        subprocess.run([sips, "-Z", str(width), str(fallback_dst)], stdout=subprocess.DEVNULL, check=False)
    print(f"Warning: cwebp not found; saved resized PNG to {fallback_dst.relative_to(ROOT)}")


def capture_url(
    item_id: str,
    url: str,
    width: int = 1440,
    height: int = 900,
    out_width: int = 1200,
    wait_ms: int = 4000,
) -> Path:
    chrome = find_chrome()
    dst = PREVIEWS_DIR / f"{item_id}.webp"

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_png = Path(tmpdir) / "capture.png"
        profile_dir = Path(tmpdir) / "profile"
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile_dir}",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
        ]
        if wait_ms > 0:
            cmd.append(f"--virtual-time-budget={wait_ms}")
        cmd.extend([f"--screenshot={raw_png}", url])
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=35, check=False)
        except subprocess.TimeoutExpired:
            # Graceful fallback: try page's og:image if Chrome timed out on heavy animations
            og_url = find_og_image(url)
            if og_url:
                print(f"Headless capture timed out for {url}; falling back to og:image ({og_url})...")
                return download_image(item_id, og_url, out_width=out_width)
            raise SystemExit(f"Screenshot timed out for {url} and no og:image fallback was found.")
        if not raw_png.is_file():
            raise SystemExit(f"Screenshot failed for {url}:\n{res.stderr.strip()}")
        convert_to_webp(raw_png, dst, width=out_width)

    size_kb = dst.stat().st_size / 1024
    print(f"Captured [{item_id}] -> {dst.relative_to(ROOT)} ({size_kb:.1f} KB)")
    return dst


def find_og_image(url: str) -> str | None:
    if not url.startswith(("http://", "https://")):
        return None
    res = subprocess.run(["curl", "-sL", "--compressed", "--max-time", "12", url], capture_output=True, text=True, check=False)
    if res.returncode != 0 or not res.stdout:
        return None
    m = re.search(
        r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)["\']',
        res.stdout,
        re.I,
    )
    return urljoin(url, m.group(1)) if m else None


def download_image(item_id: str, image_url: str, out_width: int = 1200) -> Path:
    dst = PREVIEWS_DIR / f"{item_id}.webp"
    with tempfile.TemporaryDirectory() as tmpdir:
        raw_img = Path(tmpdir) / "downloaded"
        subprocess.run(
            ["curl", "-sL", "--fail", "--max-time", "20", image_url, "-o", str(raw_img)],
            check=True,
        )
        # Convert non-PNG/JPEG formats or resize via sips if needed before cwebp
        convert_to_webp(raw_img, dst, width=out_width)
    size_kb = dst.stat().st_size / 1024
    print(f"Saved image [{item_id}] -> {dst.relative_to(ROOT)} ({size_kb:.1f} KB)")
    return dst


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture WebP previews for Nice-UI-Collection.")
    parser.add_argument("item_id", nargs="?", help="Item id (matches id in data/collection.toml).")
    parser.add_argument("url", nargs="?", help="URL to screenshot (defaults to item's url in collection.toml).")
    parser.add_argument("--image", help="Download an existing image URL instead of screenshotting a page.")
    parser.add_argument("--all-missing", action="store_true", help="Capture screenshots for all items lacking a preview.")
    parser.add_argument("--width", type=int, default=1440, help="Viewport width (default: 1440).")
    parser.add_argument("--height", type=int, default=900, help="Viewport height (default: 900).")
    parser.add_argument("--out-width", type=int, default=1200, help="Output WebP width (default: 1200).")
    parser.add_argument("--wait-ms", type=int, default=0, help="Optional virtual time budget in ms (0 = capture on page load).")
    parser.add_argument("--no-build", action="store_true", help="Skip running scripts/build.py afterwards.")
    args = parser.parse_args()

    with DATA_PATH.open("rb") as f:
        data = tomllib.load(f)
    items_by_id = {it["id"]: it for it in data.get("items", [])}

    if args.all_missing:
        captured_any = False
        for item_id, item in items_by_id.items():
            has_preview = any((PREVIEWS_DIR / f"{item_id}{ext}").is_file() for ext in (".webp", ".png", ".jpg", ".jpeg", ".gif"))
            if not has_preview:
                capture_url(item_id, item["url"], args.width, args.height, args.out_width, args.wait_ms)
                captured_any = True
        if not captured_any:
            print("All items already have previews.")
    else:
        if not args.item_id:
            parser.error("Provide item_id or --all-missing.")
        if args.image:
            download_image(args.item_id, args.image, out_width=args.out_width)
        else:
            target_url = args.url or items_by_id.get(args.item_id, {}).get("url")
            if not target_url:
                parser.error(f"URL not provided and '{args.item_id}' not found in data/collection.toml.")
            capture_url(args.item_id, target_url, args.width, args.height, args.out_width, args.wait_ms)

    if not args.no_build:
        subprocess.run([sys.executable, str(BUILD_SCRIPT)], check=True)


if __name__ == "__main__":
    main()
