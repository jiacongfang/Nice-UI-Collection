#!/usr/bin/env python3
"""Quickly append a new item to data/collection.toml and rebuild README.md + docs/index.html.

Zero third-party dependencies (Python 3.11+ stdlib).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import subprocess
import sys
import tomllib
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "collection.toml"
BUILD_SCRIPT = ROOT / "scripts" / "build.py"
CAPTURE_SCRIPT = ROOT / "scripts" / "capture.py"


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:48] or "untitled"


def fetch_html(url: str) -> str:
    """Fetch HTML via urllib, falling back to system curl if needed (e.g., OS CA store)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Nice-UI-Collection)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        pass

    try:
        res = subprocess.run(
            ["curl", "-sL", "--compressed", "--max-time", "15", url],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout:
            return res.stdout
    except FileNotFoundError:
        pass
    return ""


def extract_metadata(url: str, raw_html: str) -> dict:
    meta: dict = {"title": "", "summary": "", "fonts": [], "repo": "", "paper": ""}
    if not raw_html:
        return meta

    # Title (prefer og:title or <title>)
    og_title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', raw_html, re.I)
    title_tag = re.search(r"<title[^>]*>(.*?)</title>", raw_html, re.S | re.I)
    raw_title = (og_title.group(1) if og_title else (title_tag.group(1) if title_tag else "")).strip()
    meta["title"] = re.sub(r"\s+", " ", html.unescape(raw_title))

    # Description
    desc = re.search(
        r'<meta[^>]+(?:name|property)=["\'](?:description|og:description)["\'][^>]+content=["\']([^"\']+)["\']',
        raw_html,
        re.I,
    )
    if desc:
        meta["summary"] = re.sub(r"\s+", " ", html.unescape(desc.group(1))).strip()

    # Google Fonts detection
    fonts: list[str] = []
    for gf_url in re.findall(r"https?://fonts\.googleapis\.com/css2?\?[^\"'\s>]+", raw_html, re.I):
        qs = parse_qs(urlparse(html.unescape(gf_url)).query)
        for fam in qs.get("family", []):
            for part in fam.split("|"):
                name = part.split(":")[0].replace("+", " ").strip()
                if name and name not in fonts and name.lower() != "material icons":
                    fonts.append(name)

    # @font-face detection
    for ff in re.findall(r"@font-face\s*\{[^}]*font-family\s*:\s*[\"']([^\"']+)[\"']", raw_html, re.S | re.I):
        name = ff.strip()
        if name and name not in fonts:
            fonts.append(name)

    meta["fonts"] = fonts

    # Repo / arXiv link hints
    github_links = re.findall(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", raw_html)
    if github_links:
        meta["repo"] = github_links[0].rstrip("/")

    arxiv_links = re.findall(r"https?://arxiv\.org/(?:abs|pdf)/[0-9]{4}\.[0-9]{4,5}", raw_html)
    if arxiv_links:
        meta["paper"] = arxiv_links[0].replace("/pdf/", "/abs/").replace("http://", "https://")

    return meta


def toml_str(val: str) -> str:
    escaped = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def toml_list(values: list[str], multiline: bool = False) -> str:
    if not values:
        return "[]"
    if multiline:
        inner = ",\n".join(f"  {toml_str(v)}" for v in values)
        return f"[\n{inner}\n]"
    return "[" + ", ".join(toml_str(v) for v in values) + "]"


def parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def main() -> None:
    with DATA_PATH.open("rb") as f:
        data = tomllib.load(f)

    valid_categories = [c["id"] for c in data.get("categories", [])]
    existing_ids = {i["id"] for i in data.get("items", [])}

    parser = argparse.ArgumentParser(description="Add a new curated item to data/collection.toml.")
    parser.add_argument("url", help="Primary URL of the resource.")
    parser.add_argument("-c", "--category", default="project-pages", choices=valid_categories, help="Category id.")
    parser.add_argument("--id", dest="item_id", help="Custom slug id (auto-generated if omitted).")
    parser.add_argument("--title", help="Item title (auto-fetched if omitted).")
    parser.add_argument("--venue", default="", help="Conference/journal/year, e.g. 'CVPR 2026'.")
    parser.add_argument("--authors", default="", help="Authors / studio / affiliation.")
    parser.add_argument("--repo", default="", help="GitHub or code repository URL.")
    parser.add_argument("--paper", default="", help="Paper or arXiv URL.")
    parser.add_argument("--video", default="", help="Video / teaser URL.")
    parser.add_argument("-t", "--tags", default="", help="Comma-separated tags, e.g. 'interactive-demo,webgl'.")
    parser.add_argument("--fonts", default="", help="Comma-separated font names.")
    parser.add_argument("--palette", default="", help="Comma-separated #RRGGBB hex colors.")
    parser.add_argument("--summary", default="", help="One-sentence summary.")
    parser.add_argument("-H", "--highlight", action="append", default=[], help="Design highlight bullet (repeatable).")
    parser.add_argument("--no-fetch", action="store_true", help="Skip fetching page HTML metadata.")
    parser.add_argument("--screenshot", action="store_true", help="Capture a WebP preview screenshot into docs/assets/previews/<id>.webp.")
    parser.add_argument("--no-build", action="store_true", help="Do not run build.py after appending.")
    args = parser.parse_args()

    fetched = {} if args.no_fetch else extract_metadata(args.url, fetch_html(args.url))

    title = args.title or fetched.get("title") or urlparse(args.url).netloc
    summary = args.summary or fetched.get("summary") or ""
    repo = args.repo or fetched.get("repo") or ""
    paper = args.paper or fetched.get("paper") or ""

    # Derive slug from explicit id, hostname/path, or title
    if args.item_id:
        item_id = slugify(args.item_id)
    else:
        parsed = urlparse(args.url)
        path_tail = parsed.path.strip("/").split("/")[-1] if parsed.path.strip("/") else ""
        host_head = parsed.netloc.split(".")[0]
        item_id = slugify(path_tail or host_head or title)

    base_id = item_id
    counter = 2
    while item_id in existing_ids:
        item_id = f"{base_id}-{counter}"
        counter += 1

    tags = parse_csv(args.tags)
    fonts = list(dict.fromkeys(parse_csv(args.fonts) + fetched.get("fonts", [])))
    palette = [c.upper() for c in parse_csv(args.palette)]
    highlights = args.highlight or ["TODO: note what makes the UI / visuals stand out"]
    today = dt.date.today().isoformat()

    block_lines = [
        "",
        "[[items]]",
        f"id = {toml_str(item_id)}",
        f"title = {toml_str(title)}",
        f"category = {toml_str(args.category)}",
        f"url = {toml_str(args.url)}",
    ]
    if paper:
        block_lines.append(f"paper = {toml_str(paper)}")
    if repo:
        block_lines.append(f"repo = {toml_str(repo)}")
    if args.video:
        block_lines.append(f"video = {toml_str(args.video)}")
    if args.venue:
        block_lines.append(f"venue = {toml_str(args.venue)}")
    if args.authors:
        block_lines.append(f"authors = {toml_str(args.authors)}")
    block_lines.append(f"added = {toml_str(today)}")
    if tags:
        block_lines.append(f"tags = {toml_list(tags)}")
    if fonts:
        block_lines.append(f"fonts = {toml_list(fonts)}")
    if palette:
        block_lines.append(f"palette = {toml_list(palette)}")
    if summary:
        block_lines.append(f"summary = {toml_str(summary)}")
    block_lines.append(f"highlights = {toml_list(highlights, multiline=True)}")
    block_lines.append("")

    with DATA_PATH.open("a", encoding="utf-8") as f:
        f.write("\n".join(block_lines))

    print(f"Added [{item_id}] {title} -> {DATA_PATH.relative_to(ROOT)}")

    if args.screenshot:
        subprocess.run([sys.executable, str(CAPTURE_SCRIPT), item_id, args.url, "--no-build"], check=True)

    if not args.no_build:
        subprocess.run([sys.executable, str(BUILD_SCRIPT)], check=True)


if __name__ == "__main__":
    main()
