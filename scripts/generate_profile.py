#!/usr/bin/env python3
"""
Generate animated contribution-square SVG cards for Matsakonz's GitHub Profile README.
Supports both GitHub Dark Mode and Light Mode, and auto-updates via GitHub Actions.
"""

import io
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from PIL import Image, ImageEnhance, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
USERNAME = os.environ.get("GH_USERNAME", "Matsakonz")

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card_bg": "#0d1117",
        "card_inner": "#161b22",
        "border": "#21262d",
        "text": "#f0f6fc",
        "subtext": "#8b949e",
        "muted": "#484f58",
        "accent": "#e11d48",
        "accent_bright": "#fb7185",
        "levels": ["#161b22", "#4c0519", "#881337", "#e11d48", "#fb7185"],
        "lang_palette": ["#fb7185", "#e11d48", "#9f1239", "#6b1029", "#484f58", "#2d333b"],
        "badge_bg": "#1f1218",
        "badge_border": "#4c0519",
    },
    "light": {
        "bg": "#ffffff",
        "card_bg": "#ffffff",
        "card_inner": "#f6f8fa",
        "border": "#d0d7de",
        "text": "#1f2328",
        "subtext": "#59636e",
        "muted": "#8c959f",
        "accent": "#e11d48",
        "accent_bright": "#be123c",
        "levels": ["#ebedf0", "#fecdd3", "#fda4af", "#e11d48", "#9f1239"],
        "lang_palette": ["#be123c", "#e11d48", "#fb7185", "#fda4af", "#8c959f", "#d0d7de"],
        "badge_bg": "#fff1f2",
        "badge_border": "#fecdd3",
    },
}

