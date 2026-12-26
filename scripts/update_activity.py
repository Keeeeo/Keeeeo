#!/usr/bin/env python3
"""Regenerates assets/activity-{light,dark}.svg as a 3D isometric contribution terrain
with a 5-axis logarithmic radar chart and top-languages donut, using GitHub GraphQL."""
import argparse
import json
import math
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_USER", "Keeeeo")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalRepositoryContributions
      restrictedContributionsCount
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
    repositories(first: 50, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        forkCount
        issues { totalCount }
        pullRequests { totalCount }
        defaultBranchRef {
          target {
            ... on Commit { history(first: 1) { totalCount } }
          }
        }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#262b33",
        "fg": "#f0f6fc",
        "muted": "#8b949e",
        "faint": "#484f58",
        "accent": "#f0f6fc",
        "accentLabel": "#c9d1d9",
        "tileTop": "#1b1f24",
        "tileLeft": "#14171c",
        "tileRight": "#0f1216",
        "tileStroke": "#24292f",
        "barStroke": "#0d1117",
        # 4 monochrome silver-to-white isometric levels: (top, left, right)
        "levels": [
            ("#4b535d", "#3a4149", "#2c3138"),
            ("#7a8490", "#616a75", "#4b525b"),
            ("#b8c0c9", "#959da6", "#767e87"),
            ("#f3f6f9", "#cfd6de", "#a8b0b9"),
        ],
        "radarRing": "#30363d",
        "radarFill": "rgba(240, 246, 252, 0.18)",
        "radarStroke": "#d0d7de",
        "donutShades": ["#f0f6fc", "#c4cbd3", "#969ea8", "#6e7681", "#4b525a", "#2d333b"],
        "otherLang": "#2d333b",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "fg": "#181c20",
        "muted": "#59636e",
        "faint": "#8c959f",
        "accent": "#181c20",
        "accentLabel": "#2f363d",
        "tileTop": "#eff2f5",
        "tileLeft": "#e2e6ea",
        "tileRight": "#d4dae0",
        "tileStroke": "#d0d7de",
        "barStroke": "#ffffff",
        # 4 monochrome graphite-to-obsidian isometric levels: (top, left, right)
        "levels": [
            ("#b8c0c9", "#9da6b0", "#838c96"),
            ("#7d8590", "#656d76", "#4e565e"),
            ("#424a53", "#2f363d", "#22272c"),
            ("#181c20", "#0e1114", "#07090b"),
        ],
        "radarRing": "#d0d7de",
        "radarFill": "rgba(24, 28, 32, 0.14)",
        "radarStroke": "#24292f",
        "donutShades": ["#181c20", "#424a53", "#68707a", "#8c959f", "#b4bcc5", "#d8dee4"],
        "otherLang": "#d8dee4",
    },
}


