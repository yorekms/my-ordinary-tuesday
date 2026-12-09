#!/usr/bin/env python3
"""
Shared Print-Layout & Figure-Readability Engine for:
  - scripts/build_kdp_editions.py (6" x 9" Amazon KDP Full-Color Paperbacks: Flagship + Vols. I–IV)
  - scripts/build_all.py          (book/Ordinary_Tuesday_Print.html & Ordinary_Tuesday_Book_Draft.pdf)

Upgrades physical print legibility without inflating page counts:
  1. Vector SVG Print Optimizer (all 42 bespoke forensic SVGs):
     - Strips redundant outer 720px wrapper border (eliminating box-inside-a-box padding).
     - Reflows 4-column narrow card strips (e.g. wire-behind-the-pain) into wide 2x2 grids.
     - Reflows 3-column narrow card strips + bottom banner into balanced 2x2 grids (Cards 1-3 + Critical Rule Card 4).
     - Wraps cramped single-line card lines & 80-115 char banners onto 2 crisp lines and enlarges small text
       safely within enclosing <rect> bounds with proportional vertical line-spacing expansion.
  2. 3-Tier Smart Clinical Exhibit Sizing & Half-Page Prose Wrapping:
     - exhibit-wrap-half: Portrait & near-square scans/photos (AR <= 1.15, excluding ECGs and multi-panel scan grids)
       float at ~50% column width right after Section 2's heading so prose wraps cleanly down the other half of the page.
     - exhibit-full-detail: All ECGs + multi-panel square scans + diagnostic scans/microscopy (1.15 < AR < 1.95)
       render across full column width with generous height caps (3.55" ECGs, 3.05" scans in 6x9 KDP).
     - exhibit-full-wide: Panoramic clinical strips (AR >= 1.95) & landscape hazard photos render cleanly at full width.
  3. Non-Destructive Print-Time ECG & Faint-Trace Contrast Enhancer:
     - Writes 2x Lanczos-upscaled, dark-stroke-enhanced copies of faint ECGs into a temporary cache outside the repo
       during PDF builds so 1-px gray ECG waveforms print crisp dark ink on CMYK halftone paper without altering web JPEGs.
"""

import copy
import math
import re
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageFilter

ET.register_namespace("", "http://www.w3.org/2000/svg")
SVG_NS = "{http://www.w3.org/2000/svg}"

ECG_RE = re.compile(
    r"\b(ecg|ekg|electrocardiogra\w*|electrogram|rhythm strip|telemetry|torsade|12-lead|qrs|ventricular fibrillation)\b",
    re.I,
)
SCAN_RE = re.compile(
    r"\b(ct\b|pmct\b|computed tomograph\w*|mri\b|magnetic resonance|flair\b|t1-weighted|t2-weighted|"
    r"x-ray|radiograph\w*|ultrasound|sonogra\w*|doppler|echocardiogra\w*|angiogra\w*|fluoroscop\w*|"
    r"endoscop\w*|colonoscop\w*|bronchoscop\w*|histomicro\w*|histopath\w*|micrograph|biopsy|smear|"
    r"blood film|fish\b|chromatogra\w*|lc-esi-ms|lc-ms|mass spectrom\w*|oct\b|multimodal)\b",
    re.I,
)
MULTIPANEL_RE = re.compile(
    r"(\([a-dA-D]\s*[–-]\s*[c-fC-F]\)|\(A\).*\(C\)|\(a\).*\(c\)|multimodal|four-panel|six-panel|four patients)",
    re.I,
)

# Mirror KDP sanitizer expansions when estimating rendered glyph width so post-sanitized strings never overflow
_PRINT_EXPANSION_PREVIEW = {
    "→": "->",
    "⇄": "<->",
    "↑": "(up)",
    "↓": "(down)",
    "≤": "<=",
    "≥": ">=",
    "≠": "!=",
    "∝": "prop.",
    "Δ": "Delta ",
    "α": "alpha",
    "β": "beta",
    "γ": "gamma",
    "δ": "delta",
    "θ": "theta",
    "ω": "omega",
    "✓": "+",
    "✗": "x",
    "✕": "x",
}


def _preview_sanitized_text(txt: str) -> str:
    s = txt
    for k, v in _PRINT_EXPANSION_PREVIEW.items():
        if k in s:
            s = s.replace(k, v)
    return s


def _tag(el) -> str:
    return el.tag.split("}")[-1]


def _num(val, default=0.0) -> float:
    if val is None:
        return default
    m = re.search(r"-?\d+(?:\.\d+)?", str(val))
    return float(m.group(0)) if m else default


