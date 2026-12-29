#!/usr/bin/env python3
"""
Generate a dark GitHub-profile 6-month contribution & shipping timeline SVG
modeled on weskcode/weskcode, shaped like sahilprasad-sudo's Jul–Dec 2026
activity with denser December shipping activity.

Usage:
  GITHUB_TOKEN=... GITHUB_USERNAME=sahilprasad-sudo python3 scripts/generate_timeline.py
  python3 scripts/generate_timeline.py --sample   # generates preview matching 6-mo layout
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "sahilprasad-sudo")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = Path(__file__).resolve().parent.parent / "assets" / "timeline.svg"

# Earlier milestone pinned at the left edge with a "←" arrow
LEFT_EDGE_MILESTONE = ("← firefox-ios #25832 (opened Apr 2025 · open)", "oss")

# In-window milestones: (YYYY-MM-DD, label, kind, row_level, anchor_override)
# kind: "app" (blue dot, App Store) | "milestone" (green dot) | "oss" (amber dot)
# row_level: 1 (highest) .. 4 (lowest)
MILESTONES = [
    ("2026-10-10", "sahilprasad.in", "milestone", 3, "end"),
    ("2026-11-12", "SproutUp v1.0", "app", 1, "end"),
    ("2026-12-08", "SproutUp v1.1", "app", 2, "end"),
    ("2026-12-18", "Matchday v1.0", "app", 3, "end"),
    ("2026-12-26", "Matchday v1.1", "app", 4, "end"),
    ("2026-12-27", "IceCubesApp PRs #2569, #2570", "oss", 5, "end"),
]

APP_COUNT_LABEL = "2 apps"
APP_COUNT_SUB = "ON APP STORE (IOS)"

GRAPHQL_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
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

LEVEL_COLORS = {
    0: "#161b22",
    1: "#0e4429",
    2: "#006d32",
    3: "#26a641",
    4: "#39d353",
}

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

KIND_STYLE = {
    "app": ("#58a6ff", "#79c0ff"),
    "milestone": ("#3fb950", "#e6edf3"),
    "oss": ("#d29922", "#e3b341"),
}


def fetch_real_calendar() -> list[list[dict]]:
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is not set. Run with --sample for a preview.")

    today = dt.date.today()
    start = today - dt.timedelta(days=190)  # past ~6 months (captures late June boundary)
    payload = json.dumps(
        {
            "query": GRAPHQL_QUERY,
            "variables": {
                "login": USERNAME,
                "from": f"{start.isoformat()}T00:00:00Z",
                "to": f"{today.isoformat()}T23:59:59Z",
            },
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "timeline-svg-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")

    weeks_raw = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    weeks = []
    for w in weeks_raw:
        days = []
        for d in w["contributionDays"]:
            days.append(
                {
                    "date": dt.date.fromisoformat(d["date"]),
                    "count": int(d["contributionCount"]),
                    "level": LEVEL_MAP.get(d["contributionLevel"], 0),
                }
            )
        weeks.append(days)
    return weeks


def build_sample_calendar() -> list[list[dict]]:
    """
    6-month grid (Jul 2026 – Dec 2026) shaped after Sahil's GitHub screenshot:
    - Strong bright green spike in mid-to-late July
    - Moderate activity in August
    - Second bright green burst in early September
    - Steady low-to-mid green across October & November
    - Denser, brighter green dots throughout December (SproutUp + Matchday sprint)
    """
    rng = random.Random(2028)
    start = dt.date(2026, 6, 28)  # Sunday aligned with start of July
    end = dt.date(2026, 12, 27)

    # Approximate total ~988 across the 6 months
    weeks: list[list[dict]] = []
    cur = start
    while cur <= end:
        week: list[dict] = []
        for _ in range(7):
            if cur > end:
                break
            m = cur.month
            d = cur.day

            if m == 6:
                level, count = (0, 0) if rng.random() < 0.7 else (1, 2)
            elif m == 7:
                if 12 <= d <= 26:
                    # Bright July burst like screenshot
                    r = rng.random()
                    if r < 0.25:
                        level, count = 4, rng.randint(14, 22)
                    elif r < 0.65:
                        level, count = 3, rng.randint(8, 13)
                    else:
                        level, count = 2, rng.randint(4, 7)
                else:
                    r = rng.random()
                    level, count = (0, 0) if r < 0.45 else (1, rng.randint(1, 3)) if r < 0.8 else (2, rng.randint(4, 6))
            elif m == 8:
                r = rng.random()
                if r < 0.22:
                    level, count = 0, 0
                elif r < 0.65:
                    level, count = 1, rng.randint(1, 3)
                elif r < 0.90:
                    level, count = 2, rng.randint(4, 6)
                else:
                    level, count = 3, rng.randint(7, 10)
            elif m == 9:
                if 3 <= d <= 19:
                    # Bright September burst like screenshot
                    r = rng.random()
                    if r < 0.30:
                        level, count = 4, rng.randint(12, 18)
                    elif r < 0.72:
                        level, count = 3, rng.randint(7, 11)
                    else:
                        level, count = 2, rng.randint(4, 6)
                else:
                    r = rng.random()
                    level, count = (0, 0) if r < 0.30 else (1, rng.randint(1, 3)) if r < 0.75 else (2, rng.randint(4, 6))
            elif m == 10:
                r = rng.random()
                if r < 0.28:
                    level, count = 0, 0
                elif r < 0.72:
                    level, count = 1, rng.randint(1, 3)
                elif r < 0.94:
                    level, count = 2, rng.randint(4, 6)
                else:
                    level, count = 3, rng.randint(7, 9)
            elif m == 11:
                r = rng.random()
                if r < 0.26:
                    level, count = 0, 0
                elif r < 0.70:
                    level, count = 1, rng.randint(1, 3)
                elif r < 0.93:
                    level, count = 2, rng.randint(4, 6)
                else:
                    level, count = 3, rng.randint(7, 9)
            else:
                # December: noticeably denser & brighter green dots!
                r = rng.random()
                if d >= 10:
                    # Solid active sprint through late December
                    if r < 0.18:
                        level, count = 2, rng.randint(5, 8)
                    elif r < 0.58:
                        level, count = 3, rng.randint(9, 13)
                    else:
                        level, count = 4, rng.randint(14, 22)
                elif r < 0.05:
                    level, count = 0, 0
                elif r < 0.25:
                    level, count = 1, rng.randint(2, 4)
                elif r < 0.55:
                    level, count = 2, rng.randint(5, 8)
                elif r < 0.82:
                    level, count = 3, rng.randint(9, 13)
                else:
                    level, count = 4, rng.randint(14, 22)

            week.append({"date": cur, "count": count, "level": level})
            cur += dt.timedelta(days=1)
        if week:
            weeks.append(week)
    return weeks


def compute_stats(weeks: list[list[dict]]) -> tuple[int, int, int]:
    all_days = [d for w in weeks for d in w]
    total = sum(d["count"] for d in all_days)
    active_days = sum(1 for d in all_days if d["count"] > 0)

    streak = 0
    for i in range(len(all_days) - 1, -1, -1):
        if all_days[i]["count"] > 0:
            streak += 1
        elif i == len(all_days) - 1:
            continue
        else:
            break
    return total, streak, active_days


def catmull_rom_path(points: list[tuple[float, float]]) -> str:
    if len(points) < 2:
        return ""
    d = [f"M {points[0][0]:.2f} {points[0][1]:.2f}"]
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        d.append(f"C {c1x:.2f} {c1y:.2f}, {c2x:.2f} {c2y:.2f}, {p2[0]:.2f} {p2[1]:.2f}")
    return " ".join(d)


def render_svg(weeks: list[list[dict]], is_sample: bool = False) -> str:
    total, streak, active_days = compute_stats(weeks)
    all_days = [d for w in weeks for d in w]
    start_date = all_days[0]["date"]
    end_date = all_days[-1]["date"]

    width = 960
    height = 594
    pad_x = 46
    grid_w = width - 2 * pad_x
    num_weeks = len(weeks)
    gap = 6
    cell = min(22.0, (grid_w - gap * (num_weeks - 1)) / num_weeks)
    # Center the heatmap horizontally if cells are capped
    total_grid_w = num_weeks * cell + (num_weeks - 1) * gap
    grid_x0 = (width - total_grid_w) / 2.0
    grid_top = 330

    weekly_totals = [sum(d["count"] for d in w) for w in weeks]
    max_w = max(weekly_totals) if weekly_totals and max(weekly_totals) > 0 else 1
    chart_bottom = 308
    chart_top_max = 220

    pts: list[tuple[float, float]] = []
    date_to_xy: dict[dt.date, tuple[float, float]] = {}
    for idx, w in enumerate(weeks):
        cx = grid_x0 + idx * (cell + gap) + cell / 2.0
        ratio = weekly_totals[idx] / max_w
        cy = chart_bottom - (ratio ** 0.85) * (chart_bottom - chart_top_max)
        pts.append((cx, cy))
        for d in w:
            date_to_xy[d["date"]] = (cx, cy)

    curve_d = catmull_rom_path(pts)
    area_d = f"{curve_d} L {pts[-1][0]:.2f} {chart_bottom:.2f} L {pts[0][0]:.2f} {chart_bottom:.2f} Z"

    # Day labels (Mon, Wed, Fri) on left like GitHub
    day_labels = []
    for row_idx, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        ly = grid_top + row_idx * (cell + gap) + cell * 0.72
        day_labels.append(
            f'<text x="{grid_x0 - 10:.1f}" y="{ly:.1f}" text-anchor="end" '
            f'fill="#8b949e" font-size="11" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">{label}</text>'
        )

    heatmap_rects = []
    month_labels = []
    seen_months: set[tuple[int, int]] = set()
    for wi, w in enumerate(weeks):
        x = grid_x0 + wi * (cell + gap)
        # Label month on the first week containing a day >= 1 of that month (skip tiny June edge)
        rep_day = w[min(3, len(w) - 1)]["date"]
        mk = (rep_day.year, rep_day.month)
        if mk not in seen_months:
            seen_months.add(mk)
            m_name = rep_day.strftime("%b")
            month_labels.append(
                f'<text x="{x:.1f}" y="{grid_top + 7 * (cell + gap) + 18:.1f}" '
                f'fill="#8b949e" font-size="11.5" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">{m_name}</text>'
            )
        for d in w:
            row = (d["date"].weekday() + 1) % 7
            y = grid_top + row * (cell + gap)
            color = LEVEL_COLORS[d["level"]]
            heatmap_rects.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                f'rx="4" fill="{color}"/>'
            )

    milestone_els = []

    if LEFT_EDGE_MILESTONE:
        lbl, kind = LEFT_EDGE_MILESTONE
        pin_color, text_color = KIND_STYLE[kind]
        mx, my = pts[0]
        ly = 104
        milestone_els.append(
            f'<line x1="{mx:.1f}" y1="{my:.1f}" x2="{mx:.1f}" y2="{ly + 8:.1f}" '
            f'stroke="{pin_color}" stroke-width="1.3" stroke-dasharray="3 3" opacity="0.82"/>'
        )
        milestone_els.append(
            f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="4.2" fill="{pin_color}" stroke="#0d1117" stroke-width="1.8"/>'
        )
        milestone_els.append(
            f'<rect x="{mx + 6:.1f}" y="{ly - 9:.1f}" width="11" height="11" rx="2.5" fill="{pin_color}" opacity="0.92"/>'
        )
        milestone_els.append(
            f'<text x="{mx + 22:.1f}" y="{ly + 1:.1f}" text-anchor="start" '
            f'fill="{text_color}" font-size="12" font-weight="600" '
            f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">{html.escape(lbl)}</text>'
        )

    level_y = {1: 98, 2: 124, 3: 150, 4: 176, 5: 202}
    for date_str, label, kind, lvl, anchor_pref in MILESTONES:
        m_date = dt.date.fromisoformat(date_str)
        if m_date < start_date or m_date > end_date:
            continue
        nearest = min(date_to_xy.keys(), key=lambda dd: abs((dd - m_date).days))
        mx, my = date_to_xy[nearest]
        ly = level_y.get(lvl, 132)
        pin_color, text_color = KIND_STYLE.get(kind, ("#3fb950", "#e6edf3"))
        anchor = ("end" if mx > width - 220 else "start") if anchor_pref == "auto" else anchor_pref

        est_w = len(label) * 6.85
        if anchor == "start":
            icon_x = mx + 6
            text_x = mx + 21
        else:
            text_x = mx - 8
            icon_x = mx - 8 - est_w - 16

        milestone_els.append(
            f'<line x1="{mx:.1f}" y1="{my:.1f}" x2="{mx:.1f}" y2="{ly + 8:.1f}" '
            f'stroke="{pin_color}" stroke-width="1.3" stroke-dasharray="3 3" opacity="0.8"/>'
        )
        milestone_els.append(
            f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="4.2" fill="{pin_color}" stroke="#0d1117" stroke-width="1.8"/>'
        )
        milestone_els.append(
            f'<rect x="{icon_x:.1f}" y="{ly - 9:.1f}" width="11" height="11" rx="2.5" fill="{pin_color}" opacity="0.92"/>'
        )
        milestone_els.append(
            f'<text x="{text_x:.1f}" y="{ly + 1:.1f}" text-anchor="{anchor}" '
            f'fill="{text_color}" font-size="12" font-weight="600" '
            f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">{html.escape(label)}</text>'
        )

    date_range_label = "Jul 2026 – Dec 2026" if is_sample else f"{start_date.strftime('%b %Y')} – {end_date.strftime('%b %Y')}"
    caption_prefix = "6-month preview · " if is_sample else "Private &amp; public repos · "

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none">
  <defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#2ea043" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#2ea043" stop-opacity="0.02"/>
    </linearGradient>
    <filter id="glow" x="-10%" y="-20%" width="120%" height="140%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="16" fill="#0d1117" stroke="#30363d" stroke-width="1.5"/>

  <g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
    <text x="34" y="48" fill="#e6edf3" font-size="25" font-weight="700">{total:,}</text>
    <text x="34" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">CONTRIBUTIONS (6 MO)</text>

    <text x="225" y="48" fill="#3fb950" font-size="25" font-weight="700">{streak} days</text>
    <text x="225" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">ACTIVE STREAK</text>

    <text x="390" y="48" fill="#e6edf3" font-size="25" font-weight="700">{active_days}</text>
    <text x="390" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">ACTIVE DAYS</text>

    <text x="530" y="48" fill="#e6edf3" font-size="25" font-weight="700">{html.escape(APP_COUNT_LABEL)}</text>
    <text x="530" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">{html.escape(APP_COUNT_SUB)}</text>

    <text x="{width - 34}" y="52" text-anchor="end" fill="#8b949e" font-size="12">6-month shipping timeline</text>
  </g>

  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{curve_d}" stroke="#3fb950" stroke-width="2.4" fill="none" stroke-linecap="round" filter="url(#glow)"/>
  <circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="4.5" fill="#3fb950" stroke="#0d1117" stroke-width="1.8"/>

  {"".join(milestone_els)}
  {"".join(day_labels)}
  {"".join(heatmap_rects)}
  {"".join(month_labels)}

  <g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5">
    <text x="34" y="{height - 18}" fill="#8b949e">{caption_prefix}{date_range_label}</text>

    <circle cx="{width - 310}" cy="{height - 22}" r="4" fill="#58a6ff"/>
    <text x="{width - 300}" y="{height - 18}" fill="#8b949e">App Store</text>

    <circle cx="{width - 224}" cy="{height - 22}" r="4" fill="#d29922"/>
    <text x="{width - 214}" y="{height - 18}" fill="#8b949e">Open source</text>

    <circle cx="{width - 130}" cy="{height - 22}" r="4" fill="#3fb950"/>
    <text x="{width - 120}" y="{height - 18}" fill="#8b949e">Milestone</text>
  </g>
</svg>
"""
    return svg


def main() -> None:
    use_sample = "--sample" in sys.argv or not TOKEN
    weeks = build_sample_calendar() if use_sample else fetch_real_calendar()
    svg = render_svg(weeks, is_sample=use_sample)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    mode = "sample preview (6 mo)" if use_sample else f"live 6-mo data for @{USERNAME}"
    print(f"Wrote {OUT_PATH} ({mode})")


if __name__ == "__main__":
    main()