# Crisp 5x7 bitmap font for pixel banner text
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

    # Current streak: walk backwards from latest day (allow today to be 0 if yesterday > 0)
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
    t = THEMES[theme_name]
    W, H = 860, 260

    # 1) Pixelate avatar into 24x24 contribution squares with high-contrast enhancement
    grid_n = 24
    sq = 7.6
    gap = 1.6
    step = sq + gap
    ox, oy = 22.0, 20.0

    gray = ImageOps.grayscale(avatar)
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(1.35)
    small = gray.resize((grid_n, grid_n), Image.Resampling.LANCZOS)
    px = small.load()

    # Quantize luminance into 5 contribution levels (dark eyes = L0, bright fur = L3/L4)
    avatar_rects = []
    for r in range(grid_n):
        for c in range(grid_n):
            v = px[c, r]
            if v < 38:
                lvl = 0
            elif v < 90:
                lvl = 1
            elif v < 145:
                lvl = 2
            elif v < 200:
                lvl = 3
            else:
                lvl = 4
            # In light mode, darker pixels should be deeper crimson (not inverted negative)
            if theme_name == "light":
                lvl = 4 - lvl
            # Soft rounded vignette corners on the 24x24 portrait
            dx = (c - (grid_n - 1) / 2.0) / (grid_n / 2.0)
            dy = (r - (grid_n - 1) / 2.0) / (grid_n / 2.0)
            if abs(dx) > 0.92 and abs(dy) > 0.92:
                continue
            x = ox + c * step
            y = oy + r * step
            # Deterministic organic scatter-to-portrait build delay (0.0s .. 2.1s)
            pseudo = ((c * 37 + r * 17 + c * r * 3) % 19) / 19.0
            delay = round(0.05 + (r / grid_n) * 1.15 + pseudo * 0.85, 3)
            fill = t["levels"][lvl]
            # Base empty cell underneath so dark grid stays intact while building
            avatar_rects.append(
                f'    <rect x="{x:.1f}" y="{y:.1f}" width="{sq:.1f}" height="{sq:.1f}" rx="1.6" fill="{t["levels"][0]}" opacity="0.55"/>'
            )
            if lvl > 0:
                avatar_rects.append(
                    f'    <rect class="px-build" x="{x:.1f}" y="{y:.1f}" width="{sq:.1f}" height="{sq:.1f}" rx="1.6" fill="{fill}" style="animation-delay:{delay}s"/>'
                )

    # 2) Pixel text "MATSAKONZ" on the right — scatters random red noise, then resolves into clean letters!
    word = "MATSAKONZ"
    p_sq = 8.4
    p_gap = 1.8
    p_step = p_sq + p_gap
    tx0 = 282.0
    ty0 = 56.0
    text_rects = []
    col_cursor = 0
    for ch_idx, ch in enumerate(word):
        glyph = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        cols = len(glyph[0])
        for row_idx, row_str in enumerate(glyph):
            for c_idx, bit in enumerate(row_str):
                gx = col_cursor + c_idx
                x = tx0 + gx * p_step
                y = ty0 + row_idx * p_step
                # Always draw base empty contribution square
                text_rects.append(
                    f'    <rect x="{x:.1f}" y="{y:.1f}" width="{p_sq:.1f}" height="{p_sq:.1f}" rx="1.8" fill="{t["levels"][0]}" opacity="0.5"/>'
                )
                hsh = (gx * 29 + row_idx * 43 + ch_idx * 11) % 23
                if bit == "1":
                    fill = t["levels"][4] if (row_idx <= 1 or (ch_idx + row_idx) % 4 == 0) else t["levels"][3]
                    # Letters lock in smoothly left-to-right with slight organic scatter (0.45s .. 2.0s)
                    delay = round(0.45 + (gx / 53.0) * 1.15 + (hsh / 23.0) * 0.45, 3)
                    text_rects.append(
                        f'    <rect class="px-build" x="{x:.1f}" y="{y:.1f}" width="{p_sq:.1f}" height="{p_sq:.1f}" rx="1.8" fill="{fill}" style="animation-delay:{delay}s"/>'
                    )
                else:
                    # ~45% of background cells briefly flash red during the scramble/build phase, then disappear cleanly
                    if hsh < 10:
                        noise_fill = t["levels"][2] if hsh < 6 else t["levels"][3]
                        n_delay = round((hsh / 10.0) * 0.95 + (gx % 5) * 0.07, 3)
                        text_rects.append(
                            f'    <rect class="px-noise" x="{x:.1f}" y="{y:.1f}" width="{p_sq:.1f}" height="{p_sq:.1f}" rx="1.8" fill="{noise_fill}" style="animation-delay:{n_delay}s"/>'
                        )
        col_cursor += cols + 1

    # Subtitle & metadata
    bio = "Robotic engineering student · Robotics, IoT &amp; full-stack web"
    sub = "KMUTNB · Keep building. Keep learning."

    # 12s cycle: builds cleanly (0-18%), stays 100% solid & clean (18-86%), clears (86-94%), repeats
    css = f"""
      @keyframes buildHold {{
        0% {{ opacity: 0; }}
        4% {{ opacity: 1; }}
        80% {{ opacity: 1; }}
        88% {{ opacity: 0; }}
        100% {{ opacity: 0; }}
      }}
      @keyframes noiseFlash {{
        0% {{ opacity: 0; }}
        3% {{ opacity: 0.92; }}
        11% {{ opacity: 0.92; }}
        16% {{ opacity: 0; }}
        100% {{ opacity: 0; }}
      }}
      @keyframes metaHold {{
        0%, 10% {{ opacity: 0; }}
        18%, 84% {{ opacity: 1; }}
        92%, 100% {{ opacity: 0; }}
      }}
      .px-build {{ opacity: 0; animation: buildHold 12s ease-in-out infinite; }}
      .px-noise {{ opacity: 0; animation: noiseFlash 12s ease-in-out infinite; }}
      .meta {{ animation: metaHold 12s ease-in-out infinite; }}
    """

    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <!-- Pixelated Avatar Grid -->
  <g>
{chr(10).join(avatar_rects)}
  </g>
  <!-- Pixel Art Name -->
  <g>
{chr(10).join(text_rects)}
  </g>
  <!-- Subtitle & Status -->
  <g class="meta">
    <text class="mono" x="{tx0:.1f}" y="158" font-size="13.5" font-weight="600" fill="{t['text']}">{bio}</text>
    <text class="mono" x="{tx0:.1f}" y="182" font-size="12" fill="{t['subtext']}">{sub}</text>
    <rect x="{tx0:.1f}" y="200" width="10" height="10" rx="2" fill="{t['accent']}"/>
    <text class="mono" x="{tx0 + 18:.1f}" y="209" font-size="11.5" fill="{t['muted']}">@{escape(profile['login'])}  ·  built out of contribution squares  ·  auto-synced daily</text>
  </g>"""
    return svg_wrap(W, H, css, body)


def generate_about(theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 860, 238

    commits = [
        ("a9f4c12", "(HEAD -> main)", "Building full-stack web apps with TypeScript, React & modern tooling"),
        ("7e3b8d0", "", "Trained YOLOv8 + DIP model for real-time CCTV weapon detection"),
        ("5c1a9f4", "", "Built YOM smart planter — IoT sensors, embedded C/C++ & plant DB"),
        ("3d8e2b1", "", "Kyutech × KMUTNB international PBL robotics engineering project"),
        ("1b0f6e9", "", "init: Robotic Engineering student — Robotics, IoT & Web Dev"),
    ]

    rows_svg = []
    start_y = 66
    dy = 32
    line_x = 31

    # Connecting graph rail
    rows_svg.append(
        f'  <line x1="{line_x}" y1="{start_y}" x2="{line_x}" y2="{start_y + dy * (len(commits) - 1)}" stroke="{t["levels"][2]}" stroke-width="2"/>'
    )

    for i, (sha, ref, msg) in enumerate(commits):
        y = start_y + i * dy
        delay = round(0.25 * i, 2)
        node_fill = t["accent_bright"] if i == 0 else t["accent"]
        ref_svg = ""
        msg_x = 112
        if ref:
            ref_svg = f'<text class="mono" x="112" y="{y + 4}" font-size="12.5" font-weight="700" fill="{t["accent_bright"]}">{escape(ref)}</text>'
            msg_x = 228
        rows_svg.append(f"""  <g class="row" style="animation-delay:{delay}s">
    <rect x="{line_x - 5}" y="{y - 5}" width="10" height="10" rx="2.5" fill="{node_fill}"/>
    <text class="mono" x="50" y="{y + 4}" font-size="12.5" font-weight="600" fill="{t['accent']}">{sha}</text>
    {ref_svg}
    <text class="mono" x="{msg_x}" y="{y + 4}" font-size="12.5" fill="{t['text']}">{escape(msg)}</text>
  </g>""")

    css = """
      @keyframes logBuild {
        0% { opacity: 0; transform: translateX(-6px); }
        5% { opacity: 1; transform: translateX(0); }
        82% { opacity: 1; transform: translateX(0); }
        89% { opacity: 0; transform: translateX(0); }
        100% { opacity: 0; transform: translateX(-6px); }
      }
      .row { opacity: 0; animation: logBuild 12s ease-out infinite; }
    """

    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="24" y="22" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="42" y="31" font-size="13.5" font-weight="700" fill="{t['text']}">about</text>
  <text class="mono" x="98" y="31" font-size="12" fill="{t['muted']}">git log --graph --oneline</text>
{chr(10).join(rows_svg)}"""
    return svg_wrap(W, H, css, body)