def fetch_graphql(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{login}-profile-3d-activity",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode())
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def iso_bar(cx: float, cy: float, dx: float, dy: float, h: float, cls: str, date_str: str, cnt: int) -> str:
    nx, ny = cx, cy - dy - h
    ex, ey = cx + dx, cy - h
    sx, sy = cx, cy + dy - h
    wx, wy = cx - dx, cy - h

    top_pts = f"{nx:.1f},{ny:.1f} {ex:.1f},{ey:.1f} {sx:.1f},{sy:.1f} {wx:.1f},{wy:.1f}"
    left_pts = f"{wx:.1f},{wy:.1f} {sx:.1f},{sy:.1f} {cx:.1f},{cy + dy:.1f} {cx - dx:.1f},{cy:.1f}"
    right_pts = f"{sx:.1f},{sy:.1f} {ex:.1f},{ey:.1f} {cx + dx:.1f},{cy:.1f} {cx:.1f},{cy + dy:.1f}"
    unit = "commit" if cnt == 1 else "commits"
    label = f"{date_str}  ·  {cnt} {unit}"

    return (
        f'<g class="day">'
        f"<title>{label}</title>"
        f'<g class="bar">'
        f'<polygon class="{cls}l" points="{left_pts}"/>'
        f'<polygon class="{cls}r" points="{right_pts}"/>'
        f'<polygon class="{cls}t" points="{top_pts}"/>'
        f"</g>"
        f'<g class="tip" transform="translate(28, 20)">'
        f'<rect width="232" height="28" rx="6" class="tip-bg"/>'
        f'<text x="12" y="18.5" class="tip-txt">{label}</text>'
        f"</g>"
        f"</g>"
    )


def build_radar(cx: float, cy: float, radius: float, values: dict, c: dict) -> str:
    axes = [
        ("Commit", values["commits"]),
        ("Issue", values["issues"]),
        ("PullReq", values["prs"]),
        ("Review", values["reviews"]),
        ("Repo", values["repos"]),
    ]
    n = len(axes)
    angles = [-math.pi / 2 + i * (2 * math.pi / n) for i in range(n)]

    parts = []
    # 5 log rings: 1 (r=0.08), 10 (0.31), 100 (0.54), 1K (0.77), 10K (1.00)
    ring_fracs = [0.08, 0.31, 0.54, 0.77, 1.0]
    ring_labels = ["1", "10", "100", "1K", "10K"]
    for frac, lbl in zip(ring_fracs, ring_labels):
        r = radius * frac
        pts = " ".join(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}" for a in angles)
        parts.append(
            f'  <polygon points="{pts}" fill="none" stroke="{c["radarRing"]}" stroke-width="1" stroke-dasharray="3 3"/>'
        )
        parts.append(
            f'  <text x="{cx + 5:.1f}" y="{cy - r + 3:.1f}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5" fill="{c["muted"]}">{lbl}</text>'
        )

    # Spokes + axis labels
    for (name, _), a in zip(axes, angles):
        x2 = cx + radius * math.cos(a)
        y2 = cy + radius * math.sin(a)
        parts.append(
            f'  <line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c["radarRing"]}" stroke-width="1" stroke-dasharray="3 3"/>'
        )
        lx = cx + (radius + 22) * math.cos(a)
        ly = cy + (radius + 18) * math.sin(a) + 4
        anchor = "middle"
        if math.cos(a) > 0.35:
            anchor = "start"
            lx = cx + (radius + 12) * math.cos(a)
        elif math.cos(a) < -0.35:
            anchor = "end"
            lx = cx + (radius + 12) * math.cos(a)
        parts.append(
            f'  <text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13" font-weight="500" fill="{c["accentLabel"]}">{name}</text>'
        )

    # Data polygon (log10 mapped onto [0.08 .. 1.0] for values 1 .. 10000; 0 -> 0.08)
    data_pts = []
    for (_, val), a in zip(axes, angles):
        if val <= 0:
            frac = 0.08
        else:
            logv = min(4.0, math.log10(max(1.0, float(val))))
            frac = 0.08 + (logv / 4.0) * 0.92
        r = radius * frac
        data_pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    parts.append(
        f'  <polygon points="{" ".join(data_pts)}" fill="{c["radarFill"]}" stroke="{c["radarStroke"]}" stroke-width="2" stroke-linejoin="round"/>'
    )
    return "\n".join(parts)


def build_donut(cx: float, cy: float, r_out: float, r_in: float, langs: list, c: dict) -> str:
    total = sum(sz for _, sz, _ in langs) or 1
    angle = -math.pi / 2
    parts = []
    for name, sz, color in langs:
        frac = sz / total
        sweep = frac * 2 * math.pi
        if sweep <= 0.001:
            continue
        if sweep >= 2 * math.pi - 0.001:
            sweep = 2 * math.pi - 0.001
        end = angle + sweep
        large = 1 if sweep > math.pi else 0
        x1o, y1o = cx + r_out * math.cos(angle), cy + r_out * math.sin(angle)
        x2o, y2o = cx + r_out * math.cos(end), cy + r_out * math.sin(end)
        x1i, y1i = cx + r_in * math.cos(end), cy + r_in * math.sin(end)
        x2i, y2i = cx + r_in * math.cos(angle), cy + r_in * math.sin(angle)
        d = (
            f"M {x1o:.1f} {y1o:.1f} "
            f"A {r_out} {r_out} 0 {large} 1 {x2o:.1f} {y2o:.1f} "
            f"L {x1i:.1f} {y1i:.1f} "
            f"A {r_in} {r_in} 0 {large} 0 {x2i:.1f} {y2i:.1f} Z"
        )
        parts.append(f'  <path d="{d}" fill="{color}"><title>{name}: {frac * 100:.1f}%</title></path>')
        angle = end

    # Legend to the right of donut
    lx = cx + r_out + 24
    ly = cy - (len(langs) * 24) / 2 + 16
    for i, (name, sz, color) in enumerate(langs):
        y = ly + i * 24
        pct = sz / total * 100
        parts.append(f'  <rect x="{lx:.1f}" y="{y - 11:.1f}" width="12" height="12" rx="2.5" fill="{color}"/>')
        parts.append(
            f'  <text x="{lx + 19:.1f}" y="{y:.1f}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif" font-size="13" fill="{c["fg"]}">{name} <tspan fill="{c["muted"]}" font-size="11.5">{pct:.0f}%</tspan></text>'
        )
    return "\n".join(parts)


def render_svg(user: dict, mode: str) -> str:
    c = THEMES[mode]
    W, H = 1120, 680

    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    weeks = cal["weeks"]
    all_days = [d for w in weeks for d in w["contributionDays"]]
    date_start = all_days[0]["date"] if all_days else ""
    date_end = all_days[-1]["date"] if all_days else ""
    max_day = max((d["contributionCount"] for d in all_days), default=1) or 1

    # Repos + languages
    repos_nodes = user.get("repositories", {}).get("nodes", [])
    repo_count = user.get("repositories", {}).get("totalCount", len(repos_nodes))
    stars = sum(r.get("stargazerCount", 0) for r in repos_nodes)
    forks = sum(r.get("forkCount", 0) for r in repos_nodes)

    repo_commits = sum(
        (r.get("defaultBranchRef") or {}).get("target", {}).get("history", {}).get("totalCount", 0)
        for r in repos_nodes
    )
    repo_prs = sum((r.get("pullRequests") or {}).get("totalCount", 0) for r in repos_nodes)
    repo_issues = sum((r.get("issues") or {}).get("totalCount", 0) for r in repos_nodes)

    radar_vals = {
        "commits": max(cc.get("totalCommitContributions", 0), repo_commits, cc.get("restrictedContributionsCount", 0)),
        "issues": max(cc.get("totalIssueContributions", 0), repo_issues),
        "prs": max(cc.get("totalPullRequestContributions", 0), repo_prs),
        "reviews": cc.get("totalPullRequestReviewContributions", 0),
        "repos": max(cc.get("totalRepositoryContributions", 0), repo_count),
    }

    lang_totals = {}
    for r in repos_nodes:
        for edge in (r.get("languages") or {}).get("edges", []):
            name = edge["node"]["name"]
            color = edge["node"].get("color") or c["otherLang"]
            sz = edge["size"]
            prev = lang_totals.get(name, [0, color])
            lang_totals[name] = [prev[0] + sz, color]

    sorted_langs = sorted(lang_totals.items(), key=lambda kv: -kv[1][0])
    shades = c["donutShades"]
    top_langs = [(n, sz, shades[i]) for i, (n, (sz, _)) in enumerate(sorted_langs[:5])]
    other_sz = sum(sz for _, (sz, _) in sorted_langs[5:])
    if other_sz > 0:
        top_langs.append(("Other", other_sz, shades[min(len(top_langs), len(shades) - 1)]))

    # Isometric 3D calendar terrain (53 weeks x 7 days, back-to-front painter's order)
    dx, dy = 15.2, 8.75
    ox, oy = 156.0, 128.0
    terrain = []
    for w_idx, week in enumerate(weeks):
        for d_idx, day in enumerate(week["contributionDays"]):
            cnt = day["contributionCount"]
            date_str = day["date"]
            cx = ox + (w_idx - d_idx) * dx
            cy = oy + (w_idx + d_idx) * dy
            if cnt == 0:
                terrain.append(iso_bar(cx, cy, dx * 0.94, dy * 0.94, 4.0, "b0", date_str, cnt))
            else:
                ratio = cnt / max_day
                lvl = 4 if ratio >= 0.65 else (3 if ratio >= 0.35 else (2 if ratio >= 0.15 else 1))
                h = 10.0 + min(74.0, 19.0 * (cnt ** 0.52))
                terrain.append(iso_bar(cx, cy, dx * 0.94, dy * 0.94, h, f"b{lvl}", date_str, cnt))

    lvl_css = [
        f".b0t{{fill:{c['tileTop']};stroke:{c['tileStroke']}}}"
        f".b0l{{fill:{c['tileLeft']};stroke:{c['tileStroke']}}}"
        f".b0r{{fill:{c['tileRight']};stroke:{c['tileStroke']}}}"
    ]
    for i, (top, left, right) in enumerate(c["levels"], start=1):
        lvl_css.append(
            f".b{i}t{{fill:{top};stroke:{c['barStroke']}}}"
            f".b{i}l{{fill:{left};stroke:{c['barStroke']}}}"
            f".b{i}r{{fill:{right};stroke:{c['barStroke']}}}"
        )

    hover_stroke = "#ffffff" if mode == "dark" else "#181c20"
    tip_bg = "#161b22" if mode == "dark" else "#f6f8fa"
    tip_border = "#30363d" if mode == "dark" else "#d0d7de"
    hover_css = (
        ".day .bar{transition:transform .16s cubic-bezier(.22,1,.36,1);cursor:pointer}"
        ".day .bar polygon{transition:fill .12s ease,stroke .12s ease}"
        ".day:hover .bar{transform:translateY(-7px)}"
        f".day:hover .bar polygon:nth-child(1){{fill:#e6edf3;stroke:{hover_stroke};stroke-width:.7}}"
        f".day:hover .bar polygon:nth-child(2){{fill:#cfd6de;stroke:{hover_stroke};stroke-width:.7}}"
        f".day:hover .bar polygon:nth-child(3){{fill:#ffffff;stroke:{hover_stroke};stroke-width:.7}}"
        ".day .tip{opacity:0;pointer-events:none;transition:opacity .12s ease}"
        ".day:hover .tip{opacity:1}"
        f".tip-bg{{fill:{tip_bg};stroke:{tip_border};stroke-width:1}}"
        f".tip-txt{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;font-weight:600;fill:{c['fg']}}}"
        "@media(prefers-reduced-motion:reduce){.day .bar,.day .bar polygon,.day .tip{transition:none}}"
    )

    radar_svg = build_radar(900, 214, 108, radar_vals, c)
    donut_svg = build_donut(148, 504, 80, 44, top_langs, c) if top_langs else ""

    # Footer summary stats
    footer_items = [f'<tspan font-size="22" font-weight="700" fill="{c["accent"]}">{total_contribs}</tspan> <tspan font-size="14" fill="{c["muted"]}">contributions</tspan>']
    footer_items.append(f'<tspan dx="28" font-size="22" font-weight="700" fill="{c["fg"]}">{repo_count}</tspan> <tspan font-size="14" fill="{c["muted"]}">repos</tspan>')
    if stars > 0:
        footer_items.append(f'<tspan dx="28" font-size="22" font-weight="700" fill="{c["fg"]}">&#x2606; {stars}</tspan>')
    if forks > 0:
        footer_items.append(f'<tspan dx="20" font-size="22" font-weight="700" fill="{c["fg"]}">{forks}</tspan> <tspan font-size="14" fill="{c["muted"]}">forks</tspan>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="3D GitHub activity graph: {total_contribs} contributions ({date_start} to {date_end})">
  <style>.t polygon{{stroke-width:.45;stroke-linejoin:round}}{"".join(lvl_css)}{hover_css}</style>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{c["bg"]}" stroke="{c["border"]}" stroke-width="1"/>
  <text x="{W - 28}" y="38" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12.5" fill="{c["muted"]}">{date_start} / {date_end}</text>

  <!-- 5-axis logarithmic contribution radar -->
{radar_svg}

  <!-- 3D isometric 53-week contribution terrain -->
  <g class="t">
    {"".join(terrain)}
  </g>

  <!-- Top languages donut -->
{donut_svg}

  <!-- Summary metrics -->
  <text x="515" y="{H - 28}" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif">{"".join(footer_items)}</text>
</svg>
'''


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="Optional local GraphQL JSON snapshot")
    parser.add_argument("--out-dir", default="assets")
    args = parser.parse_args()

    if args.input:
        raw = json.load(open(args.input, encoding="utf-8"))
        user = raw["data"].get("user") or raw["data"].get("viewer")
    else:
        token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("Set GITHUB_TOKEN (or PROFILE_TOKEN to include private repos).")
        user = fetch_graphql(USERNAME, token)

    os.makedirs(args.out_dir, exist_ok=True)
    for mode in ("light", "dark"):
        out_path = os.path.join(args.out_dir, f"activity-{mode}.svg")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(render_svg(user, mode))
        print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