def _fmt(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _elem_xy(el) -> tuple[float, float]:
    t = _tag(el)
    if t in ("rect", "text", "image", "use"):
        return _num(el.attrib.get("x"), 0.0), _num(el.attrib.get("y"), 0.0)
    if t in ("circle", "ellipse"):
        return _num(el.attrib.get("cx"), 0.0), _num(el.attrib.get("cy"), 0.0)
    if t == "line":
        x1, x2 = _num(el.attrib.get("x1")), _num(el.attrib.get("x2"))
        y1, y2 = _num(el.attrib.get("y1")), _num(el.attrib.get("y2"))
        return 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    if t == "path":
        nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", el.attrib.get("d", ""))]
        if len(nums) >= 2:
            xs = nums[0::2]
            ys = nums[1::2]
            return sum(xs) / len(xs), sum(ys) / len(ys)
    return 0.0, 0.0


def _estimate_text_width_px(txt: str, fs: float, font_family: str, font_weight: str = "") -> float:
    s = _preview_sanitized_text(txt)
    ff = (font_family or "").lower()
    bold_bump = 0.035 if ("700" in str(font_weight) or "bold" in str(font_weight).lower()) else 0.0
    if "mono" in ff or "courier" in ff:
        char_em = 0.61
    elif ("georgia" in ff or "newsreader" in ff or "times" in ff or "serif" in ff) and "sans" not in ff:
        up_ratio = sum(1 for c in s if c.isupper()) / max(1, len(s))
        char_em = 0.525 + 0.11 * up_ratio + bold_bump
    else:
        up_ratio = sum(1 for c in s if c.isupper()) / max(1, len(s))
        char_em = 0.505 + 0.145 * up_ratio + bold_bump
    return len(s) * fs * char_em


def _boost_card_group_texts(
    elements: list,
    card_x: float,
    card_y: float,
    card_w: float,
    card_h: float,
    target_scale: float,
    max_fs: float = 15.2,
    min_floor: float = 12.0,
    parent_container=None,
    allow_wrap: bool = True,
) -> float:
    """
    Boosts <text> font-sizes inside a card while clamping strictly to enclosing <rect> width,
    wrapping overly long single-line card sentences onto 2 lines when `allow_wrap=True`,
    and expanding vertical line spacing when stacked lines grow taller.
    Returns extra height added to card_h.
    """
    sub_rects = []
    for el in elements:
        if _tag(el) == "rect":
            rx, ry = _num(el.attrib.get("x")), _num(el.attrib.get("y"))
            rw, rh = _num(el.attrib.get("width")), _num(el.attrib.get("height"))
            if rw < card_w - 4 or rh < card_h - 4:
                sub_rects.append((rx, ry, rw, rh, el))

    # Optional pre-pass: wrap plain-text left-aligned lines that are so long (>48 chars) they'd be clamped < 12.8px
    if allow_wrap and parent_container is not None:
        idx = 0
        while idx < len(elements):
            el = elements[idx]
            if _tag(el) != "text" or list(el):  # skip <text> with <tspan> children
                idx += 1
                continue
            fs = _num(el.attrib.get("font-size"), 11.0)
            tx = _num(el.attrib.get("x"), card_x + 14)
            ty = _num(el.attrib.get("y"), card_y + 20)
            anchor = el.attrib.get("text-anchor", "start")
            txt = re.sub(r"\s+", " ", (el.text or "")).strip()
            ff = el.attrib.get("font-family", "")
            fw = el.attrib.get("font-weight", "")
            in_sub = any(rx - 4 <= tx <= rx + rw + 4 and ry <= ty <= ry + rh + 4 and rh < 95 for rx, ry, rw, rh, _ in sub_rects)
            avail_w = (card_x + card_w - 10) - tx
            if not in_sub and anchor == "start" and fs <= 12.5 and len(txt) >= 35:
                desired = max(min_floor, min(max_fs, fs * target_scale))
                est = _estimate_text_width_px(txt, desired, ff, fw)
                if est > avail_w * 1.03:
                    # Wrap cleanly into 2 balanced lines!
                    target_chars = max(22, int(len(txt) * 0.58))
                    wrapped = textwrap.wrap(txt, width=target_chars)
                    if len(wrapped) == 2:
                        dy_wrap = round(min(15.5, desired * 1.18), 1)
                        el.text = wrapped[0]
                        clone = copy.deepcopy(el)
                        clone.text = wrapped[1]
                        clone.attrib["y"] = _fmt(ty + dy_wrap)
                        # Shift all elements below ty in this card down by dy_wrap
                        for other in elements:
                            if other is el:
                                continue
                            ot = _tag(other)
                            if ot in ("text", "rect") and _num(other.attrib.get("y")) > ty + 1.0:
                                if not (ot == "rect" and _num(other.attrib.get("width")) >= card_w - 2):
                                    other.attrib["y"] = _fmt(_num(other.attrib.get("y")) + dy_wrap)
                        # Insert clone right after el in both parent_container and elements
                        p_children = list(parent_container)
                        if el in p_children:
                            parent_container.insert(p_children.index(el) + 1, clone)
                        elements.insert(idx + 1, clone)
                        idx += 2
                        continue
            idx += 1

    # Recompute sub_rects & circles after any y-shifts
    sub_rects = []
    circles = []
    texts = []
    for el in elements:
        t = _tag(el)
        if t == "rect":
            rx, ry = _num(el.attrib.get("x")), _num(el.attrib.get("y"))
            rw, rh = _num(el.attrib.get("width")), _num(el.attrib.get("height"))
            if rw < card_w - 4 or rh < card_h - 4:
                sub_rects.append((rx, ry, rw, rh, el))
        elif t == "circle":
            circles.append((_num(el.attrib.get("cx")), _num(el.attrib.get("cy")), _num(el.attrib.get("r"))))
        elif t == "text":
            texts.append(el)

    orig_y = []
    new_fs_list = []
    for el in texts:
        fs = _num(el.attrib.get("font-size"), 11.0)
        tx = _num(el.attrib.get("x"), card_x + 14)
        ty = _num(el.attrib.get("y"), card_y + 20)
        orig_y.append(ty)
        anchor = el.attrib.get("text-anchor", "start")
        txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        ff = el.attrib.get("font-family", "")
        fw = el.attrib.get("font-weight", "")

        # Keep labels centered inside graphic circles (e.g. coin battery / blood cell icons) neatly inside the ring
        in_circle = [cr for (ccx, ccy, cr) in circles if cr >= 12 and abs(tx - ccx) <= 10 and (ccy - cr) <= ty <= (ccy + cr)]
        if in_circle:
            min_r = min(in_circle)
            avail_c = max(24.0, 1.65 * min_r)
            est_c = _estimate_text_width_px(txt, fs, ff, fw)
            nfs_c = round(min(fs, fs * (avail_c / est_c)) if est_c > avail_c else fs, 2)
            el.attrib["font-size"] = _fmt(nfs_c)
            new_fs_list.append(nfs_c)
            continue

        enc_x, enc_y, enc_w, enc_h = card_x, card_y, card_w, card_h
        in_small_pill = False
        for rx, ry, rw, rh, _rel in sub_rects:
            if rx - 4 <= tx <= rx + rw + 4 and ry <= ty <= ry + rh + 4 and rh < 95:
                enc_x, enc_y, enc_w, enc_h = rx, ry, rw, rh
                in_small_pill = True
                break

        # Switch cramped monospace text to clean sans-serif when fixed-pitch Courier prevents readable scaling
        if ("mono" in ff.lower() or "courier" in ff.lower()) and len(_preview_sanitized_text(txt)) >= 18:
            est_mono = _estimate_text_width_px(txt, max(min_floor, fs * 1.24), ff, fw)
            avail_check = (enc_w - 14) if anchor == "middle" else ((enc_x + enc_w - 9) - tx)
            if est_mono > avail_check:
                ff = "Helvetica, Arial, sans-serif"
                el.attrib["font-family"] = ff

        if anchor == "middle":
            half_avail = min(tx - (enc_x + 7), (enc_x + enc_w - 7) - tx)
            avail_w = max(36.0, 2.0 * half_avail)
        elif anchor == "end":
            avail_w = max(36.0, tx - (enc_x + 8))
        else:
            avail_w = max(36.0, (enc_x + enc_w - 9) - tx)

        if fs >= 17.5:
            est = _estimate_text_width_px(txt, fs, ff, fw)
            nfs = min(fs, fs * (avail_w / est)) if est > avail_w else fs
        else:
            desired = max(min_floor, min(max_fs, fs * target_scale))
            if in_small_pill and enc_h <= 28:
                desired = min(desired, enc_h * 0.58)
            est = _estimate_text_width_px(txt, desired, ff, fw)
            if est > avail_w and est > 0:
                desired = desired * (avail_w / est)
            nfs = round(desired, 2)

        el.attrib["font-size"] = _fmt(nfs)
        for tsp in el.findall(f".//{SVG_NS}tspan"):
            if "font-size" in tsp.attrib:
                tsp.attrib["font-size"] = _fmt(nfs)
        new_fs_list.append(nfs)

    # Expand vertical line spacing where boosted fonts need breathing room
    indexed = sorted(range(len(texts)), key=lambda i: orig_y[i])
    y_shift = {i: 0.0 for i in range(len(texts))}
    for pos in range(1, len(indexed)):
        i_prev = indexed[pos - 1]
        i_cur = indexed[pos]
        el_prev, el_cur = texts[i_prev], texts[i_cur]
        x_prev = _num(el_prev.attrib.get("x"))
        x_cur = _num(el_cur.attrib.get("x"))
        y_prev_orig = orig_y[i_prev]
        y_cur_orig = orig_y[i_cur]
        dy_orig = y_cur_orig - y_prev_orig
        if 10.5 <= dy_orig <= 24.0 and abs(x_cur - x_prev) <= 45:
            in_pill = any(
                rh < 75 and ((ry <= y_cur_orig <= ry + rh + 2) or (ry <= y_prev_orig <= ry + rh + 2))
                for rx, ry, rw, rh, _ in sub_rects
            )
            req_dy = max(dy_orig, round(new_fs_list[i_cur] * 1.25, 1))
            prev_new_y = y_prev_orig + y_shift[i_prev]
            cur_new_y = y_cur_orig + y_shift[i_cur]
            if not in_pill and (cur_new_y - prev_new_y) < req_dy:
                delta = req_dy - (cur_new_y - prev_new_y)
                for later_pos in range(pos, len(indexed)):
                    i_lat = indexed[later_pos]
                    if orig_y[i_lat] >= y_cur_orig - 0.5:
                        y_shift[i_lat] += delta

    max_bottom = card_y + card_h
    for i, el in enumerate(texts):
        ny = orig_y[i] + y_shift[i]
        el.attrib["y"] = _fmt(ny)
        max_bottom = max(max_bottom, ny + 13.0)

    extra_h = max(0.0, math.ceil(max_bottom - (card_y + card_h)))
    return extra_h


def _reflow_4card_to_2x2(root: ET.Element, cards: list) -> tuple[str, str]:
    """Reflows 4 narrow horizontal cards into a crisp, wide 2x2 print grid (viewBox width 452)."""
    children = list(root)
    cards_sorted = sorted(cards, key=lambda r: r[0])

    buckets = [[], [], [], []]
    footer_texts = []
    footer_bg_fill = "#181B20"
    footer_text_fill = "#FCA5A5"
    footer_stroke = None

    max_card_bottom = max(r[1] + r[3] for r in cards_sorted)

    for ch in children:
        t = _tag(ch)
        if t == "rect" and _num(ch.attrib.get("width")) >= 700:
            continue
        cx, cy = _elem_xy(ch)
        if t == "rect" and _num(ch.attrib.get("y")) >= max_card_bottom - 2 and _num(ch.attrib.get("width")) >= 500:
            footer_bg_fill = ch.attrib.get("fill", "#181B20")
            footer_stroke = ch.attrib.get("stroke")
            continue
        if cy >= max_card_bottom + 4:
            if t == "text":
                txt = re.sub(r"\s+", " ", "".join(ch.itertext())).strip()
                if txt:
                    footer_texts.append(txt)
                    footer_text_fill = ch.attrib.get("fill", "#FCA5A5")
                    if footer_text_fill == "#78716C":
                        footer_bg_fill = "#F3F1EC"
                        footer_text_fill = "#44403C"
                        footer_stroke = "#D6D1C7"
            continue

        best_idx = min(
            range(4),
            key=lambda idx: abs(cx - (cards_sorted[idx][0] + 0.5 * cards_sorted[idx][2])),
        )
        buckets[best_idx].append(ch)

    target_w = 216.0
    col_x = [4.0, 232.0]

    new_root = ET.Element(
        f"{SVG_NS}svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "role": root.attrib.get("role", "img"),
            "aria-label": root.attrib.get("aria-label", ""),
        },
    )

    card_heights = []
    groups = []
    for idx in range(4):
        cx0, cy0, cw0, ch0, crect = cards_sorted[idx]
        w_delta = target_w - cw0
        crect.attrib["width"] = _fmt(target_w)
        g = ET.Element(f"{SVG_NS}g")
        for el in buckets[idx]:
            g.append(el)
            if el is crect:
                continue
            et = _tag(el)
            if et == "rect":
                rw = _num(el.attrib.get("width"))
                rx = _num(el.attrib.get("x"))
                if abs(rw - cw0) <= 4:
                    el.attrib["width"] = _fmt(target_w)
                elif rw >= 80 and abs((rx + 0.5 * rw) - (cx0 + 0.5 * cw0)) <= 12:
                    # Widen centered inner display screen (e.g. "LOOKS CLEAR / MISSES THIN WIRE" in wire-behind-the-pain)
                    grow = round(0.75 * w_delta, 1)
                    el.attrib["width"] = _fmt(rw + grow)
                    el.attrib["x"] = _fmt(rx + 0.5 * (w_delta - grow))
                elif abs((rx + 0.5 * rw) - (cx0 + 0.5 * cw0)) <= 12:
                    el.attrib["x"] = _fmt(rx + 0.5 * w_delta)
            elif et == "text" and el.attrib.get("text-anchor") == "middle":
                el.attrib["x"] = _fmt(_num(el.attrib.get("x")) + 0.5 * w_delta)
            elif et == "line":
                el.attrib["x1"] = _fmt(_num(el.attrib.get("x1")) + 0.5 * w_delta)
                el.attrib["x2"] = _fmt(_num(el.attrib.get("x2")) + 0.5 * w_delta)
            elif et == "circle":
                el.attrib["cx"] = _fmt(_num(el.attrib.get("cx")) + 0.5 * w_delta)
            elif et == "path":
                tokens = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", el.attrib.get("d", ""))
                out_tok = []
                num_idx = 0
                for tk in tokens:
                    if tk.isalpha():
                        out_tok.append(tk)
                        num_idx = 0
                    else:
                        v = float(tk)
                        if num_idx % 2 == 0:
                            v += 0.5 * w_delta
                        out_tok.append(_fmt(v))
                        num_idx += 1
                el.attrib["d"] = " ".join(out_tok)

        extra = _boost_card_group_texts(
            buckets[idx], cx0, cy0, target_w, ch0,
            target_scale=1.26, max_fs=14.4, min_floor=11.8, parent_container=g, allow_wrap=False
        )
        card_heights.append(ch0 + extra)
        groups.append(g)

    row0_h = max(card_heights[0], card_heights[1])
    row1_h = max(card_heights[2], card_heights[3])
    row_y = [4.0, 4.0 + row0_h + 10.0]

    for idx in range(4):
        cx0, cy0, cw0, ch0, crect = cards_sorted[idx]
        rh = row0_h if idx < 2 else row1_h
        crect.attrib["height"] = _fmt(rh)
        dx = col_x[idx % 2] - cx0
        dy = row_y[idx // 2] - cy0
        groups[idx].attrib["transform"] = f"translate({_fmt(dx)}, {_fmt(dy)})"
        new_root.append(groups[idx])

    cur_y = row_y[1] + row1_h + 10.0
    if footer_texts:
        full_ft = " ".join(footer_texts)
        wrapped = textwrap.wrap(full_ft, width=56) or [full_ft]
        ban_h = 16.0 + len(wrapped) * 15.5
        ban_attrs = {
            "x": "4",
            "y": _fmt(cur_y),
            "width": "444",
            "height": _fmt(ban_h),
            "rx": "7",
            "fill": footer_bg_fill,
        }
        if footer_stroke:
            ban_attrs["stroke"] = footer_stroke
        ET.SubElement(new_root, f"{SVG_NS}rect", ban_attrs)
        for li, ln in enumerate(wrapped):
            t_el = ET.SubElement(
                new_root,
                f"{SVG_NS}text",
                {
                    "x": "226",
                    "y": _fmt(cur_y + 18.5 + li * 15.5),
                    "text-anchor": "middle",
                    "font-family": "Helvetica, Arial, sans-serif",
                    "font-size": "11.5",
                    "font-weight": "700",
                    "fill": footer_text_fill,
                },
            )
            t_el.text = ln
        cur_y += ban_h + 4.0
    else:
        cur_y += 2.0

    new_root.attrib["viewBox"] = f"0 0 452 {_fmt(cur_y)}"
    return ET.tostring(new_root, encoding="unicode"), "svg-grid-2x2"


def _reflow_3card_to_2x2(root: ET.Element, cards: list) -> tuple[str, str]:
    """
    Reflows 3 narrow 212px horizontal cards + bottom banner into a balanced 2x2 grid (viewBox width 456):
      Top Row:    Card 1 | Card 2
      Bottom Row: Card 3 | Card 4 (Critical Takeaway Box built from bottom banner)
    """
    children = list(root)
    cards_sorted = sorted(cards, key=lambda r: r[0])
    max_card_bottom = max(r[1] + r[3] for r in cards_sorted)

    buckets = [[], [], []]
    footer_lines = []
    footer_kicker = "CRITICAL TAKEAWAY"
    footer_bg = "#181B20"
    footer_kicker_fill = "#FCA5A5"
    footer_body_fill = "#FFFFFF"
    footer_stroke = "#B41C1C"

    for ch in children:
        t = _tag(ch)
        if t == "rect" and _num(ch.attrib.get("width")) >= 700:
            continue
        cx, cy = _elem_xy(ch)
        if t == "rect" and _num(ch.attrib.get("y")) >= max_card_bottom - 2 and _num(ch.attrib.get("width")) >= 500:
            fill_c = ch.attrib.get("fill", "#181B20")
            if fill_c.upper() == "#FDF2F2":
                footer_bg = "#FDF2F2"
                footer_kicker_fill = "#B41C1C"
                footer_body_fill = "#18181B"
                footer_stroke = "#B41C1C"
            continue
        if cy >= max_card_bottom + 4:
            if t == "text":
                txt = re.sub(r"\s+", " ", "".join(ch.itertext())).strip()
                if txt:
                    footer_lines.append(txt)
            continue
        if t == "text" and len("".join(ch.itertext()).strip()) <= 3:
            c1_right = cards_sorted[0][0] + cards_sorted[0][2]
            c2_left = cards_sorted[1][0]
            c2_right = cards_sorted[1][0] + cards_sorted[1][2]
            c3_left = cards_sorted[2][0]
            if (c2_right <= cx <= c3_left) or (c1_right <= cx <= c2_left):
                continue

        best_idx = min(
            range(3),
            key=lambda idx: abs(cx - (cards_sorted[idx][0] + 0.5 * cards_sorted[idx][2])),
        )
        buckets[best_idx].append(ch)

    target_w = 218.0
    col_x = [4.0, 234.0]
    card_heights = []
    groups = []
    for idx in range(3):
        cx0, cy0, cw0, ch0, crect = cards_sorted[idx]
        w_delta = target_w - cw0
        crect.attrib["width"] = _fmt(target_w)
        g = ET.Element(f"{SVG_NS}g")
        for el in buckets[idx]:
            g.append(el)
            if el is crect:
                continue
            et = _tag(el)
            if et == "rect" and abs(_num(el.attrib.get("width")) - cw0) <= 4:
                el.attrib["width"] = _fmt(target_w)
            elif et == "text" and el.attrib.get("text-anchor") == "middle":
                el.attrib["x"] = _fmt(_num(el.attrib.get("x")) + 0.5 * w_delta)
            elif et == "circle":
                el.attrib["cx"] = _fmt(_num(el.attrib.get("cx")) + 0.5 * w_delta)
        extra = _boost_card_group_texts(
            buckets[idx], cx0, cy0, target_w, ch0,
            target_scale=1.15, max_fs=13.5, min_floor=11.0, parent_container=g, allow_wrap=False
        )
        card_heights.append(ch0 + extra)
        groups.append(g)

    row0_h = max(card_heights[0], card_heights[1])
    row1_h = max(card_heights[2], 168.0)
    row_y = [4.0, 4.0 + row0_h + 10.0]

    new_root = ET.Element(
        f"{SVG_NS}svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "role": root.attrib.get("role", "img"),
            "aria-label": root.attrib.get("aria-label", ""),
        },
    )

    for idx in range(3):
        cx0, cy0, cw0, ch0, crect = cards_sorted[idx]
        rh = row0_h if idx < 2 else row1_h
        crect.attrib["height"] = _fmt(rh)
        dx = col_x[idx % 2] - cx0
        dy = row_y[idx // 2] - cy0
        groups[idx].attrib["transform"] = f"translate({_fmt(dx)}, {_fmt(dy)})"
        new_root.append(groups[idx])

    # Build Card 4 (bottom-right) from footer_lines
    if len(footer_lines) >= 2 and len(footer_lines[0]) <= 46 and footer_lines[0].endswith(":"):
        footer_kicker = footer_lines[0].rstrip(":")
        body_str = " ".join(footer_lines[1:])
    else:
        body_str = " ".join(footer_lines)
        if ":" in body_str and body_str.index(":") <= 34:
            k_part, b_part = body_str.split(":", 1)
            footer_kicker = k_part.strip()
            body_str = b_part.strip()

    is_upper = sum(1 for c in body_str if c.isupper()) > 0.6 * max(1, len(body_str))
    wrap_cols = 23 if is_upper else 28
    body_fs = "11.2" if is_upper else "11.8"
    wrapped_body = textwrap.wrap(body_str, width=wrap_cols) if body_str else ["Follow 60-second protocol."]
    needed_c4_h = 54.0 + len(wrapped_body) * 15.5 + 14.0
    if needed_c4_h > row1_h:
        row1_h = needed_c4_h
        cards_sorted[2][4].attrib["height"] = _fmt(row1_h)

    c4_x, c4_y = col_x[1], row_y[1]
    ET.SubElement(
        new_root,
        f"{SVG_NS}rect",
        {
            "x": _fmt(c4_x),
            "y": _fmt(c4_y),
            "width": _fmt(target_w),
            "height": _fmt(row1_h),
            "rx": "8",
            "fill": footer_bg,
            "stroke": footer_stroke,
            "stroke-width": "1.8",
        },
    )
    k_lines = textwrap.wrap(footer_kicker.upper(), width=23) or ["CRITICAL RULE"]
    ky = c4_y + 23.0
    for kl in k_lines[:2]:
        kt = ET.SubElement(
            new_root,
            f"{SVG_NS}text",
            {
                "x": _fmt(c4_x + 13.0),
                "y": _fmt(ky),
                "font-family": "Helvetica, Arial, sans-serif",
                "font-size": "10.8",
                "font-weight": "700",
                "fill": footer_kicker_fill,
            },
        )
        kt.text = kl
        ky += 14.0

    by0 = ky + 8.0
    for li, ln in enumerate(wrapped_body):
        bt = ET.SubElement(
            new_root,
            f"{SVG_NS}text",
            {
                "x": _fmt(c4_x + 13.0),
                "y": _fmt(by0 + li * 15.5),
                "font-family": "Helvetica, Arial, sans-serif",
                "font-size": body_fs,
                "font-weight": "700",
                "fill": footer_body_fill,
            },
        )
        bt.text = ln

    total_h = row_y[1] + row1_h + 4.0
    new_root.attrib["viewBox"] = f"0 0 456 {_fmt(total_h)}"
    return ET.tostring(new_root, encoding="unicode"), "svg-grid-2x2"


def _optimize_2card_or_wide(root: ET.Element, slug: str) -> tuple[str, str]:
    """
    Optimizes 2-card (width ~330px each) and full-width diagrams (viewBox ~684px wide):
      - Removes outer 720px wrapper rect and crops viewBox tightly to inner content.
      - Wraps cramped single-line card sentences & full-width footer banners (>56 chars) onto 2 lines.
      - Boosts small <text> elements up to 13.8-15.6px (~6.7-7.5pt printed across 4.57") within enclosing <rect> bounds.
    """
    vb = [float(x) for x in root.attrib["viewBox"].split()]
    vw, vh = vb[2], vb[3]

    # 1. Remove outer background wrapper <rect width="720" .../>
    for ch in list(root):
        if _tag(ch) == "rect" and _num(ch.attrib.get("width")) >= 700 and _num(ch.attrib.get("height")) >= vh - 10:
            root.remove(ch)
            break

    # Targeted micro-widening for narrow graphic boxes in specific diagrams so labels aren't cramped:
    if slug == "fractal-wood-burning":
        for ch in list(root):
            if _tag(ch) == "rect" and _num(ch.attrib.get("x")) == 34 and _num(ch.attrib.get("width")) == 92:
                ch.attrib["x"] = "24"
                ch.attrib["width"] = "112"
            elif _tag(ch) == "text" and "Current jumps" in "".join(ch.itertext()):
                ch.text = "Current jumps"
                clone = copy.deepcopy(ch)
                clone.text = "arm-to-arm"
                clone.attrib["y"] = _fmt(_num(ch.attrib.get("y")) + 12)
                root.insert(list(root).index(ch) + 1, clone)
    elif slug == "driveway-ied-truck-tire":
        for ch in root.iter():
            if _tag(ch) == "rect" and _num(ch.attrib.get("x")) == 176 and _num(ch.attrib.get("width")) == 128:
                ch.attrib["x"] = "154"
                ch.attrib["width"] = "172"
    elif slug == "handlebar-and-hidden-pancreatic-duct":
        for ch in root.iter():
            if _tag(ch) == "rect" and _num(ch.attrib.get("x")) == 304 and _num(ch.attrib.get("width")) == 112:
                ch.attrib["x"] = "296"
                ch.attrib["width"] = "130"
    elif slug == "family-behind-the-enzyme-g6pd":
        for ch in list(root):
            if _tag(ch) == "text" and "5-yr-old:" in "".join(ch.itertext()) and "·" in "".join(ch.itertext()):
                parts_sp = [p.strip() for p in "".join(ch.itertext()).split("·", 1)]
                ch.text = parts_sp[0]
                ch.attrib["y"] = "158"
                clone = copy.deepcopy(ch)
                clone.text = parts_sp[1]
                clone.attrib["y"] = "173"
                root.insert(list(root).index(ch) + 1, clone)
            elif _tag(ch) == "rect" and _num(ch.attrib.get("y")) == 124 and _num(ch.attrib.get("height")) == 54:
                ch.attrib["height"] = "60"
    elif slug == "dry-ice-riding-shotgun":
        for ch in root.iter():
            if _tag(ch) == "rect" and _num(ch.attrib.get("x")) == 536 and _num(ch.attrib.get("width")) == 166:
                ch.attrib["x"] = "524"
                ch.attrib["width"] = "182"
            elif _tag(ch) == "text" and _num(ch.attrib.get("x")) == 550:
                ch.attrib["x"] = "535"

    all_rects = [
        (_num(el.attrib.get("x")), _num(el.attrib.get("y")), _num(el.attrib.get("width")), _num(el.attrib.get("height")), el)
        for el in root.iter()
        if _tag(el) == "rect"
    ]

    # Widen tight 296px sub-pills inside 328-330px cards slightly (x-6, w+12 -> 308px) for extra glyph breathing room
    for rx, ry, rw, rh, rel in all_rects:
        if 292 <= rw <= 298 and rh <= 70:
            rel.attrib["x"] = _fmt(rx - 5)
            rel.attrib["width"] = _fmt(rw + 10)

    all_rects = [
        (_num(el.attrib.get("x")), _num(el.attrib.get("y")), _num(el.attrib.get("width")), _num(el.attrib.get("height")), el)
        for el in root.iter()
        if _tag(el) == "rect"
    ]

    cards = [r for r in all_rects if 150 <= r[2] <= 690 and r[3] >= 54 and not (r[2] >= 600 and r[3] <= 56 and r[1] >= 195)]
    footer_banners = [r for r in all_rects if r[2] >= 600 and r[3] <= 56 and r[1] >= 195]

    max_extra_card_h = 0.0
    handled_texts = set()
    if cards and all(c[2] <= 440 for c in cards):
        for cx0, cy0, cw0, ch0, crect in cards:
            is_nested = any(
                (other[4] is not crect and other[0] <= cx0 and other[1] <= cy0 and other[0] + other[2] >= cx0 + cw0 and other[1] + other[3] >= cy0 + ch0)
                for other in cards
            )
            if is_nested:
                continue
            in_card = []
            for el in list(root):
                ex, ey = _elem_xy(el)
                if el is crect or (cx0 - 2 <= ex <= cx0 + cw0 + 2 and cy0 - 2 <= ey <= cy0 + ch0 + 2):
                    in_card.append(el)
                    if _tag(el) == "text":
                        handled_texts.add(el)

            has_paths_or_lines = sum(1 for e in in_card if _tag(e) in ("path", "line", "circle")) >= 3
            if not has_paths_or_lines:
                extra = _boost_card_group_texts(
                    in_card, cx0, cy0, cw0, ch0,
                    target_scale=1.36, max_fs=15.6, min_floor=13.6, parent_container=root, allow_wrap=True
                )
                # Refresh handled_texts with any newly wrapped clone lines
                for e in in_card:
                    if _tag(e) == "text":
                        handled_texts.add(e)
                if extra > 0:
                    crect.attrib["height"] = _fmt(ch0 + extra)
                    max_extra_card_h = max(max_extra_card_h, extra)
            else:
                for el in in_card:
                    if _tag(el) != "text":
                        continue
                    fs = _num(el.attrib.get("font-size"), 10.0)
                    if fs >= 13.8:
                        continue
                    tx = _num(el.attrib.get("x"))
                    ty = _num(el.attrib.get("y"))
                    anchor = el.attrib.get("text-anchor", "start")
                    txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
                    ff = el.attrib.get("font-family", "")
                    fw = el.attrib.get("font-weight", "")
                    enc_x, enc_w = cx0, cw0
                    for rx, ry, rw, rh, _ in all_rects:
                        # Ignore ultra-narrow decorative inner bars (<45px) when an outer box encloses the label
                        if 48 <= rw < cw0 - 4 and rx - 3 <= tx <= rx + rw + 3 and ry <= ty <= ry + rh + 3:
                            enc_x, enc_w = rx, rw
                            break
                    if anchor == "middle":
                        avail = 2.0 * min(tx - (enc_x + 5), (enc_x + enc_w - 5) - tx)
                    elif anchor == "end":
                        avail = tx - (enc_x + 6)
                    else:
                        avail = (enc_x + enc_w - 6) - tx
                    desired = min(13.5, max(12.2, fs * 1.28))
                    if ("mono" in ff.lower() or "courier" in ff.lower()) and _estimate_text_width_px(txt, desired, ff, fw) > avail:
                        ff = "Helvetica, Arial, sans-serif"
                        el.attrib["font-family"] = ff
                    est = _estimate_text_width_px(txt, desired, ff, fw)
                    if est > avail > 20:
                        desired = desired * (avail / est)
                    el.attrib["font-size"] = _fmt(desired)

        top_cards = [c for c in cards if c[1] <= 30 and not any(o[4] is not c[4] and o[0] <= c[0] and o[0] + o[2] >= c[0] + c[2] for o in cards)]
        if len(top_cards) == 2 and max_extra_card_h > 0:
            new_top_h = max(_num(c[4].attrib.get("height")) for c in top_cards)
            for c in top_cards:
                c[4].attrib["height"] = _fmt(new_top_h)
            for fb in footer_banners:
                fb[4].attrib["y"] = _fmt(_num(fb[4].attrib.get("y")) + max_extra_card_h)
            for el in list(root):
                if _tag(el) == "text" and el not in handled_texts and _num(el.attrib.get("y")) >= 198:
                    el.attrib["y"] = _fmt(_num(el.attrib.get("y")) + max_extra_card_h)

    elif cards and all(c[2] >= 600 for c in cards):
        cum_dy = 0.0
        for cx0, cy0, cw0, ch0, crect in sorted(cards, key=lambda r: r[1]):
            in_card = []
            for el in list(root):
                ex, ey = _elem_xy(el)
                if el is crect or (cx0 - 2 <= ex <= cx0 + cw0 + 2 and cy0 - 2 <= ey <= cy0 + ch0 + 2):
                    in_card.append(el)
                    if _tag(el) == "text":
                        handled_texts.add(el)
            if cum_dy > 0:
                for el in in_card:
                    if _tag(el) in ("rect", "text"):
                        el.attrib["y"] = _fmt(_num(el.attrib.get("y")) + cum_dy)
                    elif _tag(el) == "line":
                        el.attrib["y1"] = _fmt(_num(el.attrib.get("y1")) + cum_dy)
                        el.attrib["y2"] = _fmt(_num(el.attrib.get("y2")) + cum_dy)
            has_lines = sum(1 for e in in_card if _tag(e) in ("line", "path")) >= 2
            if not has_lines:
                extra = _boost_card_group_texts(
                    in_card, cx0, cy0 + cum_dy, cw0, ch0,
                    target_scale=1.32, max_fs=15.4, min_floor=13.5, parent_container=root, allow_wrap=True
                )
                for e in in_card:
                    if _tag(e) == "text":
                        handled_texts.add(e)
                if extra > 0:
                    crect.attrib["height"] = _fmt(ch0 + extra)
                    cum_dy += extra
            else:
                for el in in_card:
                    if _tag(el) == "text" and _num(el.attrib.get("font-size"), 10) < 13.0:
                        fs = _num(el.attrib.get("font-size"), 10.0)
                        tx = _num(el.attrib.get("x"))
                        ty = _num(el.attrib.get("y"))
                        anchor = el.attrib.get("text-anchor", "start")
                        txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
                        ff = el.attrib.get("font-family", "")
                        fw = el.attrib.get("font-weight", "")
                        enc_x, enc_w = cx0, cw0
                        for rx, ry, rw, rh, _ in all_rects:
                            if 48 <= rw < cw0 - 4 and rx - 3 <= tx <= rx + rw + 3 and ry <= ty <= ry + rh + 3:
                                enc_x, enc_w = rx, rw
                                break
                        avail = (2.0 * min(tx - (enc_x + 5), (enc_x + enc_w - 5) - tx)) if anchor == "middle" else ((enc_x + enc_w - 6) - tx)
                        desired = min(13.0, max(12.2, fs * 1.24))
                        if ("mono" in ff.lower() or "courier" in ff.lower()) and _estimate_text_width_px(txt, desired, ff, fw) > avail:
                            ff = "Helvetica, Arial, sans-serif"
                            el.attrib["font-family"] = ff
                        est = _estimate_text_width_px(txt, desired, ff, fw)
                        if est > avail > 20:
                            desired = desired * (avail / est)
                        el.attrib["font-size"] = _fmt(desired)

    # 3. Upgrade remaining unhandled <text> (free diagram labels & bottom banners)
    for el in list(root):
        if _tag(el) != "text" or el in handled_texts:
            continue
        fs = _num(el.attrib.get("font-size"), 10.5)
        tx = _num(el.attrib.get("x"), 36.0)
        ty = _num(el.attrib.get("y"), 235.0)
        txt = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        ff = el.attrib.get("font-family", "")
        fw = el.attrib.get("font-weight", "")

        if ty >= 198 and len(txt) > 56:
            wrapped = textwrap.wrap(txt, width=60)
            if len(wrapped) >= 2:
                enc_fb = None
                for fb in footer_banners:
                    fby = _num(fb[4].attrib.get("y"))
                    fbh = _num(fb[4].attrib.get("height"))
                    if fby - 4 <= ty <= fby + fbh + 12:
                        enc_fb = fb[4]
                        break
                el.attrib["font-family"] = "Helvetica, Arial, sans-serif"
                el.attrib["font-size"] = "13.5"
                el.attrib["font-weight"] = "700"
                if enc_fb is not None:
                    fby = _num(enc_fb.attrib.get("y"))
                    new_fbh = 16.0 + len(wrapped) * 16.8
                    enc_fb.attrib["height"] = _fmt(new_fbh)
                    y0 = fby + 20.5
                else:
                    y0 = ty - 1.0
                el.text = wrapped[0]
                el.attrib["y"] = _fmt(y0)
                idx_in_root = list(root).index(el)
                for li, extra_ln in enumerate(wrapped[1:], start=1):
                    clone = copy.deepcopy(el)
                    clone.text = extra_ln
                    clone.attrib["y"] = _fmt(y0 + li * 16.8)
                    root.insert(idx_in_root + li, clone)
                continue

        # Check if free label sits inside a small free box (like "110 PSI / ZIPPER" inside 60px tire)
        enc_box = None
        for rx, ry, rw, rh, _ in all_rects:
            if rw >= 48 and rx - 3 <= tx <= rx + rw + 3 and ry <= ty <= ry + rh + 3:
                if enc_box is None or (rw * rh) < (enc_box[2] * enc_box[3]):
                    enc_box = (rx, ry, rw, rh)
        desired = min(13.5, max(12.2, fs * 1.26))
        if enc_box is not None:
            rx, ry, rw, rh = enc_box
            anchor = el.attrib.get("text-anchor", "start")
            avail = (2.0 * min(tx - (rx + 4), (rx + rw - 4) - tx)) if anchor == "middle" else ((rx + rw - 5) - tx)
            if ("mono" in ff.lower() or "courier" in ff.lower()) and _estimate_text_width_px(txt, desired, ff, fw) > avail:
                ff = "Helvetica, Arial, sans-serif"
                el.attrib["font-family"] = ff
            est = _estimate_text_width_px(txt, desired, ff, fw)
            if est > avail > 16:
                desired = desired * (avail / est)
        if fs < 13.5:
            el.attrib["font-size"] = _fmt(desired)

    # 4. Crop viewBox tightly around actual inner content
    min_x, min_y = 14.0, 14.0
    max_x, max_y = vw - 14.0, vh - 10.0
    for el in root.iter():
        t = _tag(el)
        if t == "rect":
            rx, ry = _num(el.attrib.get("x")), _num(el.attrib.get("y"))
            rw, rh = _num(el.attrib.get("width")), _num(el.attrib.get("height"))
            min_x = min(min_x, rx - 3)
            min_y = min(min_y, ry - 3)
            max_x = max(max_x, rx + rw + 3)
            max_y = max(max_y, ry + rh + 4)
        elif t == "text":
            ty = _num(el.attrib.get("y"))
            max_y = max(max_y, ty + 10)
        elif t == "circle":
            cx, cy, cr = _num(el.attrib.get("cx")), _num(el.attrib.get("cy")), _num(el.attrib.get("r"))
            max_y = max(max_y, cy + cr + 4)

    min_x = max(0.0, min_x)
    min_y = max(0.0, min_y)
    crop_w = max_x - min_x
    crop_h = max_y - min_y
    root.attrib["viewBox"] = f"{_fmt(min_x)} {_fmt(min_y)} {_fmt(crop_w)} {_fmt(crop_h)}"
    return ET.tostring(root, encoding="unicode"), "svg-wide"


def optimize_svg_for_print(slug: str, svg_str: str) -> tuple[str, str]:
    """
    Transforms a web 720px bespoke SVG into a high-legibility print vector diagram.
    Returns (svg_markup, box_modifier_class).
    """
    root = ET.fromstring(svg_str)
    rects = []
    for el in list(root):
        if _tag(el) == "rect":
            rx = _num(el.attrib.get("x"))
            ry = _num(el.attrib.get("y"))
            rw = _num(el.attrib.get("width"))
            rh = _num(el.attrib.get("height"))
            rects.append((rx, ry, rw, rh, el))

    top_row_cards = [r for r in rects if 140 <= r[2] <= 240 and r[3] >= 140 and r[1] <= 35]
    if len(top_row_cards) == 4 and all(r[2] <= 170 for r in top_row_cards):
        return _reflow_4card_to_2x2(root, top_row_cards)
    if len(top_row_cards) == 3 and all(195 <= r[2] <= 230 for r in top_row_cards):
        return _reflow_3card_to_2x2(root, top_row_cards)
    return _optimize_2card_or_wide(root, slug)


def classify_print_exhibit(fg: dict, img_path: Path) -> dict:
    """
    Classifies an exhibit image into one of 4 print layout modes:
      - 'wrap-half':   Portrait or near-square (AR <= 1.15) single/vertical-stack scans & clinical/hazard photos.
                       Floats right at ~50% column width at the top of Section 2 so prose wraps down the left half!
      - 'full-ecg':    All 12-lead ECGs & rhythm strips (full column width + max-height 3.55" + dark-trace sharpening).
      - 'full-detail': Medical scans, microscopy, chromatograms & multi-panel square grids (full width, max-height 3.05").
      - 'full-wide':   Panoramic scans (AR >= 1.95) & landscape clinical/hazard photos (full width, compact height).
    """
    cap = fg.get("caption", "") or ""
    tier = fg.get("tier", "primary")
    w, h = 800, 600
    if img_path.exists():
        with Image.open(img_path) as im:
            w, h = im.size
    ar = w / max(1, h)

    is_ecg = bool(ECG_RE.search(cap)) and tier != "hazard"
    is_scan = bool(SCAN_RE.search(cap)) and tier != "hazard"
    is_multi = bool(MULTIPANEL_RE.search(cap))

    if is_ecg:
        mode = "full-ecg"
    elif ar <= 1.15 and not (is_multi and tier != "hazard" and ar >= 0.85):
        mode = "wrap-half"
    elif is_scan or (tier in ("primary", "reference") and 1.15 < ar < 1.95):
        mode = "full-detail"
    else:
        mode = "full-wide"

    return {
        "mode": mode,
        "width": w,
        "height": h,
        "ar": ar,
        "is_ecg": is_ecg,
        "is_scan": is_scan,
        "tier": tier,
    }


def prepare_print_exhibit_image(img_path: Path, meta: dict, cache_dir: Path) -> Path:
    """
    For faint 1-pixel ECG waveform JPEGs (which wash out in CMYK halftone screening when source resolution
    is 650-750px wide with light-gray anti-aliased strokes), produces a 2x Lanczos supersampled +
    selective dark-trace contrast-enhanced print copy in `cache_dir` (outside assets/exhibits/).
    Saved as 4:4:4 (subsampling=0, quality=94) high-DPI JPEG so waveforms remain razor-sharp while
    keeping every KDP interior PDF comfortably under 20 MB for built-in PDF viewers.
    """
    if not meta.get("is_ecg") or not img_path.exists():
        return img_path

    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / f"PRINT_ECG_{img_path.stem}.jpg"
    if out_path.exists() and out_path.stat().st_mtime >= img_path.stat().st_mtime:
        return out_path

    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if w < 1500:
            scale = 2
            rgb = rgb.resize((w * scale, h * scale), Image.Resampling.LANCZOS)

        gray = rgb.convert("L")
        hist = gray.histogram()
        total_px = sum(hist)
        cum = 0
        bg_lum = 235
        for val, cnt in enumerate(hist):
            cum += cnt
            if cum >= 0.85 * total_px:
                bg_lum = max(185, val)
                break

        thresh = max(150.0, bg_lum - 10.0)
        lut_channel = []
        for v in range(256):
            if v >= thresh:
                nv = int(round(v + 0.28 * (255 - v))) if bg_lum >= 220 else v
            else:
                norm = v / thresh
                nv = int(round(thresh * (norm ** 1.80)))
            lut_channel.append(max(0, min(255, nv)))

        enhanced = rgb.point(lut_channel * 3)
        enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=1.0, percent=135, threshold=4))
        enhanced.save(out_path, format="JPEG", quality=94, subsampling=0, optimize=True)

    return out_path


