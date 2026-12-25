#!/usr/bin/env python3
"""Regenerates assets/activity-{light,dark}.svg from GitHub's GraphQL contribution calendar."""
import json
import os
import urllib.request
from datetime import datetime

USERNAME = os.environ.get("GITHUB_USER", "Keeeeo")
TOKEN = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
if not TOKEN:
    raise SystemExit("Set GITHUB_TOKEN (or PROFILE_TOKEN to include private contributions).")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

req = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode(),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": f"{USERNAME}-profile-activity",
    },
)
with urllib.request.urlopen(req, timeout=20) as resp:
    payload = json.loads(resp.read().decode())

cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
total_yr = cal["totalContributions"]
weeks = cal["weeks"][-26:]
weekly = [
    (w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"]))
    for w in weeks
]
max_w = max((v for _, v in weekly), default=1) or 1

def fmt_month(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%b")

start_label = fmt_month(weekly[0][0])
mid_label = fmt_month(weekly[len(weekly) // 2][0])
end_label = fmt_month(weekly[-1][0])

THEMES = {
    "light": {
        "hairline": "#d8dee4",
        "muted": "#59636e",
        "faint": "#8c959f",
        "accent": "#2449e8",
        "barLow": "#d0d7de",
        "barMid": "#6e7781",
        "barHigh": "#1f2328",
    },
    "dark": {
        "hairline": "#262c36",
        "muted": "#8b949e",
        "faint": "#656d76",
        "accent": "#6b8cff",
        "barLow": "#262c36",
        "barMid": "#6e7681",
        "barHigh": "#e6edf3",
    },
}

W, H = 760, 108
base_y = 76
max_bar_h = 46
slot = W / len(weekly)
bar_w = 10

for mode, c in THEMES.items():
    bars = []
    for i, (dt, val) in enumerate(weekly):
        x = round(i * slot + (slot - bar_w) / 2, 1)
        if val == 0:
            bh = 2
            fill = c["barLow"]
        else:
            bh = max(4, round((val / max_w) * max_bar_h))
            fill = c["accent"] if val == max_w else (c["barHigh"] if val >= max_w * 0.45 else c["barMid"])
        y = base_y - bh
        delay = round(i * 0.02, 2)
        bars.append(
            f'  <rect class="b" x="{x}" y="{y}" width="{bar_w}" height="{bh}" rx="2" fill="{fill}" style="animation-delay:{delay}s">'
            f"<title>{dt}: {val} contributions</title></rect>"
        )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Recent GitHub activity: {total_yr} contributions over the past year">
  <style>
    .b {{ transform-box: fill-box; transform-origin: center bottom; transform: scaleY(0); animation: rise .45s cubic-bezier(.22,1,.36,1) forwards; }}
    @keyframes rise {{ to {{ transform: scaleY(1); }} }}
    @media (prefers-reduced-motion: reduce) {{ .b {{ animation: none; transform: scaleY(1); }} }}
  </style>
  <text x="0" y="14" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="12" fill="{c['muted']}">Weekly commits · last 6 months</text>
  <text x="{W}" y="14" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12" fill="{c['muted']}">{total_yr} contributions / yr</text>
  <line x1="0" y1="{base_y + 0.5}" x2="{W}" y2="{base_y + 0.5}" stroke="{c['hairline']}" stroke-width="1"/>
{chr(10).join(bars)}
  <text x="0" y="96" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" fill="{c['faint']}">{start_label}</text>
  <text x="{W/2:.0f}" y="96" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" fill="{c['faint']}">{mid_label}</text>
  <text x="{W}" y="96" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11" fill="{c['faint']}">{end_label}</text>
</svg>
'''
    with open(f"assets/activity-{mode}.svg", "w", encoding="utf-8") as fh:
        fh.write(svg)

print(f"Updated activity SVGs ({total_yr} contributions).")
