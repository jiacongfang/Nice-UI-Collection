#!/usr/bin/env python3
"""Validate data/collection.toml and generate README.md and docs/index.html.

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
PREVIEWS_DIR = ROOT / "assets" / "previews"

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


def format_palette_md(palette: list[str]) -> str:
    if not palette:
        return ""
    chips = []
    for hex_color in palette:
        code = hex_color.upper()
        chips.append(f"`{code}`")
    return " · ".join(chips)


def render_readme(categories: list[dict], items: list[dict]) -> str:
    by_cat: dict[str, list[dict]] = collections.defaultdict(list)
    for item in items:
        by_cat[item["category"]].append(item)

    # Sort newest first within each category, then by title
    for cat_items in by_cat.values():
        cat_items.sort(key=lambda x: (str(x.get("added", "")), x["title"].lower()), reverse=True)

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
        "[Structured Data (`data/collection.toml`)](data/collection.toml) · "
        "[Maintenance Guide (`MAINTENANCE.md`)](MAINTENANCE.md) · "
        "[Static Visual Gallery (`docs/index.html`)](docs/index.html)"
    )
    lines.append("")

    # Table of contents
    lines.append("## Categories")
    lines.append("")
    lines.append("| Category | Items | Focus |")
    lines.append("| :--- | :---: | :--- |")
    for cat in categories:
        count = len(by_cat[cat["id"]])
        icon = cat.get("icon", "•")
        anchor = re.sub(r"[^a-z0-9 -]", "", f"{cat['name']}".lower()).strip().replace(" ", "-")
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
                f"`python3 scripts/add.py <url> -c {cat['id']}` or edit `data/collection.toml`._"
            )
            lines.append("")
            continue

        for item in cat_items:
            venue = f" `{item['venue']}`" if item.get("venue") else ""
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
                lines.append(f"![{item['title']} preview]({preview})")
                lines.append("")

            if item.get("summary"):
                lines.append(item["summary"])
                lines.append("")

            details: list[str] = []
            if item.get("fonts"):
                fonts_str = ", ".join(f"`{f}`" for f in item["fonts"])
                details.append(f"- **Fonts:** {fonts_str}")
            if item.get("palette"):
                details.append(f"- **Palette:** {format_palette_md(item['palette'])}")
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
            used_in = ", ".join(f"[{it['id']}]({it['url']})" for it in font_map[font])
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
    lines.append("# Auto-fetch metadata from a URL and rebuild README + gallery")
    lines.append('python3 scripts/add.py https://example.github.io/ -c project-pages -t interactive-demo,editorial --venue "CVPR 2026"')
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
        # docs/index.html sits one directory down from repo root
        preview_rel = f"../{preview}" if preview and not preview.startswith(("http://", "https://")) else preview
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
                "summary": item.get("summary", ""),
                "highlights": item.get("highlights", []),
                "preview": preview_rel or "",
            }
        )

    payload_items.sort(key=lambda x: (x["added"], x["title"].lower()), reverse=True)
    payload = {"categories": categories, "items": payload_items}
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Nice-UI-Collection — Research Aesthetic &amp; UI Showcase</title>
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
      --radius: 12px;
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
      max-width: 1080px;
      margin: 0 auto;
      padding: 2.5rem 1.25rem 4rem;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 1rem;
      flex-wrap: wrap;
      padding-bottom: 1.5rem;
      border-bottom: 1px solid var(--border);
    }}
    h1 {{
      margin: 0;
      font-size: 1.75rem;
      letter-spacing: -0.02em;
    }}
    .subtitle {{
      margin: 0.4rem 0 0;
      color: var(--ink-2);
      max-width: 64ch;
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
      padding: 0.45rem 0.75rem;
      font-family: var(--font-mono);
      font-size: 0.8rem;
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
    input[type="search"] {{
      flex: 1;
      min-width: 240px;
      padding: 0.65rem 0.9rem;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      font-size: 0.95rem;
      font-family: inherit;
    }}
    input[type="search"]:focus {{
      outline: 2px solid var(--accent);
      outline-offset: 1px;
    }}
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
      padding: 0.32rem 0.78rem;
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
      grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
      gap: 1.15rem;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.15rem 1.2rem;
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      transition: border-color 0.15s, transform 0.15s;
    }}
    .card:hover {{
      border-color: var(--border-strong);
      transform: translateY(-1px);
    }}
    .preview {{
      width: 100%;
      aspect-ratio: 16 / 9;
      object-fit: cover;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface-subtle);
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
      padding: 0.15rem 0.5rem;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}
    .card h2 {{
      margin: 0;
      font-size: 1.08rem;
      line-height: 1.35;
      letter-spacing: -0.01em;
    }}
    .card h2 a {{
      color: var(--ink);
      text-decoration: none;
    }}
    .card h2 a:hover {{
      color: var(--accent);
      text-decoration: underline;
      text-underline-offset: 3px;
    }}
    .authors {{
      font-size: 0.82rem;
      color: var(--ink-3);
      margin: -0.35rem 0 0;
    }}
    .summary {{
      margin: 0;
      font-size: 0.9rem;
      color: var(--ink-2);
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
    .swatches {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      align-items: center;
    }}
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
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 1px solid rgba(128, 128, 128, 0.35);
      flex-shrink: 0;
    }}
    .meta-chips {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
    }}
    .chip {{
      font-family: var(--font-mono);
      font-size: 0.73rem;
      padding: 0.16rem 0.48rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-subtle);
      color: var(--ink-2);
      cursor: pointer;
    }}
    .chip.font-chip {{
      border-style: dashed;
    }}
    .chip:hover {{
      border-color: var(--accent);
      color: var(--accent);
    }}
    .links {{
      margin-top: auto;
      padding-top: 0.65rem;
      border-top: 1px solid var(--border);
      display: flex;
      gap: 0.85rem;
      flex-wrap: wrap;
      font-family: var(--font-mono);
      font-size: 0.79rem;
    }}
    .links a {{
      color: var(--accent);
      text-decoration: none;
    }}
    .links a:hover {{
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
    }}
    .toast.show {{ opacity: 1; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Nice-UI-Collection</h1>
        <p class="subtitle">Curated research project pages, scientific figures, typography pairings, and presentation videos.</p>
      </div>
      <div class="header-actions">
        <button class="ghost" id="themeBtn" type="button">Toggle theme</button>
      </div>
    </header>

    <section class="controls">
      <div class="search-row">
        <input id="search" type="search" placeholder="Search titles, fonts, tags, venues, highlights..." />
        <span class="count" id="count"></span>
      </div>
      <div class="pills" id="catPills"></div>
      <div class="active-filter" id="activeFilter">
        <span id="activeFilterLabel"></span>
        <button class="ghost" id="clearFilterBtn" type="button">Clear</button>
      </div>
    </section>

    <main class="grid" id="grid"></main>
  </div>
  <div class="toast" id="toast"></div>

  <script id="collection-data" type="application/json">{data_json}</script>
  <script>
    const DATA = JSON.parse(document.getElementById("collection-data").textContent);
    const state = {{ category: "all", query: "", chipType: null, chipValue: null }};

    const gridEl = document.getElementById("grid");
    const countEl = document.getElementById("count");
    const pillsEl = document.getElementById("catPills");
    const searchEl = document.getElementById("search");
    const activeFilterEl = document.getElementById("activeFilter");
    const activeFilterLabelEl = document.getElementById("activeFilterLabel");
    const toastEl = document.getElementById("toast");

    const catById = Object.fromEntries(DATA.categories.map(c => [c.id, c]));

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
        const previewHtml = item.preview
          ? `<img class="preview" src="${{esc(item.preview)}}" alt="${{esc(item.title)}} preview" loading="lazy" />`
          : "";
        const venueHtml = item.venue ? `<span class="venue">${{esc(item.venue)}}</span>` : "";
        const authorsHtml = item.authors ? `<p class="authors">${{esc(item.authors)}}</p>` : "";
        const summaryHtml = item.summary ? `<p class="summary">${{esc(item.summary)}}</p>` : "";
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
        ].filter(Boolean).join("");

        return `
          <article class="card">
            ${{previewHtml}}
            <div class="card-top">
              <span>${{esc((cat.icon ? cat.icon + " " : "") + cat.name)}}</span>
              ${{venueHtml}}
            </div>
            <h2><a href="${{esc(item.url)}}" target="_blank" rel="noopener">${{esc(item.title)}}</a></h2>
            ${{authorsHtml}}
            ${{summaryHtml}}
            ${{highlightsHtml}}
            ${{paletteHtml}}
            <div class="meta-chips">${{fontsHtml}}${{tagsHtml}}</div>
            <div class="links">${{links}}</div>
          </article>
        `;
      }}).join("");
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

    gridEl.addEventListener("click", (e) => {{
      const copyBtn = e.target.closest("[data-copy]");
      if (copyBtn) {{
        const val = copyBtn.dataset.copy;
        navigator.clipboard?.writeText(val).then(() => showToast(`Copied ${{val}}`));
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
    parser = argparse.ArgumentParser(description="Build README.md and docs/index.html from data/collection.toml.")
    parser.add_argument("--check", action="store_true", help="Validate TOML and check that generated files are up to date.")
    args = parser.parse_args()

    categories, items = load_and_validate()
    readme_content = render_readme(categories, items)
    gallery_content = render_gallery_html(categories, items)

    if args.check:
        stale: list[str] = []
        if not README_PATH.is_file() or README_PATH.read_text(encoding="utf-8") != readme_content:
            stale.append("README.md")
        if not DOCS_PATH.is_file() or DOCS_PATH.read_text(encoding="utf-8") != gallery_content:
            stale.append("docs/index.html")
        if stale:
            print(f"Out of sync: {', '.join(stale)}. Run `python3 scripts/build.py`.", file=sys.stderr)
            raise SystemExit(1)
        print(f"OK: {len(items)} items validated, generated files are up to date.")
        return

    README_PATH.write_text(readme_content, encoding="utf-8")
    DOCS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOCS_PATH.write_text(gallery_content, encoding="utf-8")
    print(f"Generated README.md and docs/index.html ({len(items)} items across {len(categories)} categories).")


if __name__ == "__main__":
    main()
