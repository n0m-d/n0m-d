"""Generate the line-art HUD banner. Usage: GITHUB_TOKEN=... python art.py <user> <out.svg>"""
import base64, json, math, os, random, sys, urllib.request

W, H = 900, 420
WHITE, DIM, GRID, FRAME = "#ffffff", "#8a8a8a", "#1c1c1c", "#6b6b6b"
L, T, R, B, C = 40, 40, 860, 380, 22  # frame edges and corner chamfer


def hexagon(cx, cy, s, rot=0):
    return " ".join("%.1f,%.1f" % (cx + s * math.cos(k * math.pi / 3 + rot), cy + s * math.sin(k * math.pi / 3 + rot)) for k in range(6))


def frame_path():
    return f"M{L + C} {T}H{R - C}L{R} {T + C}V{B - C}L{R - C} {B}H{L + C}L{L} {B - C}V{T + C}Z"


def big_grid():
    """Faint large hexes behind everything, as texture."""
    s, out = 44, []
    for col in range(-1, 22):
        for row in range(-1, 6):
            out.append(f'<polygon points="{hexagon(L + col * s * 1.5, T + row * s * math.sqrt(3) + (col % 2) * s * math.sqrt(3) / 2, s)}"/>')
    return f'<g clip-path="url(#inside)" fill="none" stroke="{GRID}" stroke-width="1">{"".join(out)}</g>'


def honeycomb(ccx=300, ccy=210):
    """Outline cells rippling outward from the warning core, with ragged gaps."""
    rnd = random.Random(9)  # fixed seed: same gaps every run
    # layered sine "noise": where it peaks, cells drop out in ragged blobs
    noise = lambda x, y: (math.sin(x * .031 + 1.3) * math.sin(y * .047 + .7) + .6 * math.sin(x * .073 + y * .051 + 2.1)
                          + .4 * math.sin(x * .13 - y * .09 + .4) + .3 * math.sin(y * .11 - x * .02))
    s, out = 15, []
    for col in range(-18, 19):
        for row in range(-8, 9):
            cx = ccx + col * s * 1.5
            cy = ccy + row * s * math.sqrt(3) + (col % 2) * s * math.sqrt(3) / 2
            dist = math.hypot(cx - ccx, cy - ccy)
            if dist > 50 and 226 < cx < 610 and T + 14 < cy < B - 14 and \
                    noise(cx, cy) < .45 + rnd.uniform(-.3, .3) and rnd.random() > .08:
                out.append(f'<polygon points="{hexagon(cx, cy, s - 2)}" class="cell" style="animation-delay:{dist / 90:.2f}s"/>')
    return (f'<g stroke="{WHITE}" stroke-width="1">{"".join(out)}</g>'
            f'<polygon points="{hexagon(ccx, ccy, 44)}" fill="#000" stroke="{WHITE}" stroke-width="1.6" class="alarm"/>'
            f'<polygon points="{hexagon(ccx, ccy, 52)}" fill="none" stroke="{DIM}" stroke-dasharray="3 5"/>'
            f'<text x="{ccx}" y="{ccy + 10}" text-anchor="middle" class="kanji alarm">警告</text>')


