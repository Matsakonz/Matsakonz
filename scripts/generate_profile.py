#!/usr/bin/env python3
"""
Generate cinema-grade animated contribution-square SVG cards for Matsakonz's GitHub Profile README.
Choreographed to build cleanly, hold crisp & still, and rebuild smoothly.
Supports GitHub Dark Mode & Light Mode and auto-updates daily via GitHub Actions.
"""

import io
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from PIL import Image, ImageEnhance, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
USERNAME = os.environ.get("GH_USERNAME", "Matsakonz")

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "surface": "#161b22",
        "divider": "#1f242c",
        "border": "#21262d",
        "text": "#f0f6fc",
        "subtext": "#8b949e",
        "muted": "#484f58",
        "accent": "#e51d2e",
        "accent_bright": "#ff3b4a",
        # Deep cinema crimson scale (L0 = subtle empty grid, L1..L4 = vivid reds)
        "levels": ["#161b22", "#4a0a11", "#8c111d", "#d91b2c", "#ff3b4a"],
        # Waffle chart: vivid red -> deep red -> crisp white/silver contrast (like the clip)
        "lang_palette": ["#e51d2e", "#b81422", "#7a0e18", "#f0f6fc", "#c9d1d9", "#6e7681"],
        "badge_bg": "#1a0c0f",
        "badge_border": "#4a0a11",
        "ok": "#3fb950",
    },
    "light": {
        "bg": "#ffffff",
        "surface": "#f6f8fa",
        "divider": "#eaeef2",
        "border": "#d0d7de",
        "text": "#1f2328",
        "subtext": "#59636e",
        "muted": "#8c959f",
        "accent": "#d91b2c",
        "accent_bright": "#b81422",
        "levels": ["#ebedf0", "#fecdd3", "#fb7185", "#e51d2e", "#9f1224"],
        "lang_palette": ["#d91b2c", "#9f1224", "#fb7185", "#1f2328", "#59636e", "#afb8c1"],
        "badge_bg": "#fff1f2",
        "badge_border": "#fecdd3",
        "ok": "#1a7f37",
    },
}

# Bold 5x7 pixel font
PIXEL_FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    bio
    location
    avatarUrl(size: 400)
    followers { totalCount }
    following { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, orderBy: {field: UPDATED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        isPrivate
        isFork
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          isPrivate
          stargazerCount
          languages(first: 4, orderBy: {field: SIZE, direction: DESC}) {
            nodes { name color }
          }
        }
      }
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""


