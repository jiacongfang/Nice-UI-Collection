<!-- AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY. -->
<!-- Edit data/collection.toml and run `python3 scripts/build.py`. -->

# Nice-UI-Collection

> A curated personal collection of well-crafted **research project pages**, **scientific figures & plots**, **typography & font pairings**, **paper presentation videos**, and **design resources**.

**2** items · **1/5** active categories · **4** fonts spotted · Last updated `2026-12-14`

Quick links: [Structured Data (`data/collection.toml`)](data/collection.toml) · [Maintenance Guide (`MAINTENANCE.md`)](MAINTENANCE.md) · [Static Visual Gallery (`docs/index.html`)](docs/index.html)

## Categories

| Category | Items | Focus |
| :--- | :---: | :--- |
| 🌐 [Research Project Pages](#research-project-pages) | 2 | Interactive demos, editorial layouts, storytelling explainers, and refined academic websites. |
| 📊 [Figures & Scientific Plots](#figures--scientific-plots) | 0 | Clean architecture diagrams, data visualizations, qualitative comparison layouts, and color systems. |
| 🔤 [Typography & Fonts](#typography--fonts) | 0 | Font pairings, monospace/sans combinations, and type hierarchies for papers, web pages, and slides. |
| 🎬 [Presentation & Teaser Videos](#presentation--teaser-videos) | 0 | Compelling paper teasers, motion graphics, oral talks, and visual storytelling reels. |
| 🛠️ [Templates & Design Resources](#templates--design-resources) | 0 | Reusable web templates, plotting libraries, icon packs, and color palette references. |

## Research Project Pages

_Interactive demos, editorial layouts, storytelling explainers, and refined academic websites._

### [MOD-ISP: A Modular, Open, and Differentiable Image Signal Processor](https://modisp.github.io/) `arXiv 2026`

[Website](https://modisp.github.io/) · [Code](https://github.com/KaranpreetRaja/modisp) — Karanpreet Raja, SaiKiran Tedla, Michael S. Brown (York University & University of Toronto)

PyTorch 17-stage DNG-compliant differentiable ISP paired with a crisp editorial project page and an in-browser WebGL interactive demo.

- **Fonts:** `IBM Plex Sans`, `IBM Plex Mono`
- **Palette:** `#FBFBFA` · `#16181B` · `#C4401A` · `#A7C4FF` · `#1D3A8A`
- **Tags:** `#interactive-demo` `#webgl` `#editorial` `#design-tokens` `#light-theme` `#pipeline-diagram` `#isp`
- **Added:** `2026-12-14`

**Why it stands out:**
- Shared CSS design token system (tokens.css) using a warm paper ground (#FBFBFA), hairline borders, and vermilion accent (#C4401A)
- Self-hosted IBM Plex Sans + IBM Plex Mono typography for clean technical readability
- In-browser WebGL interactive demo stepping through 17 ISP stages with split comparison sliders (vs. DNG SDK, RawPy, Darktable) and a spotlight tutorial
- Web pipeline diagrams intentionally harmonized with the paper's figure palette (#A7C4FF fills with #1D3A8A navy ink)

### [GLUT: 3D Gaussian Lookup Table for Continuous Color Transformation](https://color.cvc.uab.cat/glut/) `NeurIPS 2026`

[Website](https://color.cvc.uab.cat/glut/) · [Paper](https://arxiv.org/abs/2605.19889) · [Code](https://github.com/CVC-Color/glut) — Danna Xue, David Serrano-Lozano, Shaolin Su, Javier Vazquez-Corral (Color Group @ CVC / UAB)

Continuous, compact, and editable Gaussian-based 3D color LUT representation showcased in a disciplined dark-mode interactive explainer.

- **Fonts:** `Hanken Grotesk`, `DM Mono`
- **Palette:** `#0B0C0E` · `#131519` · `#E8EAED` · `#2BB3A3` · `#E8505B` · `#6F95EA`
- **Tags:** `#interactive-demo` `#threejs` `#dark-theme` `#storytelling` `#color-science` `#try-your-own-photo`
- **Added:** `2026-12-14`

**Why it stands out:**
- Intentional dark studio palette (#0B0C0E ground, #131519 demo stage) constrained strictly to three logo hues (teal, red, blue) so photos stay focal
- Balanced reading geometry: centered 46rem prose column paired with a slightly wider 50rem interactive demo stage
- Hanken Grotesk + DM Mono pairing with uppercase monospace section labels and sticky numbered navigation (1 Motivation -> 4 LUT Editing)
- Real models running directly in-browser (Three.js + WebGL): .cube LUT explorer, style blending, interactive LUT editing, and 'Try your own photo'

## Figures & Scientific Plots

_Clean architecture diagrams, data visualizations, qualitative comparison layouts, and color systems._

_No entries yet. Add one with `python3 scripts/add.py <url> -c figures` or edit `data/collection.toml`._

## Typography & Fonts

_Font pairings, monospace/sans combinations, and type hierarchies for papers, web pages, and slides._

_No entries yet. Add one with `python3 scripts/add.py <url> -c typography` or edit `data/collection.toml`._

## Presentation & Teaser Videos

_Compelling paper teasers, motion graphics, oral talks, and visual storytelling reels._

_No entries yet. Add one with `python3 scripts/add.py <url> -c videos` or edit `data/collection.toml`._

## Templates & Design Resources

_Reusable web templates, plotting libraries, icon packs, and color palette references._

_No entries yet. Add one with `python3 scripts/add.py <url> -c tools` or edit `data/collection.toml`._

## Typography & Fonts Seen in the Wild

| Font Family | Used In |
| :--- | :--- |
| `DM Mono` | [glut](https://color.cvc.uab.cat/glut/) |
| `Hanken Grotesk` | [glut](https://color.cvc.uab.cat/glut/) |
| `IBM Plex Mono` | [mod-isp](https://modisp.github.io/) |
| `IBM Plex Sans` | [mod-isp](https://modisp.github.io/) |

## Tags

`#interactive-demo` (2) · `#color-science` (1) · `#dark-theme` (1) · `#design-tokens` (1) · `#editorial` (1) · `#isp` (1) · `#light-theme` (1) · `#pipeline-diagram` (1) · `#storytelling` (1) · `#threejs` (1) · `#try-your-own-photo` (1) · `#webgl` (1)

## Quick Add & Maintenance

```bash
# Auto-fetch metadata from a URL and rebuild README + gallery
python3 scripts/add.py https://example.github.io/ -c project-pages -t interactive-demo,editorial --venue "CVPR 2026"

# Or edit data/collection.toml manually and regenerate
python3 scripts/build.py
```

See [MAINTENANCE.md](MAINTENANCE.md) for the full curation workflow, tagging conventions, and GitHub Pages setup.