def fetch_weeks(user, token):
    """Contribution counts per calendar week (Sun..Sat) for the last year, oldest first; the first and last weeks may be partial."""
    q = "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{contributionCount}}}}}}"
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": q, "variables": {"u": user}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "hud-banner"})
    body = json.load(urllib.request.urlopen(req))
    if "errors" in body:
        sys.exit(f"graphql error: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [[d["contributionCount"] for d in w["contributionDays"]] for w in weeks]


PW, PH = 150, 70  # terminal panel size


def panel(x, y, inner):
    c = 8
    box = f"M{x + c} {y}H{x + PW}V{y + PH - c}L{x + PW - c} {y + PH}H{x}V{y + c}Z"
    cid = f"panel{int(y)}"
    return (f'<clipPath id="{cid}"><path d="{box}"/></clipPath><path d="{box}" fill="#000" stroke="{DIM}"/>'
            f'<g clip-path="url(#{cid})">{inner}</g><path d="M{x} {y + PH + 6}H{x + 24}" stroke="{WHITE}" stroke-width="2"/>')


def activity(x, y, weeks):
    """Weekly contributions over the year: a light pulse flows along the line; the peak week pings."""
    weeks = [sum(w) for w in weeks][-52:]
    peak = max(weeks + [1])
    pts = [(x + 6 + i * (PW - 12) / max(len(weeks) - 1, 1), y + PH - 8 - c / peak * (PH - 18)) for i, c in enumerate(weeks)]
    line = " ".join("%.1f,%.1f" % p for p in pts)
    area = f"{x + 6},{y + PH} {line} {x + PW - 6},{y + PH}"
    d = "M" + "L".join("%.1f %.1f" % p for p in pts)
    px, py = pts[weeks.index(max(weeks))]
    # pulse: one dash per unit pathLength, so offset 1 == offset 0 and the loop never jumps
    return panel(x, y, f'''<polygon points="{area}" fill="{WHITE}" fill-opacity=".08"/>
<path d="{d}" fill="none" stroke="{WHITE}" stroke-opacity=".55" stroke-width="1.2" stroke-linejoin="round"/>
<path d="{d}" pathLength="1" fill="none" stroke="{WHITE}" stroke-width="3" stroke-linecap="round" class="pulse" filter="url(#bloom)"/>
<path d="{d}" pathLength="1" fill="none" stroke="{WHITE}" stroke-width="1.6" stroke-linecap="round" class="pulse"/>
<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="none" stroke="{WHITE}" class="ping"/>''')


def grid(x, y, weeks):
    """Last 26 calendar weeks as a mini contribution grid (row = weekday); a sweep lights each column in turn."""
    weeks, cell, gap = weeks[-26:], 4, 1.4
    recent = [c for w in weeks for c in w]
    peak = sorted(recent)[int(len(recent) * .9)] or 1  # 90th percentile so one huge day doesn't wash out the rest
    ox, oy = x + (PW - 26 * (cell + gap)) / 2, y + (PH - 7 * (cell + gap)) / 2
    cols = []
    for wk, week in enumerate(weeks):
        top = 7 - len(week) if wk == 0 else 0  # a partial first week ends on Saturday, so shift it down
        cells = "".join(f'<rect x="{ox + wk * (cell + gap):.1f}" y="{oy + (top + d) * (cell + gap):.1f}" width="{cell}" height="{cell}" '
                        f'fill-opacity="{.12 if c == 0 else .35 + .65 * min(c / peak, 1):.2f}"/>'
                        for d, c in enumerate(week))
        cols.append(f'<g class="col" style="animation-delay:{wk * .12:.2f}s">{cells}</g>')
    return panel(x, y, f'<g fill="{WHITE}">{"".join(cols)}</g>')


def bars(x, y, days):
    """Last 30 days as equalizer bars that bob gently around their real height."""
    recent = days[-30:]
    peak = max(recent + [1])
    step = (PW - 12) / 30
    out = "".join(f'<rect x="{x + 6 + i * step:.1f}" y="{y + PH - 8 - max(1.5, c / peak * (PH - 18)):.1f}" width="{step - 1.4:.1f}" '
                  f'height="{max(1.5, c / peak * (PH - 18)):.1f}" class="bob" style="animation-delay:-{i * .37 % 3:.2f}s"/>'
                  for i, c in enumerate(recent))
    return panel(x, y, f'<path d="M{x} {y + PH - 8}H{x + PW}" stroke="{WHITE}" stroke-opacity=".2"/><g fill="{WHITE}">{out}</g>')


def mech(x=586, y=10, h=420):
    """Line-art figure from assets/mech.png (white lines on transparent), embedded so GitHub's <img> can show it."""
    path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "mech.png")
    data = base64.b64encode(open(path, "rb").read()).decode()
    w = round(h * 478 / 640)  # mech.png is 478x640
    img = f'x="{x}" y="{y}" width="{w}" height="{h}" href="data:image/png;base64,{data}"'
    return f'''<image {img} class="aura" filter="url(#bloom)"/>
<image {img}/>
<g transform="translate({x + 120},{y + 113}) rotate(-24)">
  <ellipse rx="34" ry="10" fill="{WHITE}" class="flare" filter="url(#bloom)"/>
  <ellipse rx="19" ry="4" fill="{WHITE}" class="eye"/>
</g>'''


