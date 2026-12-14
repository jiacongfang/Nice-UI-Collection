#!/usr/bin/env python3
"""Validate data/collection.toml and generate:
  - assets/palettes/<id>.svg  (crisp visual color swatches for GitHub README)
  - README.md                 (visual wall + categorized catalog + font/tag indices)
  - docs/index.html           (interactive visual showcase with lightbox & live type tester)

Zero third-party dependencies (requires Python 3.11+ for stdlib tomllib).
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "collection.toml"
README_PATH = ROOT / "README.md"
DOCS_PATH = ROOT / "docs" / "index.html"
PREVIEWS_DIR = ROOT / "docs" / "assets" / "previews"
PALETTES_DIR = ROOT / "docs" / "assets" / "palettes"

PREVIEW_EXTS = (".webp", ".png", ".jpg", ".jpeg", ".gif")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/")
    return f"{host}{path}"


def find_preview(item: dict) -> str | None:
    explicit = item.get("preview")
    if explicit:
        rel = Path(explicit)
        if (ROOT / rel).is_file():
            return rel.as_posix()
        return explicit

    item_id = item["id"]
    for ext in PREVIEW_EXTS:
        candidate = PREVIEWS_DIR / f"{item_id}{ext}"
        if candidate.is_file():
            return candidate.relative_to(ROOT).as_posix()
    return None


def github_anchor(text: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", text.lower()).strip().replace(" ", "-")


def load_and_validate() -> tuple[list[dict], list[dict]]:
    if not DATA_PATH.is_file():
        raise SystemExit(f"Error: {DATA_PATH} not found.")

    with DATA_PATH.open("rb") as f:
        data = tomllib.load(f)

    categories = data.get("categories", [])
    items = data.get("items", [])

    if not categories:
        raise SystemExit("Error: data/collection.toml must define at least one [[categories]] entry.")

    cat_ids: set[str] = set()
    errors: list[str] = []

    for idx, cat in enumerate(categories):
        for field in ("id", "name"):
            if not cat.get(field):
                errors.append(f"Category #{idx + 1} missing required field '{field}'.")
        cid = cat.get("id", "")
        if cid in cat_ids:
            errors.append(f"Duplicate category id: '{cid}'.")
        cat_ids.add(cid)

    seen_ids: set[str] = set()
    seen_urls: dict[str, str] = {}

    for idx, item in enumerate(items):
        label = item.get("id") or f"item #{idx + 1}"
        for field in ("id", "title", "category", "url"):
            if not item.get(field):
                errors.append(f"[{label}] Missing required field '{field}'.")

        item_id = item.get("id", "")
        if item_id and not SLUG_RE.match(item_id):
            errors.append(f"[{label}] id must be lowercase alphanumeric + hyphens (got '{item_id}').")
        if item_id in seen_ids:
            errors.append(f"[{label}] Duplicate item id '{item_id}'.")
        seen_ids.add(item_id)

        category = item.get("category", "")
        if category and category not in cat_ids:
            errors.append(f"[{label}] Unknown category '{category}'. Valid: {sorted(cat_ids)}.")

        url = item.get("url", "")
        if url:
            norm = normalize_url(url)
            if norm in seen_urls:
                errors.append(f"[{label}] Duplicate URL '{url}' (already used by '{seen_urls[norm]}').")
            seen_urls[norm] = item_id

        added = item.get("added", "")
        if added and not DATE_RE.match(str(added)):
            errors.append(f"[{label}] 'added' should be YYYY-MM-DD (got '{added}').")

        for color in item.get("palette", []):
            if not HEX_COLOR_RE.match(color):
                errors.append(f"[{label}] Invalid hex color '{color}' in palette (expected #RRGGBB).")

    if errors:
        print("Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        raise SystemExit(1)

    return categories, items


def render_palette_svg(palette: list[str]) -> str:
    """Render a compact, crisp SVG color swatch strip for GitHub README."""
    swatch_w = 78
    swatch_h = 26
    gap = 8
    pad_x = 4
    pad_y = 4
    label_h = 16
    total_w = pad_x * 2 + len(palette) * swatch_w + max(0, len(palette) - 1) * gap
    total_h = pad_y * 2 + swatch_h + label_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" '
        f'viewBox="0 0 {total_w} {total_h}" role="img" aria-label="Color palette">',
        "  <style>",
        '    .hex { font: 500 10.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: #6e7781; }',
        "  </style>",
    ]
    for idx, color in enumerate(palette):
        code = color.upper()
        x = pad_x + idx * (swatch_w + gap)
        cx = x + swatch_w / 2
        parts.append(
            f'  <rect x="{x}" y="{pad_y}" width="{swatch_w}" height="{swatch_h}" rx="6" '
            f'fill="{code}" stroke="#8c959f" stroke-opacity="0.38" stroke-width="1"/>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{pad_y + swatch_h + 13}" text-anchor="middle" class="hex">{code}</text>'
        )
    parts.append("</svg>\n")
    return "\n".join(parts)


def compute_palette_svgs(items: list[dict]) -> dict[str, str]:
    svgs: dict[str, str] = {}
    for item in items:
        palette = item.get("palette", [])
        if palette:
            svgs[f"{item['id']}.svg"] = render_palette_svg(palette)
    return svgs


def html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_readme(categories: list[dict], items: list[dict], palette_files: dict[str, str]) -> str:
    cat_by_id = {c["id"]: c for c in categories}
    by_cat: dict[str, list[dict]] = collections.defaultdict(list)
    for item in items:
        by_cat[item["category"]].append(item)

    # Sort newest first within each category, preserving file order on tie
    for cat_items in by_cat.values():
        cat_items.sort(key=lambda x: str(x.get("added", "")), reverse=True)

    font_map: dict[str, list[dict]] = collections.defaultdict(list)
    tag_counter: collections.Counter[str] = collections.Counter()
    for item in items:
        for font in item.get("fonts", []):
            font_map[font].append(item)
        for tag in item.get("tags", []):
            tag_counter[tag] += 1

    latest_date = max((str(i.get("added", "")) for i in items), default=dt.date.today().isoformat())

    lines: list[str] = []
    lines.append("<!-- AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY. -->")
    lines.append("<!-- Edit data/collection.toml and run `python3 scripts/build.py`. -->")
    lines.append("")
    lines.append("# Nice-UI-Collection")
    lines.append("")
    lines.append(
        "> A curated personal collection of well-crafted **research project pages**, "
        "**scientific figures & plots**, **typography & font pairings**, **paper presentation videos**, "
        "and **design resources**."
    )
    lines.append("")
    lines.append(
        f"**{len(items)}** items · "
        f"**{sum(1 for c in categories if by_cat[c['id']])}/{len(categories)}** active categories · "
        f"**{len(font_map)}** fonts spotted · "
        f"Last updated `{latest_date}`"
    )
    lines.append("")
    lines.append(
        "Quick links: "
        "[Live Visual Gallery ↗](https://jiacongfang.github.io/Nice-UI-Collection/) · "
        "[Visual Wall](#visual-wall) · "
        "[Categories](#categories) · "
        "[Structured Data (`data/collection.toml`)](data/collection.toml) · "
        "[Maintenance Guide (`MAINTENANCE.md`)](MAINTENANCE.md)"
    )
    lines.append("")

    # Visual Wall (2-column thumbnail showcase right at the top!)
    visual_items = [it for it in items if find_preview(it)]
    if visual_items:
        lines.append("## Visual Wall")
        lines.append("")
        lines.append("<table>")
        for i in range(0, len(visual_items), 2):
            row = visual_items[i : i + 2]
            lines.append("  <tr>")
            for item in row:
                preview = find_preview(item)
                cat = cat_by_id[item["category"]]
                badge = f"{cat.get('icon', '')} {cat['name']}".strip()
                venue = f" · <code>{html_escape(item['venue'])}</code>" if item.get("venue") else ""
                title_esc = html_escape(item["title"])
                url_esc = html_escape(item["url"])
                lines.append('    <td width="50%" valign="top">')
                lines.append(
                    f'      <a href="{url_esc}"><img src="{preview}" alt="{title_esc}" width="100%" /></a><br />'
                )
                lines.append(
                    f'      <strong><a href="{url_esc}">{title_esc}</a></strong><br />'
                )
                lines.append(f"      <sub>{html_escape(badge)}{venue} · <a href=\"#{item['id']}\">Notes ↓</a></sub>")
                lines.append("    </td>")
            if len(row) == 1:
                lines.append('    <td width="50%"></td>')
            lines.append("  </tr>")
        lines.append("</table>")
        lines.append("")

    # Table of contents
    lines.append("## Categories")
    lines.append("")
    lines.append("| Category | Items | Focus |")
    lines.append("| :--- | :---: | :--- |")
    for cat in categories:
        count = len(by_cat[cat["id"]])
        icon = cat.get("icon", "•")
        anchor = github_anchor(cat["name"])
        lines.append(f"| {icon} [{cat['name']}](#{anchor}) | {count} | {cat.get('description', '')} |")
    lines.append("")

    # Category sections
    for cat in categories:
        lines.append(f"## {cat['name']}")
        lines.append("")
        if cat.get("description"):
            lines.append(f"_{cat['description']}_")
            lines.append("")

        cat_items = by_cat[cat["id"]]
        if not cat_items:
            lines.append(
                f"_No entries yet. Add one with "
                f"`python3 scripts/add.py <url> -c {cat['id']} --screenshot` or edit `data/collection.toml`._"
            )
            lines.append("")
            continue

        for item in cat_items:
            venue = f" `{item['venue']}`" if item.get("venue") else ""
            lines.append(f'<a id="{item["id"]}"></a>')
            lines.append("")
            lines.append(f"### [{item['title']}]({item['url']}){venue}")
            lines.append("")

            # Link row
            link_parts = [f"[Website]({item['url']})"]
            if item.get("paper"):
                link_parts.append(f"[Paper]({item['paper']})")
            if item.get("repo"):
                link_parts.append(f"[Code]({item['repo']})")
            if item.get("video"):
                link_parts.append(f"[Video]({item['video']})")
            meta_line = " · ".join(link_parts)
            if item.get("authors"):
                meta_line += f" — {item['authors']}"
            lines.append(meta_line)
            lines.append("")

            preview = find_preview(item)
            if preview:
                lines.append(
                    f'<a href="{html_escape(item["url"])}">'
                    f'<img src="{preview}" alt="{html_escape(item["title"])} preview" width="760" />'
                    f"</a>"
                )
                lines.append("")

            if item.get("summary"):
                lines.append(item["summary"])
                lines.append("")

            palette_svg = f"{item['id']}.svg"
            if palette_svg in palette_files:
                lines.append(f"![{item['title']} color palette](docs/assets/palettes/{palette_svg})")
                lines.append("")

            details: list[str] = []
            if item.get("fonts"):
                fonts_str = ", ".join(f"`{f}`" for f in item["fonts"])
                details.append(f"- **Fonts:** {fonts_str}")
            if item.get("tags"):
                tags_str = " ".join(f"`#{t}`" for t in item["tags"])
                details.append(f"- **Tags:** {tags_str}")
            if item.get("added"):
                details.append(f"- **Added:** `{item['added']}`")
            if details:
                lines.extend(details)
                lines.append("")

            highlights = item.get("highlights", [])
            if highlights:
                lines.append("**Why it stands out:**")
                for h in highlights:
                    lines.append(f"- {h}")
                lines.append("")

    # Fonts index
    if font_map:
        lines.append("## Typography & Fonts Seen in the Wild")
        lines.append("")
        lines.append("| Font Family | Used In |")
        lines.append("| :--- | :--- |")
        for font in sorted(font_map, key=lambda s: (-len(font_map[s]), s.lower())):
            used_in = ", ".join(f"[{it['id']}](#{it['id']})" for it in font_map[font])
            lines.append(f"| `{font}` | {used_in} |")
        lines.append("")

    # Tag index
    if tag_counter:
        lines.append("## Tags")
        lines.append("")
        tag_list = " · ".join(
            f"`#{tag}` ({count})"
            for tag, count in sorted(tag_counter.items(), key=lambda kv: (-kv[1], kv[0]))
        )
        lines.append(tag_list)
        lines.append("")

    # Quick workflow footer
    lines.append("## Quick Add & Maintenance")
    lines.append("")
    lines.append("```bash")
    lines.append("# Auto-fetch metadata + capture WebP preview screenshot + rebuild README & gallery")
    lines.append('python3 scripts/add.py https://example.github.io/ -c project-pages -t interactive-demo --venue "CVPR 2026" --screenshot')
    lines.append("")
    lines.append("# Capture or refresh a preview screenshot for an existing item")
    lines.append("python3 scripts/capture.py mod-isp")
    lines.append("")
    lines.append("# Or edit data/collection.toml manually and regenerate")
    lines.append("python3 scripts/build.py")
    lines.append("```")
    lines.append("")
    lines.append("See [MAINTENANCE.md](MAINTENANCE.md) for the full curation workflow, tagging conventions, and GitHub Pages setup.")
    lines.append("")

    return "\n".join(lines)


def render_gallery_html(categories: list[dict], items: list[dict]) -> str:
    payload_items = []
    for item in items:
        preview = find_preview(item)
        if preview and preview.startswith("docs/"):
            preview_rel = preview[len("docs/") :]
        elif preview and not preview.startswith(("http://", "https://")):
            preview_rel = f"../{preview}"
        else:
            preview_rel = preview
        payload_items.append(
            {
                "id": item["id"],
                "title": item["title"],
                "category": item["category"],
                "url": item["url"],
                "paper": item.get("paper", ""),
                "repo": item.get("repo", ""),
                "video": item.get("video", ""),
                "venue": item.get("venue", ""),
                "authors": item.get("authors", ""),
                "added": str(item.get("added", "")),
                "tags": item.get("tags", []),
                "fonts": item.get("fonts", []),
                "palette": item.get("palette", []),
                "specimen_font": item.get("specimen_font", ""),
                "specimen_sample": item.get("specimen_sample", ""),
                "summary": item.get("summary", ""),
                "highlights": item.get("highlights", []),
                "preview": preview_rel or "",
            }
        )

    payload = {"categories": categories, "items": payload_items}
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Nice-UI-Collection — Visual Research Aesthetic Showcase</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Hanken+Grotesk:wght@400;600;700&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #fbfbfa;
      --surface: #ffffff;
      --surface-subtle: #f3f3f1;
      --border: #e2e2dd;
      --border-strong: #c8c8c2;
      --ink: #16181b;
      --ink-2: #43474f;
      --ink-3: #6c727d;
      --accent: #c4401a;
      --accent-soft: #fbebe4;
      --shadow: 0 8px 28px rgba(22, 24, 27, 0.08);
      --radius: 14px;
      --font-sans: "IBM Plex Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      --font-mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }}
    @media (prefers-color-scheme: dark) {{
      :root:not([data-theme="light"]) {{
        --bg: #0b0c0e;
        --surface: #131519;
        --surface-subtle: #1b1e24;
        --border: #272b33;
        --border-strong: #3a404c;
        --ink: #e8eaed;
        --ink-2: #b4bac4;
        --ink-3: #7f8794;
        --accent: #2bb3a3;
        --accent-soft: rgba(43, 179, 163, 0.14);
        --shadow: 0 10px 32px rgba(0, 0, 0, 0.35);
      }}
    }}
    :root[data-theme="dark"] {{
      --bg: #0b0c0e;
      --surface: #131519;
      --surface-subtle: #1b1e24;
      --border: #272b33;
      --border-strong: #3a404c;
      --ink: #e8eaed;
      --ink-2: #b4bac4;
      --ink-3: #7f8794;
      --accent: #2bb3a3;
      --accent-soft: rgba(43, 179, 163, 0.14);
      --shadow: 0 10px 32px rgba(0, 0, 0, 0.35);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }}
    .wrap {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 2.25rem 1.25rem 4.5rem;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 1rem;
      flex-wrap: wrap;
      padding-bottom: 1.4rem;
      border-bottom: 1px solid var(--border);
    }}
    h1 {{
      margin: 0;
      font-size: 1.85rem;
      letter-spacing: -0.025em;
    }}
    .subtitle {{
      margin: 0.4rem 0 0;
      color: var(--ink-2);
      max-width: 68ch;
      font-size: 0.96rem;
    }}
    .header-actions {{
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }}
    button.ghost {{
      background: var(--surface);
      color: var(--ink-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.45rem 0.78rem;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      cursor: pointer;
    }}
    button.ghost:hover {{
      border-color: var(--border-strong);
      color: var(--ink);
    }}
    .controls {{
      margin-top: 1.25rem;
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
    }}
    .search-row {{
      display: flex;
      gap: 0.75rem;
      flex-wrap: wrap;
      align-items: center;
    }}
    input[type="search"], input[type="text"] {{
      padding: 0.62rem 0.9rem;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      font-size: 0.94rem;
      font-family: inherit;
    }}
    input[type="search"] {{ flex: 1; min-width: 240px; }}
    input:focus {{ outline: 2px solid var(--accent); outline-offset: 1px; }}
    .count {{
      font-family: var(--font-mono);
      font-size: 0.82rem;
      color: var(--ink-3);
    }}
    .pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}
    .pill {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink-2);
      border-radius: 999px;
      padding: 0.34rem 0.82rem;
      font-size: 0.84rem;
      cursor: pointer;
      transition: border-color 0.15s, background 0.15s;
    }}
    .pill:hover {{ border-color: var(--border-strong); color: var(--ink); }}
    .pill.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
      font-weight: 600;
    }}
    .type-bar {{
      display: none;
      align-items: center;
      gap: 0.8rem;
      flex-wrap: wrap;
      padding: 0.8rem 1rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
    }}
    .type-bar.show {{ display: flex; }}
    .type-bar label {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      color: var(--ink-3);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .type-bar input[type="text"] {{ flex: 1; min-width: 240px; padding: 0.48rem 0.75rem; }}
    .type-bar input[type="range"] {{ width: 110px; accent-color: var(--accent); }}
    .active-filter {{
      display: none;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.84rem;
      color: var(--ink-2);
    }}
    .active-filter.show {{ display: flex; }}
    .grid {{
      margin-top: 1.5rem;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 1.35rem;
    }}
    .grid.compact {{
      grid-template-columns: 1fr;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
      display: flex;
      flex-direction: column;
      transition: border-color 0.18s, transform 0.18s, box-shadow 0.18s;
    }}
    .card:hover {{
      border-color: var(--border-strong);
      transform: translateY(-2px);
      box-shadow: var(--shadow);
    }}
    .palette-ribbon {{
      display: flex;
      height: 5px;
      width: 100%;
    }}
    .palette-ribbon span {{ flex: 1; }}
    .preview-wrap {{
      position: relative;
      overflow: hidden;
      background: var(--surface-subtle);
      border-bottom: 1px solid var(--border);
      cursor: zoom-in;
      aspect-ratio: 16 / 10;
    }}
    .preview {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      object-position: top center;
      display: block;
      transition: transform 0.3s ease;
    }}
    .preview-wrap:hover .preview {{ transform: scale(1.025); }}
    .preview-hint {{
      position: absolute;
      right: 10px;
      bottom: 10px;
      background: rgba(11, 12, 14, 0.72);
      color: #f4f5f7;
      padding: 0.24rem 0.55rem;
      border-radius: 6px;
      font-family: var(--font-mono);
      font-size: 0.72rem;
      backdrop-filter: blur(6px);
      opacity: 0;
      transition: opacity 0.18s;
    }}
    .preview-wrap:hover .preview-hint {{ opacity: 1; }}
    .card-body {{
      padding: 1.1rem 1.2rem 1.15rem;
      display: flex;
      flex-direction: column;
      gap: 0.7rem;
      flex: 1;
    }}
    .card-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      font-family: var(--font-mono);
      font-size: 0.75rem;
      color: var(--ink-3);
    }}
    .venue {{
      background: var(--surface-subtle);
      color: var(--ink-2);
      padding: 0.15rem 0.52rem;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}
    .card h2 {{
      margin: 0;
      font-size: 1.08rem;
      line-height: 1.35;
      letter-spacing: -0.01em;
    }}
    .card h2 a {{ color: var(--ink); text-decoration: none; }}
    .card h2 a:hover {{
      color: var(--accent);
      text-decoration: underline;
      text-underline-offset: 3px;
    }}
    .authors {{ font-size: 0.82rem; color: var(--ink-3); margin: -0.35rem 0 0; }}
    .summary {{ margin: 0; font-size: 0.9rem; color: var(--ink-2); }}
    .live-specimen {{
      padding: 0.85rem 0.95rem;
      border-radius: 10px;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      line-height: 1.25;
      color: var(--ink);
      overflow-wrap: anywhere;
    }}
    .live-specimen-cap {{
      display: block;
      font-family: var(--font-mono);
      font-size: 0.68rem;
      color: var(--ink-3);
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 0.35rem;
    }}
    .highlights {{
      margin: 0;
      padding-left: 1.1rem;
      font-size: 0.84rem;
      color: var(--ink-2);
      display: flex;
      flex-direction: column;
      gap: 0.28rem;
    }}
    .swatches {{ display: flex; flex-wrap: wrap; gap: 0.35rem; align-items: center; }}
    .swatch {{
      display: inline-flex;
      align-items: center;
      gap: 0.32rem;
      padding: 0.16rem 0.45rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-subtle);
      font-family: var(--font-mono);
      font-size: 0.72rem;
      color: var(--ink-2);
      cursor: pointer;
    }}
    .dot {{
      width: 11px;
      height: 11px;
      border-radius: 50%;
      border: 1px solid rgba(128, 128, 128, 0.35);
      flex-shrink: 0;
    }}
    .meta-chips {{ display: flex; flex-wrap: wrap; gap: 0.35rem; }}
    .chip {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      padding: 0.16rem 0.48rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-subtle);
      color: var(--ink-2);
      cursor: pointer;
    }}
    .chip.font-chip {{ border-style: dashed; }}
    .chip:hover {{ border-color: var(--accent); color: var(--accent); }}
    .links {{
      margin-top: auto;
      padding-top: 0.7rem;
      border-top: 1px solid var(--border);
      display: flex;
      gap: 0.85rem;
      flex-wrap: wrap;
      align-items: center;
      font-family: var(--font-mono);
      font-size: 0.79rem;
    }}
    .links a, .links button {{
      color: var(--accent);
      text-decoration: none;
      background: none;
      border: none;
      padding: 0;
      font: inherit;
      cursor: pointer;
    }}
    .links a:hover, .links button:hover {{
      text-decoration: underline;
      text-underline-offset: 3px;
    }}
    .empty {{
      grid-column: 1 / -1;
      text-align: center;
      padding: 3rem 1rem;
      border: 1px dashed var(--border);
      border-radius: var(--radius);
      color: var(--ink-3);
    }}
    /* Lightbox modal */
    dialog.lightbox {{
      width: min(1080px, 94vw);
      max-height: 92vh;
      padding: 0;
      border: 1px solid var(--border-strong);
      border-radius: 16px;
      background: var(--surface);
      color: var(--ink);
      box-shadow: 0 24px 80px rgba(0, 0, 0, 0.45);
      overflow: hidden;
    }}
    dialog.lightbox::backdrop {{
      background: rgba(11, 12, 14, 0.72);
      backdrop-filter: blur(4px);
    }}
    .lb-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      padding: 0.9rem 1.2rem;
      border-bottom: 1px solid var(--border);
    }}
    .lb-title {{ font-weight: 600; font-size: 0.98rem; }}
    .lb-actions {{ display: flex; gap: 0.5rem; align-items: center; }}
    .lb-body {{
      padding: 1rem 1.2rem 1.25rem;
      overflow-y: auto;
      max-height: calc(92vh - 64px);
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }}
    .lb-stage img {{
      width: 100%;
      border-radius: 10px;
      border: 1px solid var(--border);
      display: block;
    }}
    .lb-stage iframe {{
      width: 100%;
      height: 68vh;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #fff;
    }}
    .lb-note {{
      font-size: 0.82rem;
      color: var(--ink-3);
      font-family: var(--font-mono);
    }}
    .toast {{
      position: fixed;
      bottom: 1.25rem;
      right: 1.25rem;
      background: var(--ink);
      color: var(--bg);
      padding: 0.5rem 0.85rem;
      border-radius: 8px;
      font-family: var(--font-mono);
      font-size: 0.8rem;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s;
      z-index: 99;
    }}
    .toast.show {{ opacity: 1; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Nice-UI-Collection</h1>
        <p class="subtitle">Visual moodboard of research project pages, scientific figures, typography pairings, and presentation videos.</p>
      </div>
      <div class="header-actions">
        <button class="ghost" id="typeTesterBtn" type="button">Aa Type Tester</button>
        <button class="ghost" id="themeBtn" type="button">Theme</button>
      </div>
    </header>

    <section class="controls">
      <div class="search-row">
        <input id="search" type="search" placeholder="Search titles, fonts, tags, venues, highlights..." />
        <span class="count" id="count"></span>
      </div>
      <div class="pills" id="catPills"></div>
      <div class="type-bar" id="typeBar">
        <label for="sampleText">Live Sample</label>
        <input id="sampleText" type="text" value="Differentiable Optical Rendering — 0123456789" />
        <label for="sampleSize">Size</label>
        <input id="sampleSize" type="range" min="18" max="44" value="26" />
      </div>
      <div class="active-filter" id="activeFilter">
        <span id="activeFilterLabel"></span>
        <button class="ghost" id="clearFilterBtn" type="button">Clear</button>
      </div>
    </section>

    <main class="grid" id="grid"></main>
  </div>

  <dialog class="lightbox" id="lightbox">
    <div class="lb-head">
      <span class="lb-title" id="lbTitle"></span>
      <div class="lb-actions">
        <button class="ghost" id="lbModeBtn" type="button">Live Embed</button>
        <a class="ghost" id="lbOpenLink" href="#" target="_blank" rel="noopener" style="text-decoration:none;">Open Site ↗</a>
        <button class="ghost" id="lbCloseBtn" type="button">Close</button>
      </div>
    </div>
    <div class="lb-body">
      <div class="lb-stage" id="lbStage"></div>
      <div id="lbMeta"></div>
    </div>
  </dialog>

  <div class="toast" id="toast"></div>

  <script id="collection-data" type="application/json">{data_json}</script>
  <script>
    const DATA = JSON.parse(document.getElementById("collection-data").textContent);
    const state = {{
      category: "all",
      query: "",
      chipType: null,
      chipValue: null,
      showTypeTester: false,
      sampleText: "Differentiable Optical Rendering — 0123456789",
      sampleSize: 26,
      lbItem: null,
      lbLive: false,
    }};

    const gridEl = document.getElementById("grid");
    const countEl = document.getElementById("count");
    const pillsEl = document.getElementById("catPills");
    const searchEl = document.getElementById("search");
    const typeBarEl = document.getElementById("typeBar");
    const sampleTextEl = document.getElementById("sampleText");
    const sampleSizeEl = document.getElementById("sampleSize");
    const activeFilterEl = document.getElementById("activeFilter");
    const activeFilterLabelEl = document.getElementById("activeFilterLabel");
    const toastEl = document.getElementById("toast");
    const lightboxEl = document.getElementById("lightbox");
    const lbTitleEl = document.getElementById("lbTitle");
    const lbStageEl = document.getElementById("lbStage");
    const lbMetaEl = document.getElementById("lbMeta");
    const lbModeBtn = document.getElementById("lbModeBtn");
    const lbOpenLink = document.getElementById("lbOpenLink");

    const catById = Object.fromEntries(DATA.categories.map(c => [c.id, c]));
    const itemById = Object.fromEntries(DATA.items.map(it => [it.id, it]));

    function esc(str) {{
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function showToast(msg) {{
      toastEl.textContent = msg;
      toastEl.classList.add("show");
      clearTimeout(showToast._t);
      showToast._t = setTimeout(() => toastEl.classList.remove("show"), 1600);
    }}

    const LOADED_FONTS = new Set(["IBM Plex Sans", "IBM Plex Mono", "Hanken Grotesk", "DM Mono", "Optima"]);

    function fontStackFor(item) {{
      if (item.specimen_font) return item.specimen_font;
      const available = (item.fonts || []).filter(f => LOADED_FONTS.has(f));
      if (available.length) {{
        return available.map(f => `"${{f}}"`).join(", ") + ", sans-serif";
      }}
      return "";
    }}

    function renderPills() {{
      const counts = {{ all: DATA.items.length }};
      for (const item of DATA.items) counts[item.category] = (counts[item.category] || 0) + 1;
      const pills = [
        {{ id: "all", label: `All (${{counts.all}})` }},
        ...DATA.categories.map(c => ({{ id: c.id, label: `${{c.icon || ""}} ${{c.name}} (${{counts[c.id] || 0}})`.trim() }}))
      ];
      pillsEl.innerHTML = pills.map(p =>
        `<button class="pill ${{state.category === p.id ? "active" : ""}}" data-cat="${{esc(p.id)}}" type="button">${{esc(p.label)}}</button>`
      ).join("");
    }}

    function matches(item) {{
      if (state.category !== "all" && item.category !== state.category) return false;
      if (state.chipType === "tag" && !item.tags.includes(state.chipValue)) return false;
      if (state.chipType === "font" && !item.fonts.includes(state.chipValue)) return false;
      if (state.query) {{
        const hay = [
          item.title, item.venue, item.authors, item.summary,
          ...item.tags, ...item.fonts, ...item.highlights
        ].join(" ").toLowerCase();
        if (!hay.includes(state.query)) return false;
      }}
      return true;
    }}

    function renderGrid() {{
      const visible = DATA.items.filter(matches);
      countEl.textContent = `${{visible.length}} / ${{DATA.items.length}} shown`;

      const showBar = state.showTypeTester || state.category === "typography";
      typeBarEl.classList.toggle("show", showBar);

      if (state.chipType) {{
        activeFilterLabelEl.textContent = `Filtered by ${{state.chipType}}: ${{state.chipValue}}`;
        activeFilterEl.classList.add("show");
      }} else {{
        activeFilterEl.classList.remove("show");
      }}

      if (!visible.length) {{
        gridEl.innerHTML = `<div class="empty">No matching items. Try clearing filters or adding one via <code>scripts/add.py</code>.</div>`;
        return;
      }}

      gridEl.innerHTML = visible.map(item => {{
        const cat = catById[item.category] || {{ name: item.category, icon: "" }};
        const ribbonHtml = item.palette.length
          ? `<div class="palette-ribbon">${{item.palette.map(hex => `<span style="background:${{esc(hex)}}"></span>`).join("")}}</div>`
          : "";
        const previewHtml = item.preview
          ? `<div class="preview-wrap" data-zoom="${{esc(item.id)}}">
               <img class="preview" src="${{esc(item.preview)}}" alt="${{esc(item.title)}} preview" loading="lazy" />
               <span class="preview-hint">Inspect / Live Preview</span>
             </div>`
          : "";
        const venueHtml = item.venue ? `<span class="venue">${{esc(item.venue)}}</span>` : "";
        const authorsHtml = item.authors ? `<p class="authors">${{esc(item.authors)}}</p>` : "";
        const summaryHtml = item.summary ? `<p class="summary">${{esc(item.summary)}}</p>` : "";

        const stack = fontStackFor(item);
        const showSpecimen = (item.category === "typography" || state.showTypeTester) && stack;
        const specimenHtml = showSpecimen
          ? `<div class="live-specimen" style="font-family:${{esc(stack)}};font-size:${{state.sampleSize}}px">
               <span class="live-specimen-cap">Live Render · ${{esc(item.fonts.join(" + "))}}</span>
               ${{esc(state.sampleText || item.specimen_sample || item.title)}}
             </div>`
          : "";

        const highlightsHtml = item.highlights.length
          ? `<ul class="highlights">${{item.highlights.map(h => `<li>${{esc(h)}}</li>`).join("")}}</ul>`
          : "";
        const paletteHtml = item.palette.length
          ? `<div class="swatches">${{item.palette.map(hex =>
              `<button class="swatch" data-copy="${{esc(hex)}}" title="Click to copy ${{esc(hex)}}" type="button"><span class="dot" style="background:${{esc(hex)}}"></span>${{esc(hex.toUpperCase())}}</button>`
            ).join("")}}</div>`
          : "";
        const fontsHtml = item.fonts.map(f =>
          `<button class="chip font-chip" data-font="${{esc(f)}}" type="button">Aa ${{esc(f)}}</button>`
        ).join("");
        const tagsHtml = item.tags.map(t =>
          `<button class="chip" data-tag="${{esc(t)}}" type="button">#${{esc(t)}}</button>`
        ).join("");
        const links = [
          `<a href="${{esc(item.url)}}" target="_blank" rel="noopener">Website ↗</a>`,
          item.paper ? `<a href="${{esc(item.paper)}}" target="_blank" rel="noopener">Paper</a>` : "",
          item.repo ? `<a href="${{esc(item.repo)}}" target="_blank" rel="noopener">Code</a>` : "",
          item.video ? `<a href="${{esc(item.video)}}" target="_blank" rel="noopener">Video</a>` : "",
          item.preview ? `<button type="button" data-zoom="${{esc(item.id)}}">Zoom</button>` : "",
        ].filter(Boolean).join("");

        return `
          <article class="card">
            ${{ribbonHtml}}
            ${{previewHtml}}
            <div class="card-body">
              <div class="card-top">
                <span>${{esc((cat.icon ? cat.icon + " " : "") + cat.name)}}</span>
                ${{venueHtml}}
              </div>
              <h2><a href="${{esc(item.url)}}" target="_blank" rel="noopener">${{esc(item.title)}}</a></h2>
              ${{authorsHtml}}
              ${{specimenHtml}}
              ${{summaryHtml}}
              ${{highlightsHtml}}
              ${{paletteHtml}}
              <div class="meta-chips">${{fontsHtml}}${{tagsHtml}}</div>
              <div class="links">${{links}}</div>
            </div>
          </article>
        `;
      }}).join("");
    }}

    function renderLightbox() {{
      const item = state.lbItem;
      if (!item) return;
      lbTitleEl.textContent = item.title;
      lbOpenLink.href = item.url;
      lbModeBtn.textContent = state.lbLive ? "Screenshot" : "Live Embed";

      if (state.lbLive) {{
        lbStageEl.innerHTML = `
          <iframe src="${{esc(item.url)}}" title="${{esc(item.title)}}" referrerpolicy="no-referrer"></iframe>
          <p class="lb-note">Note: Some sites (e.g. X/Twitter) block iframe embedding — use "Open Site ↗" if blank.</p>
        `;
      }} else {{
        lbStageEl.innerHTML = item.preview
          ? `<img src="${{esc(item.preview)}}" alt="${{esc(item.title)}}" />`
          : `<p class="lb-note">No screenshot available yet.</p>`;
      }}

      const swatches = item.palette.map(hex =>
        `<button class="swatch" data-copy="${{esc(hex)}}" type="button"><span class="dot" style="background:${{esc(hex)}}"></span>${{esc(hex.toUpperCase())}}</button>`
      ).join("");
      const bullets = item.highlights.map(h => `<li>${{esc(h)}}</li>`).join("");
      lbMetaEl.innerHTML = `
        <div class="swatches" style="margin-bottom:0.6rem">${{swatches}}</div>
        ${{bullets ? `<ul class="highlights">${{bullets}}</ul>` : ""}}
      `;
    }}

    function openLightbox(itemId) {{
      const item = itemById[itemId];
      if (!item) return;
      state.lbItem = item;
      state.lbLive = false;
      renderLightbox();
      lightboxEl.showModal();
    }}

    pillsEl.addEventListener("click", (e) => {{
      const btn = e.target.closest("[data-cat]");
      if (!btn) return;
      state.category = btn.dataset.cat;
      renderPills();
      renderGrid();
    }});

    searchEl.addEventListener("input", (e) => {{
      state.query = e.target.value.trim().toLowerCase();
      renderGrid();
    }});

    sampleTextEl.addEventListener("input", (e) => {{
      state.sampleText = e.target.value;
      renderGrid();
    }});

    sampleSizeEl.addEventListener("input", (e) => {{
      state.sampleSize = Number(e.target.value);
      renderGrid();
    }});

    document.getElementById("typeTesterBtn").addEventListener("click", () => {{
      state.showTypeTester = !state.showTypeTester;
      renderGrid();
    }});

    document.addEventListener("click", (e) => {{
      const copyBtn = e.target.closest("[data-copy]");
      if (copyBtn) {{
        const val = copyBtn.dataset.copy;
        navigator.clipboard?.writeText(val).then(() => showToast(`Copied ${{val}}`));
        return;
      }}
      const zoomBtn = e.target.closest("[data-zoom]");
      if (zoomBtn) {{
        openLightbox(zoomBtn.dataset.zoom);
        return;
      }}
      const tagBtn = e.target.closest("[data-tag]");
      if (tagBtn) {{
        state.chipType = "tag";
        state.chipValue = tagBtn.dataset.tag;
        renderGrid();
        return;
      }}
      const fontBtn = e.target.closest("[data-font]");
      if (fontBtn) {{
        state.chipType = "font";
        state.chipValue = fontBtn.dataset.font;
        renderGrid();
      }}
    }});

    lbModeBtn.addEventListener("click", () => {{
      state.lbLive = !state.lbLive;
      renderLightbox();
    }});

    document.getElementById("lbCloseBtn").addEventListener("click", () => lightboxEl.close());
    lightboxEl.addEventListener("click", (e) => {{
      if (e.target === lightboxEl) lightboxEl.close();
    }});

    document.getElementById("clearFilterBtn").addEventListener("click", () => {{
      state.chipType = null;
      state.chipValue = null;
      renderGrid();
    }});

    document.getElementById("themeBtn").addEventListener("click", () => {{
      const cur = document.documentElement.getAttribute("data-theme");
      const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
      const next = cur ? (cur === "dark" ? "light" : "dark") : (prefersDark ? "light" : "dark");
      document.documentElement.setAttribute("data-theme", next);
    }});

    renderPills();
    renderGrid();
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build palettes, README.md, and docs/index.html from data/collection.toml.")
    parser.add_argument("--check", action="store_true", help="Validate TOML and check that generated files are up to date.")
    args = parser.parse_args()

    categories, items = load_and_validate()
    palette_svgs = compute_palette_svgs(items)
    readme_content = render_readme(categories, items, palette_svgs)
    gallery_content = render_gallery_html(categories, items)

    if args.check:
        stale: list[str] = []
        if not README_PATH.is_file() or README_PATH.read_text(encoding="utf-8") != readme_content:
            stale.append("README.md")
        if not DOCS_PATH.is_file() or DOCS_PATH.read_text(encoding="utf-8") != gallery_content:
            stale.append("docs/index.html")
        for fname, content in palette_svgs.items():
            p = PALETTES_DIR / fname
            if not p.is_file() or p.read_text(encoding="utf-8") != content:
                stale.append(f"docs/assets/palettes/{fname}")
        if stale:
            print(f"Out of sync: {', '.join(stale)}. Run `python3 scripts/build.py`.", file=sys.stderr)
            raise SystemExit(1)
        print(f"OK: {len(items)} items validated, generated files are up to date.")
        return

    PALETTES_DIR.mkdir(parents=True, exist_ok=True)
    # Remove stale palette SVGs
    for existing in PALETTES_DIR.glob("*.svg"):
        if existing.name not in palette_svgs:
            existing.unlink()
    for fname, content in palette_svgs.items():
        (PALETTES_DIR / fname).write_text(content, encoding="utf-8")

    README_PATH.write_text(readme_content, encoding="utf-8")
    DOCS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOCS_PATH.write_text(gallery_content, encoding="utf-8")
    print(
        f"Generated {len(palette_svgs)} palette SVGs, README.md, and docs/index.html "
        f"({len(items)} items across {len(categories)} categories)."
    )


if __name__ == "__main__":
    main()
