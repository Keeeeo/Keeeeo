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


def build_cat_animation(weeks: list, dx: float, dy: float, ox: float, oy: float, mode: str) -> tuple[str, dict[int, str]]:
    """Builds a 4-frame animated white cat that walks in a seamless isometric loop
    strictly along empty alleys and perimeter edges, inserted at exact 3D painter's-depth
    layers (keyed by week index w: -1 = behind all, 0..52 = after week w, 53 = in front of all)
    so it NEVER clips or floats on top of any commit tower."""
    n_weeks = len(weeks)

    def day_cnt(w: int, d: int) -> int:
        if 0 <= w < n_weeks and 0 <= d < len(weeks[w]):
            return weeks[w][d]["contributionCount"]
        return 0

    def iso_pt(w: float, d: float) -> tuple[float, float]:
        # Paws rest cleanly on top of flat 4px base tiles
        return (ox + (w - d) * dx, oy + (w + d) * dy - 4.0)

    def find_open_alley(start_w: int, end_w: int, d_range: range, fallback: int) -> int:
        step = 1 if end_w >= start_w else -1
        for w in range(start_w, end_w + step, step):
            if all(day_cnt(w, d) == 0 for d in d_range):
                return w
        return fallback

    alley_mid = find_open_alley(31, 24, range(2, 7), 27)
    alley_end = find_open_alley(min(n_weeks - 2, 49), max(38, n_weeks - 10), range(1, 7), min(n_weeks - 2, 49))
    w_right = min(n_weeks - 2, alley_end + 2)
    w_turn = max(12, alley_mid - 3)
    w_left = max(10, alley_mid - 21)

    # Waypoints: (w, d, z_layer) where segment i -> i+1 renders at painter's depth z_layer:
    #   -1 = behind entire terrain; w_k = immediately after week w_k; n_weeks = in front of entire terrain.
    waypoints = [
        (w_left, 5.0, w_turn),         # open tiles w_left..w_turn (in front of w<=w_turn, behind w>w_turn)
        (w_turn, 5.0, w_turn),         # turn NE up w_turn (behind w_turn+1 towers)
        (w_turn, 2.0, alley_mid),      # bridge SE to alley_mid (behind alley_mid+1 skyline)
        (alley_mid, 2.0, alley_mid),   # walk SW through alley_mid canyon (behind alley_mid+1 skyline!)
        (alley_mid, 6.95, n_weeks),    # step onto foreground sidewalk -> walk SE in front of all towers
        (alley_end, 6.95, w_right),    # turn NE up alley_end canyon (in front of <=alley_end, behind w_right+1)
        (alley_end, 1.2, w_right),     # step SE to w_right
        (w_right, 1.2, w_right),       # walk NE to back rim
        (w_right, -0.95, -1),          # step behind board -> walk NW behind entire skyline!
        (w_left, -0.95, w_left),       # step back onto open left tiles at w_left
        (w_left, 5.0, w_turn),         # close loop seamlessly
    ]

    pts = [(iso_pt(w, d), z) for (w, d, z) in waypoints]
    seg_lens = [
        math.hypot(pts[i + 1][0][0] - pts[i][0][0], pts[i + 1][0][1] - pts[i][0][1])
        for i in range(len(pts) - 1)
    ]
    total_len = sum(seg_lens) or 1.0

    pcts = [0.0]
    acc = 0.0
    for L in seg_lens:
        acc += L
        pcts.append(acc / total_len * 100.0)

    unique_layers = sorted({z for (_, z) in pts[:-1]})
    pos_frames = []
    dir_frames = []
    layer_vis = {z: [] for z in unique_layers}

    for i in range(len(pts) - 1):
        p0 = pts[i][0]
        p1 = pts[i + 1][0]
        z_cur = pts[i][1]
        t0 = pcts[i]
        facing = 1 if p1[0] >= p0[0] else -1

        pos_frames.append(f"{t0:.2f}%{{transform:translate({p0[0]:.1f}px,{p0[1]:.1f}px)}}")
        dir_frames.append(f"{t0:.2f}%{{transform:scaleX({facing})}}")
        for z in unique_layers:
            layer_vis[z].append(f"{t0:.2f}%{{opacity:{1 if z == z_cur else 0}}}")

    p_end = pts[-1][0]
    first_face = 1 if pts[1][0][0] >= pts[0][0][0] else -1
    first_z = pts[0][1]
    pos_frames.append(f"100%{{transform:translate({p_end[0]:.1f}px,{p_end[1]:.1f}px)}}")
    dir_frames.append(f"100%{{transform:scaleX({first_face})}}")
    for z in unique_layers:
        layer_vis[z].append(f"100%{{opacity:{1 if z == first_z else 0}}}")

    outline = "#181c20"
    far_fur = "#d8dee4"
    shadow = "rgba(0,0,0,0.34)" if mode == "dark" else "rgba(0,0,0,0.16)"
    dur = "26s"
    stride = "0.56s"

    def layer_id(z: int) -> str:
        return "neg" if z < 0 else str(z)

    layer_css_parts = []
    reduced_parts = []
    for z in unique_layers:
        lid = layer_id(z)
        layer_css_parts.append(
            f".cat-z{lid}{{animation:catVis{lid} {dur} steps(1,end) infinite;pointer-events:none}}"
            f"@keyframes catVis{lid}{{{''.join(layer_vis[z])}}}"
        )
        reduced_parts.append(f".cat-z{lid}{{animation:none;opacity:{1 if z == first_z else 0}}}")

    cat_css = (
        f".cat-pos{{animation:catPath {dur} linear infinite}}"
        f".cat-dir{{animation:catDir {dur} steps(1,end) infinite}}"
        f".cf1{{animation:cf1 {stride} steps(1,end) infinite}}"
        f".cf2{{animation:cf2 {stride} steps(1,end) infinite}}"
        f".cf3{{animation:cf3 {stride} steps(1,end) infinite}}"
        f".cf4{{animation:cf4 {stride} steps(1,end) infinite}}"
        f"@keyframes catPath{{{''.join(pos_frames)}}}"
        f"@keyframes catDir{{{''.join(dir_frames)}}}"
        "@keyframes cf1{0%{opacity:1}25%,100%{opacity:0}}"
        "@keyframes cf2{0%,24.9%{opacity:0}25%{opacity:1}50%,100%{opacity:0}}"
        "@keyframes cf3{0%,49.9%{opacity:0}50%{opacity:1}75%,100%{opacity:0}}"
        "@keyframes cf4{0%,74.9%{opacity:0}75%{opacity:1}100%{opacity:0}}"
        f"{''.join(layer_css_parts)}"
        "@media(prefers-reduced-motion:reduce){"
        f".cat-pos{{animation:none;transform:translate({pts[0][0][0]:.1f}px,{pts[0][0][1]:.1f}px)}}"
        ".cat-dir,.cf1,.cf2,.cf3,.cf4{animation:none}.cf1{opacity:1}.cf2,.cf3,.cf4{opacity:0}"
        f"{''.join(reduced_parts)}}}"
    )

    def leg(d: str, fur: str) -> str:
        return (
            f'<path d="{d}" fill="none" stroke="{outline}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{fur}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def pose(body_dy: float, tail_d: str, fl_far: str, hl_far: str, fl_near: str, hl_near: str) -> str:
        # Seamless organic white cat torso + neck + rounded head + pointed ears
        torso_head = (
            f'<path d="M-10 -8.5 C-10.5 -12.8, -5.5 -14.2, 2.5 -13.6 '
            f'C4.8 -13.4, 6.0 -14.5, 6.8 -16.8 L6.8 -21.8 L10.3 -18.2 '
            f'C11.2 -18.4, 12.1 -18.3, 12.9 -18.0 L15.2 -21.5 L15.7 -16.4 '
            f'C17.4 -15.0, 17.6 -12.3, 15.8 -10.7 C14.5 -9.6, 12.6 -9.4, 10.6 -9.6 '
            f'C9.2 -7.2, 6.4 -5.8, 1.5 -5.8 L-5.5 -5.8 C-8.8 -5.8, -9.8 -6.8, -10 -8.5 Z" '
            f'fill="#ffffff" stroke="{outline}" stroke-width="1.25" stroke-linejoin="round"/>'
            f'<circle cx="13.6" cy="-13.6" r="1.0" fill="{outline}"/>'
            '<circle cx="16.3" cy="-12.1" r="0.65" fill="#8c959f"/>'
        )
        tail = (
            f'<path d="{tail_d}" fill="none" stroke="{outline}" stroke-width="3.8" stroke-linecap="round"/>'
            f'<path d="{tail_d}" fill="none" stroke="#ffffff" stroke-width="2.1" stroke-linecap="round"/>'
        )
        return (
            f'<g transform="translate(0,{body_dy:.1f})">'
            f"{tail}"
            f"{leg(hl_far, far_fur)}{leg(fl_far, far_fur)}"
            f"{torso_head}"
            f"{leg(hl_near, '#ffffff')}{leg(fl_near, '#ffffff')}"
            "</g>"
        )

    # 4-frame quadruped walk cycle (natural contact -> passing -> opposite contact -> opposite passing)
    f1 = pose(
        0.0,
        "M-9.5 -9.5 C-15 -12, -16 -19, -11.5 -21.5",
        "M4.5 -6.5 Q3.5 -3 1.5 0",
        "M-5.5 -6.5 Q-4.5 -3 -2.5 0",
        "M5.5 -6.5 Q7.5 -3 9.2 0",
        "M-7 -6.5 Q-9.5 -3 -11.2 0",
    )
    f2 = pose(
        -1.1,
        "M-9.5 -9.5 C-14.5 -13, -14.5 -20, -9.8 -22",
        "M4.5 -6.5 Q6.2 -3.2 7.2 -1.0",
        "M-6.2 -6.5 Q-6.8 -3 -6.8 0",
        "M5.2 -6.5 Q5.0 -3 4.8 0",
        "M-6.5 -6.5 Q-5.2 -3.4 -3.6 -1.1",
    )
    f3 = pose(
        0.0,
        "M-9.5 -9.5 C-15.5 -11.5, -16.5 -18.5, -12 -21",
        "M5.5 -6.5 Q7.5 -3 9.2 0",
        "M-7 -6.5 Q-9.5 -3 -11.2 0",
        "M4.5 -6.5 Q3.5 -3 1.5 0",
        "M-5.5 -6.5 Q-4.5 -3 -2.5 0",
    )
    f4 = pose(
        -1.1,
        "M-9.5 -9.5 C-15 -12.5, -15 -19.8, -10.5 -21.8",
        "M5.2 -6.5 Q5.0 -3 4.8 0",
        "M-6.5 -6.5 Q-5.2 -3.4 -3.6 -1.1",
        "M4.5 -6.5 Q6.2 -3.2 7.2 -1.0",
        "M-6.2 -6.5 Q-6.8 -3 -6.8 0",
    )

    cat_sprite = (
        '<g class="cat-pos"><g class="cat-dir"><g transform="scale(1.15)">'
        f'<ellipse cx="0" cy="1.1" rx="11.2" ry="3.1" fill="{shadow}"/>'
        f'<g class="cf1">{f1}</g>'
        f'<g class="cf2">{f2}</g>'
        f'<g class="cf3">{f3}</g>'
        f'<g class="cf4">{f4}</g>'
        "</g></g></g>"
    )

    cat_layers = {z: f'<g class="cat-z{layer_id(z)}">{cat_sprite}</g>' for z in unique_layers}
    return cat_css, cat_layers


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

    # Isometric 3D calendar terrain (53 weeks x 7 days, exact painter's order with Z-interleaved cat layers)
    dx, dy = 15.2, 8.75
    ox, oy = 156.0, 128.0
    cat_css, cat_layers = build_cat_animation(weeks, dx, dy, ox, oy, mode)

    terrain = []
    if -1 in cat_layers:
        terrain.append(cat_layers[-1])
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
        if w_idx in cat_layers:
            terrain.append(cat_layers[w_idx])
    if len(weeks) in cat_layers:
        terrain.append(cat_layers[len(weeks)])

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
  <style>.t polygon{{stroke-width:.45;stroke-linejoin:round}}{"".join(lvl_css)}{hover_css}{cat_css}</style>
  <text x="{W - 28}" y="38" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12.5" fill="{c["muted"]}">{date_start} / {date_end}</text>

  <!-- 5-axis logarithmic contribution radar -->
{radar_svg}

  <!-- 3D isometric 53-week contribution terrain with Z-sorted animated white cat -->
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