def frame():
    hatch = lambda x, y0, y1: "".join(f'<line x1="{x - 3}" y1="{y + 4}" x2="{x + 3}" y2="{y}"/>' for y in range(y0, y1, 7))
    plus = lambda x, y: f'<path d="M{x - 4} {y}H{x + 4}M{x} {y - 4}V{y + 4}"/>'
    return (f'<g fill="none" stroke="{FRAME}" stroke-width="2"><path d="{frame_path()}"/>'
            f'{hatch(L - 10, 140, 280)}{hatch(R + 10, 120, 300)}'
            f'{plus(L + 60, T - 12)}{plus(L + 76, T - 12)}{plus(R - 60, B + 12)}{plus(R - 76, B + 12)}{plus(R + 12, B - 60)}</g>')


def render(weeks):
    days = [c for w in weeks for c in w]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>
  .kanji {{ font-family: "Noto Serif CJK JP", "Yu Mincho", "Hiragino Mincho ProN", serif; font-size: 26px; font-weight: 900; fill: {WHITE}; }}
  .cell {{ fill: {WHITE}; fill-opacity: 0; stroke-opacity: .3; animation: ripple 9s ease-out infinite; }}
  .alarm {{ animation: alarm 2.4s ease-in-out infinite; }}
  .aura {{ animation: aura 7s ease-out infinite; }}
  .eye {{ animation: eye 1.4s ease-in-out infinite; }}
  .flare {{ animation: flare 7s ease-out infinite; }}
  .pulse {{ stroke-dasharray: .12 .88; animation: pulse 6s linear infinite; }}
  .ping {{ transform-box: fill-box; transform-origin: center; animation: ping 2.4s ease-out infinite; }}
  .col {{ opacity: .6; animation: col 9s ease-out infinite; }}
  .bob {{ transform-box: fill-box; transform-origin: bottom; animation: bob 3s ease-in-out infinite; }}
  @keyframes pulse {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
  @keyframes ping {{ 0% {{ transform: scale(1); opacity: 1; }} 100% {{ transform: scale(3.5); opacity: 0; }} }}
  @keyframes col {{ 0%,100% {{ opacity: .6; }} 3% {{ opacity: 1; }} 12% {{ opacity: .6; }} }}
  @keyframes bob {{ 0%,100% {{ transform: scaleY(1); }} 50% {{ transform: scaleY(.7); }} }}
  @keyframes ripple {{ 0% {{ fill-opacity: 0; stroke-opacity: .25; }} 4% {{ fill-opacity: .22; stroke-opacity: 1; }} 14%,100% {{ fill-opacity: 0; stroke-opacity: .25; }} }}
  @keyframes alarm {{ 0%,100% {{ opacity: .4; }} 50% {{ opacity: 1; }} }}
  @keyframes aura {{ 0%,55% {{ opacity: .15; }} 62% {{ opacity: .9; }} 85%,100% {{ opacity: .15; }} }}
  @keyframes eye {{ 0%,100% {{ opacity: .7; }} 50% {{ opacity: 1; }} }}
  @keyframes flare {{ 0%,55% {{ opacity: .35; transform: scale(1); }} 62% {{ opacity: 1; transform: scale(1.6); }} 85%,100% {{ opacity: .35; transform: scale(1); }} }}
</style>
<defs>
<filter id="bloom" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter><clipPath id="inside"><path d="{frame_path()}"/></clipPath></defs>
<rect width="{W}" height="{H}" fill="#000"/>
{big_grid()}
{frame()}
{honeycomb()}
{activity(58, 60, weeks)}
{grid(58, 168, weeks)}
{bars(58, 276, days)}
{mech()}
</svg>'''


if __name__ == "__main__":
    # usage: GITHUB_TOKEN=... python art.py <user> <out.svg>
    weeks = fetch_weeks(sys.argv[1], os.environ["GITHUB_TOKEN"])
    with open(sys.argv[2], "w") as f:
        f.write(render(weeks))
