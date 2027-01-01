#!/usr/bin/env python3
"""Render crisp themed IDE/terminal/dashboard PNG textures for all 7 studio screens.

Uses RGBA alpha-composited drawing (`ImageDraw.Draw(img, "RGBA")`) so status badges,
sparkline fills, gridlines, and diff highlights blend cleanly with razor-sharp text.

Outputs into assets/screens/:
  - antigravity_main.png (1024x576)
  - antigravity_side.png (576x1024 or 1024x576 via --side-layout)
  - codex_main.png       (1024x576)
  - codex_side.png       (576x1024 portrait per docs/art_bible.md)
  - claude_main.png      (1024x576)
  - claude_side.png      (576x1024 or 1024x576 via --side-layout)
  - wall_hub.png         (1280x512)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:
    # The telemetry server can still serve live session data and the WebGL
    # viewer without the optional PNG renderer.
    if __name__ != "__main__":
        raise
    raise SystemExit(
        "Pillow is required for bridge/screen_renderer.py. "
        "Install with: pip install pillow"
    ) from exc

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_STATUS_PATH = ROOT_DIR / "bridge" / "agent_status.json"
DEFAULT_OUT_DIR = ROOT_DIR / "assets" / "screens"

FONT_SANS_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]
FONT_SANS_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_MONO_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
]
FONT_MONO_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf",
]


def _pick_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def font_sans(size: int, bold: bool = False):
    return _pick_font(FONT_SANS_BOLD_CANDIDATES if bold else FONT_SANS_CANDIDATES, size)


def font_mono(size: int, bold: bool = False):
    return _pick_font(FONT_MONO_BOLD_CANDIDATES if bold else FONT_MONO_CANDIDATES, size)


def hex_to_rgb(value: str, fallback: Tuple[int, int, int] = (0, 212, 255)) -> Tuple[int, int, int]:
    if not isinstance(value, str):
        return fallback
    cleaned = value.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback


def rgba(rgb: Tuple[int, int, int], alpha: int = 255) -> Tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], max(0, min(255, alpha)))


def blend(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def status_color(status: str, accent: Tuple[int, int, int]) -> Tuple[int, int, int]:
    st = (status or "").lower()
    if st == "working":
        return accent
    if st == "thinking":
        return (255, 185, 105)
    return (148, 163, 184)


def truncate_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    ellipsis = "..."
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if draw.textlength(text[:mid] + ellipsis, font=font) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ellipsis


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int, max_lines: int = 3) -> List[str]:
    words = text.split()
    if not words:
        return [""]
    lines: List[str] = []
    current = words[0]
    used = 0
    for idx, word in enumerate(words[1:], start=1):
        candidate = f"{current} {word}"
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            used = idx
            current = word
            if len(lines) == max_lines - 1:
                tail = " ".join(words[used:])
                lines.append(truncate_text(draw, tail, font, max_width))
                return lines
    lines.append(truncate_text(draw, current, font, max_width))
    return lines[:max_lines]


def make_gradient_bg(
    w: int,
    h: int,
    top_rgb: Tuple[int, int, int],
    bot_rgb: Tuple[int, int, int],
    glow_rgb: Tuple[int, int, int],
    glow_pos: Tuple[float, float] = (0.82, 0.15),
    glow_strength: float = 0.22,
) -> Image.Image:
    base = Image.new("RGBA", (w, h), rgba(top_rgb))
    draw = ImageDraw.Draw(base)
    for y in range(h):
        c = blend(top_rgb, bot_rgb, y / max(1, h - 1))
        draw.line([(0, y), (w, y)], fill=rgba(c))

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    cx, cy = int(w * glow_pos[0]), int(h * glow_pos[1])
    max_r = int(math.hypot(w, h) * 0.55)
    steps = 18
    for i in range(steps, 0, -1):
        frac = i / steps
        r = int(max_r * frac)
        alpha = int(255 * glow_strength * (1.0 - frac) ** 1.8)
        if alpha > 0:
            od.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgba(glow_rgb, alpha))
    return Image.alpha_composite(base, overlay)


def draw_panel(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int],
    radius: int = 12,
    width: int = 1,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_progress_bar(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int,
    h: int,
    pct: float,
    accent: Tuple[int, int, int],
    track: Tuple[int, int, int, int],
    secondary: Optional[Tuple[int, int, int]] = None,
) -> None:
    r = max(2, h // 2)
    draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=track)
    fill_w = int(w * max(0.0, min(100.0, pct)) / 100.0)
    if fill_w > 2:
        c_end = secondary or blend(accent, (255, 255, 255), 0.25)
        draw.rounded_rectangle([x, y, x + max(h, fill_w), y + h], radius=r, fill=rgba(accent))
        if fill_w > h * 2:
            tip_w = max(10, fill_w // 3)
            draw.rounded_rectangle(
                [x + fill_w - tip_w, y, x + fill_w, y + h],
                radius=r,
                fill=rgba(c_end, 210),
            )


def draw_sparkline(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    values: List[float],
    color: Tuple[int, int, int],
    fill_alpha: int = 58,
) -> None:
    x0, y0, x1, y1 = box
    if not values or len(values) < 2:
        return
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    # Subtle horizontal reference lines
    for frac in (0.25, 0.5, 0.75):
        gy = int(y0 + h * frac)
        draw.line([(x0, gy), (x1, gy)], fill=rgba(color, 34), width=1)

    lo = min(values) * 0.85
    hi = max(values) * 1.08
    span = max(1.0, hi - lo)
    pts = []
    for i, v in enumerate(values):
        px = x0 + (w * i) / (len(values) - 1)
        py = y1 - ((v - lo) / span) * h
        pts.append((px, py))

    poly = [(x0, y1)] + pts + [(x1, y1)]
    draw.polygon(poly, fill=rgba(color, fill_alpha))
    draw.line(pts, fill=rgba(color, 255), width=3, joint="curve")
    lx, ly = pts[-1]
    draw.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=rgba(color, 95))
    draw.ellipse([lx - 3, ly - 3, lx + 3, ly + 3], fill=(255, 255, 255, 255), outline=rgba(color), width=1)


def draw_status_pill(
    draw: ImageDraw.ImageDraw,
    right_x: int,
    center_y: int,
    status: str,
    accent: Tuple[int, int, int],
    font_size: int = 13,
) -> None:
    st = str(status or "idle").upper()
    sc = status_color(st, accent)
    f_badge = font_mono(font_size, bold=True)
    tw = draw.textlength(st, font=f_badge)
    pad_x = 12
    dot_space = 14
    bw = int(tw + pad_x * 2 + dot_space)
    bh = font_size + 14
    bx1 = right_x
    bx0 = bx1 - bw
    by0 = center_y - bh // 2
    by1 = by0 + bh
    draw.rounded_rectangle([bx0, by0, bx1, by1], radius=bh // 2, fill=rgba(sc, 42), outline=rgba(sc, 230), width=2)
    draw.ellipse([bx0 + 10, center_y - 4, bx0 + 18, center_y + 4], fill=rgba(sc, 255))
    draw.text((bx0 + 24, by0 + 6), st, font=f_badge, fill=rgba(blend(sc, (255, 255, 255), 0.35)))


def draw_syntax_line(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    line: str,
    font,
    theme: Dict[str, Tuple[int, int, int]],
    max_width: int,
    is_diff: bool = False,
) -> None:
    stripped = line.lstrip()
    if stripped.startswith("##"):
        draw.text((x, y), truncate_text(draw, line, font, max_width), font=font, fill=rgba(theme["accent2"]))
        return
    if stripped.startswith("#") or stripped.startswith("//"):
        draw.text((x, y), truncate_text(draw, line, font, max_width), font=font, fill=rgba(theme["accent"] if stripped.startswith("# ") else theme["comment"]))
        return
    if is_diff and line.startswith("@@"):
        draw.text((x, y), truncate_text(draw, line, font, max_width), font=font, fill=rgba(theme["accent2"]))
        return
    if is_diff and line.startswith("+") and not line.startswith("+++"):
        draw.rectangle([x - 6, y - 2, x + max_width + 4, y + 20], fill=(52, 229, 164, 34))
        draw.text((x, y), truncate_text(draw, line, font, max_width), font=font, fill=(134, 242, 201, 255))
        return
    if is_diff and line.startswith("-") and not line.startswith("---"):
        draw.rectangle([x - 6, y - 2, x + max_width + 4, y + 20], fill=(244, 63, 94, 40))
        draw.text((x, y), truncate_text(draw, line, font, max_width), font=font, fill=(253, 164, 175, 255))
        return

    keywords = {
        "async", "function", "const", "let", "return", "if", "def", "class",
        "new", "true", "false", "import", "from", "for", "in", "self",
    }
    tokens = re.findall(r"(\s+|'[^']*'|\"[^\"]*\"|`[^`]*`|\*\*[^*]+\*\*|\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|.)", line)
    cx = x
    limit_x = x + max_width
    for tok in tokens:
        if cx >= limit_x:
            break
        if tok.isspace():
            cx += draw.textlength(tok, font=font)
            continue
        if tok.startswith(("'", '"', "`")):
            col = theme["string"]
        elif tok.startswith("**") and tok.endswith("**"):
            col = theme["accent2"]
        elif tok in keywords:
            col = theme["keyword"]
        elif re.fullmatch(r"\d+(?:\.\d+)?", tok):
            col = theme["number"]
        elif tok in ("{", "}", "(", ")", "[", "]", ":", ",", ";", "=", "=>", ".", "-"):
            col = theme["punct"]
        elif tok.startswith("THREE") or tok.startswith("Screen"):
            col = theme["accent"]
        else:
            col = theme["text"]
        tw = draw.textlength(tok, font=font)
        if cx + tw > limit_x:
            break
        draw.text((cx, y), tok, font=font, fill=rgba(col))
        cx += tw


def build_theme(agent: Dict) -> Dict[str, Tuple[int, int, int]]:
    aid = agent.get("id", "antigravity")
    accent = hex_to_rgb(agent.get("accent_hex", "#00D4FF"))
    accent2 = hex_to_rgb(agent.get("secondary_hex", "#4285F4"))
    accent3 = hex_to_rgb(agent.get("tertiary_hex", "#7C5CFF"))
    if aid == "codex":
        return {
            "bg_top": (11, 17, 16),       # #0B1110 Deep Terminal Glass
            "bg_bot": (15, 22, 22),       # #0F1616 Obsidian Terminal
            "surface": (20, 29, 28),
            "surface2": (26, 37, 36),
            "border": (44, 82, 68),
            "text": (232, 247, 240),
            "muted": (140, 174, 160),
            "accent": accent,             # #34E5A4 Crisp Mint Emerald
            "accent2": accent2,           # #10A37F Emerald Core
            "accent3": accent3,           # #86F2C9 Pale Seafoam
            "keyword": (52, 229, 164),
            "string": (134, 242, 201),
            "number": (110, 231, 183),
            "comment": (94, 130, 118),
            "punct": (152, 186, 172),
        }
    if aid == "claude":
        return {
            "bg_top": (28, 20, 16),       # Espresso Glass #241B16 darkened slightly
            "bg_bot": (38, 28, 22),       # #231A15 warm espresso
            "surface": (46, 34, 27),
            "surface2": (58, 43, 34),
            "border": (118, 79, 60),
            "text": (247, 239, 228),      # #F7EFE4 Soft Parchment
            "muted": (196, 166, 148),
            "accent": accent,             # #C97A57 Terracotta Clay
            "accent2": accent2,           # #FFB969 Soft Warm Amber
            "accent3": accent3,           # #EFE7DA Warm Cream Ceramic
            "keyword": (255, 185, 105),
            "string": (240, 176, 138),    # #F0B08A Soft Peach
            "number": (201, 122, 87),
            "comment": (154, 126, 108),
            "punct": (214, 184, 164),
        }
    # Antigravity (Google) — Deep Cobalt Slate #101B2D
    return {
        "bg_top": (12, 21, 37),
        "bg_bot": (16, 27, 45),           # #101B2D
        "surface": (20, 35, 58),
        "surface2": (26, 44, 72),
        "border": (50, 96, 148),
        "text": (242, 245, 249),          # #F2F5F9 Pearl Matte White
        "muted": (143, 174, 210),
        "accent": accent,                 # #00D4FF Electric Cyan
        "accent2": accent2,               # #4285F4 Google Blue
        "accent3": accent3,               # #7C5CFF Indigo Violet
        "keyword": (124, 92, 255),
        "string": (103, 232, 249),
        "number": (66, 133, 244),
        "comment": (104, 136, 178),
        "punct": (166, 198, 232),
    }


def draw_header_bar(
    draw: ImageDraw.ImageDraw,
    w: int,
    agent: Dict,
    theme: Dict[str, Tuple[int, int, int]],
    compact: bool = False,
) -> int:
    bar_h = 54 if compact else 58
    draw.rectangle([0, 0, w, bar_h], fill=rgba(theme["surface"], 242))
    draw.line([(0, bar_h), (w, bar_h)], fill=rgba(theme["border"], 220), width=2)
    segs = 12
    for i in range(segs):
        t = i / max(1, segs - 1)
        col = blend(theme["accent"], theme["accent3"], t)
        x0 = int(w * i / segs)
        x1 = int(w * (i + 1) / segs) + 1
        draw.rectangle([x0, 0, x1, 4], fill=rgba(col))

    dx = 22
    for i, c in enumerate([theme["accent"], theme["accent2"], theme["accent3"]]):
        draw.ellipse([dx + i * 16, bar_h // 2 - 4, dx + i * 16 + 8, bar_h // 2 + 4], fill=rgba(c))

    title = f"{agent.get('display_name', 'Agent').upper()}  ·  {agent.get('provider', '')}"
    draw.text((dx + 60, 10), title, font=font_sans(19 if compact else 21, bold=True), fill=rgba(theme["text"]))
    sub = f"{agent.get('model_name', '')}   |   {agent.get('active_file', '')}"
    draw.text((dx + 60, 34), truncate_text(draw, sub, font_mono(12), w - 280), font=font_mono(12), fill=rgba(theme["muted"]))
    draw_status_pill(draw, w - 20, bar_h // 2 + 1, agent.get("status", "idle"), theme["accent"], font_size=12 if compact else 13)
    return bar_h


def render_main_screen(agent: Dict) -> Image.Image:
    w, h = 1024, 576
    theme = build_theme(agent)
    img = make_gradient_bg(w, h, theme["bg_top"], theme["bg_bot"], theme["accent"], (0.85, 0.18), 0.16)
    img = img.convert("RGB")
    gd = ImageDraw.Draw(img, "RGBA")
    for gx in range(0, w, 64):
        gd.line([(gx, 58), (gx, h)], fill=rgba(theme["border"], 26), width=1)
    for gy in range(58, h, 64):
        gd.line([(0, gy), (w, gy)], fill=rgba(theme["border"], 26), width=1)

    header_h = draw_header_bar(gd, w, agent, theme, compact=False)

    pad = 20
    task_y = header_h + 14
    task_h = 74
    draw_panel(gd, (pad, task_y, w - pad, task_y + task_h), rgba(theme["surface"], 226), rgba(theme["border"], 195), radius=12)
    gd.text((pad + 16, task_y + 10), "ACTIVE TASK", font=font_mono(11, bold=True), fill=rgba(theme["accent"]))
    task_text = str(agent.get("current_task", ""))
    gd.text((pad + 16, task_y + 27), truncate_text(gd, task_text, font_sans(19, bold=True), w - 255), font=font_sans(19, bold=True), fill=rgba(theme["text"]))
    pct = float(agent.get("progress_pct", 0))
    draw_progress_bar(gd, pad + 16, task_y + 56, w - 255, 9, pct, theme["accent"], rgba(theme["bg_top"], 230), theme["accent2"])

    kpi_x = w - 208
    gd.line([(kpi_x, task_y + 12), (kpi_x, task_y + task_h - 12)], fill=rgba(theme["border"], 160), width=1)
    gd.text((kpi_x + 18, task_y + 10), f"{int(round(pct))}%", font=font_sans(28, bold=True), fill=rgba(theme["accent"]))
    gd.text((kpi_x + 102, task_y + 14), f"CPU {agent.get('cpu_pct', 0):.0f}%", font=font_mono(13, bold=True), fill=rgba(theme["text"]))
    gd.text((kpi_x + 102, task_y + 36), f"{agent.get('tokens_per_sec', 0)} tok/s", font=font_mono(12), fill=rgba(theme["muted"]))
    gd.text((kpi_x + 18, task_y + 49), "TASK PROGRESS", font=font_mono(10), fill=rgba(theme["muted"]))

    body_y = task_y + task_h + 14
    body_h = h - body_y - 34
    code_w = 576
    draw_panel(gd, (pad, body_y, pad + code_w, body_y + body_h), rgba(theme["bg_top"], 240), rgba(theme["border"], 200), radius=12)
    gd.rounded_rectangle([pad, body_y, pad + code_w, body_y + 32], radius=12, fill=rgba(theme["surface2"], 245))
    gd.rectangle([pad, body_y + 20, pad + code_w, body_y + 32], fill=rgba(theme["surface2"], 245))
    gd.line([(pad, body_y + 32), (pad + code_w, body_y + 32)], fill=rgba(theme["border"], 190), width=1)
    active_file = str(agent.get("active_file", "main.py"))
    gd.text((pad + 14, body_y + 8), active_file, font=font_mono(13, bold=True), fill=rgba(theme["text"]))
    gd.text((pad + code_w - 106, body_y + 9), "UTF-8  LIVE", font=font_mono(11), fill=rgba(theme["accent"]))

    raw_snippet = str(agent.get("code_snippet", ""))
    is_diff = "@@" in raw_snippet or "\n+++" in raw_snippet or "\n---" in raw_snippet
    code_lines = raw_snippet.splitlines()
    f_code = font_mono(12)
    f_lnum = font_mono(11)
    ly = body_y + 45
    for idx, line in enumerate(code_lines[:12], start=1):
        gd.text((pad + 12, ly + 1), f"{idx:02d}", font=f_lnum, fill=rgba(theme["comment"]))
        draw_syntax_line(gd, pad + 40, ly, line, f_code, theme, code_w - 56, is_diff=is_diff)
        ly += 24
    gd.rectangle([pad + 40, ly + 2, pad + 48, ly + 17], fill=rgba(theme["accent"], 235))

    rx = pad + code_w + 14
    rw = w - rx - pad
    term_h = int(body_h * 0.62)
    draw_panel(gd, (rx, body_y, rx + rw, body_y + term_h), rgba(theme["surface"], 232), rgba(theme["border"], 200), radius=12)
    gd.text((rx + 14, body_y + 10), "LIVE TERMINAL STREAM", font=font_mono(11, bold=True), fill=rgba(theme["accent2"]))
    gd.line([(rx + 12, body_y + 29), (rx + rw - 12, body_y + 29)], fill=rgba(theme["border"], 150), width=1)
    term_lines = list(agent.get("terminal_lines", []))[-7:]
    f_term = font_mono(11)
    ty = body_y + 40
    for tline in term_lines:
        col = theme["text"]
        if "[PASS]" in tline or " OK " in tline:
            col = (134, 242, 201)
        elif "[RUN" in tline or "SYNC" in tline or "EXEC" in tline:
            col = theme["accent"]
        elif tline.startswith("$") or tline.startswith(">"):
            col = theme["accent2"]
        gd.text((rx + 14, ty), truncate_text(gd, tline, f_term, rw - 26), font=f_term, fill=rgba(col))
        ty += 24

    sp_y = body_y + term_h + 12
    sp_h = body_h - term_h - 12
    draw_panel(gd, (rx, sp_y, rx + rw, sp_y + sp_h), rgba(theme["surface"], 232), rgba(theme["border"], 200), radius=12)
    gd.text((rx + 14, sp_y + 10), "THROUGHPUT & TELEMETRY", font=font_mono(11, bold=True), fill=rgba(theme["accent"]))
    gd.text((rx + rw - 88, sp_y + 10), f"MEM {agent.get('mem_gb', 8.0):.1f}G", font=font_mono(11), fill=rgba(theme["muted"]))
    hist = agent.get("throughput_history", [50, 60, 58, 72, 68, 80])
    draw_sparkline(gd, (rx + 14, sp_y + 34, rx + rw - 14, sp_y + sp_h - 14), hist, theme["accent"], 58)

    fy = h - 26
    gd.rectangle([0, fy, w, h], fill=rgba(theme["surface"], 244))
    gd.line([(0, fy), (w, fy)], fill=rgba(theme["border"], 180), width=1)
    gd.text((20, fy + 6), f"AI-AGENTS STUDIO  ·  {agent.get('role', '')}", font=font_mono(11), fill=rgba(theme["muted"]))
    gd.text((w - 255, fy + 6), f"UPDATED {str(agent.get('updated_at', ''))[:19]}Z", font=font_mono(11), fill=rgba(theme["muted"]))
    return img


def render_side_panel_contents(
    gd: ImageDraw.ImageDraw,
    agent: Dict,
    theme: Dict[str, Tuple[int, int, int]],
    box: Tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = box
    aid = agent.get("id", "antigravity")
    w = x1 - x0
    draw_panel(gd, box, rgba(theme["surface"], 232), rgba(theme["border"], 205), radius=14)
    if aid == "antigravity":
        gd.text((x0 + 18, y0 + 14), "ORCHESTRATION TASK GRAPH", font=font_mono(13, bold=True), fill=rgba(theme["accent"]))
        nodes = agent.get("task_graph", [])
        step_y = max(44, (y1 - y0 - 66) // max(1, min(5, len(nodes))))
        ny = y0 + 52
        for idx, node in enumerate(nodes[:5]):
            state = node.get("state", "queued")
            ncol = theme["accent"] if state == "active" else (134, 242, 201) if state == "done" else theme["muted"]
            if idx < len(nodes[:5]) - 1:
                gd.line([(x0 + 34, ny + 22), (x0 + 34, ny + step_y + 2)], fill=rgba(theme["border"], 220), width=3)
            gd.ellipse([x0 + 22, ny + 2, x0 + 46, ny + 26], fill=rgba(ncol, 55), outline=rgba(ncol), width=3)
            if state == "done":
                gd.ellipse([x0 + 29, ny + 9, x0 + 39, ny + 19], fill=rgba(ncol))
            elif state == "active":
                gd.ellipse([x0 + 30, ny + 10, x0 + 38, ny + 18], fill=(255, 255, 255, 255))
            gd.text((x0 + 62, ny + 3), truncate_text(gd, node.get("label", ""), font_sans(17, bold=(state == "active")), w - 165), font=font_sans(17, bold=(state == "active")), fill=rgba(theme["text"]))
            gd.text((x1 - 88, ny + 6), state.upper(), font=font_mono(12, bold=True), fill=rgba(ncol))
            ny += step_y
    elif aid == "codex":
        gd.text((x0 + 18, y0 + 14), "AUTOMATED TEST RUNNER", font=font_mono(13, bold=True), fill=rgba(theme["accent"]))
        tests = agent.get("test_suite", [])
        ny = y0 + 48
        for t in tests[:6]:
            st = t.get("status", "PASS")
            sc = (52, 229, 164) if st == "PASS" else (255, 185, 105) if st == "RUN" else (248, 113, 113)
            draw_panel(gd, (x0 + 16, ny, x1 - 16, ny + 38), rgba(theme["bg_top"], 228), rgba(sc, 110), radius=8)
            gd.text((x0 + 28, ny + 11), st, font=font_mono(12, bold=True), fill=rgba(sc))
            gd.text((x0 + 84, ny + 11), truncate_text(gd, t.get("name", ""), font_mono(13), w - 168), font=font_mono(13), fill=rgba(theme["text"]))
            gd.text((x1 - 72, ny + 11), f"{t.get('ms', 0)}ms", font=font_mono(12), fill=rgba(theme["muted"]))
            ny += 45
    else:
        gd.text((x0 + 18, y0 + 14), "REASONING TRACE", font=font_mono(13, bold=True), fill=rgba(theme["accent2"]))
        traces = agent.get("reasoning_trace", [])
        ny = y0 + 50
        for step in traces[:4]:
            draw_panel(gd, (x0 + 16, ny, x1 - 16, ny + 58), rgba(theme["bg_top"], 214), rgba(theme["border"], 165), radius=10)
            lines = wrap_text(gd, step, font_sans(14), w - 64, max_lines=2)
            for li, sl in enumerate(lines):
                gd.text((x0 + 30, ny + 11 + li * 19), sl, font=font_sans(14), fill=rgba(theme["text"]))
            ny += 66


def render_side_screen_portrait(agent: Dict) -> Image.Image:
    w, h = 576, 1024
    theme = build_theme(agent)
    img = make_gradient_bg(w, h, theme["bg_top"], theme["bg_bot"], theme["accent3"], (0.2, 0.85), 0.2)
    img = img.convert("RGB")
    gd = ImageDraw.Draw(img, "RGBA")
    header_h = draw_header_bar(gd, w, agent, theme, compact=True)

    pad = 20
    y = header_h + 18
    card_h = 152
    draw_panel(gd, (pad, y, w - pad, y + card_h), rgba(theme["surface"], 232), rgba(theme["border"], 205), radius=14)
    gd.text((pad + 18, y + 14), agent.get("role", "AI AGENT").upper(), font=font_mono(12, bold=True), fill=rgba(theme["accent"]))
    task_lines = wrap_text(gd, str(agent.get("current_task", "")), font_sans(21, bold=True), w - 76, max_lines=3)
    ty = y + 38
    for tl in task_lines:
        gd.text((pad + 18, ty), tl, font=font_sans(21, bold=True), fill=rgba(theme["text"]))
        ty += 28
    pct = float(agent.get("progress_pct", 0))
    draw_progress_bar(gd, pad + 18, y + card_h - 26, w - 120, 11, pct, theme["accent"], rgba(theme["bg_top"], 230), theme["accent2"])
    gd.text((w - pad - 56, y + card_h - 30), f"{int(round(pct))}%", font=font_mono(16, bold=True), fill=rgba(theme["accent"]))

    y += card_h + 18
    m_gap = 12
    mw = (w - 2 * pad - 2 * m_gap) // 3
    mh = 86
    metrics = [
        ("CPU LOAD", f"{agent.get('cpu_pct', 0):.0f}%", theme["accent"]),
        ("TOKENS/S", f"{agent.get('tokens_per_sec', 0)}", theme["accent2"]),
        ("DONE", f"{agent.get('tasks_completed', 0)}", theme["accent3"]),
    ]
    for i, (label, val, col) in enumerate(metrics):
        mx = pad + i * (mw + m_gap)
        draw_panel(gd, (mx, y, mx + mw, y + mh), rgba(theme["surface2"], 228), rgba(theme["border"], 195), radius=12)
        gd.text((mx + 14, y + 14), label, font=font_mono(11, bold=True), fill=rgba(theme["muted"]))
        gd.text((mx + 14, y + 36), val, font=font_sans(28, bold=True), fill=rgba(col))

    y += mh + 18
    center_h = 330
    render_side_panel_contents(gd, agent, theme, (pad, y, w - pad, y + center_h))

    y += center_h + 18
    rem_h = h - y - 22
    draw_panel(gd, (pad, y, w - pad, y + rem_h), rgba(theme["bg_top"], 238), rgba(theme["border"], 200), radius=14)
    gd.text((pad + 18, y + 14), "EVENT LOG & ACTIVITY", font=font_mono(12, bold=True), fill=rgba(theme["accent"]))
    tlines = list(agent.get("terminal_lines", []))[-6:]
    ly = y + 44
    for tl in tlines:
        gd.text((pad + 18, ly), truncate_text(gd, tl, font_mono(13), w - 76), font=font_mono(13), fill=rgba(theme["text"]))
        ly += 24
    draw_sparkline(gd, (pad + 18, y + rem_h - 92, w - pad - 18, y + rem_h - 18), agent.get("throughput_history", [40, 55, 62, 74]), theme["accent"], 58)
    return img


def render_side_screen_landscape(agent: Dict) -> Image.Image:
    """1024x576 secondary monitor layout matching dual 16:9 stations cleanly."""
    w, h = 1024, 576
    theme = build_theme(agent)
    img = make_gradient_bg(w, h, theme["bg_top"], theme["bg_bot"], theme["accent3"], (0.18, 0.85), 0.18)
    img = img.convert("RGB")
    gd = ImageDraw.Draw(img, "RGBA")
    header_h = draw_header_bar(gd, w, agent, theme, compact=False)

    pad = 20
    y = header_h + 16
    body_h = h - y - 22
    left_w = 540
    render_side_panel_contents(gd, agent, theme, (pad, y, pad + left_w, y + body_h))

    rx = pad + left_w + 16
    rw = w - rx - pad
    mh = 108
    m_gap = 12
    cw = (rw - 2 * m_gap) // 3
    for i, (label, val, col) in enumerate([
        ("CPU", f"{agent.get('cpu_pct', 0):.0f}%", theme["accent"]),
        ("TOK/S", f"{agent.get('tokens_per_sec', 0)}", theme["accent2"]),
        ("DONE", f"{agent.get('tasks_completed', 0)}", theme["accent3"]),
    ]):
        mx = rx + i * (cw + m_gap)
        draw_panel(gd, (mx, y, mx + cw, y + mh), rgba(theme["surface2"], 232), rgba(theme["border"], 195), radius=12)
        gd.text((mx + 14, y + 16), label, font=font_mono(11, bold=True), fill=rgba(theme["muted"]))
        gd.text((mx + 14, y + 44), val, font=font_sans(30, bold=True), fill=rgba(col))

    ly = y + mh + 14
    lh = 196
    draw_panel(gd, (rx, ly, rx + rw, ly + lh), rgba(theme["bg_top"], 238), rgba(theme["border"], 200), radius=12)
    gd.text((rx + 16, ly + 12), "ACTIVITY FEED", font=font_mono(11, bold=True), fill=rgba(theme["accent"]))
    ty = ly + 38
    for tl in list(agent.get("terminal_lines", []))[-6:]:
        gd.text((rx + 16, ty), truncate_text(gd, tl, font_mono(12), rw - 32), font=font_mono(12), fill=rgba(theme["text"]))
        ty += 24

    sy = ly + lh + 14
    sh = y + body_h - sy
    draw_panel(gd, (rx, sy, rx + rw, sy + sh), rgba(theme["surface"], 232), rgba(theme["border"], 200), radius=12)
    gd.text((rx + 16, sy + 12), "THROUGHPUT HISTORY", font=font_mono(11, bold=True), fill=rgba(theme["accent2"]))
    draw_sparkline(gd, (rx + 16, sy + 36, rx + rw - 16, sy + sh - 16), agent.get("throughput_history", [45, 55, 62, 74]), theme["accent"], 58)
    return img


def render_wall_hub(status_data: Dict) -> Image.Image:
    w, h = 1280, 512
    agents_map = status_data.get("agents", {})
    img = make_gradient_bg(w, h, (19, 26, 34), (15, 21, 29), (0, 212, 255), (0.16, 0.22), 0.14)
    warm_wash = make_gradient_bg(w, h, (0, 0, 0), (0, 0, 0), (201, 122, 87), (0.85, 0.78), 0.14)
    img = Image.alpha_composite(img, Image.blend(Image.new("RGBA", (w, h), (0, 0, 0, 0)), warm_wash, 0.35))
    img = img.convert("RGB")
    gd = ImageDraw.Draw(img, "RGBA")

    gd.rectangle([0, 0, w, 68], fill=(22, 28, 38, 242))
    gd.line([(0, 68), (w, 68)], fill=(58, 74, 102, 220), width=2)
    # Tri-brand top bar matching art bible hub LED gradient
    gd.rectangle([0, 0, w // 3, 5], fill=(0, 212, 255, 255))
    gd.rectangle([w // 3, 0, (2 * w) // 3, 5], fill=(52, 229, 164, 255))
    gd.rectangle([(2 * w) // 3, 0, w, 5], fill=(255, 185, 105, 255))

    studio = str(status_data.get("studio_name", "AI AGENTS STUDIO")).upper()
    gd.text((28, 17), f"{studio}  ·  LIVE TELEMETRY HUB", font=font_sans(25, bold=True), fill=(241, 245, 249, 255))
    active_count = sum(1 for a in agents_map.values() if a.get("status") in ("working", "thinking"))
    total_tps = sum(int(a.get("tokens_per_sec", 0)) for a in agents_map.values())
    total_done = sum(int(a.get("tasks_completed", 0)) for a in agents_map.values())
    kpi_str = f"ACTIVE {active_count}/3   |   {total_tps} TOK/S   |   {total_done} TASKS DONE"
    kw = gd.textlength(kpi_str, font=font_mono(15, bold=True))
    gd.text((w - kw - 28, 26), kpi_str, font=font_mono(15, bold=True), fill=(186, 230, 253, 255))

    order = ["antigravity", "codex", "claude"]
    pad = 26
    gap = 22
    cw = (w - 2 * pad - 2 * gap) // 3
    cy = 90
    ch = h - cy - 48

    for idx, aid in enumerate(order):
        agent = agents_map.get(aid, {"id": aid, "display_name": aid.title(), "status": "idle"})
        theme = build_theme(agent)
        cx = pad + idx * (cw + gap)
        draw_panel(gd, (cx, cy, cx + cw, cy + ch), rgba(theme["surface"], 236), rgba(theme["accent"], 178), radius=16, width=2)
        gd.rounded_rectangle([cx + 16, cy + 12, cx + cw - 16, cy + 17], radius=3, fill=rgba(theme["accent"]))

        gd.text((cx + 20, cy + 28), agent.get("display_name", aid.title()), font=font_sans(26, bold=True), fill=rgba(theme["text"]))
        gd.text((cx + 20, cy + 60), f"{agent.get('provider', '')}  ·  {agent.get('model_name', '')}", font=font_mono(12), fill=rgba(theme["muted"]))
        draw_status_pill(gd, cx + cw - 18, cy + 44, agent.get("status", "idle"), theme["accent"], font_size=11)

        task_lines = wrap_text(gd, str(agent.get("current_task", "")), font_sans(16, bold=True), cw - 40, max_lines=2)
        ty = cy + 92
        for tl in task_lines:
            gd.text((cx + 20, ty), tl, font=font_sans(16, bold=True), fill=rgba(theme["text"]))
            ty += 23

        af = truncate_text(gd, f"file: {agent.get('active_file', '')}", font_mono(12), cw - 40)
        gd.text((cx + 20, cy + 148), af, font=font_mono(12), fill=rgba(theme["accent2"]))

        pct = float(agent.get("progress_pct", 0))
        gd.text((cx + 20, cy + 178), "PROGRESS", font=font_mono(11, bold=True), fill=rgba(theme["muted"]))
        gd.text((cx + cw - 66, cy + 176), f"{int(round(pct))}%", font=font_mono(14, bold=True), fill=rgba(theme["accent"]))
        draw_progress_bar(gd, cx + 20, cy + 198, cw - 40, 12, pct, theme["accent"], rgba(theme["bg_top"], 230), theme["accent2"])

        gd.text((cx + 20, cy + 224), f"CPU {agent.get('cpu_pct', 0):.0f}%   ·   {agent.get('tokens_per_sec', 0)} tok/s", font=font_mono(12), fill=rgba(theme["text"]))
        draw_sparkline(
            gd,
            (cx + 20, cy + 250, cx + cw - 20, cy + ch - 20),
            agent.get("throughput_history", [45, 55, 50, 70, 65, 80]),
            theme["accent"],
            58,
        )

    # Bottom ticker + thin gradient LED strip echo
    gd.rectangle([0, h - 36, w, h], fill=(16, 21, 29, 246))
    gd.line([(0, h - 36), (w, h - 36)], fill=(48, 62, 88, 210), width=1)
    gd.text(
        (28, h - 25),
        "SYNC: LIVE BRIDGE /api/status   ·   SCREENS: 7 ACTIVE   ·   WORKSPACE: CoderVLSI/Ai-Agents-Workspace",
        font=font_mono(12),
        fill=(148, 163, 184, 255),
    )
    gd.text((w - 220, h - 25), f"{str(status_data.get('updated_at', ''))[:19]}Z", font=font_mono(12), fill=(148, 163, 184, 255))
    gd.rectangle([0, h - 4, w // 3, h], fill=(0, 212, 255, 255))
    gd.rectangle([w // 3, h - 4, (2 * w) // 3, h], fill=(52, 229, 164, 255))
    gd.rectangle([(2 * w) // 3, h - 4, w, h], fill=(255, 185, 105, 255))
    return img


def _atomic_save_png(img: Image.Image, target: Path) -> None:
    """Save PNG atomically so readers or abrupt shutdowns never observe a truncated file."""
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        with tmp.open("wb") as fh:
            img.save(fh, format="PNG", optimize=True)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def render_all(
    status_path: Path = DEFAULT_STATUS_PATH,
    out_dir: Path = DEFAULT_OUT_DIR,
    dual_side_layout: str = "landscape",
) -> List[Path]:
    with status_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    agents = data.get("agents", {})
    for aid in ("antigravity", "codex", "claude"):
        agent = agents.get(aid)
        if not agent:
            continue
        main_img = render_main_screen(agent).convert("RGB")
        main_path = out_dir / f"{aid}_main.png"
        _atomic_save_png(main_img, main_path)
        written.append(main_path)

        # Codex side is always portrait 9:16 per docs/art_bible.md; others default to landscape 16:9
        use_landscape = (aid != "codex") and (dual_side_layout == "landscape")
        side_img = (render_side_screen_landscape(agent) if use_landscape else render_side_screen_portrait(agent)).convert("RGB")
        side_path = out_dir / f"{aid}_side.png"
        _atomic_save_png(side_img, side_path)
        written.append(side_path)

    hub_img = render_wall_hub(data).convert("RGB")
    hub_path = out_dir / "wall_hub.png"
    _atomic_save_png(hub_img, hub_path)
    written.append(hub_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Render studio monitor PNG textures from agent_status.json")
    parser.add_argument("--status", type=Path, default=DEFAULT_STATUS_PATH, help="Path to agent_status.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for screen PNGs")
    parser.add_argument(
        "--side-layout",
        choices=("portrait", "landscape"),
        default="landscape",
        help="Layout for Antigravity/Claude side screens (codex_side is always portrait 576x1024)",
    )
    args = parser.parse_args()
    paths = render_all(args.status, args.out, dual_side_layout=args.side_layout)
    for p in paths:
        print(f"wrote {p} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