_SWIFT_METER_SRC = r"""
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count >= 2, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else {
    print("[]")
    exit(0)
}
var chStarts: [(Int, String)] = []
let rx = try! NSRegularExpression(pattern: "CHAPTER \\d+ \\· FILE NO\\. (\\d+)")
for i in 0..<doc.pageCount {
    guard let pg = doc.page(at: i), let s = pg.string else { continue }
    let ns = s as NSString
    if let m = rx.firstMatch(in: s, range: NSRange(location: 0, length: min(240, ns.length))) {
        chStarts.append((i + 1, ns.substring(with: m.range(at: 1))))
    }
}
var rows: [[String: Any]] = []
for idx in 0..<chStarts.count {
    let startP = chStarts[idx].0
    let fno = chStarts[idx].1
    var endP = (idx + 1 < chStarts.count) ? (chStarts[idx + 1].0 - 1) : doc.pageCount
    if endP > startP, let ep = doc.page(at: endP - 1), let es = ep.string,
       es.contains("PART ") && !es.contains("PRIMARY RECORD") && es.count < 260 {
        endP -= 1
    }
    let lastPage = doc.page(at: endP - 1)!
    let fullStr = lastPage.string ?? ""
    let ns = fullStr as NSString
    var lowestY: CGFloat = 608.0
    var pos = 0
    while pos < ns.length {
        let r = NSRange(location: pos, length: min(10, ns.length - pos))
        if let sel = lastPage.selection(for: r) {
            let b = sel.bounds(for: lastPage)
            if b.minY > 36.0 && b.width > 0 && b.minY < lowestY {
                lowestY = b.minY
            }
        }
        pos += 6
    }
    // Live bottom margin on 6x9 KDP page is 0.56in = 40.32pt; live column height = 7.89in
    let freeIn = Double(max(0.0, lowestY - 40.32) / 72.0)
    let usedIn = max(0.05, 7.89 - freeIn)
    rows.append([
        "fileNo": fno,
        "pages": endP - startP + 1,
        "startP": startP,
        "endP": endP,
        "freeIn": round(freeIn * 1000) / 1000.0,
        "usedLastIn": round(usedIn * 1000) / 1000.0
    ])
}
let data = try! JSONSerialization.data(withJSONObject: rows)
print(String(data: data, encoding: .utf8)!)
"""