def generate_stack(theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 860, 214

    items = [
        ("TS", "TypeScript", "#3178c6"),
        ("JS", "JavaScript", "#f7df1e"),
        ("PY", "Python", "#3776ab"),
        ("C", "C", "#5c6bc0"),
        ("C++", "C++", "#00599c"),
        ("HTML", "HTML/CSS", "#e34f26"),
        ("RE", "React", "#61dafb"),
        ("NX", "Next.js", "#e11d48"),
        ("ND", "Node.js", "#5fa04e"),
        ("CV", "OpenCV", "#e11d48"),
        ("AI", "YOLOv8", "#fb7185"),
        ("IoT", "Robotics", "#f59e0b"),
    ]

    tiles = []
    cols = 6
    tile_w = 124
    tile_h = 62
    gap_x = 13
    gap_y = 14
    ox = 24
    oy = 54

    for idx, (abbr, label, color) in enumerate(items):
        r = idx // cols
        c = idx % cols
        x = ox + c * (tile_w + gap_x)
        y = oy + r * (tile_h + gap_y)
        delay = round(0.11 * idx, 2)
        # Badge text color (dark text on bright yellow/cyan)
        fg = "#0d1117" if color in ("#f7df1e", "#61dafb", "#f59e0b", "#fb7185") else "#ffffff"
        tiles.append(f"""  <g class="tile" style="animation-delay:{delay}s">
    <rect x="{x}" y="{y}" width="{tile_w}" height="{tile_h}" rx="8" fill="{t['card_inner']}" stroke="{t['border']}"/>
    <rect x="{x + 12}" y="{y + 15}" width="32" height="32" rx="7" fill="{color}"/>
    <text class="mono" x="{x + 28}" y="{y + 35}" text-anchor="middle" font-size="{10 if len(abbr) > 2 else 12}" font-weight="800" fill="{fg}">{abbr}</text>
    <text class="mono" x="{x + 52}" y="{y + 35}" font-size="11" font-weight="600" fill="{t['text']}">{escape(label)}</text>
  </g>""")

    css = """
      @keyframes tileBuild {
        0% { opacity: 0; transform: translateY(6px); }
        5% { opacity: 1; transform: translateY(0); }
        82% { opacity: 1; transform: translateY(0); }
        89% { opacity: 0; transform: translateY(0); }
        100% { opacity: 0; transform: translateY(6px); }
      }
      .tile { opacity: 0; animation: tileBuild 12s ease-out infinite; }
    """

    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="24" y="22" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="42" y="31" font-size="13.5" font-weight="700" fill="{t['text']}">stack</text>
  <text class="mono" x="98" y="31" font-size="12" fill="{t['muted']}">ls ~/stack | wc -l   {len(items)}</text>
{chr(10).join(tiles)}"""
    return svg_wrap(W, H, css, body)


def generate_stats_and_languages(theme_name: str, profile: dict, langs: list[tuple[str, float]]) -> str:
    t = THEMES[theme_name]
    W, H = 860, 248

    # Left card: Stats (x=0..466)
    lw = 466
    # Right card: Languages (x=480..860)
    rx0 = 480
    rw = W - rx0

    cc = profile["contributionsCollection"]
    commits = cc["totalCommitContributions"] + cc.get("restrictedContributionsCount", 0)
    prs = profile["pullRequests"]["totalCount"]
    issues = profile["issues"]["totalCount"]
    stars = sum(r.get("stargazerCount", 0) for r in profile["repositories"]["nodes"])
    repos = profile["repositories"]["totalCount"]

    metrics = [
        ("COMMITS", commits),
        ("REPOS", repos),
        ("STARS", stars),
        ("PRS", prs),
        ("ISSUES", issues),
    ]
    max_val = max((v for _, v in metrics), default=1) or 1

    # Draw square-brick bar columns (5 columns, each 3 bricks wide x up to 10 bricks tall)
    bars_svg = []
    col_spacing = 82
    base_x = 34
    base_y = 202
    b_sq = 11
    b_gap = 2.5
    b_step = b_sq + b_gap
    max_rows = 9

    for m_idx, (label, val) in enumerate(metrics):
        cx = base_x + m_idx * col_spacing
        # Ensure non-zero values get at least 1 row, proportional via sqrt so small & large both look great
        if val == 0:
            filled_rows = 0
        else:
            filled_rows = max(1, min(max_rows, int(round(math.sqrt(val / max_val) * max_rows))))

        # Background ghost rows + filled animated rows (builds bottom-to-top, stays clean, resets)
        for r in range(max_rows):
            y = base_y - (r + 1) * b_step
            for c in range(3):
                x = cx + c * b_step
                bars_svg.append(
                    f'    <rect x="{x:.1f}" y="{y:.1f}" width="{b_sq}" height="{b_sq}" rx="2" fill="{t["levels"][0]}" opacity="0.5"/>'
                )
                if r < filled_rows:
                    lvl = 4 if r == filled_rows - 1 else (3 if r >= filled_rows - 3 else 2)
                    delay = round(0.22 * m_idx + 0.11 * r + 0.02 * c, 3)
                    bars_svg.append(
                        f'    <rect class="brick" x="{x:.1f}" y="{y:.1f}" width="{b_sq}" height="{b_sq}" rx="2" fill="{t["levels"][lvl]}" style="animation-delay:{delay}s"/>'
                    )

        val_y = base_y - max(filled_rows, 1) * b_step - 8
        center_x = cx + 1.5 * b_step - b_gap / 2
        val_delay = round(0.22 * m_idx + 0.11 * max(filled_rows, 1), 3)
        bars_svg.append(
            f'    <text class="mono brick" x="{center_x:.1f}" y="{val_y:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{t["text"]}" style="animation-delay:{val_delay}s">{val:,}</text>'
        )
        bars_svg.append(
            f'    <text class="mono" x="{center_x:.1f}" y="224" text-anchor="middle" font-size="10.5" fill="{t["subtext"]}">{label}</text>'
        )

    # Right card: 10x10 Waffle Chart for Languages
    waffle_cells = []
    counts = []
    assigned = 0
    for idx, (name, pct) in enumerate(langs):
        n = max(1, int(round(pct))) if pct >= 0.5 else 0
        counts.append((name, pct, n, t["lang_palette"][idx % len(t["lang_palette"])]))
        assigned += n
    # Normalize total to exactly 100 squares
    if counts:
        diff = 100 - assigned
        name, pct, n, col = counts[0]
        counts[0] = (name, pct, max(1, n + diff), col)

    flat_colors = []
    for _, _, n, col in counts:
        flat_colors.extend([col] * n)
    flat_colors = (flat_colors + [t["levels"][0]] * 100)[:100]

    wx0 = rx0 + 24
    wy0 = 60
    w_sq = 13.5
    w_gap = 2.5
    w_step = w_sq + w_gap
    for i in range(100):
        r = i // 10
        c = i % 10
        x = wx0 + c * w_step
        y = wy0 + r * w_step
        delay = round(0.018 * i, 3)
        waffle_cells.append(
            f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w_sq}" height="{w_sq}" rx="2.5" fill="{t["levels"][0]}" opacity="0.5"/>'
        )
        waffle_cells.append(
            f'    <rect class="brick" x="{x:.1f}" y="{y:.1f}" width="{w_sq}" height="{w_sq}" rx="2.5" fill="{flat_colors[i]}" style="animation-delay:{delay}s"/>'
        )

    # Legend next to waffle chart
    lx0 = wx0 + 10 * w_step + 18
    legend_svg = []
    for idx, (name, pct, _, col) in enumerate(counts):
        ly = wy0 + 12 + idx * 26
        short_name = name[:11]
        legend_svg.append(f"""    <rect x="{lx0:.1f}" y="{ly - 9}" width="10" height="10" rx="2" fill="{col}"/>
    <text class="mono" x="{lx0 + 16:.1f}" y="{ly}" font-size="11.5" font-weight="600" fill="{t['text']}">{escape(short_name)}</text>
    <text class="mono" x="{W - 22}" y="{ly}" text-anchor="end" font-size="11" fill="{t['subtext']}">{pct:.1f}%</text>""")

    css = """
      @keyframes brickBuild {
        0% { opacity: 0; }
        3% { opacity: 1; }
        80% { opacity: 1; }
        88% { opacity: 0; }
        100% { opacity: 0; }
      }
      .brick { opacity: 0; animation: brickBuild 12s ease-in-out infinite; }
    """

    body = f"""  <!-- Left Card: Stats -->
  <rect x="0.5" y="0.5" width="{lw - 1}" height="{H - 1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="24" y="22" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="42" y="31" font-size="13.5" font-weight="700" fill="{t['text']}">stats</text>
  <text class="mono" x="96" y="31" font-size="11.5" fill="{t['muted']}">last 12 months</text>
  <g>
{chr(10).join(bars_svg)}
  </g>
  <!-- Right Card: Languages -->
  <rect x="{rx0 + 0.5}" y="0.5" width="{rw - 1}" height="{H - 1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="{rx0 + 24}" y="22" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="{rx0 + 42}" y="31" font-size="13.5" font-weight="700" fill="{t['text']}">languages</text>
  <g>
{chr(10).join(waffle_cells)}
  </g>
  <g>
{chr(10).join(legend_svg)}
  </g>"""
    return svg_wrap(W, H, css, body)


def generate_streak(theme_name: str, profile: dict) -> str:
    t = THEMES[theme_name]
    W, H = 860, 206

    weeks = profile["contributionsCollection"]["contributionCalendar"]["weeks"]
    total, current, longest = compute_streaks(weeks)

    # Show last 50 weeks cleanly on the left
    recent_weeks = weeks[-50:]
    gx0 = 46.0
    gy0 = 66.0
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

    for w_idx, week in enumerate(recent_weeks):
        days = week["contributionDays"]
        if days:
            dt = datetime.strptime(days[0]["date"], "%Y-%m-%d")
            m_key = (dt.year, dt.month)
            if m_key not in seen_months and w_idx < len(recent_weeks) - 1:
                seen_months.add(m_key)
                mx = gx0 + w_idx * step
                month_labels.append(
                    f'  <text class="mono" x="{mx:.1f}" y="56" font-size="9.5" fill="{t["muted"]}">{months_short[dt.month - 1]}</text>'
                )
        for d_idx, day in enumerate(days):
            lvl = level_map.get(day["contributionLevel"], 0)
            x = gx0 + w_idx * step
            y = gy0 + d_idx * step
            fill = t["levels"][lvl]
            # Sweeping wave across the 50-week grid (just like the clip's red scan wave)
            wave_delay = round(w_idx * 0.08 + abs(d_idx - 3) * 0.045, 3)
            cells.append(
                f'    <rect x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{t["levels"][0]}"/>'
            )
            if lvl > 0:
                cells.append(
                    f'    <rect class="cell-active" x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{fill}" style="animation-delay:{wave_delay}s"/>'
                )
            else:
                cells.append(
                    f'    <rect class="cell-wave" x="{x:.1f}" y="{y:.1f}" width="{sq}" height="{sq}" rx="2" fill="{t["levels"][2]}" style="animation-delay:{wave_delay}s"/>'
                )

    # Weekday labels
    day_labels = [
        (1, "Mon"),
        (3, "Wed"),
        (5, "Fri"),
    ]
    day_svg = [
        f'  <text class="mono" x="18" y="{gy0 + d * step + 8:.1f}" font-size="9.5" fill="{t["muted"]}">{lbl}</text>'
        for d, lbl in day_labels
    ]

    # Right summary column
    sx = 678
    stats_col = f"""  <line x1="658" y1="54" x2="658" y2="174" stroke="{t['border']}" stroke-width="1"/>
  <text class="mono" x="{sx}" y="76" font-size="22" font-weight="800" fill="{t['accent_bright']}">{total:,}</text>
  <text class="mono" x="{sx}" y="92" font-size="10.5" fill="{t['subtext']}">contributions / year</text>

  <text class="mono" x="{sx}" y="124" font-size="18" font-weight="700" fill="{t['text']}">{current} days</text>
  <text class="mono" x="{sx}" y="139" font-size="10.5" fill="{t['subtext']}">current streak</text>

  <text class="mono" x="{sx}" y="168" font-size="18" font-weight="700" fill="{t['text']}">{longest} days</text>
  <text class="mono" x="{sx}" y="183" font-size="10.5" fill="{t['subtext']}">longest streak</text>"""

    css = f"""
      @keyframes waveGlow {{
        0% {{ opacity: 0; }}
        4% {{ opacity: 0.72; }}
        10% {{ opacity: 0; }}
        100% {{ opacity: 0; }}
      }}
      @keyframes activeBuild {{
        0% {{ opacity: 0; }}
        5% {{ opacity: 1; }}
        82% {{ opacity: 1; }}
        90% {{ opacity: 0; }}
        100% {{ opacity: 0; }}
      }}
      .cell-wave {{ opacity: 0; animation: waveGlow 9s ease-in-out infinite; }}
      .cell-active {{ opacity: 0; animation: activeBuild 9s ease-in-out infinite; }}
    """

    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="24" y="22" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="42" y="31" font-size="13.5" font-weight="700" fill="{t['text']}">streak</text>
  <text class="mono" x="108" y="31" font-size="11.5" fill="{t['muted']}">contribution activity</text>
{chr(10).join(month_labels)}
{chr(10).join(day_svg)}
  <g>
{chr(10).join(cells)}
  </g>
{stats_col}"""
    return svg_wrap(W, H, css, body)


def generate_projects_header(theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 860, 44
    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="24" y="17" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="42" y="26" font-size="13.5" font-weight="700" fill="{t['text']}">projects</text>
  <text class="mono" x="122" y="26" font-size="12" fill="{t['muted']}">gh repo list --pinned</text>"""
    return svg_wrap(W, H, "", body)


def wrap_text(text: str, max_chars: int = 46, max_lines: int = 2) -> list[str]:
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
    W, H = 424, 132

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
    lx = 22
    for l_idx, lname in enumerate(langs):
        dot_color = t["levels"][4] if l_idx == 0 else t["levels"][3 - min(l_idx, 2)]
        lang_tags.append(
            f'  <rect x="{lx}" y="102" width="8" height="8" rx="2" fill="{dot_color}"/>'
            f'<text class="mono" x="{lx + 13}" y="110" font-size="11" fill="{t["subtext"]}">{escape(lname)}</text>'
        )
        lx += 26 + len(lname) * 6.8

    star_svg = (
        f'<text class="mono" x="{W - 22}" y="110" text-anchor="end" font-size="11" fill="{t["muted"]}">★ {stars}</text>'
        if stars > 0
        else ""
    )

    desc_svg = "\n".join(
        f'  <text class="sans" x="22" y="{62 + i * 18}" font-size="12.5" fill="{t["subtext"]}">{escape(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    delay = round(0.2 * idx, 2)
    css = """
      @keyframes cardBuild {
        0% { opacity: 0; transform: translateY(6px); }
        5% { opacity: 1; transform: translateY(0); }
        84% { opacity: 1; transform: translateY(0); }
        91% { opacity: 0; transform: translateY(0); }
        100% { opacity: 0; transform: translateY(6px); }
      }
      .card { opacity: 0; animation: cardBuild 12s ease-out infinite; }
    """

    body = f"""  <g class="card" style="animation-delay:{delay}s">
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="11" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="22" y="21" width="9" height="9" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="39" y="30" font-size="13.5" font-weight="700" fill="{t['accent_bright']}">{escape(name[:28])}</text>
  <rect x="{W - 72}" y="16" width="52" height="20" rx="10" fill="{t['badge_bg']}" stroke="{t['badge_border']}"/>
  <text class="mono" x="{W - 46}" y="29.5" text-anchor="middle" font-size="10" fill="{t['subtext']}">{vis}</text>
{desc_svg}
{chr(10).join(lang_tags)}
  {star_svg}
  </g>"""
    return svg_wrap(W, H, css, body)


def generate_footer(theme_name: str, profile: dict) -> str:
    t = THEMES[theme_name]
    W, H = 860, 48
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    body = f"""  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{t['card_bg']}" stroke="{t['border']}"/>
  <rect x="22" y="19" width="10" height="10" rx="2" fill="{t['accent']}"/>
  <text class="mono" x="40" y="28" font-size="12" font-weight="700" fill="{t['text']}">@{escape(profile['login'])}</text>
  <text class="mono" x="128" y="28" font-size="12" fill="{t['accent_bright']}">main</text>
  <text class="mono" x="176" y="28" font-size="11.5" fill="{t['muted']}">Writing objects: 100%, done.</text>
  <text class="mono" x="{W - 22}" y="28" text-anchor="end" font-size="11" fill="{t['muted']}">synced {now_str} · Keep building. Keep learning.</text>"""
    return svg_wrap(W, H, "", body)


def picture_block(base_name: str, alt: str, width: str = "100%") -> str:
    return (
        f'<picture>'
        f'<source media="(prefers-color-scheme: dark)" srcset="./assets/{base_name}-dark.svg" />'
        f'<source media="(prefers-color-scheme: light)" srcset="./assets/{base_name}-light.svg" />'
        f'<img src="./assets/{base_name}-dark.svg" alt="{escape(alt)}" width="{width}" />'
        f'</picture>'
    )


def generate_readme(pinned: list[dict]) -> str:
    # Render up to 4 pinned repos in a clean 2x2 clickable grid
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
