#!/usr/bin/env python3
"""
Builds Press-Ready 6" x 9" Amazon KDP Full-Color Editions + 300-DPI Wraparound Print Covers
+ Web Bookstore Cover Thumbnails + Social OpenGraph Card for:
  - Flagship 1-Volume Trade Edition (54 Curated Signature Chapters across Parts I–VI)
  - Complete 295-Chapter Full-Color 4-Volume Set (Volumes I, II, III, IV — all strictly <= 600 pages
    for KDP Standard Color Paperback eligibility at $1.00 + $0.0255/page!)

Outputs:
  - book/kdp/KDP_<ID>_Interior_6x9_Color.pdf
  - book/kdp/KDP_<ID>_Cover_Wrap_Color.pdf
  - assets/covers/cover_<id>.jpg            (crisp front-cover thumbnails for website bookstore)
  - assets/og-card.png                      (1200x630 social preview image)
  - assets/favicon.svg                      (vector site icon)
  - data/kdp_editions.json                  (exact page counts, spine widths, KDP costs & ASIN slots)
"""
import html as html_mod
import json
import math
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from PIL import Image

from print_layout_helpers import (
    classify_print_exhibit,
    compute_adaptive_chapter_overrides,
    measure_kdp_chapter_pagination,
    optimize_svg_for_print,
    prepare_print_exhibit_image,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BOOK_DIR = ROOT / "book"
KDP_DIR = BOOK_DIR / "kdp"
COVERS_DIR = ROOT / "assets" / "covers"
PRINT_EXHIBIT_CACHE = Path("/tmp/ot_kdp_print_exhibits")

CHROME_CANDIDATES = [
    shutil.which("google-chrome"),
    shutil.which("chromium"),
    shutil.which("chromium-browser"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]
CHROME = next((c for c in CHROME_CANDIDATES if c and Path(c).exists()), None)


def count_pdf_pages(pdf_path: Path) -> int:
    raw = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page\b", raw))


_SUB_MAP = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP_MAP = {
    "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5",
    "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9", "⁺": "+", "⁻": "-",
}
_DIRECT_PRINT_MAP = {
    "\u00a0": " ",
    "\u200d": "",
    "\ufe0f": "",
    "‐": "-",
    "−": "-",
    "№": "No.",
    "✂": "[60s]",
    "📊": "",
    "▸": "&raquo;",
    "▼": "v",
    "✓": "+",
    "✗": "x",
    "✕": "x",
    "→": "-&gt;",
    "↑": "(up)",
    "↓": "(down)",
    "⇄": "&lt;-&gt;",
    "≈": "~",
    "≠": "!=",
    "≤": "&lt;=",
    "≥": "&gt;=",
    "√": "sqrt",
    "∝": "prop.",
    "‰": " per mille",
}
_SAFE_TYPO = set("©®°±×÷·–—‘’“”•…")


def sanitize_kdp_print_html(html_str: str) -> str:
    """
    Guarantees 100% KDP RIP font compatibility by replacing dingbats, emojis,
    Unicode sub/superscripts, arrows, and non-Latin fallback glyphs that trigger
    macOS CoreText system fallback fonts (e.g. LucidaGrande-Bold, AppleMyungjo).
    """
    # Normalize SVG/CSS system font aliases to KDP-approved PostScript families
    s = (
        html_str
        .replace("font-family: monospace", 'font-family: "Courier New", Courier')
        .replace("font-family:monospace", 'font-family:"Courier New", Courier')
        .replace('font-family="monospace"', "font-family=\"'Courier New', Courier\"")
        .replace("font-family='monospace'", "font-family=\"'Courier New', Courier\"")
        .replace("Menlo", "Courier New")
        .replace("ui-monospace", "Courier New")
        .replace("SFMono-Regular", "Courier New")
        .replace("-apple-system, BlinkMacSystemFont, \"Helvetica Neue\", Arial, sans-serif", "Helvetica, Arial, sans-serif")
        .replace("-apple-system, sans-serif", "Helvetica, Arial, sans-serif")
        .replace("system-ui, -apple-system, sans-serif", "Helvetica, Arial, sans-serif")
        .replace("system-ui, sans-serif", "Helvetica, Arial, sans-serif")
    )
    # Convert runs of Unicode subscripts/superscripts: plain digits inside <svg>, <sub>/<sup> outside <svg>
    def _clean_svg_sub_sup(m_svg):
        blk = m_svg.group(0).translate(_SUB_MAP)
        return re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+", lambda ms: "".join(_SUP_MAP[c] for c in ms.group(0)), blk)

    s = re.sub(r"<svg\b[\s\S]*?</svg>", _clean_svg_sub_sup, s, flags=re.IGNORECASE)
    s = re.sub(r"[₀₁₂₃₄₅₆₇₈₉]+", lambda m: f"<sub>{m.group(0).translate(_SUB_MAP)}</sub>", s)
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+", lambda m: f"<sup>{''.join(_SUP_MAP[c] for c in m.group(0))}</sup>", s)
    for k, v in _DIRECT_PRINT_MAP.items():
        if k in s:
            s = s.replace(k, v)

    out = []
    for ch in s:
        cp = ord(ch)
        if cp < 128 or ch in _SAFE_TYPO or (0x00C0 <= cp <= 0x00FF):
            out.append(ch)
        elif 0x0100 <= cp <= 0x024F:
            # Strip diacritics on Extended-Latin characters missing in Georgia-Bold if needed, or decompose cleanly
            decomp = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
            out.append(decomp if decomp else "")
        elif 0x0370 <= cp <= 0x03FF:
            # Render Greek letters explicitly in Times New Roman (never LucidaGrande)
            greek_names = {
                "Δ": "Delta ", "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta",
                "θ": "theta", "μ": "u", "µ": "u", "π": "pi", "σ": "sigma", "ω": "omega",
            }
            out.append(greek_names.get(ch, ""))
        elif ch == "µ":
            out.append("u")
        else:
            # Drop emojis, flags, CJK/Cyrillic affiliation parentheticals that force OS fallback fonts
            continue
    return "".join(out)


def assert_kdp_fonts(pdf_path: Path):
    data = pdf_path.read_bytes()
    fonts = sorted(set(m.decode("latin1") for m in re.findall(rb"/BaseFont\s*/([^\s/<>\[\]()]+)", data)))
    bad = []
    allowed_roots = ("Georgia", "TimesNewRoman", "Helvetica", "Arial", "CourierNew", "Menlo")
    for f in fonts:
        clean = f.split("+", 1)[-1]
        if not clean.startswith(allowed_roots):
            bad.append(clean)
    if bad:
        raise RuntimeError(f"KDP unsupported font(s) detected in {pdf_path.name}: {sorted(set(bad))} (all={fonts})")


def select_flagship_54(catalog, stories, exhibits):
    """Pick 9 standout illustrated chapters per room (= 54 chapters, ~330-370 pages at 6x9)."""
    priority_slugs = [
        # Garage (9)
        "fractal-wood-burning", "driveway-ied-truck-tire", "dry-ice-suv", "pressure-washer-pinhole",
        "bungee-cord-blindness", "burn-that-stole-calcium-hf-acid", "lactate-that-was-not-lactate-antifreeze",
        "eight-hours-after-cough-nitric-acid", "wheel-without-the-guard-angle-grinder",
        # Kitchen (9)
        "wire-behind-the-pain", "bleach-plus-acid-chlorine", "when-ice-water-burns-ciguatera",
        "black-sea-mad-honey-bradycardia", "toxin-reheating-could-not-undo-cereulide",
        "glaze-in-the-pitcher-citrus-lead", "mushroom-that-outlasted-boiling-bongkrekic",
        "three-spoonfuls-same-table-hemlock", "bone-beyond-the-scope-fish-bone",
        # Medicine (9)
        "chocolate-brown-blood", "hot-baths-fentanyl-patches-deadly", "ten-year-prescription-airway",
        "battery-already-in-the-stomach", "gas-station-royal-honey-blue-vision",
        "vitamin-brain-could-not-spare-wernicke", "shared-root-in-two-prescriptions",
        "bitter-remedy-in-gourd-colocynth", "vape-liquid-off-the-standard-screen-5f-adb",
        # Outdoors (9)
        "spin-class-rhabdo", "contact-lens-tap-water-amoeba", "van-that-was-not-empty",
        "pool-had-another-hazard-drain-suction", "lesson-after-the-rescue-drowning",
        "boots-in-the-snow-and-heatstroke", "meal-and-the-match",
        "harness-and-sudden-drop-suspension", "thirty-seconds-on-pitch-vf-arrest",
        # Hospital (9)
        "negative-test-ectopic-bleed", "nail-gun-normal-xray", "testicular-torsion-doppler",
        "toy-that-kept-growing-water-beads", "metallic-taste-before-cardiac-arrest",
        "potassium-that-rose-in-the-tube", "family-behind-the-enzyme-g6pd",
        "first-two-hours-on-the-chest-supc", "tumor-behind-the-teenage-collapse-ales",
        # Pets (9)
        "bouquet-and-silent-bladder", "minoxidil-pillow-cat", "dog-flea-drops-on-kitten",
        "gum-and-second-emergency", "puppy-with-the-twisted-stomach-gdv",
        "super-rat-bait-and-vitamin-k-trap", "cream-reached-blood-zinc-oxide-dog",
        "patient-in-other-clinic-leptospirosis", "bite-marks-that-cleared-the-suspect-dogs",
    ]
    by_slug = {c["slug"]: c for c in catalog["cases"] if c["slug"] in stories}
    chosen = []
    for pid in [p["id"] for p in catalog["parts"]]:
        room_picks = [by_slug[s] for s in priority_slugs if s in by_slug and by_slug[s]["part"] == pid]
        if len(room_picks) < 9:
            extras = [
                c for c in catalog["cases"]
                if c["part"] == pid and c["slug"] in stories and c not in room_picks
                and (exhibits["stories"].get(c["slug"], {}).get("clinicalFigures") or exhibits["stories"].get(c["slug"], {}).get("diagramId"))
            ]
            room_picks.extend(extras[: 9 - len(room_picks)])
        chosen.extend(room_picks[:9])
    return chosen


def render_kdp_interior_html(ed, parts_meta, cases_list, stories, exhibits, bespoke_diagrams, epi, chapter_overrides=None):
    chapter_overrides = chapter_overrides or {}
    epi_domains = {d["id"]: d for d in epi.get("domains", [])}
    epi_countries = epi.get("countries", {})
    epi_map = epi.get("storyMap", {})

    # Group cases by part
    grouped = []
    ch_seq = 0
    for p in parts_meta:
        p_cases = [c for c in cases_list if c["part"] == p["id"] and c["slug"] in stories]
        if not p_cases:
            continue
        p_cases.sort(key=lambda x: (x.get("bookOrder", 999999), int(x["fileNo"])))
        numbered = []
        for c in p_cases:
            ch_seq += 1
            numbered.append((ch_seq, c))
        grouped.append((p, numbered))

    # Compact, ultra-crisp 6" x 9" KDP Standard Color book typography
    # Mirrored margins: :right (odd recto) has spine on LEFT (0.78in); :left (even verso) has spine on RIGHT (0.78in)
    # Live column: 4.72" x 7.89" (well inside KDP's 0.50" gutter & 0.25"/0.375" outer margin specifications)
    css = f"""
      @page {{
        size: 6in 9in;
        margin: 0.55in 0.50in 0.56in 0.78in;
        @bottom-center {{
          content: counter(page);
          font-family: "Courier New", monospace;
          font-size: 8pt;
          color: #57534E;
          vertical-align: top;
          padding-top: 0.08in;
        }}
      }}
      @page :right {{
        margin: 0.55in 0.50in 0.56in 0.78in;
        @top-right {{
          content: "{ed['runningHeader']}";
          font-family: "Courier New", monospace;
          font-size: 6.9pt;
          letter-spacing: 0.08em;
          color: #78716C;
          vertical-align: bottom;
          padding-bottom: 0.08in;
        }}
      }}
      @page :left {{
        margin: 0.55in 0.78in 0.56in 0.50in;
        @top-left {{
          content: "HOW NOT TO DIE ON AN ORDINARY TUESDAY";
          font-family: "Courier New", monospace;
          font-size: 6.9pt;
          letter-spacing: 0.08em;
          color: #78716C;
          vertical-align: bottom;
          padding-bottom: 0.08in;
        }}
      }}
      @page :first {{
        @top-left {{ content: normal; }}
        @top-right {{ content: normal; }}
        @bottom-center {{ content: normal; }}
      }}
      * {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
      body {{
        font-family: Georgia, "Times New Roman", serif;
        font-size: 9.2pt;
        line-height: 1.41;
        color: #141311;
        margin: 0;
        padding: 0;
      }}
      a {{ color: inherit; text-decoration: none; }}
      .half-title {{
        page-break-after: always;
        padding-top: 2.3in;
        text-align: center;
      }}
      .half-title .k {{ font-family: monospace; font-size: 8pt; letter-spacing: 0.14em; color: #B41C1C; text-transform: uppercase; font-weight: bold; }}
      .half-title h1 {{ font-size: 20pt; line-height: 1.08; margin: 8px 0 6px; }}
      .half-title h1 em {{ color: #B41C1C; }}
      .copyright-page {{
        page-break-after: always;
        padding-top: 2.6in;
        font-size: 7.8pt;
        line-height: 1.48;
        color: #3F3A34;
      }}
      .title-page {{
        page-break-after: always;
        padding-top: 1.35in;
        text-align: center;
        border-bottom: 3px double #141311;
        padding-bottom: 0.6in;
      }}
      .title-page .vol-pill {{
        display: inline-block;
        font-family: monospace;
        font-size: 8pt;
        font-weight: bold;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        background: #181B20;
        color: #FCA5A5;
        padding: 4px 10px;
        border-radius: 3px;
        margin-bottom: 14px;
      }}
      .title-page h1 {{ font-size: 23pt; line-height: 1.04; margin: 0 0 10px; }}
      .title-page h1 em {{ color: #B41C1C; }}
      .title-page .sub {{ font-size: 10.2pt; color: #433E37; max-width: 4.1in; margin: 0 auto 18px; line-height: 1.38; }}
      .title-page .au {{ font-family: monospace; font-size: 8.5pt; font-weight: bold; margin-top: 26px; letter-spacing: 0.06em; }}
      .toc-page {{ page-break-after: always; }}
      .toc-part {{ font-family: monospace; font-size: 8pt; font-weight: bold; color: #B41C1C; text-transform: uppercase; margin: 9px 0 3px; border-bottom: 1px solid #D6D1C7; padding-bottom: 2px; }}
      .toc-list {{ list-style: none; margin: 0; padding: 0; font-size: 7.7pt; line-height: 1.32; }}
      .toc-list li {{ display: flex; justify-content: space-between; gap: 6px; padding: 1px 0; border-bottom: 0.5pt dotted #E5E0D6; }}
      .toc-num {{ font-family: monospace; font-weight: bold; color: #181B20; min-width: 38px; }}
      .part-divider {{
        page-break-before: always;
        page-break-after: always;
        padding-top: 0.78in;
        text-align: left;
        border-top: 4px solid #181B20;
      }}
      .part-divider .pr {{ font-family: monospace; font-size: 9pt; font-weight: bold; letter-spacing: 0.14em; color: #B41C1C; text-transform: uppercase; }}
      .part-divider h2 {{ font-size: 19pt; line-height: 1.1; margin: 6px 0 8px; }}
      .part-epi-panel {{
        margin-top: 18px;
        border: 1px solid #D6D1C7;
        border-left: 3.5px solid #181B20;
        background: #F6F5F0;
        padding: 10px 12px;
        font-size: 8.2pt;
        line-height: 1.38;
        color: #27272A;
      }}
      .part-epi-panel .pep-kicker {{
        font-family: monospace;
        font-size: 7.4pt;
        font-weight: bold;
        letter-spacing: 0.1em;
        color: #B41C1C;
        text-transform: uppercase;
        margin-bottom: 6px;
      }}
      .part-epi-row {{
        padding: 5px 0;
        border-top: 0.5pt dashed #D1CCC2;
      }}
      .part-epi-row:first-of-type {{ border-top: none; padding-top: 2px; }}
      .part-epi-row strong {{ color: #141311; }}
      .part-epi-row .pep-stat {{ color: #B41C1C; font-weight: bold; }}
      .part-epi-row em {{ color: #57534E; font-size: 7.4pt; }}
      .chapter {{
        page-break-before: always;
      }}
      .chapter::after {{
        content: "";
        display: block;
        clear: both;
      }}
      /* Subtle per-chapter orphan-page elimination classes (pull 1-6 lonely lines back onto preceding page) */
      .chapter.tight-fit-mild {{ line-height: 1.382; }}
      .chapter.tight-fit-mild p {{ margin: 0 0 4.4px; }}
      .chapter.tight-fit-mild h4 {{ margin: 6px 0 2px; }}
      .chapter.tight-fit-mild .sec-kicker {{ margin-top: 5px; }}
      .chapter.tight-fit-mild .verdict-strip,
      .chapter.tight-fit-mild .diagram-box,
      .chapter.tight-fit-mild .exhibit,
      .chapter.tight-fit-mild .epi-strip,
      .chapter.tight-fit-mild .card {{ margin: 5px 0; padding: 5px 7px; }}
      .chapter.tight-fit-strong {{ line-height: 1.362; }}
      .chapter.tight-fit-strong p {{ margin: 0 0 3.9px; }}
      .chapter.tight-fit-strong h4 {{ margin: 5px 0 2px; }}
      .chapter.tight-fit-strong .sec-kicker {{ margin-top: 4px; }}
      .chapter.tight-fit-strong .ch-deck {{ margin: 0 0 5px; }}
      .chapter.tight-fit-strong .verdict-strip,
      .chapter.tight-fit-strong .diagram-box,
      .chapter.tight-fit-strong .exhibit,
      .chapter.tight-fit-strong .epi-strip,
      .chapter.tight-fit-strong .card {{ margin: 4px 0; padding: 4.5px 6.5px; }}
      .ch-kicker {{ font-family: monospace; font-size: 7.5pt; font-weight: bold; letter-spacing: 0.08em; color: #B41C1C; text-transform: uppercase; }}
      .chapter h3 {{ font-size: 13.5pt; line-height: 1.14; margin: 3px 0 4px; color: #141311; }}
      .ch-deck {{ font-style: italic; font-size: 8.9pt; color: #44403C; margin: 0 0 7px; line-height: 1.35; }}
      .verdict-strip {{
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 7px;
        background: #FAF8F5;
        border: 1px solid #D6D1C7;
        border-left: 3px solid #B41C1C;
        padding: 6px 8px;
        margin: 0 0 8px;
        font-size: 8.3pt;
        line-height: 1.33;
      }}
      .verdict-strip b {{ font-family: monospace; font-size: 7.3pt; text-transform: uppercase; display: block; color: #57534E; margin-bottom: 1px; }}
      .verdict-strip .act b {{ color: #B41C1C; }}
      .chapter h4 {{ font-size: 9.8pt; margin: 8px 0 3px; color: #181B20; page-break-after: avoid; }}
      .sec-kicker {{ font-family: monospace; font-size: 7.3pt; font-weight: bold; letter-spacing: 0.08em; color: #78716C; text-transform: uppercase; margin-top: 7px; page-break-after: avoid; }}
      .chapter p {{ margin: 0 0 5.5px; text-align: justify; hyphens: auto; }}
      .chapter ul {{ margin: 3px 0 6px; padding-left: 15px; font-size: 8.7pt; }}
      .chapter li {{ margin-bottom: 2px; }}
      .diagram-box {{
        clear: both;
        margin: 7px 0;
        padding: 6px 7px;
        border: 1px solid #D1CCC2;
        border-top: 2.5px solid #181B20;
        background: #FAF9F6;
        page-break-inside: avoid;
        break-inside: avoid;
      }}
      .diagram-box h5 {{ font-size: 8.9pt; margin: 2px 0 4px; color: #141311; }}
      .diagram-box svg {{ width: 100%; max-height: 3.25in; height: auto; display: block; margin: 2px auto; }}
      .diagram-box.svg-grid-2x2 svg {{ max-height: 3.72in; }}
      .diagram-box figcaption {{ font-size: 7.7pt; line-height: 1.32; color: #3F3A34; margin-top: 4px; }}
      .exhibit {{
        margin: 7px 0;
        padding: 6px 7px;
        border: 1px solid #D1CCC2;
        border-top: 2.5px solid #B41C1C;
        background: #FAF9F6;
        page-break-inside: avoid;
        break-inside: avoid;
      }}
      .exhibit.tier-reference {{ border-top-color: #0F766E; }}
      .exhibit.tier-hazard {{ border-top-color: #B45309; }}
      .exhibit img {{ width: 100%; max-width: 100%; max-height: 2.95in; height: auto; display: block; margin: 3px auto 4px; object-fit: contain; }}
      .exhibit.mode-wrap-half,
      .chapter.tight-fit-mild .exhibit.mode-wrap-half,
      .chapter.tight-fit-strong .exhibit.mode-wrap-half {{
        float: right;
        width: 2.24in;
        margin: 0.10in 0 0.14in 0.22in;
        padding: 6px 7px;
      }}
      .exhibit.mode-wrap-half img {{
        width: 100%;
        max-height: 3.28in;
        margin: 2px auto 4px;
      }}
      .exhibit.mode-wrap-half.tier-hazard img {{
        max-height: 2.85in;
      }}
      .exhibit.mode-full-ecg {{
        clear: both;
      }}
      .exhibit.mode-full-ecg img {{
        width: 100%;
        max-height: 3.85in;
      }}
      .exhibit.mode-full-detail {{
        clear: both;
      }}
      .exhibit.mode-full-detail img {{
        width: 100%;
        max-height: 3.05in;
      }}
      .exhibit.mode-full-wide {{
        clear: both;
      }}
      .exhibit.mode-full-wide img {{
        width: 100%;
        max-height: 2.35in;
      }}
      .exhibit.mode-full-wide.tier-hazard img {{
        max-height: 2.08in;
      }}
      .exhibit figcaption {{ font-size: 7.7pt; line-height: 1.31; color: #3F3A34; }}
      .epi-strip {{
        clear: both;
        border-left: 2.5px solid #181B20;
        background: #F4F2ED;
        padding: 6px 8px;
        margin: 6px 0;
        font-size: 8.1pt;
        line-height: 1.35;
        page-break-inside: avoid;
        break-inside: avoid;
      }}
      .card {{
        clear: both;
        border: 1.5px dashed #181B20;
        background: #FAF7F2;
        padding: 7px 9px;
        margin: 7px 0 5px;
        font-size: 8.4pt;
        line-height: 1.34;
        page-break-inside: avoid;
        break-inside: avoid;
      }}
      .card ol {{ margin: 3px 0 0; padding-left: 16px; }}
      .card li {{ margin-bottom: 2px; }}
      .src-foot {{
        clear: both;
        font-family: monospace;
        font-size: 7.3pt;
        line-height: 1.32;
        color: #57534E;
        border-top: 0.5pt solid #D6D1C7;
        padding-top: 4px;
        margin-top: 5px;
      }}
    """

    parts_html = [
        f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html_mod.escape(ed['fullTitle'])}</title><style>{css}</style></head><body>",
        f"""<section class="half-title">
          <div class="k">{html_mod.escape(ed['volumeLabel'])}</div>
          <h1>How Not to Die<br><em>on an Ordinary Tuesday</em></h1>
          <p style="font-size:9.5pt;color:#57534E;margin-top:8px;">{html_mod.escape(ed['volumeTitle'])}</p>
        </section>""",
        f"""<section class="title-page">
          <div class="vol-pill">{html_mod.escape(ed['volumeLabel'])} · ILLUSTRATED COLOR EDITION</div>
          <h1>How Not to Die<br><em>on an Ordinary Tuesday</em></h1>
          <p style="font-size:12pt;font-weight:bold;margin:4px 0 8px;color:#181B20;">{html_mod.escape(ed['volumeTitle'])}</p>
          <p class="sub">{html_mod.escape(ed['subtitle'])}</p>
          <div class="au">MATTHEW S. YOREK</div>
          <div style="font-family:monospace;font-size:7.4pt;color:#57534E;margin-top:6px;">OPEN-SCIENCE FORENSIC ARCHIVE · PEER-REVIEWED CASE DISPATCHES</div>
        </section>""",
        f"""<section class="copyright-page">
          <p><strong>{html_mod.escape(ed['fullTitle'])}</strong><br>{html_mod.escape(ed['subtitle'])}</p>
          <p>Copyright © 2026 by Matthew S. Yorek, M.S. (ORCID: 0000-0002-4737-9367). Text and original vector forensic diagrams licensed for open educational reading alongside this print edition; all third-party clinical figures and hazard photographs are reproduced strictly under verified commercial-compatible open licenses (CC BY 4.0, CC BY 3.0, CC BY 2.0, CC0 1.0, or Public Domain) with full attribution in each figure caption.</p>
          <p><strong>Medical &amp; Safety Disclaimer:</strong> This book is a work of educational science, forensic pathology, and preventive public-health journalism grounded in peer-reviewed medical literature. It is not a substitute for individualized medical advice, diagnosis, treatment, or emergency dispatch. In any suspected medical, chemical, electrical, or veterinary emergency, call 911 (or your local emergency number) and Poison Control (1-800-222-1222 in the U.S.) immediately.</p>
          <p><strong>Companion Audio, Interactive Reader &amp; Verbatim DOIs:</strong><br>
          yorekms.github.io/my-ordinary-tuesday · my-ordinary-tuesday.carrd.co</p>
          <p>First Print Edition (2026) · Trim Size: 6.0" × 9.0" · Standard Color Interior{f'<br>ISBN: {html_mod.escape(ed["isbn"])}' if ed.get("isbn") else ''}<br>
          Independently published · Printed in the United States / Global Print-on-Demand</p>
        </section>""",
    ]

    # Table of contents
    toc_lines = ['<section class="toc-page"><div class="ch-kicker">CONTENTS</div><h2 style="font-size:15pt;margin:2px 0 8px;">Table of Contents</h2>']
    for p, numbered in grouped:
        toc_lines.append(f'<div class="toc-part">{html_mod.escape(p["roman"])} — {html_mod.escape(p["title"])} ({len(numbered)} Cases)</div><ul class="toc-list">')
        for ch_n, c in numbered:
            toc_lines.append(f'<li><span><span class="toc-num">Ch. {ch_n:02d}</span> {html_mod.escape(c["title"])}</span><span style="font-family:monospace;color:#78716C;white-space:nowrap;">File № {html_mod.escape(c["fileNo"])}</span></li>')
        toc_lines.append("</ul>")
    toc_lines.append("</section>")
    parts_html.append("\n".join(toc_lines))

    # Chapters (with broad Part-level Population Scale shown ONCE on each Part divider, and unique hazard-specific boxes inside each chapter!)
    seen_part_domains = set()
    for p, numbered in grouped:
        # Summarize the top broad epidemiological domains present in this Part (at most once per book)
        part_dom_counts = {}
        for _, c_item in numbered:
            d_id = (epi_map.get(c_item["slug"]) or {}).get("domainId", "")
            if d_id and d_id in epi_domains:
                part_dom_counts[d_id] = part_dom_counts.get(d_id, 0) + 1
        ordered_part_doms = [
            d_id for d_id, _ in sorted(part_dom_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            if d_id not in seen_part_domains
        ]
        # Prefer domains with >=2 cases (or top 2 if Flagship has 9 cases spread thin), max 3 rows so Part divider always fits cleanly on 1 page
        chosen_doms = [d for d in ordered_part_doms if part_dom_counts[d] >= 2][:3]
        if not chosen_doms:
            chosen_doms = ordered_part_doms[:2]
        for d_id in chosen_doms:
            seen_part_domains.add(d_id)
        part_epi_html = ""
        if chosen_doms:
            rows_html = []
            for d_id in chosen_doms:
                d_obj = epi_domains[d_id]
                rows_html.append(
                    f'<div class="part-epi-row">'
                    f'<strong>{html_mod.escape(d_obj["title"])}:</strong> '
                    f'<span class="pep-stat">{html_mod.escape(d_obj["headlineNumber"] + " " + d_obj["headlineUnit"])}</span> — '
                    f'{html_mod.escape(d_obj["demographicSkew"])} '
                    f'<em>[{html_mod.escape(d_obj["sourceCitation"])}]</em></div>'
                )
            part_epi_html = (
                f'<div class="part-epi-panel">'
                f'<div class="pep-kicker">PART POPULATION SCALE · OPEN-SOURCE SURVEILLANCE BASELINE</div>'
                f'{"".join(rows_html)}</div>'
            )
        parts_html.append(
            f'<section class="part-divider"><div class="pr">{html_mod.escape(p["roman"])} · {html_mod.escape(p["stamp"])}</div>'
            f'<h2>{html_mod.escape(p["title"])}</h2><p style="font-size:10pt;font-style:italic;color:#44403C;">{html_mod.escape(p["tagline"])}</p>'
            f'{part_epi_html}</section>'
        )
        for ch_n, c in numbered:
            st = stories[c["slug"]]
            ov = chapter_overrides.get(c["slug"]) or {}
            ex_entry = (exhibits.get("stories") or {}).get(c["slug"]) or {}
            diag_id = ex_entry.get("diagramId") or c["slug"]
            diag_obj = bespoke_diagrams.get(diag_id)
            diag_html = ""
            if diag_obj and diag_obj.get("svg"):
                opt_svg, svg_cls = optimize_svg_for_print(diag_id, diag_obj["svg"])
                svg_style = ""
                if ov.get("svg_max_h_in"):
                    opt_svg = opt_svg.replace("<svg ", f'<svg style="max-height:{ov["svg_max_h_in"]:.2f}in;" ', 1)
                diag_html = (
                    f'<figure class="diagram-box {svg_cls}">'
                    f'<div class="ch-kicker">{html_mod.escape(diag_obj.get("badge", "FORENSIC INFOGRAPHIC"))}</div>'
                    f'<h5>{html_mod.escape(diag_obj.get("title", ""))}</h5>'
                    f'{opt_svg}'
                    f'<figcaption>{html_mod.escape(diag_obj.get("caption", ""))}</figcaption></figure>'
                )

            figs = ex_entry.get("clinicalFigures") or []
            figs_html = ""
            fig_mode = ""
            if figs:
                fg = figs[0]  # Keep 1 primary/reference exhibit per chapter in 6x9 KDP to maintain crisp pagination <=550 pp
                tier = fg.get("tier", "primary")
                t_note = (
                    " [Illustrative CC BY reference case; not index patient]" if tier == "reference"
                    else (" [Verified hazard photo; not index scene]" if tier == "hazard" else "")
                )
                raw_img_path = (ROOT / fg["src"]).resolve()
                ex_meta = classify_print_exhibit(fg, raw_img_path)
                fig_mode = ov.get("override_mode") or ex_meta["mode"]
                print_img_path = prepare_print_exhibit_image(raw_img_path, ex_meta, PRINT_EXHIBIT_CACHE)
                img_abs = print_img_path.as_uri()

                fig_style_bits = []
                if fig_mode == "wrap-half" and ov.get("float_box_w_in"):
                    fig_style_bits.append(f'width:{ov["float_box_w_in"]:.2f}in;')
                fig_style_attr = f' style="{"".join(fig_style_bits)}"' if fig_style_bits else ""

                img_style_bits = []
                if ov.get("img_max_h_in"):
                    img_style_bits.append(f'max-height:{ov["img_max_h_in"]:.2f}in;')
                if ov.get("img_max_w_in"):
                    img_style_bits.append(f'max-width:{ov["img_max_w_in"]:.2f}in;')
                img_style_attr = f' style="{"".join(img_style_bits)}"' if img_style_bits else ""

                figs_html = (
                    f'<figure class="exhibit tier-{html_mod.escape(tier)} mode-{html_mod.escape(fig_mode)}"{fig_style_attr}>'
                    f'<div class="ch-kicker">{html_mod.escape(fg.get("exhibitCode", "EXHIBIT"))} · {html_mod.escape(fg.get("license", "CC BY"))}</div>'
                    f'<img src="{img_abs}" alt=""{img_style_attr} />'
                    f'<figcaption>{html_mod.escape(fg["caption"])}{html_mod.escape(t_note)} — <em>{html_mod.escape(fg["citation"])} ({html_mod.escape(fg["license"])})</em></figcaption></figure>'
                )

            sm = epi_map.get(c["slug"]) or {}
            dom = epi_domains.get(sm.get("domainId", ""))
            co = epi_countries.get(sm.get("countryIso3", ""), epi_countries.get("WLD", {}))
            epi_html = ""
            co_tag = f" · Setting: {html_mod.escape(co.get('short', 'Global'))}" if co and co.get("iso3") != "WLD" else ""
            if sm.get("hazardLabel") and sm.get("headlineStat") and sm.get("summary"):
                epi_html = (
                    f'<div class="epi-strip"><strong>POPULATION SCALE ({html_mod.escape(sm["hazardLabel"].upper())}{co_tag}):</strong> '
                    f'{html_mod.escape(sm["headlineStat"])} — {html_mod.escape(sm["summary"])} '
                    f'<em>[{html_mod.escape(sm.get("sourceCitation", ""))}]</em></div>'
                )
            elif dom:
                epi_html = (
                    f'<div class="epi-strip"><strong>POPULATION SCALE ({html_mod.escape(dom["shortTitle"].upper())}{co_tag}):</strong> '
                    f'{html_mod.escape(dom["headlineNumber"] + " " + dom["headlineUnit"])} — {html_mod.escape(dom["demographicSkew"])} '
                    f'<em>[{html_mod.escape(dom["sourceCitation"])}]</em></div>'
                )

            ch_cls_extra = f' {ov["chapter_class"]}' if ov.get("chapter_class") else ""
            ch_parts = [
                f'<article class="chapter{ch_cls_extra}">',
                f'<div class="ch-kicker">CHAPTER {ch_n} · FILE № {html_mod.escape(st["fileNo"])} · {html_mod.escape(c["ep"])} · AVOIDABILITY: {html_mod.escape(st["toeTag"]["avoidability"])}</div>',
                f'<h3>{html_mod.escape(st["title"])}</h3>',
                f'<p class="ch-deck">{html_mod.escape(st["deck"])}</p>',
                f'<div class="verdict-strip"><div><b>Looks Like on Tuesday</b>{html_mod.escape(st["looksLike"])}</div><div class="act"><b>Actually Is</b>{html_mod.escape(st["actuallyIs"])}</div></div>',
            ]
            placed_fig = False
            for s_idx, sec in enumerate(st["sections"]):
                if sec.get("kicker"):
                    ch_parts.append(f'<div class="sec-kicker">{html_mod.escape(sec["kicker"])}</div>')
                ch_parts.append(f'<h4>{html_mod.escape(sec["heading"])}</h4>')
                # Float half-width portrait/square scans right after Section 2's heading so prose wraps beside the image!
                if s_idx == 1 and figs_html and fig_mode == "wrap-half":
                    ch_parts.append(figs_html)
                    placed_fig = True
                for para in sec.get("paragraphs", []):
                    ch_parts.append(f'<p>{html_mod.escape(para)}</p>')
                if sec.get("bullets"):
                    ch_parts.append("<ul>" + "".join(f"<li>{html_mod.escape(b)}</li>" for b in sec["bullets"]) + "</ul>")
                if s_idx == 0 and diag_html:
                    ch_parts.append(diag_html)
                if s_idx == 1 and figs_html and not placed_fig:
                    ch_parts.append(figs_html)
                    placed_fig = True
            if figs_html and not placed_fig:
                ch_parts.append(figs_html)
            if epi_html:
                ch_parts.append(epi_html)

            steps_li = "".join(
                f'<li><strong>{html_mod.escape(s["action"])}:</strong> {html_mod.escape(s["detail"])}</li>'
                for s in st["survivalCard"]["steps"]
            )
            def _clean_src_label(lbl, max_len=92):
                lbl = (lbl or "").strip()
                if len(lbl) <= max_len:
                    return lbl
                cut = lbl[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-—–(")
                return cut + "…"
            srcs_short = " · ".join(html_mod.escape(_clean_src_label(s["label"])) for s in (st.get("sources") or [])[:2])
            sub_html = f'<p style="margin:2px 0 4px;"><em>{html_mod.escape(st["survivalCard"]["subhead"])}</em></p>' if st["survivalCard"].get("subhead") else ""
            sc_head = (st["survivalCard"].get("headline") or "").strip()
            sc_kicker = sc_head if sc_head.upper().startswith("FIRST 60 SECONDS") else f"FIRST 60 SECONDS — {sc_head}"
            ch_parts.append(f'<div class="card"><div class="ch-kicker">✂ {html_mod.escape(sc_kicker)}</div>{sub_html}<ol>{steps_li}</ol></div>')
            if srcs_short:
                ch_parts.append(f'<div class="src-foot"><strong>PRIMARY RECORD:</strong> {srcs_short}</div>')
            ch_parts.append("</article>")
            parts_html.append("\n".join(ch_parts))

    parts_html.append("</body></html>")
    return sanitize_kdp_print_html("\n".join(parts_html))


def render_kdp_wrap_cover(ed, page_count, wrap_pdf_path: Path, front_jpg_path: Path):
    """
    Renders both:
      1) Press-ready KDP Full-Wrap Cover PDF (Back + Spine + Front + 0.125" bleed on all 4 sides)
         Width  = 12.5" + (page_count * 0.002252")
         Height = 9.25"
      2) Crisp Front-Cover JPEG (1200 x 1800 px) for the website bookstore shelf
    """
    spine_in = round(page_count * 0.002252, 4)
    total_w_in = round(12.5 + spine_in, 4)
    total_h_in = 9.25
    back_left_in = 0.125
    spine_left_in = round(6.125, 4)
    front_left_in = round(6.125 + spine_in, 4)

    accent = ed["coverAccent"]
    badge = ed["volumeLabel"]

    wrap_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
    <style>
      @page {{ size: {total_w_in}in {total_h_in}in; margin: 0; }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
      html, body {{
        width: {total_w_in}in;
        height: {total_h_in}in;
        background: #14171C;
        color: #FAF9F6;
        font-family: Georgia, "Times New Roman", serif;
        overflow: hidden;
        position: relative;
      }}
      .grid-bg {{
        position: absolute; top: -0.08in; left: -0.08in; right: -0.08in; bottom: -0.08in;
        background-color: #14171C;
        background-image:
          linear-gradient(to right, rgba(255,255,255,0.035) 1px, transparent 1px),
          linear-gradient(to bottom, rgba(255,255,255,0.035) 1px, transparent 1px);
        background-size: 0.25in 0.25in;
      }}
      .top-band {{
        position: absolute; top: -0.08in; left: -0.08in; right: -0.08in; height: 0.36in;
        background: {accent};
      }}
      /* BACK COVER (6.0" trim starting at 0.125" bleed; keep text >=0.45" inside trim) */
      .back {{
        position: absolute;
        left: {back_left_in}in;
        top: 0.125in;
        width: 6.0in;
        height: 9.0in;
        padding: 0.62in 0.58in 0.58in 0.58in;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .kicker {{
        font-family: "Courier New", monospace;
        font-size: 8.5pt;
        font-weight: bold;
        letter-spacing: 0.14em;
        color: #FCA5A5;
        text-transform: uppercase;
      }}
      .back h2 {{
        font-size: 16.5pt;
        line-height: 1.15;
        margin: 8px 0 12px;
        color: #FFFFFF;
      }}
      .back p {{
        font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
        font-size: 9.4pt;
        line-height: 1.5;
        color: #E2E8F0;
        margin-bottom: 10px;
      }}
      .back-bullets {{
        margin: 8px 0 12px;
        padding: 12px 14px;
        background: rgba(255,255,255,0.05);
        border-left: 3px solid {accent};
        border-radius: 4px;
        font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
        font-size: 8.7pt;
        line-height: 1.45;
        color: #F1F5F9;
      }}
      .back-bullets div {{ margin-bottom: 6px; }}
      .back-bullets div:last-child {{ margin-bottom: 0; }}
      .back-foot {{
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        gap: 0.25in;
      }}
      .author-mini {{
        font-family: -apple-system, sans-serif;
        font-size: 8pt;
        line-height: 1.4;
        color: #94A3B8;
        max-width: 2.55in;
      }}
      /* KDP MANDATORY CLEAR BARCODE ZONE: transparent spacer so KDP's own white barcode box lands cleanly on dark slate */
      .barcode-box {{
        width: 2.25in;
        height: 1.35in;
        background: transparent;
        flex-shrink: 0;
      }}
      /* SPINE */
      .spine {{
        position: absolute;
        left: {spine_left_in}in;
        top: -0.08in;
        width: {spine_in}in;
        height: {round(total_h_in + 0.16, 4)}in;
        background: #0E1014;
        border-left: 0.5pt solid rgba(255,255,255,0.12);
        border-right: 0.5pt solid rgba(255,255,255,0.12);
        display: flex;
        align-items: center;
        justify-content: center;
      }}
      .spine-text {{
        writing-mode: vertical-rl;
        transform: rotate(0deg);
        font-family: "Courier New", monospace;
        font-size: {9.5 if spine_in >= 0.72 else 8.0}pt;
        font-weight: bold;
        letter-spacing: 0.08em;
        color: #FAF9F6;
        white-space: nowrap;
      }}
      .spine-text span {{ color: #FCA5A5; }}
      /* FRONT COVER */
      .front {{
        position: absolute;
        left: {front_left_in}in;
        top: 0.125in;
        width: 6.0in;
        height: 9.0in;
        padding: 0.66in 0.58in 0.62in 0.58in;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .vol-chip {{
        display: inline-block;
        font-family: "Courier New", monospace;
        font-size: 8.5pt;
        font-weight: bold;
        letter-spacing: 0.14em;
        background: {accent};
        color: #FFFFFF;
        padding: 5px 11px;
        border-radius: 3px;
        text-transform: uppercase;
        margin-bottom: 16px;
      }}
      .front h1 {{
        font-size: 33pt;
        line-height: 0.98;
        letter-spacing: -0.02em;
        color: #FFFFFF;
        margin-bottom: 12px;
      }}
      .front h1 em {{
        color: #F87171;
        font-style: italic;
      }}
      .vol-title-card {{
        margin: 14px 0;
        padding: 14px 16px;
        background: #FAF9F6;
        color: #14171C;
        border-left: 5px solid {accent};
        border-radius: 4px;
      }}
      .vol-title-card .vt-k {{
        font-family: "Courier New", monospace;
        font-size: 7.8pt;
        font-weight: bold;
        letter-spacing: 0.1em;
        color: {accent};
        text-transform: uppercase;
        margin-bottom: 4px;
      }}
      .vol-title-card .vt-h {{
        font-size: 15.5pt;
        font-weight: bold;
        line-height: 1.15;
        margin-bottom: 5px;
      }}
      .vol-title-card .vt-s {{
        font-family: -apple-system, sans-serif;
        font-size: 8.6pt;
        line-height: 1.38;
        color: #44403C;
      }}
      .toe-tag-badge {{
        border: 1.5px dashed rgba(252,165,165,0.55);
        padding: 10px 12px;
        border-radius: 4px;
        font-family: "Courier New", monospace;
        font-size: 7.8pt;
        line-height: 1.45;
        color: #E2E8F0;
        background: rgba(180,28,28,0.12);
      }}
      .front-author {{
        border-top: 1px solid rgba(255,255,255,0.2);
        padding-top: 12px;
        display: flex;
        justify-content: space-between;
        align-items: baseline;
      }}
      .front-author strong {{
        font-family: "Courier New", monospace;
        font-size: 10.5pt;
        letter-spacing: 0.08em;
        color: #FFFFFF;
      }}
      .front-author span {{
        font-family: "Courier New", monospace;
        font-size: 7.5pt;
        color: #94A3B8;
      }}
    </style></head><body>
      <div class="grid-bg"></div>
      <div class="top-band"></div>
      <div class="back">
        <div>
          <div class="kicker">PEER-REVIEWED FORENSIC &amp; EMERGENCY DISPATCHES</div>
          <h2>Physics Doesn’t Care That It’s Tuesday.</h2>
          <p>{html_mod.escape(ed['backLead'])}</p>
          <div class="back-bullets">
            {''.join(f'<div><strong>▸ {html_mod.escape(b[0])}:</strong> {html_mod.escape(b[1])}</div>' for b in ed['backBullets'])}
          </div>
          <p style="font-size:8.6pt;color:#CBD5E1;">Every chapter pairs narrative forensic reconstruction with commercial-cleared medical/hazard imaging, bespoke vector mechanism blueprints, open-source epidemiological benchmarks, and a tear-out <strong>First 60 Seconds</strong> survival protocol.</p>
        </div>
        <div class="back-foot">
          <div class="author-mini">
            <strong style="color:#FFF;">MATTHEW S. YOREK, M.S.</strong><br>
            Biomedical researcher (18 peer-reviewed papers) &amp; creator of the 1,951-episode Deep Dive Open-Science Network.<br>
            <span style="color:#FCA5A5;">my-ordinary-tuesday.carrd.co</span>
          </div>
          <div class="barcode-box"></div>
        </div>
      </div>
      <div class="spine">
        <div class="spine-text">HOW NOT TO DIE ON AN ORDINARY TUESDAY · <span>{html_mod.escape(ed['spineShort'])}</span> · YOREK</div>
      </div>
      <div class="front">
        <div>
          <div class="vol-chip">{html_mod.escape(badge)} · {ed['chapterCount']} ILLUSTRATED CASES</div>
          <h1>How Not<br>to Die <em>on an<br>Ordinary<br>Tuesday</em></h1>
        </div>
        <div>
          <div class="vol-title-card">
            <div class="vt-k">{html_mod.escape(ed['roomsLabel'])}</div>
            <div class="vt-h">{html_mod.escape(ed['volumeTitle'])}</div>
            <div class="vt-s">{html_mod.escape(ed['subtitle'])}</div>
          </div>
          <div class="toe-tag-badge">
            ✓ FULL-COLOR CLINICAL &amp; HAZARD EXHIBITS<br>
            ✓ VECTOR MECHANISM DIAGRAMS + EPI BENCHMARKS<br>
            ✓ TEAR-OUT “FIRST 60 SECONDS” ACTION CARDS
          </div>
        </div>
        <div class="front-author">
          <strong>MATTHEW S. YOREK</strong>
          <span>OPEN-SCIENCE ARCHIVE</span>
        </div>
      </div>
    </body></html>"""

    wrap_html = sanitize_kdp_print_html(wrap_html)
    tmp_wrap_html = KDP_DIR / f"_tmp_cover_{ed['id']}.html"
    tmp_wrap_html.write_text(wrap_html, encoding="utf-8")
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        f"--print-to-pdf={wrap_pdf_path}", "--no-pdf-header-footer", tmp_wrap_html.as_uri()
    ], check=True, stderr=subprocess.DEVNULL)

    # Also render crisp standalone 1200x1800 Front-Cover PNG -> JPEG for website bookstore!
    front_only_html = wrap_html.replace(
        f"@page {{ size: {total_w_in}in {total_h_in}in; margin: 0; }}",
        "@page { size: 6in 9in; margin: 0; }"
    ).replace(
        f"width: {total_w_in}in;\n        height: {total_h_in}in;",
        "width: 6in;\n        height: 9in;"
    ).replace(
        f"left: {front_left_in}in;\n        top: 0.125in;",
        "left: 0in;\n        top: 0in;"
    ).replace('<div class="back">', '<div class="back" style="display:none">').replace('<div class="spine">', '<div class="spine" style="display:none">')

    tmp_front_html = KDP_DIR / f"_tmp_front_{ed['id']}.html"
    tmp_front_png = KDP_DIR / f"_tmp_front_{ed['id']}.png"
    tmp_front_html.write_text(front_only_html, encoding="utf-8")
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--window-size=576,864", "--device-scale-factor=2",
        f"--screenshot={tmp_front_png}", tmp_front_html.as_uri()
    ], check=True, stderr=subprocess.DEVNULL)

    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    with Image.open(tmp_front_png) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((900, 1350), Image.Resampling.LANCZOS)
        rgb.save(front_jpg_path, "JPEG", quality=88, optimize=True)

    for tp in (tmp_wrap_html, tmp_front_html, tmp_front_png):
        tp.unlink(missing_ok=True)

    return spine_in, total_w_in, total_h_in


def render_og_card_and_favicon(total_cases, ex_images, svg_count):
    og_png = ROOT / "assets" / "og-card.png"
    fav_svg = ROOT / "assets" / "favicon.svg"
    fav_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="12" fill="#181B20"/>'
        '<rect x="0" y="0" width="64" height="8" rx="4" fill="#B41C1C"/>'
        '<text x="32" y="45" text-anchor="middle" font-family="Georgia,serif" font-size="34" font-weight="bold" fill="#FAF9F6">T</text>'
        '<circle cx="50" cy="18" r="5" fill="#EF4444"/>'
        '</svg>\n',
        encoding="utf-8",
    )

    og_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1200px; height: 630px; background: #181B20; color: #FAF9F6; font-family: Georgia, serif; overflow: hidden; position: relative; }}
      .bar {{ height: 12px; background: #B41C1C; width: 100%; }}
      .wrap {{ padding: 54px 68px; display: flex; justify-content: space-between; align-items: center; height: 618px; gap: 44px; }}
      .kicker {{ font-family: Menlo, monospace; font-size: 15px; font-weight: bold; letter-spacing: 0.14em; color: #FCA5A5; text-transform: uppercase; margin-bottom: 16px; }}
      h1 {{ font-size: 64px; line-height: 1.02; color: #FFF; margin-bottom: 18px; }}
      h1 em {{ color: #F87171; font-style: italic; }}
      p {{ font-family: -apple-system, sans-serif; font-size: 22px; line-height: 1.45; color: #CBD5E1; max-width: 700px; margin-bottom: 26px; }}
      .chips {{ display: flex; gap: 12px; flex-wrap: wrap; font-family: Menlo, monospace; font-size: 14px; font-weight: bold; }}
      .chip {{ padding: 8px 14px; border-radius: 99px; background: #262B35; border: 1px solid #3F4756; color: #F8FAFC; }}
      .chip.red {{ background: #B41C1C; border-color: #EF4444; color: #FFF; }}
      .card-mock {{ width: 310px; background: #FAF9F6; color: #181B20; border-radius: 12px; border-top: 6px solid #B41C1C; padding: 26px 24px; box-shadow: 0 24px 60px rgba(0,0,0,0.55); flex-shrink: 0; }}
      .cm-k {{ font-family: Menlo, monospace; font-size: 11px; font-weight: bold; color: #B41C1C; letter-spacing: 0.1em; margin-bottom: 10px; }}
      .cm-h {{ font-size: 24px; font-weight: bold; line-height: 1.18; margin-bottom: 12px; }}
      .cm-b {{ font-family: -apple-system, sans-serif; font-size: 14px; line-height: 1.45; color: #44403C; border-left: 3px solid #B41C1C; padding-left: 10px; margin-bottom: 14px; }}
      .cm-f {{ font-family: Menlo, monospace; font-size: 11px; color: #57534E; }}
    </style></head><body>
      <div class="bar"></div>
      <div class="wrap">
        <div>
          <div class="kicker">THE MORGUE GAZETTE · OPEN-SCIENCE FORENSIC ARCHIVE &amp; PRINT SERIES</div>
          <h1>How Not to Die<br><em>on an Ordinary Tuesday</em></h1>
          <p>True peer-reviewed autopsy &amp; ER dispatches—roasting bad physics and deceptive “normal” lab tests so you make the right call in the first 60 seconds.</p>
          <div class="chips">
            <span class="chip red">{total_cases} Live Chapters</span>
            <span class="chip">{ex_images} Cleared Exhibits</span>
            <span class="chip">{svg_count} Vector Diagrams</span>
            <span class="chip">Print &amp; Free PDF</span>
          </div>
        </div>
        <div class="card-mock">
          <div class="cm-k">✂ FIRST 60 SECONDS</div>
          <div class="cm-h">6" × 9" Full-Color Print Editions</div>
          <div class="cm-b">Available as the 54-Case Flagship Edition &amp; Complete 4-Volume Collector’s Set—or read 100% free online.</div>
          <div class="cm-f">MATTHEW S. YOREK, M.S.</div>
        </div>
      </div>
    </body></html>"""
    tmp_og = KDP_DIR / "_tmp_og.html"
    tmp_og.write_text(og_html, encoding="utf-8")
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--window-size=1200,630", "--device-scale-factor=1",
        f"--screenshot={og_png}", tmp_og.as_uri()
    ], check=True, stderr=subprocess.DEVNULL)
    tmp_og.unlink(missing_ok=True)


def main():
    if not CHROME:
        raise RuntimeError("Google Chrome / Chromium not found for headless KDP PDF rendering.")

    KDP_DIR.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((DATA_DIR / "catalog.json").read_text(encoding="utf-8"))
    stories = json.loads((DATA_DIR / "stories.json").read_text(encoding="utf-8"))
    exhibits = json.loads((DATA_DIR / "exhibits.json").read_text(encoding="utf-8"))
    epi = json.loads((DATA_DIR / "epidemiology.json").read_text(encoding="utf-8"))

    diag_json = subprocess.check_output(
        ["node", "-e", f"global.window={{}}; require({json.dumps(str(ROOT / 'assets/diagrams.js'))}); console.log(JSON.stringify(window.OT_DIAGRAMS || {{}}));"],
        text=True,
    )
    bespoke_diagrams = json.loads(diag_json)

    flagship_cases = select_flagship_54(catalog, stories, exhibits)

    editions_spec = [
        {
            "id": "flagship",
            "fileCode": "Flagship_54_Cases",
            "volumeLabel": "FLAGSHIP TRADE EDITION",
            "spineShort": "THE 54 ESSENTIAL DISPATCHES",
            "runningHeader": "THE 54 ESSENTIAL DISPATCHES",
            "volumeTitle": "The 54 Essential Field Dispatches",
            "fullTitle": "How Not to Die on an Ordinary Tuesday: The 54 Essential Field Dispatches",
            "roomsLabel": "CURATED BEST-OF · ALL 6 DANGER ZONES",
            "subtitle": "Nine Landmark Peer-Reviewed Cases From Each Everyday Danger Zone—Workshop, Kitchen, Medicine Cabinet, Trail, ER & Pets",
            "coverAccent": "#B41C1C",
            "retailPrice": 27.95,
            "cases": flagship_cases,
            "backLead": "A single-volume, full-color tour through 54 unforgettable Tuesday traps—from 15,000-volt craft tables and wire grill bristles to frozen 85% pulse oximeters and lethal Easter lilies.",
            "backBullets": [
                ("Workshop & Kitchen", "Lichtenberg arcs, pressure-washer pinholes, chlorine clouds, ciguatera & bongkrekic acid."),
                ("Medicine Cabinet & Trail", "Benzocaine chocolate blood, hot-bath patches, button batteries & commotio cordis."),
                ("ER Fakeouts & Pets", "Lying pregnancy strips, migrating bones, xylitol gum & One-Medicine saves."),
            ],
        },
        {
            "id": "vol1",
            "fileCode": "Vol1_Workshop_and_Kitchen",
            "volumeLabel": "COMPLETE ARCHIVE · VOLUME I OF IV",
            "spineShort": "VOL. I · WORKSHOP & KITCHEN",
            "runningHeader": "VOL. I · WORKSHOP, YARD & KITCHEN",
            "volumeTitle": "Volume I: The Workshop, Backyard & Kitchen",
            "fullTitle": "How Not to Die on an Ordinary Tuesday — Volume I: The Workshop, Backyard & Kitchen",
            "roomsLabel": "PARTS I & II · COMPLETE ILLUSTRATED CASES",
            "subtitle": "High-Voltage Craft Tables, Pressurized Tires, Confined Gas Pits, Domestic Chlorine Clouds & Heat-Stable Food Toxins",
            "coverAccent": "#B41C1C",
            "retailPrice": 29.95,
            "cases": [c for c in catalog["cases"] if c["part"] in ("garage", "kitchen")],
            "backLead": "Volume I of the complete 295-case forensic archive covers the two deadliest rooms inside an ordinary house: the Saturday workshop and the Tuesday dinner table.",
            "backBullets": [
                ("Part I — Garage & Yard", "39 cases of high-voltage arcs, HF acid splashes, dry-ice SUVs, angle grinders & confined pits."),
                ("Part II — Kitchen & Table", "25 cases of bleach alchemy, grill-brush wires, reef-fish neurotoxins & fermented-food locks."),
            ],
        },
        {
            "id": "vol2",
            "fileCode": "Vol2_Medicine_and_Outdoors",
            "volumeLabel": "COMPLETE ARCHIVE · VOLUME II OF IV",
            "spineShort": "VOL. II · MED CABINET & TRAIL",
            "runningHeader": "VOL. II · MEDICINE CABINET & OUTDOORS",
            "volumeTitle": "Volume II: Medicine Cabinet Roulette & The Trail",
            "fullTitle": "How Not to Die on an Ordinary Tuesday — Volume II: Medicine Cabinet Roulette & The Trail",
            "roomsLabel": "PARTS III & IV · COMPLETE ILLUSTRATED CASES",
            "subtitle": "OTC Overdoses, Drug-Herb Collisions, Unlisted Vape/Supplement Molecules, Spin-Class Rhabdo, Drowning & Thermal Extremes",
            "coverAccent": "#0F766E",
            "retailPrice": 32.95,
            "cases": [c for c in catalog["cases"] if c["part"] in ("medicine", "outdoors")],
            "backLead": "Volume II unites 82 peer-reviewed dispatches from bathroom shelves, supplement counters, indoor spin studios, swimming pools, and backcountry trails.",
            "backBullets": [
                ("Part III — Medicine Cabinet", "46 cases of OTC methemoglobinemia, sustained-release time bombs, Kampo potassium crashes & 5F-ADB."),
                ("Part IV — Gym, Trail & Water", "36 cases of exertional rhabdo, silent pool-deck drowning, drain suction & harness shock."),
            ],
        },
        {
            "id": "vol3",
            "fileCode": "Vol3_ER_Diagnostic_Fakeouts",
            "volumeLabel": "COMPLETE ARCHIVE · VOLUME III OF IV",
            "spineShort": "VOL. III · ER DIAGNOSTIC FAKEOUTS",
            "runningHeader": "VOL. III · THE FIRST TEST LOOKED NORMAL",
            "volumeTitle": "Volume III: “The First Test Looked Normal”",
            "fullTitle": "How Not to Die on an Ordinary Tuesday — Volume III: “The First Test Looked Normal”",
            "roomsLabel": "PART V · ALL 93 ER & FORENSIC FAKEOUTS",
            "subtitle": "Lying Lab Tubes, Assay Blindspots, Clear Scans Over Active Dissections, Occult Sepsis & Bedside Counter-Questions",
            "coverAccent": "#991B1B",
            "retailPrice": 34.95,
            "cases": [c for c in catalog["cases"] if c["part"] == "hospital"],
            "backLead": "Across U.S. clinics and emergency rooms, diagnostic errors cause ~795,000 serious harms annually. Volume III documents 93 real cases where the first test printed 'normal'—and how clinicians or families broke the illusion.",
            "backBullets": [
                ("Pre-Analytical & Assay Traps", "Hemolyzed potassium, lithium-heparin tubes, hook-effect hCG strips & narrow serogroup tests."),
                ("Anatomical & Vascular Blindzones", "Subclavian tears, pulmonary AVMs, extraluminal bones, SUPC & Poiseuille airway cliffs."),
            ],
        },
        {
            "id": "vol4",
            "fileCode": "Vol4_One_Medicine_Pets",
            "volumeLabel": "COMPLETE ARCHIVE · VOLUME IV OF IV",
            "spineShort": "VOL. IV · ONE MEDICINE & PETS",
            "runningHeader": "VOL. IV · ONE MEDICINE & COMPANION ANIMALS",
            "volumeTitle": "Volume IV: One Medicine: Four-Legged Roommates",
            "fullTitle": "How Not to Die on an Ordinary Tuesday — Volume IV: One Medicine & Four-Legged Roommates",
            "roomsLabel": "PART VI · ALL 56 VETERINARY & ZOONOTIC CASES",
            "subtitle": "Easter Lilies, Minoxidil Pillows, Xylitol Gum, Puppy Bloat, Backyard Lead & Shared Household Zoonoses",
            "coverAccent": "#B45309",
            "retailPrice": 27.95,
            "cases": [c for c in catalog["cases"] if c["part"] == "pets"],
            "backLead": "Over 451,000 animal poison calls hit U.S. toxicology hotlines every year. Volume IV brings all 56 companion-animal, exotic-pet, equine, and shared-household One-Medicine emergencies under one roof.",
            "backBullets": [
                ("Household Counter Traps", "Lilium pollen, topical minoxidil, dog permethrin on kittens, xylitol gum & zinc diaper cream."),
                ("Surgical & Shared Clues", "14-pound puppy GDV bloat, grass awns, super-rat Vitamin K1 & canine-to-human leptospirosis."),
            ],
        },
    ]

    existing_kdp = {}
    kdp_json_path = DATA_DIR / "kdp_editions.json"
    if kdp_json_path.exists():
        try:
            for item in json.loads(kdp_json_path.read_text(encoding="utf-8")).get("editions", []):
                existing_kdp[item["id"]] = item
        except Exception:
            pass

    out_editions = []
    for ed in editions_spec:
        prev = existing_kdp.get(ed["id"]) or {}
        ed["isbn"] = prev.get("isbn", "")
        ed["chapterCount"] = len(ed["cases"])
        tmp_int_html = KDP_DIR / f"_tmp_int_{ed['id']}.html"
        int_pdf = KDP_DIR / f"KDP_{ed['fileCode']}_Interior_6x9_Color.pdf"
        wrap_pdf = KDP_DIR / f"KDP_{ed['fileCode']}_Cover_Wrap_Color.pdf"
        front_jpg = COVERS_DIR / f"cover_{ed['id']}.jpg"

        def _render_pass(ch_overrides):
            html_s = render_kdp_interior_html(
                ed, catalog["parts"], ed["cases"], stories, exhibits, bespoke_diagrams, epi, chapter_overrides=ch_overrides
            )
            tmp_int_html.write_text(html_s, encoding="utf-8")
            subprocess.run([
                CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                f"--print-to-pdf={int_pdf}", "--no-pdf-header-footer", tmp_int_html.as_uri()
            ], check=True, stderr=subprocess.DEVNULL)

        # Pass 1: Baseline pagination measurement
        _render_pass(None)
        m1 = measure_kdp_chapter_pagination(int_pdf)
        if m1:
            overrides = compute_adaptive_chapter_overrides(ed["cases"], exhibits, ROOT, m1)
            if overrides:
                # Pass 2: Apply adaptive figure expansions & orphan-page pulls
                _render_pass(overrides)
                m2 = measure_kdp_chapter_pagination(int_pdf)
                needs_pass3 = False
                by_slug_case = {c["slug"]: c for c in ed["cases"]}
                for sl, ov in list(overrides.items()):
                    fno = by_slug_case[sl]["fileNo"]
                    p1 = m1.get(fno, {}).get("pages", 0)
                    p2 = m2.get(fno, {}).get("pages", 0)
                    u2 = m2.get(fno, {}).get("usedLastIn", 7.89)
                    if ov.get("intent") == "expand_buffer" and p2 > p1:
                        # Guardrail: an intermediate page-break bumped this chapter +1 page -> step height down to 72% first!
                        needs_pass3 = True
                        if "override_mode" in ov and ov.get("img_max_h_in", 0) > 2.85:
                            ov.pop("svg_max_h_in", None)
                            ov["img_max_h_in"] = round(max(2.75, ov["img_max_h_in"] * 0.72), 2)
                        elif "override_mode" in ov:
                            del ov["override_mode"]
                            ov.pop("img_max_w_in", None)
                            ov.pop("img_max_h_in", None)
                        elif "img_max_h_in" in ov:
                            ov.pop("svg_max_h_in", None)
                            ov["img_max_h_in"] = round(max(2.35, ov["img_max_h_in"] - 0.55), 2)
                        else:
                            del overrides[sl]
                    elif ov.get("intent") == "trim_orphan" and p2 >= p1:
                        needs_pass3 = True
                        if ov.get("chapter_class") == "tight-fit-mild":
                            ov["chapter_class"] = "tight-fit-strong"
                            ov["img_max_h_in"] = 2.60
                            ov["svg_max_h_in"] = 3.20
                        else:
                            # Could not pull tail onto preceding page mildly -> drop squeeze & expand figure slightly so final page is balanced!
                            overrides[sl] = {"intent": "balanced_tail", "baseline_pages": p1, "img_max_h_in": 3.55}
                if needs_pass3:
                    _render_pass(overrides)
                    # Final strict check: never allow any expand_buffer override to add +1 page over Pass 1
                    m3 = measure_kdp_chapter_pagination(int_pdf)
                    strict_revert = False
                    for sl, ov in list(overrides.items()):
                        fno = by_slug_case[sl]["fileNo"]
                        if ov.get("intent") == "expand_buffer" and m3.get(fno, {}).get("pages", 0) > m1.get(fno, {}).get("pages", 0):
                            del overrides[sl]
                            strict_revert = True
                    if strict_revert:
                        _render_pass(overrides)
                n_exp = sum(1 for v in overrides.values() if v.get("intent") == "expand_buffer")
                n_orp = sum(1 for v in overrides.values() if v.get("intent") == "trim_orphan")
                print(f"    [adaptive] {ed['id']:8s}: +{n_exp} chapters expanded into free buffer, -{n_orp} orphan pages eliminated (0 extra pages)")
        tmp_int_html.unlink(missing_ok=True)

        pages = count_pdf_pages(int_pdf)
        # Ensure even page count for KDP spine calculation (KDP pads odd page count by 1 blank page)
        kdp_pages = pages if pages % 2 == 0 else pages + 1
        assert 72 <= kdp_pages <= 600, f"KDP Standard Color requires 72..600 pages; {ed['id']} rendered {pages} pages!"

        spine_in, cov_w_in, cov_h_in = render_kdp_wrap_cover(ed, kdp_pages, wrap_pdf, front_jpg)
        assert_kdp_fonts(int_pdf)
        assert_kdp_fonts(wrap_pdf)

        std_color_cost = round(1.00 + 0.0255 * kdp_pages, 2)
        bw_cost = round(1.00 + 0.012 * kdp_pages, 2)
        min_list_price = round(std_color_cost / 0.60 + 0.05, 2)
        est_royalty = round(0.60 * ed["retailPrice"] - std_color_cost, 2)
        prev = existing_kdp.get(ed["id"]) or {}

        rec = {
            "id": ed["id"],
            "fileCode": ed["fileCode"],
            "volumeLabel": ed["volumeLabel"],
            "volumeTitle": ed["volumeTitle"],
            "fullTitle": ed["fullTitle"],
            "roomsLabel": ed["roomsLabel"],
            "subtitle": ed["subtitle"],
            "chapterCount": ed["chapterCount"],
            "pageCount": pages,
            "kdpBilledPages": kdp_pages,
            "trimSize": "6.0 x 9.0 in",
            "spineWidthIn": spine_in,
            "wrapCoverDimsIn": f"{cov_w_in:.4f} x {cov_h_in:.2f} in",
            "kdpStandardColorPrintCostUsd": std_color_cost,
            "kdpBwPrintCostUsd": bw_cost,
            "kdpMinListPriceUsd": min_list_price,
            "suggestedRetailUsd": ed["retailPrice"],
            "estimatedAuthorRoyaltyUsd": est_royalty,
            "coverThumb": f"assets/covers/cover_{ed['id']}.jpg",
            "interiorPdfRepo": f"book/kdp/{int_pdf.name}",
            "wrapCoverPdfRepo": f"book/kdp/{wrap_pdf.name}",
            "releaseInteriorUrl": f"https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/{int_pdf.name}",
            "releaseCoverUrl": f"https://github.com/yorekms/my-ordinary-tuesday/releases/download/latest-book/{wrap_pdf.name}",
            "amazonUrl": prev.get("amazonUrl", ""),
            "isbn": prev.get("isbn", ""),
        }
        out_editions.append(rec)
        print(
            f"  [KDP] {ed['id']:8s} | {ed['chapterCount']:2d} ch | {pages:3d} pp | "
            f"Spine {spine_in:.3f}\" | StdColor Cost ${std_color_cost:5.2f} (B&W ${bw_cost:4.2f}) | "
            f"Retail ${ed['retailPrice']:5.2f} -> Royalty ${est_royalty:5.2f}/sale | {int_pdf.stat().st_size/1024/1024:.1f} MB"
        )

    render_og_card_and_favicon(
        len(catalog["cases"]),
        exhibits.get("meta", {}).get("ccByClinicalExhibitImages", 294),
        len(bespoke_diagrams),
    )

    payload = {
        "updated": catalog["meta"]["updated"],
        "totalCompleteSetPrintCostColorUsd": round(sum(x["kdpStandardColorPrintCostUsd"] for x in out_editions if x["id"] != "flagship"), 2),
        "totalCompleteSetPrintCostBwUsd": round(sum(x["kdpBwPrintCostUsd"] for x in out_editions if x["id"] != "flagship"), 2),
        "editions": out_editions,
    }
    kdp_json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Sync printEditions summary into catalog.json so index.html, story.html & carrd/embed.js render it natively!
    catalog["meta"]["printEditions"] = out_editions
    (DATA_DIR / "catalog.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(PRINT_EXHIBIT_CACHE, ignore_errors=True)
    print(f"Wrote {kdp_json_path} + updated catalog.meta.printEditions ({len(out_editions)} KDP editions)!")


if __name__ == "__main__":
    main()