def fetch_github_data() -> dict:
    local_json = os.environ.get("PROFILE_JSON_PATH")
    if local_json and Path(local_json).exists():
        raw = json.loads(Path(local_json).read_text())
        return raw["data"].get("user") or raw["data"].get("viewer")

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("Missing GH_TOKEN / GITHUB_TOKEN (or PROFILE_JSON_PATH for local build)")

    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "matsakonz-profile-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def load_avatar(avatar_url: str) -> Image.Image:
    cached = ASSETS_DIR / "avatar.png"
    try:
        if avatar_url and not os.environ.get("OFFLINE_AVATAR"):
            req = urllib.request.Request(avatar_url, headers={"User-Agent": "matsakonz-profile-generator"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            ASSETS_DIR.mkdir(parents=True, exist_ok=True)
            img.save(cached)
            return img
    except Exception as e:
        print(f"Warning: could not fetch avatar ({e}), using cached fallback", file=sys.stderr)
    if cached.exists():
        return Image.open(cached).convert("RGB")
    raise FileNotFoundError("No avatar image available")


def compute_streaks(weeks: list) -> tuple[int, int, int]:
    days = []
    for w in weeks:
        for d in w["contributionDays"]:
            days.append((d["date"], d["contributionCount"]))
    days.sort(key=lambda x: x[0])

    total = sum(c for _, c in days)
    longest = 0
    run = 0
    for _, c in days:
        if c > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    current = 0
    if days:
        idx = len(days) - 1
        if days[idx][1] == 0 and idx > 0 and days[idx - 1][1] > 0:
            idx -= 1
        while idx >= 0 and days[idx][1] > 0:
            current += 1
            idx -= 1

    return total, current, longest


def compute_languages(repos: list) -> list[tuple[str, float]]:
    totals = {}
    for r in repos:
        if r.get("isFork"):
            continue
        for edge in r.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            if name in ("Jupyter Notebook", "PLpgSQL"):
                continue
            totals[name] = totals.get(name, 0) + edge["size"]
    grand = sum(totals.values()) or 1
    ordered = sorted(totals.items(), key=lambda kv: -kv[1])
    top5 = ordered[:5]
    rest = sum(v for _, v in ordered[5:])
    res = [(k, v / grand * 100.0) for k, v in top5]
    if rest > 0:
        res.append(("Other", rest / grand * 100.0))
    return res


def svg_wrap(width: int, height: int, css: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" role="img">
  <defs>
    <style>
      .mono {{ font-family: ui-monospace, 'SFMono-Regular', 'JetBrains Mono', Menlo, Monaco, Consolas, monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
{css}
    </style>
  </defs>
{body}
</svg>
"""


def generate_header(theme_name: str, avatar: Image.Image, profile: dict) -> str:
    """
    Play-once hero choreography:
      - Left: Full 30x30 SQUARE pixelated portrait emerging organically out of pure background.
      - Right: MATSAKONZ pixel letters with left-to-right red-noise scramble -> crisp lock-in,
        then subtitle fades in and everything stays 100% crisp & still.
    """
    t = THEMES[theme_name]
    W, H = 860, 266

    # 1) Full 30x30 SQUARE portrait (no rounded corner clipping)
    grid_n = 30
    sq = 6.2
    gap = 1.2
    step = sq + gap
    ox, oy = 18.0, 22.0

    gray = ImageOps.grayscale(avatar)
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(1.42)
    small = gray.resize((grid_n, grid_n), Image.Resampling.LANCZOS)
    px = small.load()

    if theme_name == "dark":
        p_shades = [None, "#3d080e", "#780f1a", "#c81929", "#ff3344"]
    else:
        p_shades = [None, "#fecdd3", "#fb7185", "#d91b2c", "#8f0e1d"]

    avatar_rects = []
    cx_mid = (grid_n - 1) / 2.0
    cy_mid = (grid_n - 1) / 2.0
    for r in range(grid_n):
        for c in range(grid_n):
            v = px[c, r]
            if v < 36:
                lvl = 0
            elif v < 88:
                lvl = 1
            elif v < 142:
                lvl = 2
            elif v < 198:
                lvl = 3
            else:
                lvl = 4
            if theme_name == "light":
                lvl = 4 - lvl
            if lvl == 0:
                continue

            x = ox + c * step
            y = oy + r * step
            nx = (c - cx_mid) / (grid_n / 2.0)
            ny = (r - cy_mid) / (grid_n / 2.0)
            dist = math.hypot(nx, ny) / 1.42
            hsh = ((c * 41 + r * 23 + c * r * 7) % 29) / 29.0
            delay = round(0.05 + dist * 0.9 + hsh * 0.85, 3)
            fill = p_shades[lvl]
            avatar_rects.append(
                f'    <rect class="p-px" x="{x:.1f}" y="{y:.1f}" width="{sq:.1f}" height="{sq:.1f}" rx="1.2" fill="{fill}" style="animation-delay:{delay}s"/>'
            )

    # 2) Pixel Art Name "MATSAKONZ" — left-to-right scramble -> lock-in (plays ONCE)
    word = "MATSAKONZ"
    p_sq = 8.4
    p_gap = 1.9
    p_step = p_sq + p_gap
    tx0 = 278.0
    ty0 = 62.0
    total_cols = len(word) * 6 - 1

    text_rects = []
    band_css = []
    n_bands = 6
    for b in range(n_bands):
        dur = round(1.15 + b * 0.28, 2)  # left locks at 1.15s, right locks at 2.55s
        band_css.append(f"""
      @keyframes nBand{b} {{
        0% {{ opacity: 0; }}
        18% {{ opacity: 0.92; }}
        42% {{ opacity: 0.22; }}
        68% {{ opacity: 0.95; }}
        88% {{ opacity: 0.65; }}
        100% {{ opacity: 0; }}
      }}
      @keyframes lBand{b} {{
        0% {{ opacity: 0; }}
        25% {{ opacity: 0.45; }}
        52% {{ opacity: 0.15; }}
        82% {{ opacity: 1; }}
        100% {{ opacity: 1; }}
      }}
      .nb{b} {{ animation: nBand{b} {dur}s ease-in-out both; }}
      .lb{b} {{ animation: lBand{b} {dur}s ease-in-out both; }}""")

    col_cursor = 0
    for ch_idx, ch in enumerate(word):
        glyph = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        cols = len(glyph[0])
        for row_idx, row_str in enumerate(glyph):
            for c_idx, bit in enumerate(row_str):
                gx = col_cursor + c_idx
                x = tx0 + gx * p_step
                y = ty0 + row_idx * p_step
                band = min(n_bands - 1, int(gx / total_cols * n_bands))
                hsh = (gx * 31 + row_idx * 47 + ch_idx * 13) % 23
                micro_delay = round(0.12 + band * 0.06 + (hsh % 7) * 0.04, 3)

                if bit == "1":
                    fill = t["levels"][4] if (row_idx <= 1 or (ch_idx + row_idx) % 3 == 0) else t["levels"][3]
                    text_rects.append(
                        f'    <rect class="lb{band}" x="{x:.1f}" y="{y:.1f}" width="{p_sq:.1f}" height="{p_sq:.1f}" rx="1.6" fill="{fill}" style="animation-delay:{micro_delay}s"/>'
                    )
                else:
                    if hsh < 13:
                        n_fill = t["levels"][1] if hsh < 5 else (t["levels"][2] if hsh < 10 else t["levels"][3])
                        text_rects.append(
                            f'    <rect class="nb{band}" x="{x:.1f}" y="{y:.1f}" width="{p_sq:.1f}" height="{p_sq:.1f}" rx="1.6" fill="{n_fill}" style="animation-delay:{micro_delay}s"/>'
                        )
        col_cursor += cols + 1

    bio = "Robotic engineering student · Robotics, IoT &amp; full-stack web"
    sub = "KMUTNB · Keep building. Keep learning."

    css = f"""
      @keyframes pBuild {{
        from {{ opacity: 0; }}
        to {{ opacity: 1; }}
      }}
      @keyframes metaFade {{
        from {{ opacity: 0; transform: translateY(6px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      .p-px {{ animation: pBuild 0.38s ease-out both; }}
      .meta {{ animation: metaFade 0.55s cubic-bezier(0.22, 1, 0.36, 1) 2.45s both; }}
{''.join(band_css)}
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <!-- Full Square 30x30 Pixelated Portrait -->
  <g>
{chr(10).join(avatar_rects)}
  </g>
  <!-- Left-to-Right Scramble -> Resolve Name -->
  <g>
{chr(10).join(text_rects)}
  </g>
  <!-- Subtitle & Status -->
  <g class="meta">
    <text class="mono" x="{tx0:.1f}" y="168" font-size="13.5" font-weight="600" fill="{t['text']}">{bio}</text>
    <text class="mono" x="{tx0:.1f}" y="191" font-size="12" fill="{t['subtext']}">{sub}</text>
    <rect x="{tx0:.1f}" y="209" width="8" height="8" rx="1.5" fill="{t['accent']}"/>
    <text class="mono" x="{tx0 + 15:.1f}" y="217" font-size="11.5" fill="{t['muted']}">@{escape(profile['login'])}  ·  built out of contribution squares</text>
  </g>
  <line x1="18" y1="{H - 1}" x2="{W - 18}" y2="{H - 1}" stroke="{t['divider']}" stroke-width="1"/>"""
    return svg_wrap(W, H, css, body)


def generate_about(theme_name: str) -> str:
    """
    Smooth play-once git log --graph:
      - Commit dots stay 100% locked on the vertical rail x-coordinate (zero horizontal drift).
      - Each rail segment smoothly draws downward from commit i to i+1.
      - Text glides in smoothly beside its fixed node.
    """
    t = THEMES[theme_name]
    W, H = 860, 232

    commits = [
        ("a9f4c12", "(HEAD -> main)", "Building full-stack web apps with TypeScript, React & modern tooling", "Today"),
        ("7e3b8d0", "", "Trained YOLOv8 + DIP model for real-time CCTV weapon detection", "2025"),
        ("5c1a9f4", "", "Built YOM smart planter — IoT sensors, embedded C/C++ & plant DB", "2025"),
        ("3d8e2b1", "", "Kyutech × KMUTNB international PBL robotics engineering project", "2024"),
        ("1b0f6e9", "", "init: Robotic Engineering student — Robotics, IoT & Web Dev", "init"),
    ]

    rails_svg = []
    nodes_svg = []
    texts_svg = []
    start_y = 66
    dy = 32
    line_x = 26

    for i, (sha, ref, msg, stamp) in enumerate(commits):
        y = start_y + i * dy
        t_node = round(0.1 + 0.24 * i, 2)
        t_text = round(t_node + 0.04, 2)
        node_fill = t["accent_bright"] if i == 0 else t["accent"]

        # Individual rail segment from this commit downward to the next commit
        if i < len(commits) - 1:
            t_seg = round(t_node + 0.1, 2)
            rails_svg.append(
                f'  <line class="seg" x1="{line_x}" y1="{y}" x2="{line_x}" y2="{y + dy}" stroke="{t["levels"][2]}" stroke-width="2" stroke-dasharray="{dy}" stroke-dashoffset="{dy}" style="animation-delay:{t_seg}s"/>'
            )

        # Fixed commit dot aligned dead-center on line_x (pure opacity + tiny crisp scale, zero X-shift)
        nodes_svg.append(
            f'  <rect class="dot" x="{line_x - 4.5}" y="{y - 4.5}" width="9" height="9" rx="2" fill="{node_fill}" style="animation-delay:{t_node}s"/>'
        )

        ref_svg = ""
        msg_x = 104
        if ref:
            ref_svg = f'<text class="mono" x="104" y="{y + 4}" font-size="12.5" font-weight="700" fill="{t["accent_bright"]}">{escape(ref)}</text>'
            msg_x = 218
        texts_svg.append(f"""  <g class="row-txt" style="animation-delay:{t_text}s">
    <text class="mono" x="44" y="{y + 4}" font-size="12.5" font-weight="600" fill="{t['accent']}">{sha}</text>
    {ref_svg}
    <text class="mono" x="{msg_x}" y="{y + 4}" font-size="12.5" fill="{t['text']}">{escape(msg)}</text>
    <text class="mono" x="{W - 20}" y="{y + 4}" text-anchor="end" font-size="11" fill="{t['muted']}">{escape(stamp)}</text>
  </g>""")

    css = f"""
      @keyframes segDraw {{
        from {{ stroke-dashoffset: {dy}; opacity: 0.4; }}
        to {{ stroke-dashoffset: 0; opacity: 1; }}
      }}
      @keyframes dotIn {{
        from {{ opacity: 0; }}
        to {{ opacity: 1; }}
      }}
      @keyframes txtIn {{
        from {{ opacity: 0; transform: translateX(-6px); }}
        to {{ opacity: 1; transform: translateX(0); }}
      }}
      .seg {{ animation: segDraw 0.28s cubic-bezier(0.22, 1, 0.36, 1) both; }}
      .dot {{ animation: dotIn 0.28s ease-out both; }}
      .row-txt {{ animation: txtIn 0.44s cubic-bezier(0.22, 1, 0.36, 1) both; }}
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <rect x="20" y="20" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="28.5" font-size="13.5" font-weight="700" fill="{t['text']}">about</text>
  <text class="mono" x="92" y="28.5" font-size="12" fill="{t['muted']}">git log --graph</text>
{chr(10).join(rails_svg)}
{chr(10).join(nodes_svg)}
{chr(10).join(texts_svg)}
  <line x1="18" y1="{H - 1}" x2="{W - 18}" y2="{H - 1}" stroke="{t['divider']}" stroke-width="1"/>"""
    return svg_wrap(W, H, css, body)


def stack_icon_svg(key: str, cx: float, cy: float, theme_name: str) -> str:
    """Clean borderless vector brand icons matching the floating icon aesthetic in the clip."""
    white = "#f0f6fc" if theme_name == "dark" else "#1f2328"
    inv = "#0d1117" if theme_name == "dark" else "#ffffff"
    if key == "ts":
        return (
            f'<rect x="{cx-16}" y="{cy-16}" width="32" height="32" rx="5" fill="#3178c6"/>'
            f'<text class="sans" x="{cx+2}" y="{cy+10}" text-anchor="middle" font-size="16" font-weight="800" fill="#ffffff">TS</text>'
        )
    if key == "js":
        return (
            f'<rect x="{cx-16}" y="{cy-16}" width="32" height="32" rx="5" fill="#f7df1e"/>'
            f'<text class="sans" x="{cx+3}" y="{cy+10}" text-anchor="middle" font-size="16" font-weight="800" fill="#111111">JS</text>'
        )
    if key == "py":
        return (
            f'<path d="M{cx-2},{cy-15} h8 a6,6 0 0 1 6,6 v6 h-14 v-2 h8 v-2 h-11 a5,5 0 0 1 -5,-5 v-1 a6,6 0 0 1 6,-6 z" fill="#3776ab"/>'
            f'<path d="M{cx+2},{cy+15} h-8 a6,6 0 0 1 -6,-6 v-6 h14 v2 h-8 v2 h11 a5,5 0 0 1 5,5 v1 a6,6 0 0 1 -6,6 z" fill="#ffd343"/>'
            f'<circle cx="{cx-3}" cy="{cy-10}" r="1.6" fill="#ffffff"/>'
            f'<circle cx="{cx+3}" cy="{cy+10}" r="1.6" fill="#ffffff"/>'
        )
    if key == "c":
        return (
            f'<polygon points="{cx},{cy-17} {cx+15},{cy-8.5} {cx+15},{cy+8.5} {cx},{cy+17} {cx-15},{cy+8.5} {cx-15},{cy-8.5}" fill="#5c6bc0"/>'
            f'<text class="sans" x="{cx}" y="{cy+6}" text-anchor="middle" font-size="18" font-weight="800" fill="#ffffff">C</text>'
        )
    if key == "cpp":
        return (
            f'<polygon points="{cx},{cy-17} {cx+15},{cy-8.5} {cx+15},{cy+8.5} {cx},{cy+17} {cx-15},{cy+8.5} {cx-15},{cy-8.5}" fill="#00599c"/>'
            f'<text class="sans" x="{cx}" y="{cy+5}" text-anchor="middle" font-size="13" font-weight="800" fill="#ffffff">C++</text>'
        )
    if key == "html":
        return (
            f'<polygon points="{cx-14},{cy-15} {cx+14},{cy-15} {cx+11},{cy+12} {cx},{cy+16} {cx-11},{cy+12}" fill="#e34f26"/>'
            f'<text class="sans" x="{cx}" y="{cy+6}" text-anchor="middle" font-size="15" font-weight="800" fill="#ffffff">5</text>'
        )
    if key == "react":
        return (
            f'<g stroke="#61dafb" stroke-width="1.8" fill="none">'
            f'<ellipse cx="{cx}" cy="{cy}" rx="15" ry="6"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="15" ry="6" transform="rotate(60 {cx} {cy})"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="15" ry="6" transform="rotate(120 {cx} {cy})"/>'
            f'</g><circle cx="{cx}" cy="{cy}" r="3" fill="#61dafb"/>'
        )
    if key == "next":
        return (
            f'<circle cx="{cx}" cy="{cy}" r="16" fill="{white}"/>'
            f'<text class="sans" x="{cx}" y="{cy+6}" text-anchor="middle" font-size="17" font-weight="800" fill="{inv}">N</text>'
        )
    if key == "node":
        return (
            f'<polygon points="{cx},{cy-17} {cx+15},{cy-8.5} {cx+15},{cy+8.5} {cx},{cy+17} {cx-15},{cy+8.5} {cx-15},{cy-8.5}" fill="#5fa04e"/>'
            f'<text class="sans" x="{cx}" y="{cy+5}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#ffffff">JS</text>'
        )
    if key == "cv":
        return (
            f'<circle cx="{cx}" cy="{cy-7}" r="6.2" fill="none" stroke="#e51d2e" stroke-width="3.6"/>'
            f'<circle cx="{cx-7.5}" cy="{cy+6}" r="6.2" fill="none" stroke="#3fb950" stroke-width="3.6"/>'
            f'<circle cx="{cx+7.5}" cy="{cy+6}" r="6.2" fill="none" stroke="#3b82f6" stroke-width="3.6"/>'
        )
    if key == "yolo":
        return (
            f'<rect x="{cx-15}" y="{cy-15}" width="30" height="30" rx="6" fill="none" stroke="#ff3b4a" stroke-width="2"/>'
            f'<circle cx="{cx}" cy="{cy}" r="6.5" fill="none" stroke="#ff3b4a" stroke-width="2"/>'
            f'<line x1="{cx}" y1="{cy-11}" x2="{cx}" y2="{cy-4}" stroke="#ff3b4a" stroke-width="2"/>'
            f'<line x1="{cx}" y1="{cy+4}" x2="{cx}" y2="{cy+11}" stroke="#ff3b4a" stroke-width="2"/>'
            f'<line x1="{cx-11}" y1="{cy}" x2="{cx-4}" y2="{cy}" stroke="#ff3b4a" stroke-width="2"/>'
            f'<line x1="{cx+4}" y1="{cy}" x2="{cx+11}" y2="{cy}" stroke="#ff3b4a" stroke-width="2"/>'
        )
    # robotics / iot microchip
    return (
        f'<rect x="{cx-10}" y="{cy-10}" width="20" height="20" rx="3" fill="#e51d2e"/>'
        f'<rect x="{cx-5}" y="{cy-5}" width="10" height="10" rx="1.5" fill="{inv}"/>'
        f'<g stroke="#ff6b78" stroke-width="2">'
        f'<line x1="{cx-5}" y1="{cy-15}" x2="{cx-5}" y2="{cy-10}"/>'
        f'<line x1="{cx+5}" y1="{cy-15}" x2="{cx+5}" y2="{cy-10}"/>'
        f'<line x1="{cx-5}" y1="{cy+10}" x2="{cx-5}" y2="{cy+15}"/>'
        f'<line x1="{cx+5}" y1="{cy+10}" x2="{cx+5}" y2="{cy+15}"/>'
        f'<line x1="{cx-15}" y1="{cy-5}" x2="{cx-10}" y2="{cy-5}"/>'
        f'<line x1="{cx-15}" y1="{cy+5}" x2="{cx-10}" y2="{cy+5}"/>'
        f'<line x1="{cx+10}" y1="{cy-5}" x2="{cx+15}" y2="{cy-5}"/>'
        f'<line x1="{cx+10}" y1="{cy+5}" x2="{cx+15}" y2="{cy+5}"/>'
        f'</g>'
    )


def generate_stack(theme_name: str) -> str:
    """
    Borderless floating vector tech icons popping in sequentially (matching clip f_19..f_22).
    """
    t = THEMES[theme_name]
    W, H = 860, 206
    CYCLE = 14.0

    items = [
        ("ts", "TypeScript"),
        ("js", "JavaScript"),
        ("py", "Python"),
        ("c", "C"),
        ("cpp", "C++"),
        ("html", "HTML / CSS"),
        ("react", "React"),
        ("next", "Next.js"),
        ("node", "Node.js"),
        ("cv", "OpenCV"),
        ("yolo", "YOLOv8"),
        ("iot", "Robotics"),
    ]

    tiles = []
    cols = 6
    col_w = (W - 40) / cols
    row_h = 74
    oy = 72

    for idx, (key, label) in enumerate(items):
        r = idx // cols
        c = idx % cols
        cx = 20 + c * col_w + col_w / 2.0
        cy = oy + r * row_h
        delay = round(0.09 * idx, 2)
        icon = stack_icon_svg(key, cx, cy, theme_name)
        tiles.append(f"""  <g class="tile" style="animation-delay:{delay}s">
    {icon}
    <text class="mono" x="{cx:.1f}" y="{cy + 31:.1f}" text-anchor="middle" font-size="11" fill="{t['subtext']}">{escape(label)}</text>
  </g>""")

    css = """
      @keyframes tilePop {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
      }
      .tile { animation: tilePop 0.44s cubic-bezier(0.22, 1, 0.36, 1) both; }
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <rect x="20" y="20" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="28.5" font-size="13.5" font-weight="700" fill="{t['text']}">stack</text>
  <text class="mono" x="92" y="28.5" font-size="12" fill="{t['muted']}">ls ~/stack | wc -l  {len(items)}</text>
{chr(10).join(tiles)}
  <line x1="18" y1="{H - 1}" x2="{W - 18}" y2="{H - 1}" stroke="{t['divider']}" stroke-width="1"/>"""
    return svg_wrap(W, H, css, body)


def generate_stats_and_languages(theme_name: str, profile: dict, langs: list[tuple[str, float]]) -> str:
    """
    Matches clip f_24..f_27:
      - Left (stats): Horizontal crimson brick slices DROP DOWN from above like Tetris blocks
        and stack cleanly bottom-to-top, with numbers popping in when each column lands!
      - Right (languages): 10x10 waffle chart fills ROW-BY-ROW from top to bottom with vivid red
        + crisp white/silver contrast, synced with legend items on the right!
    """
    t = THEMES[theme_name]
    W, H = 860, 246
    CYCLE = 14.0

    cc = profile["contributionsCollection"]
    commits = cc["totalCommitContributions"] + cc.get("restrictedContributionsCount", 0)
    prs = profile["pullRequests"]["totalCount"]
    issues = profile["issues"]["totalCount"]
    stars = sum(r.get("stargazerCount", 0) for r in profile["repositories"]["nodes"])
    repos = profile["repositories"]["totalCount"]

    metrics = [
        ("commits", commits),
        ("repos", repos),
        ("stars", stars),
        ("PRs", prs),
        ("issues", issues),
    ]
    max_val = max((v for _, v in metrics), default=1) or 1

    # Left: 5 Tetris-dropping brick columns (each slice is 44px wide x 10px tall)
    bars_svg = []
    col_spacing = 82
    base_x = 32
    base_y = 204
    slice_w = 46
    slice_h = 10
    slice_gap = 3.5
    slice_step = slice_h + slice_gap
    max_rows = 9

    for m_idx, (label, val) in enumerate(metrics):
        cx = base_x + m_idx * col_spacing
        if val == 0:
            filled_rows = 0
        else:
            filled_rows = max(1, min(max_rows, int(round(math.sqrt(val / max_val) * max_rows))))

        # Stack slices bottom-to-top, each dropping from above (plays ONCE)
        for r in range(filled_rows):
            y = base_y - (r + 1) * slice_step
            frac = r / max(1, filled_rows - 1)
            fill = t["levels"][4] if frac > 0.72 else (t["levels"][3] if frac > 0.35 else t["levels"][2])
            delay = round(0.14 * m_idx + 0.095 * r, 3)
            bars_svg.append(
                f'    <rect class="drop" x="{cx}" y="{y:.1f}" width="{slice_w}" height="{slice_h}" rx="2" fill="{fill}" style="animation-delay:{delay}s"/>'
            )

        if filled_rows == 0:
            bars_svg.append(
                f'    <rect x="{cx}" y="{base_y - 4}" width="{slice_w}" height="3" rx="1.5" fill="{t["levels"][0]}"/>'
            )

        val_y = base_y - max(filled_rows, 1) * slice_step - 8
        center_x = cx + slice_w / 2.0
        val_delay = round(0.14 * m_idx + 0.095 * max(filled_rows, 1) + 0.38, 3)
        bars_svg.append(
            f'    <text class="mono num" x="{center_x:.1f}" y="{val_y:.1f}" text-anchor="middle" font-size="13.5" font-weight="700" fill="{t["text"]}" style="animation-delay:{val_delay}s">{val:,}</text>'
        )
        bars_svg.append(
            f'    <text class="mono" x="{center_x:.1f}" y="224" text-anchor="middle" font-size="10.5" fill="{t["subtext"]}">{label}</text>'
        )

    # Right: 10x10 Waffle Chart filling row-by-row from top to bottom
    rx0 = 476
    counts = []
    assigned = 0
    for idx, (name, pct) in enumerate(langs):
        n = max(1, int(round(pct))) if pct >= 0.5 else 0
        counts.append((name, pct, n, t["lang_palette"][idx % len(t["lang_palette"])]))
        assigned += n
    if counts:
        diff = 100 - assigned
        name, pct, n, col = counts[0]
        counts[0] = (name, pct, max(1, n + diff), col)

    flat_colors = []
    lang_start_row = []
    cursor = 0
    for _, _, n, col in counts:
        lang_start_row.append(cursor // 10)
        flat_colors.extend([col] * n)
        cursor += n
    flat_colors = (flat_colors + [t["levels"][0]] * 100)[:100]

    wx0 = rx0 + 16
    wy0 = 54
    w_sq = 13.5
    w_gap = 2.5
    w_step = w_sq + w_gap
    waffle_cells = []
    for i in range(100):
        r = i // 10
        c = i % 10
        x = wx0 + c * w_step
        y = wy0 + r * w_step
        delay = round(0.14 * r + 0.018 * c, 3)
        waffle_cells.append(
            f'    <rect class="w-px" x="{x:.1f}" y="{y:.1f}" width="{w_sq}" height="{w_sq}" rx="2" fill="{flat_colors[i]}" style="animation-delay:{delay}s"/>'
        )

    lx0 = wx0 + 10 * w_step + 18
    legend_svg = []
    for idx, (name, pct, _, col) in enumerate(counts):
        ly = wy0 + 13 + idx * 26
        short_name = name[:11]
        l_delay = round(0.14 * lang_start_row[idx] + 0.12, 2)
        legend_svg.append(f"""  <g class="num" style="animation-delay:{l_delay}s">
    <rect x="{lx0:.1f}" y="{ly - 9}" width="9" height="9" rx="1.8" fill="{col}"/>
    <text class="mono" x="{lx0 + 15:.1f}" y="{ly}" font-size="11.5" font-weight="600" fill="{t['text']}">{escape(short_name)}</text>
    <text class="mono" x="{W - 20}" y="{ly}" text-anchor="end" font-size="11" fill="{t['subtext']}">{pct:.1f}%</text>
  </g>""")

    css = """
      @keyframes tetrisDrop {
        0% { opacity: 0; transform: translateY(-44px); }
        25% { opacity: 1; }
        100% { opacity: 1; transform: translateY(0); }
      }
      @keyframes numPop {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
      }
      @keyframes wFill {
        from { opacity: 0; }
        to { opacity: 1; }
      }
      .drop { animation: tetrisDrop 0.46s cubic-bezier(0.22, 1, 0.36, 1) both; }
      .num { animation: numPop 0.36s cubic-bezier(0.22, 1, 0.36, 1) both; }
      .w-px { animation: wFill 0.24s ease-out both; }
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <!-- Left: Stats -->
  <rect x="20" y="20" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="28.5" font-size="13.5" font-weight="700" fill="{t['text']}">stats</text>
  <g>
{chr(10).join(bars_svg)}
  </g>
  <!-- Right: Languages -->
  <rect x="{rx0 + 16}" y="20" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="{rx0 + 33}" y="28.5" font-size="13.5" font-weight="700" fill="{t['text']}">languages</text>
  <g>
{chr(10).join(waffle_cells)}
  </g>
  <g>
{chr(10).join(legend_svg)}
  </g>
  <line x1="18" y1="{H - 1}" x2="{W - 18}" y2="{H - 1}" stroke="{t['divider']}" stroke-width="1"/>"""
    return svg_wrap(W, H, css, body)


def generate_streak(theme_name: str, profile: dict) -> str:
    """
    Matches clip f_25..f_31:
      - Radial shockwave build exploding outward from the center of the 50-week calendar!
      - Empty squares briefly illuminate red as the shockwave passes, then settle cleanly;
        real contribution squares lock into vivid glowing red!
      - Smooth glowing crimson highlight pulse in the center ring + crisp KPI stats on the right.
    """
    t = THEMES[theme_name]
    W, H = 860, 198
    CYCLE = 14.0

    weeks = profile["contributionsCollection"]["contributionCalendar"]["weeks"]
    total, current, longest = compute_streaks(weeks)

    recent_weeks = weeks[-50:]
    n_w = len(recent_weeks)
    gx0 = 46.0
    gy0 = 62.0
    sq = 9.5
    gap = 2.4
    step = sq + gap

    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }

    cells = []
    month_labels = []
    seen_months = set()
    months_short = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    mid_w = (n_w - 1) / 2.0
    mid_d = 3.0

    for w_idx, week in enumerate(recent_weeks):
        days = week["contributionDays"]
        if days:
            dt = datetime.strptime(days[0]["date"], "%Y-%m-%d")
            m_key = (dt.year, dt.month)
            if m_key not in seen_months and w_idx < n_w - 1:
                seen_months.add(m_key)
                mx = gx0 + w_idx * step
                month_labels.append(
                    f'  <text class="mono" x="{mx:.1f}" y="52" font-size="9.5" fill="{t["muted"]}">{months_short[dt.month - 1]}</text>'
                )
        for d_idx, day in enumerate(days):
            lvl = level_map.get(day["contributionLevel"], 0)
            x = gx0 + w_idx * step
            y = gy0 + d_idx * step
            dist = math.hypot((w_idx - mid_w) / mid_w, (d_idx - mid_d) / 3.5) / 1.41
            delay = round(0.06 + dist * 1.45, 3)

            cells.append(
                f'    <rect class="c-base" x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{t["levels"][0]}" style="animation-delay:{delay}s"/>'
            )
            wave_col = t["levels"][3] if dist < 0.25 else (t["levels"][2] if dist < 0.6 else t["levels"][1])
            cells.append(
                f'    <rect class="c-shock" x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{wave_col}" style="animation-delay:{delay}s"/>'
            )
            if lvl > 0:
                cells.append(
                    f'    <rect class="c-real" x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{t["levels"][lvl]}" style="animation-delay:{delay}s"/>'
                )

    day_svg = [
        f'  <text class="mono" x="18" y="{gy0 + d * step + 8:.1f}" font-size="9.5" fill="{t["muted"]}">{lbl}</text>'
        for d, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]
    ]

    sx = 678
    stats_col = f"""  <g class="kpis">
    <text class="mono" x="{sx}" y="78" font-size="22" font-weight="800" fill="{t['accent_bright']}">{total:,}</text>
    <text class="mono" x="{sx}" y="94" font-size="10.5" fill="{t['subtext']}">contributions this year</text>

    <text class="mono" x="{sx}" y="124" font-size="17" font-weight="700" fill="{t['text']}">{current} days</text>
    <text class="mono" x="{sx}" y="139" font-size="10.5" fill="{t['subtext']}">current streak</text>

    <text class="mono" x="{sx}" y="166" font-size="17" font-weight="700" fill="{t['text']}">{longest} days</text>
    <text class="mono" x="{sx}" y="181" font-size="10.5" fill="{t['subtext']}">longest streak</text>
  </g>"""

    css = """
      @keyframes baseAppear {
        from { opacity: 0; }
        to { opacity: 1; }
      }
      @keyframes shockWave {
        0% { opacity: 0; }
        28% { opacity: 0.9; }
        100% { opacity: 0; }
      }
      @keyframes realHold {
        from { opacity: 0; }
        to { opacity: 1; }
      }
      @keyframes kpiIn {
        from { opacity: 0; transform: translateX(8px); }
        to { opacity: 1; transform: translateX(0); }
      }
      .c-base { animation: baseAppear 0.28s ease-out both; }
      .c-shock { animation: shockWave 0.68s ease-out both; }
      .c-real { animation: realHold 0.35s ease-out both; }
      .kpis { animation: kpiIn 0.5s cubic-bezier(0.22, 1, 0.36, 1) 0.9s both; }
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <rect x="20" y="20" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="28.5" font-size="13.5" font-weight="700" fill="{t['text']}">streak</text>
{chr(10).join(month_labels)}
{chr(10).join(day_svg)}
  <g>
{chr(10).join(cells)}
  </g>
{stats_col}
  <line x1="18" y1="{H - 1}" x2="{W - 18}" y2="{H - 1}" stroke="{t['divider']}" stroke-width="1"/>"""
    return svg_wrap(W, H, css, body)


def generate_projects_header(theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 860, 42
    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <rect x="20" y="18" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="26.5" font-size="13.5" font-weight="700" fill="{t['text']}">projects</text>
  <text class="mono" x="116" y="26.5" font-size="12" fill="{t['muted']}">gh repo list --pinned</text>"""
    return svg_wrap(W, H, "", body)


def wrap_text(text: str, max_chars: int = 48, max_lines: int = 2) -> list[str]:
    if not text:
        return ["Pinned repository on GitHub."]
    words = text.split()
    lines = []
    cur = ""
    truncated = False
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
            cur = f"{cur} {w}" if cur else w
        else:
            if len(lines) == max_lines - 1:
                truncated = True
                break
            lines.append(cur)
            cur = w
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if truncated and lines:
        lines[-1] = lines[-1][: max_chars - 1].rstrip(" .,-") + "…"
    return lines


def generate_project_card(theme_name: str, repo: dict, idx: int) -> str:
    t = THEMES[theme_name]
    W, H = 424, 126
    CYCLE = 14.0

    name = repo["name"]
    desc = repo.get("description") or {
        "Dobot_1stYproject": "1st-year robotics engineering project controlling a Dobot robotic arm with Python.",
        "Re_Comunity": "Full-stack TypeScript community web application.",
    }.get(name, "Open-source project by Matsakonz.")
    desc_lines = wrap_text(desc, max_chars=48, max_lines=2)
    langs = [l["name"] for l in repo.get("languages", {}).get("nodes", [])[:3]]
    stars = repo.get("stargazerCount", 0)
    vis = "Private" if repo.get("isPrivate") else "Public"

    lang_tags = []
    lx = 20
    for l_idx, lname in enumerate(langs):
        dot_color = t["levels"][4] if l_idx == 0 else t["levels"][3 - min(l_idx, 2)]
        lang_tags.append(
            f'  <rect x="{lx}" y="96" width="8" height="8" rx="1.8" fill="{dot_color}"/>'
            f'<text class="mono" x="{lx + 13}" y="104" font-size="11" fill="{t["subtext"]}">{escape(lname)}</text>'
        )
        lx += 26 + len(lname) * 6.8

    star_svg = (
        f'<text class="mono" x="{W - 20}" y="104" text-anchor="end" font-size="11" fill="{t["muted"]}">★ {stars}</text>'
        if stars > 0
        else ""
    )

    desc_svg = "\n".join(
        f'  <text class="sans" x="20" y="{58 + i * 18}" font-size="12.5" fill="{t["subtext"]}">{escape(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    delay = round(0.16 * idx, 2)
    css = """
      @keyframes cardBuild {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
      }
      .card { animation: cardBuild 0.45s cubic-bezier(0.22, 1, 0.36, 1) both; }
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <g class="card" style="animation-delay:{delay}s">
    <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="8" fill="{t['bg']}" stroke="{t['divider']}"/>
    <rect x="20" y="19" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
    <text class="mono" x="37" y="28" font-size="13.5" font-weight="700" fill="{t['accent_bright']}">{escape(name[:28])}</text>
    <rect x="{W - 68}" y="14" width="50" height="19" rx="9.5" fill="{t['badge_bg']}" stroke="{t['badge_border']}"/>
    <text class="mono" x="{W - 43}" y="27" text-anchor="middle" font-size="10" fill="{t['subtext']}">{vis}</text>
{desc_svg}
{chr(10).join(lang_tags)}
    {star_svg}
  </g>"""
    return svg_wrap(W, H, css, body)


def generate_footer(theme_name: str, profile: dict) -> str:
    """
    Matches clip f_33..f_34:
      @Matsakonz main
      Writing objects: 100% (N/N), done.
      [■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■] Everything up-to-date
    """
    t = THEMES[theme_name]
    W, H = 860, 86
    CYCLE = 14.0

    total = profile["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    n_sq = 56
    sq = 9.0
    gap = 2.4
    step = sq + gap
    bx0 = 20.0
    by = 56.0

    bar_rects = []
    for i in range(n_sq):
        x = bx0 + i * step
        delay = round(0.12 + i * 0.032, 3)
        fill = t["levels"][4] if i >= n_sq - 4 else (t["levels"][3] if i >= n_sq // 3 else t["levels"][2])
        bar_rects.append(
            f'    <rect x="{x:.1f}" y="{by}" width="{sq}" height="{sq}" rx="1.8" fill="{t["levels"][0]}"/>'
        )
        bar_rects.append(
            f'    <rect class="pb" x="{x:.1f}" y="{by}" width="{sq}" height="{sq}" rx="1.8" fill="{fill}" style="animation-delay:{delay}s"/>'
        )

    done_x = bx0 + n_sq * step + 12

    css = """
      @keyframes pbFill {
        from { opacity: 0; }
        to { opacity: 1; }
      }
      @keyframes doneShow {
        from { opacity: 0; transform: translateX(-4px); }
        to { opacity: 1; transform: translateX(0); }
      }
      .pb { animation: pbFill 0.16s ease-out both; }
      .done { animation: doneShow 0.4s ease-out 1.95s both; }
    """

    body = f"""  <rect width="{W}" height="{H}" fill="{t['bg']}"/>
  <line x1="18" y1="1" x2="{W - 18}" y2="1" stroke="{t['divider']}" stroke-width="1"/>
  <rect x="20" y="18" width="9" height="9" rx="1.8" fill="{t['accent']}"/>
  <text class="mono" x="37" y="26.5" font-size="12.5" font-weight="700" fill="{t['text']}">@{escape(profile['login'])}</text>
  <text class="mono" x="126" y="26.5" font-size="12" fill="{t['accent_bright']}">main</text>
  <text class="mono" x="20" y="45" font-size="11.5" fill="{t['subtext']}">Writing objects: 100% ({total}/{total}), done.</text>
  <g>
{chr(10).join(bar_rects)}
  </g>
  <text class="mono done" x="{done_x:.1f}" y="{by + 8.5}" font-size="11" fill="{t['muted']}">Everything up-to-date</text>"""
    return svg_wrap(W, H, css, body)


def picture_block(base_name: str, alt: str, width: str = "100%") -> str:
    return (
        f'<picture>'
        f'<source media="(prefers-color-scheme: dark)" srcset="./assets/{base_name}-dark.svg" />'
        f'<source media="(prefers-color-scheme: light)" srcset="./assets/{base_name}-light.svg" />'
        f'<img src="./assets/{base_name}-dark.svg" alt="{escape(alt)}" width="{width}" />'
        f'</picture>'
    )


def generate_readme(pinned: list[dict]) -> str:
    cards = pinned[:4]
    project_rows = []
    for i in range(0, len(cards), 2):
        pair = cards[i : i + 2]
        links = []
        for j, repo in enumerate(pair):
            idx = i + j
            links.append(
                f'<a href="{repo["url"]}">{picture_block(f"project-{idx}", repo["name"], width="49%")}</a>'
            )
        project_rows.append(f'<p align="center">\n  ' + "\n  ".join(links) + "\n</p>")

    projects_md = "\n".join(project_rows)

    return f"""<p align="center">
  {picture_block("header", "MATSAKONZ Header")}
</p>

<p align="center">
  {picture_block("about", "About git log")}
</p>

<p align="center">
  {picture_block("stack", "Tech Stack")}
</p>

<p align="center">
  {picture_block("stats", "GitHub Stats and Languages")}
</p>

<p align="center">
  {picture_block("streak", "Contribution Streak")}
</p>

<p align="center">
  {picture_block("projects-header", "Pinned Projects")}
</p>

{projects_md}

<p align="center">
  <a href="https://github.com/{USERNAME}">{picture_block("footer", "Footer")}</a>
</p>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    profile = fetch_github_data()
    avatar = load_avatar(profile.get("avatarUrl", ""))
    langs = compute_languages(profile["repositories"]["nodes"])
    pinned = profile.get("pinnedItems", {}).get("nodes", [])
    if not pinned:
        pinned = [r for r in profile["repositories"]["nodes"] if not r.get("isPrivate")][:4]

    for theme_name in ("dark", "light"):
        (ASSETS_DIR / f"header-{theme_name}.svg").write_text(
            generate_header(theme_name, avatar, profile), encoding="utf-8"
        )
        (ASSETS_DIR / f"about-{theme_name}.svg").write_text(
            generate_about(theme_name), encoding="utf-8"
        )
        (ASSETS_DIR / f"stack-{theme_name}.svg").write_text(
            generate_stack(theme_name), encoding="utf-8"
        )
        (ASSETS_DIR / f"stats-{theme_name}.svg").write_text(
            generate_stats_and_languages(theme_name, profile, langs), encoding="utf-8"
        )
        (ASSETS_DIR / f"streak-{theme_name}.svg").write_text(
            generate_streak(theme_name, profile), encoding="utf-8"
        )
        (ASSETS_DIR / f"projects-header-{theme_name}.svg").write_text(
            generate_projects_header(theme_name), encoding="utf-8"
        )
        for idx, repo in enumerate(pinned[:4]):
            (ASSETS_DIR / f"project-{idx}-{theme_name}.svg").write_text(
                generate_project_card(theme_name, repo, idx), encoding="utf-8"
            )
        (ASSETS_DIR / f"footer-{theme_name}.svg").write_text(
            generate_footer(theme_name, profile), encoding="utf-8"
        )

    (REPO_ROOT / "README.md").write_text(generate_readme(pinned), encoding="utf-8")
    print(f"Generated dark + light SVGs and README.md for @{profile['login']} in {REPO_ROOT}")


if __name__ == "__main__":
    main()
