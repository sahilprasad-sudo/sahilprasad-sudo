#!/usr/bin/env python3
"""
Generate a dark GitHub-profile contribution & shipping timeline SVG
modeled on weskcode/weskcode, highlighting SproutUp versions,
Matchday versions, and open source contributions.

Usage:
  GITHUB_TOKEN=... GITHUB_USERNAME=sahilprasad-sudo python3 scripts/generate_timeline.py
  python3 scripts/generate_timeline.py --sample   # generates preview with sample data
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

# Earlier milestone pinned at the left edge with a "←" arrow (like weskcode's timeline)
# Tuple: (label, kind)  kind: "app" | "milestone" | "oss"
LEFT_EDGE_MILESTONE = ("← firefox-ios #25832 (opened Apr 2025 · open)", "oss")

# In-window milestones: (YYYY-MM-DD, label, kind, row_level, anchor_override)
# kind: "app" (blue dot, App Store) | "milestone" (green dot) | "oss" (amber dot)
# row_level: 1 (highest) .. 4 (lowest)
# anchor_override: "start" | "end" | "auto"
MILESTONES = [
    ("2026-10-10", "sahilprasad.in", "milestone", 2, "end"),
    ("2026-12-01", "SproutUp init", "milestone", 4, "end"),
    ("2026-12-15", "SproutUp v1.0", "app", 1, "end"),
    ("2026-12-26", "Matchday v1.0", "app", 2, "end"),
    ("2026-12-27", "Matchday v1.1 (Ask AI)", "app", 3, "end"),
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
    start = today - dt.timedelta(days=364)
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
    """Deterministic sample data for initial layout preview."""
    rng = random.Random(42)
    end = dt.date(2026, 12, 27)
    start = end - dt.timedelta(days=363)
    while start.weekday() != 6:  # Sunday
        start -= dt.timedelta(days=1)

    weeks = []
    cur = start
    while cur <= end:
        week = []
        for _ in range(7):
            if cur > end:
                break
            days_from_start = (cur - start).days
            progress = days_from_start / 365.0
            active_prob = 0.25 + 0.55 * (progress ** 1.4)
            if cur >= dt.date(2026, 11, 1):
                active_prob = 0.88
            if rng.random() < active_prob:
                base = 2 + int(progress * 10)
                count = max(1, int(rng.gauss(base, 4)))
            else:
                count = 0
            if count == 0:
                level = 0
            elif count <= 3:
                level = 1
            elif count <= 7:
                level = 2
            elif count <= 12:
                level = 3
            else:
                level = 4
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
    height = 480
    pad_x = 34
    grid_w = width - 2 * pad_x
    num_weeks = len(weeks)
    gap = 4
    cell = (grid_w - gap * (num_weeks - 1)) / num_weeks
    grid_top = 316

    weekly_totals = [sum(d["count"] for d in w) for w in weeks]
    max_w = max(weekly_totals) if weekly_totals and max(weekly_totals) > 0 else 1
    chart_bottom = 296
    chart_top_max = 195

    pts: list[tuple[float, float]] = []
    date_to_xy: dict[dt.date, tuple[float, float]] = {}
    for idx, w in enumerate(weeks):
        cx = pad_x + idx * (cell + gap) + cell / 2.0
        ratio = weekly_totals[idx] / max_w
        cy = chart_bottom - (ratio ** 0.85) * (chart_bottom - chart_top_max)
        pts.append((cx, cy))
        for d in w:
            date_to_xy[d["date"]] = (cx, cy)

    curve_d = catmull_rom_path(pts)
    area_d = f"{curve_d} L {pts[-1][0]:.2f} {chart_bottom:.2f} L {pts[0][0]:.2f} {chart_bottom:.2f} Z"

    heatmap_rects = []
    month_labels = []
    seen_months: set[tuple[int, int]] = set()
    for wi, w in enumerate(weeks):
        x = pad_x + wi * (cell + gap)
        first_day = w[0]["date"]
        mk = (first_day.year, first_day.month)
        if mk not in seen_months and wi < num_weeks - 1:
            seen_months.add(mk)
            m_name = first_day.strftime("%b")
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
                f'rx="2.6" fill="{color}"/>'
            )

    milestone_els = []

    # Left-edge open source milestone (opened prior to 12-month window)
    if LEFT_EDGE_MILESTONE:
        lbl, kind = LEFT_EDGE_MILESTONE
        pin_color, text_color = KIND_STYLE[kind]
        mx, my = pts[0]
        ly = 108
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

    level_y = {1: 108, 2: 136, 3: 164, 4: 192}
    for date_str, label, kind, lvl, anchor_pref in MILESTONES:
        m_date = dt.date.fromisoformat(date_str)
        if m_date < start_date or m_date > end_date:
            continue
        nearest = min(date_to_xy.keys(), key=lambda dd: abs((dd - m_date).days))
        mx, my = date_to_xy[nearest]
        ly = level_y.get(lvl, 140)
        pin_color, text_color = KIND_STYLE.get(kind, ("#3fb950", "#e6edf3"))
        if anchor_pref == "auto":
            anchor = "end" if mx > width - 220 else "start"
        else:
            anchor = anchor_pref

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

    date_range_label = f"{start_date.strftime('%b %Y')} – {end_date.strftime('%b %Y')}"
    caption_prefix = "Sample preview · " if is_sample else "Private &amp; public repos · "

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
    <text x="34" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">CONTRIBUTIONS (12 MO)</text>

    <text x="235" y="48" fill="#3fb950" font-size="25" font-weight="700">{streak} days</text>
    <text x="235" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">ACTIVE STREAK</text>

    <text x="410" y="48" fill="#e6edf3" font-size="25" font-weight="700">{active_days}</text>
    <text x="410" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">ACTIVE DAYS</text>

    <text x="560" y="48" fill="#e6edf3" font-size="25" font-weight="700">{html.escape(APP_COUNT_LABEL)}</text>
    <text x="560" y="67" fill="#8b949e" font-size="11" letter-spacing="0.8">{html.escape(APP_COUNT_SUB)}</text>

    <text x="{width - 34}" y="52" text-anchor="end" fill="#8b949e" font-size="12">12-month shipping timeline</text>
  </g>

  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{curve_d}" stroke="#3fb950" stroke-width="2.4" fill="none" stroke-linecap="round" filter="url(#glow)"/>
  <circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="4.5" fill="#3fb950" stroke="#0d1117" stroke-width="1.8"/>

  {"".join(milestone_els)}
  {"".join(heatmap_rects)}
  {"".join(month_labels)}

  <g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5">
    <text x="34" y="{height - 20}" fill="#8b949e">{caption_prefix}{date_range_label}</text>

    <circle cx="{width - 310}" cy="{height - 24}" r="4" fill="#58a6ff"/>
    <text x="{width - 300}" y="{height - 20}" fill="#8b949e">App Store</text>

    <circle cx="{width - 224}" cy="{height - 24}" r="4" fill="#d29922"/>
    <text x="{width - 214}" y="{height - 20}" fill="#8b949e">Open source</text>

    <circle cx="{width - 130}" cy="{height - 24}" r="4" fill="#3fb950"/>
    <text x="{width - 120}" y="{height - 20}" fill="#8b949e">Milestone</text>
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
    mode = "sample preview" if use_sample else f"live data for @{USERNAME}"
    print(f"Wrote {OUT_PATH} ({mode})")


if __name__ == "__main__":
    main()
