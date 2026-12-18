"""Render the Strava running card for the profile README (light + dark SVG).

Reads only aggregate numbers: year-to-date run totals and weekly run distance
for the last 12 weeks. No maps, routes, start points or activity names are
read into the card. Standard library only.

Environment: STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET, STRAVA_REFRESH_TOKEN,
STRAVA_ATHLETE_ID. Use --demo to render with sample numbers (no network).
"""
import base64, datetime as dt, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "images"
ORANGE = "#fc4c02"
RUN_TYPES = {"Run", "TrailRun", "VirtualRun"}
WEEKS = 12
THEMES = {
    "light": dict(bg="#f6f8fa", ink="#1f2328", muted="#59636e", stroke="#d0d7de", track="#eaeef2"),
    "dark": dict(bg="#161b22", ink="#e6edf3", muted="#9198a1", stroke="#30363d", track="#21262d"),
}


def api(url, data=None, token=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch():
    env = os.environ
    tok = api("https://www.strava.com/oauth/token", {
        "client_id": env["STRAVA_CLIENT_ID"], "client_secret": env["STRAVA_CLIENT_SECRET"],
        "refresh_token": env["STRAVA_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if tok.get("refresh_token") and tok["refresh_token"] != env["STRAVA_REFRESH_TOKEN"]:
        # Strava rotated the refresh token; the old one keeps working only for a while.
        print("::warning::Strava returned a new refresh token. Update the STRAVA_REFRESH_TOKEN secret "
              "by running the setup again, or the card will stop updating.")
    access = tok["access_token"]
    stats = api(f"https://www.strava.com/api/v3/athletes/{env['STRAVA_ATHLETE_ID']}/stats", token=access)
    today = dt.datetime.now(dt.timezone.utc).date()
    monday = today - dt.timedelta(days=today.weekday())
    first = monday - dt.timedelta(weeks=WEEKS - 1)
    after = int(dt.datetime.combine(first, dt.time(), dt.timezone.utc).timestamp())
    weeks = [0.0] * WEEKS
    page = 1
    while True:
        acts = api("https://www.strava.com/api/v3/athlete/activities?" + urllib.parse.urlencode(
            {"after": after, "per_page": 200, "page": page}), token=access)
        for a in acts:
            if a.get("sport_type", a.get("type")) not in RUN_TYPES:
                continue
            day = dt.date.fromisoformat(a["start_date_local"][:10])
            idx = (day - first).days // 7
            if 0 <= idx < WEEKS:
                weeks[idx] += a.get("distance", 0) / 1000
        if len(acts) < 200:
            break
        page += 1
    ytd = stats.get("ytd_run_totals", {})
    return dict(year=today.year, km=ytd.get("distance", 0) / 1000, runs=ytd.get("count", 0),
                elev=ytd.get("elevation_gain", 0), hours=ytd.get("moving_time", 0) / 3600,
                weeks=weeks, first=first, updated=today)


def demo():
    today = dt.date(2026, 12, 18)
    monday = today - dt.timedelta(days=today.weekday())
    return dict(year=2026, km=1234.5, runs=142, elev=8650, hours=118.2,
                weeks=[22, 31, 18, 40, 27, 0, 35, 29, 44, 38, 25, 12],
                first=monday - dt.timedelta(weeks=WEEKS - 1), updated=today)


def fmt(n):
    return f"{n:,.0f}".replace(",", " ")


def font(name):
    return base64.b64encode((HERE / "fonts" / f"{name}.woff2").read_bytes()).decode()


def build(theme, d, fonts):
    t = THEMES[theme]
    W, H = 1000, 300
    bx0, bx1, base, top = 540, 960, 236, 92
    n = len(d["weeks"])
    peak = max(max(d["weeks"]), 1)
    slot = (bx1 - bx0) / n
    bars = []
    for i, km in enumerate(d["weeks"]):
        h = max(3.0, (base - top) * km / peak) if km > 0 else 3.0
        x = bx0 + i * slot + slot * 0.18
        fill = ORANGE if km > 0 else t["track"]
        bars.append(f'<rect class="b" x="{x:.1f}" y="{base-h:.1f}" width="{slot*0.64:.1f}" height="{h:.1f}" '
                    f'rx="5" fill="{fill}" style="animation-delay:{i*0.07:.2f}s"><title>{km:.1f} km</title></rect>')
    if d["runs"]:
        big, line = f'{fmt(d["km"])} km', f'{d["runs"]} runs · {fmt(d["elev"])} m climbed · {d["hours"]:.0f} h moving'
    else:
        big, line = "0 km", "the shoes are resting. for now."
    first = d["first"].strftime("%-d %b")
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">',
        f'<title id="t">Running in {d["year"]}: {big}</title>',
        f'<desc id="d">{line}. Bar chart of weekly running distance for the last {n} weeks.</desc>',
        "<style>",
        f'@font-face{{font-family:"Bricolage";font-weight:200 800;src:url(data:font/woff2;base64,{fonts[0]}) format("woff2")}}',
        f'@font-face{{font-family:"Instrument";font-weight:400 700;src:url(data:font/woff2;base64,{fonts[1]}) format("woff2")}}',
        f""".big{{font-family:"Bricolage",system-ui,sans-serif;font-weight:740;font-size:76px;letter-spacing:-2px;fill:{t['ink']}}}
.line{{font-family:"Instrument",system-ui,sans-serif;font-weight:480;font-size:18px;fill:{t['muted']}}}
.col{{font-family:"Instrument",system-ui,sans-serif;font-weight:520;font-size:15px;fill:{t['muted']}}}
.dot{{fill:{ORANGE}}}
.b{{transform-box:fill-box;transform-origin:50% 100%;animation:grow .9s cubic-bezier(.3,1.5,.5,1) both}}
@keyframes grow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
@media (prefers-reduced-motion:reduce){{.b{{animation:none}}}}""",
        "</style>",
        f'<rect width="{W}" height="{H}" rx="18" fill="{t["bg"]}"/>',
        f'<circle class="dot" cx="47" cy="74" r="6"/>',
        f'<text class="col" x="62" y="79">running in {d["year"]}, on Strava</text>',
        f'<text class="big" x="38" y="170">{big}</text>',
        f'<text class="line" x="40" y="212">{line}</text>',
        f'<text class="col" x="{bx0}" y="79">last {n} weeks</text>',
        f'<line x1="{bx0}" y1="{base+0.5}" x2="{bx1}" y2="{base+0.5}" stroke="{t["stroke"]}"/>',
        *bars,
        f'<text class="col" x="{bx0}" y="{base+30}">week of {first}</text>',
        f'<text class="col" x="{bx1}" y="{base+30}" text-anchor="end">this week</text>',
        f'<text class="col" x="40" y="{base+30}" style="font-size:13px">updated {d["updated"].isoformat()}</text>',
        "</svg>"])


def main():
    d = demo() if "--demo" in sys.argv else fetch()
    fonts = (font("BricolageGrotesque"), font("InstrumentSans"))
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else OUT
    out.mkdir(parents=True, exist_ok=True)
    for th in THEMES:
        (out / f"strava-{th}.svg").write_text(build(th, d, fonts))
    print(f"strava card: {d['runs']} runs, {d['km']:.0f} km this year")


if __name__ == "__main__":
    main()