def measure_kdp_chapter_pagination(pdf_path: Path) -> dict[str, dict]:
    """
    Uses compiled macOS PDFKit helper (~0.05s/book) to measure exact per-chapter page span,
    trailing free whitespace buffer (inches), and final-page used height (inches) keyed by `fileNo`.
    """
    import json as _json
    import shutil as _shutil
    import subprocess as _sp

    swiftc = _shutil.which("swiftc")
    if not swiftc or not pdf_path.exists():
        return {}

    bin_path = Path("/tmp/ot_kdp_pdf_meter")
    src_path = Path("/tmp/ot_kdp_pdf_meter.swift")
    if not bin_path.exists() or not src_path.exists() or src_path.read_text(encoding="utf-8") != _SWIFT_METER_SRC:
        src_path.write_text(_SWIFT_METER_SRC, encoding="utf-8")
        _sp.run([swiftc, "-O", str(src_path), "-o", str(bin_path)], check=True, stderr=_sp.DEVNULL)

    out = _sp.check_output([str(bin_path), str(pdf_path)], text=True)
    rows = _json.loads(out)
    return {r["fileNo"]: r for r in rows}


def compute_adaptive_chapter_overrides(
    cases_list: list,
    exhibits: dict,
    root_dir: Path,
    pass1_metrics: dict[str, dict],
) -> dict[str, dict]:
    """
    Given Pass 1 exact pagination metrics per `fileNo`, computes tasteful per-chapter overrides:
      1) Eliminates 1-to-7-line near-blank orphan spillover pages (`usedLastIn <= 1.35"`) via subtle
         typographic tightening (`tight-fit-mild` / `tight-fit-strong`).
      2) Expands constrained clinical scans, hazard figures, and 2x2 vector diagrams into unused
         trailing chapter buffer (`freeIn >= 0.65"`) — including promoting `wrap-half` scans to
         full-column plates when `freeIn >= 1.80"` — capped at native >=125 DPI sharpness and
         balanced editorial max heights so zero pages are added.
    """
    overrides: dict[str, dict] = {}
    stories_ex = exhibits.get("stories") or {}

    for c in cases_list:
        fno = c["fileNo"]
        slug = c["slug"]
        m1 = pass1_metrics.get(fno)
        if not m1:
            continue

        pages = m1["pages"]
        free_in = m1["freeIn"]
        used_last = m1["usedLastIn"]
        ex_entry = stories_ex.get(slug) or {}
        figs = ex_entry.get("clinicalFigures") or []
        has_svg = bool(ex_entry.get("diagramId"))

        fig_meta = None
        if figs:
            fg = figs[0]
            raw_fp = (root_dir / fg["src"]).resolve()
            fig_meta = classify_print_exhibit(fg, raw_fp)

        # REGIME A: Near-blank orphan tail on last page (e.g. 1-7 lines at top of an almost blank page)
        if pages >= 4 and used_last <= 1.35:
            ov = {
                "intent": "trim_orphan",
                "baseline_pages": pages,
                "chapter_class": "tight-fit-mild" if used_last <= 0.58 else "tight-fit-strong",
            }
            if used_last > 0.58 and fig_meta:
                mode = fig_meta["mode"]
                if mode == "full-ecg":
                    ov["img_max_h_in"] = 3.35
                elif mode == "full-detail":
                    ov["img_max_h_in"] = 2.65
                elif mode == "full-wide":
                    ov["img_max_h_in"] = 1.95 if fig_meta["tier"] == "hazard" else 2.10
                elif mode == "wrap-half":
                    ov["img_max_h_in"] = 2.85
            if used_last > 0.75 and has_svg:
                ov["svg_max_h_in"] = 3.25
            overrides[slug] = ov
            continue

        # REGIME B: Substantial unused trailing buffer at end of chapter -> maximize figure & SVG within reason!
        if free_in < 0.65:
            continue

        ov = {"intent": "expand_buffer", "baseline_pages": pages}
        budget_in = max(0.0, free_in - 0.38)  # Keep >=0.38" safety cushion above bottom margin

        if fig_meta:
            ar = fig_meta["ar"]
            tier = fig_meta["tier"]
            mode = fig_meta["mode"]
            px_w = fig_meta["width"] * (2 if fig_meta["is_ecg"] and fig_meta["width"] < 1500 else 1)
            px_h = fig_meta["height"] * (2 if fig_meta["is_ecg"] and fig_meta["width"] < 1500 else 1)
            # Never stretch any raster image below 125 DPI so scans remain crisp in print
            dpi_max_w = px_w / 125.0
            dpi_max_h = px_h / 125.0
            editorial_cap_h = 3.35 if tier == "hazard" else (4.65 if fig_meta["is_ecg"] else 4.55)
            full_col_nat_h = min(4.57, dpi_max_w) / max(0.25, ar)

            if mode == "wrap-half":
                cur_max_h = 2.85 if tier == "hazard" else 3.28
                cur_w = min(2.20, cur_max_h * ar)
                cur_h = cur_w / max(0.25, ar)
                cur_area = cur_w * cur_h

                # Candidate 1: Promote wrap-half -> centered full-width plate if abundant free buffer (>= 1.80")
                if free_in >= 1.80:
                    # Promoting a half-column float to a full-width block adds roughly (new_h - 0.85") net height
                    max_affordable_h = min(editorial_cap_h, dpi_max_h, full_col_nat_h, budget_in + 1.05)
                    cand_w = min(4.57, dpi_max_w, max_affordable_h * ar)
                    cand_h = cand_w / max(0.25, ar)
                    if cand_w * cand_h >= cur_area * 1.32 and cand_h >= 2.25:
                        ov["override_mode"] = "full-detail"
                        ov["img_max_h_in"] = round(cand_h + 0.04, 2)
                        ov["img_max_w_in"] = round(min(4.57, dpi_max_w), 2)
                        # Deduct approximate consumed vertical buffer before sizing SVG
                        budget_in = max(0.0, budget_in - max(0.5, cand_h - 1.15))

                # Candidate 2: Keep half-page text wrap, but allow tall portrait scans slightly more height inside the standard 2.24" float (preserving generous 0.22" text-wrap gutter!)
                if "override_mode" not in ov and ar < 0.78 and free_in >= 0.85:
                    float_cap_h = min(4.15 if tier != "hazard" else 3.35, dpi_max_h, cur_h + budget_in * 0.80)
                    cand_fw = min(2.08, dpi_max_w, float_cap_h * ar)
                    cand_fh = cand_fw / max(0.25, ar)
                    if cand_fw * cand_fh >= cur_area * 1.12:
                        ov["img_max_h_in"] = round(cand_fh + 0.04, 2)

            else:
                cur_cap = 3.85 if mode == "full-ecg" else (3.05 if mode == "full-detail" else (2.08 if tier == "hazard" else 2.35))
                cur_w = min(4.57, cur_cap * ar)
                cur_h = cur_w / max(0.25, ar)
                target_h = min(editorial_cap_h, dpi_max_h, full_col_nat_h, cur_h + budget_in)
                if target_h > cur_h + 0.16:
                    ov["img_max_h_in"] = round(target_h + 0.03, 2)
                    ov["img_max_w_in"] = round(min(4.57, dpi_max_w), 2)
                    budget_in = max(0.0, budget_in - (target_h - cur_h))

        # Also let 2x2 vector diagrams expand from 3.72" up to 4.38" (full 4.57" column width) if buffer remains
        if has_svg and budget_in >= 0.45:
            ov["svg_max_h_in"] = round(min(4.38, 3.72 + budget_in), 2)

        if len(ov) > 2:
            overrides[slug] = ov

    return overrides

