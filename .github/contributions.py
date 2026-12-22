"""Render the most recent 21 weeks of the public GitHub contribution graph."""
from datetime import date, timedelta
from html.parser import HTMLParser
from math import cos, pi, radians, sin
from pathlib import Path
from urllib.request import Request, urlopen
import re
import xml.etree.ElementTree as ET


class ContributionGraph(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.totals = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and a.get("data-date") and a.get("data-level") is not None:
            self.cells[a["id"]] = date.fromisoformat(a["data-date"]), int(a["data-level"])
        if tag == "tool-tip":
            self.tooltip = a.get("for")

    def handle_data(self, data):
        if self.tooltip:
            match = re.match(r"(No|[0-9,]+) contributions? on ", data.strip())
            if match:
                number = match.group(1)
                self.totals[self.tooltip] = 0 if number == "No" else int(number.replace(",", ""))

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None


def parse_graph(page):
    graph = ContributionGraph()
    graph.feed(page)
    graph.close()
    days = {day: (graph.totals[key], level) for key, (day, level) in graph.cells.items()
            if key in graph.totals}
    if not days or len(days) < 140 or max(days) != max(d for d, _ in graph.cells.values()):
        raise ValueError("Incomplete calendar from GitHub. Keep the last valid SVG.")
    return days


# Orthographic camera. Rotate the grid around its centre, then foreshorten
# the depth axis. The wall and roof transforms keep every tower upright.

TILT = .54
PITCH = 36
SIDE = 31
ANGLE = 28
PALETTE = [
    ("#694469", "#4c3259", "#412545", "#281933", "#39213d", "#241529"),
    ("#ce94dd", "#a96fb9", "#a2579b", "#5b306b", "#773e84", "#40244e"),
    ("#ffadb0", "#f27592", "#f46c88", "#973960", "#bd476a", "#632652"),
    ("#ffda98", "#ff955d", "#ff9150", "#d84343", "#fa5d43", "#872c4b"),
    ("#ffffde", "#ffde83", "#ffdf75", "#ff7939", "#ffa336", "#cb4d2c"),
]


def camera(deg):
    a = radians(deg)
    # Vertical unit vector in the local coordinates of the ground plane.
    x, y = -sin(a)/TILT, cos(a)/TILT
    return {
        "orbit": f"rotate({-deg}deg)",
        "front": f"matrix(1,0,{x:.6f},{y:.6f},0,0)",
        "side": f"matrix(0,1,{x:.6f},{y:.6f},0,0)",
        "roof": f"translate(calc(var(--h) * {-x:.6f}),calc(var(--h) * {-y:.6f}))",
        "label": f"rotate({deg}deg) scaleY({1/TILT:.6f})",
    }


def motion():
    # Sine-spaced views slow the camera at the ends of the arc.
    frames = [camera(round(27-9*cos(i*pi/10), 3)) for i in range(11)]
    rules = []
    for name, default in camera(ANGLE).items():
        keys = "".join(f"{10*i}%{{transform:{values[name]}}}" for i, values in enumerate(frames))
        rules.append(f".{name}{{transform:{default}}}@keyframes {name}{{{keys}}}")
        rules.append(f"@media(prefers-reduced-motion:no-preference){{.{name}{{animation:{name} 9s linear -4.8s infinite alternate}}}}")
    return "\n".join(rules)


def gradient(name, c1, c2):
    return (f'<linearGradient id="{name}" x2="0" y2="1"><stop stop-color="{c1}"/>'
            f'<stop offset="1" stop-color="{c2}"/></linearGradient>')


def block(width, depth, height, level):
    # Two shaded walls meet the top face. A narrow lit rim separates
    # neighbouring days even when they have the same contribution count.
    w, d, h = width, depth, height
    return (f'<g style="--h:{h}px">'
            f'<g class="side"><path fill="url(#s{level})" d="M0 0h{d}v-{h}H0Z"/></g>'
            f'<g transform="translate(0 {d})"><g class="front">'
            f'<path fill="url(#f{level})" d="M0 0h{w}v-{h}H0Z"/>'
            f'<path stroke="#ffefcb" opacity=".38" d="M.5 0v-{h}"/></g></g>'
            f'<g class="roof"><rect width="{w}" height="{d}" rx="1" fill="url(#t{level})"/>'
            f'<path fill="none" stroke="#fff5cc" opacity=".52" d="M0 0V{d}H{w}"/></g></g>')


def render(stats):
    end = max(stats)
    start = end - timedelta(days=140 + (end.weekday() + 1) % 7)
    days = [start + timedelta(days=i) for i in range((end-start).days+1)]
    counts = [stats[day][0] for day in days]
    peak = max(1, max(counts))
    total = sum(counts)
    first = start.strftime("%-d %b" if start.year == end.year else "%-d %b %Y")
    span = f"{first} – {end:%-d %b %Y}"
    # Include headroom for the tallest day at any point in the camera arc.
    blocks = []
    centre = 300
    for day in days:
        week, weekday = divmod((day-start).days, 7)
        x, y = (week-10)*PITCH - SIDE//2, (weekday-3)*PITCH - SIDE//2
        n, level = stats[day]
        h = 5 + round(122*(n/peak)**.63)
        for angle in range(18, 37):
            a = radians(angle)
            centre = max(centre, round(87+h+TILT*((x+SIDE)*sin(a)-y*cos(a))))
        blocks.append((weekday, -week, x, y, day, n, level, h))
    height = centre+237
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" role="img">
<title>{total:,} GitHub contributions · {span}</title>
<desc>21 weeks of daily contributions. Taller columns represent more contributions.</desc>
<defs>
<linearGradient id="bg" x2="1" y2=".75"><stop stop-color="#211932"/><stop offset="1" stop-color="#42203b"/></linearGradient>
<radialGradient id="sky" cx=".15" cy=".32" r=".8"><stop stop-color="#f16346" stop-opacity=".31"/><stop offset=".52" stop-color="#a44069" stop-opacity=".13"/><stop offset="1" stop-color="#301f3b" stop-opacity="0"/></radialGradient>
<linearGradient id="light"><stop stop-color="#ff815f" stop-opacity=".04"/><stop offset=".55" stop-color="#ffac7b"/><stop offset="1" stop-color="#ff815f" stop-opacity=".04"/></linearGradient>
<filter id="blur" x="-.3" y="-.5" width="1.6" height="2"><feGaussianBlur stdDeviation="15"/></filter>
<style>
text{{font-family:Inter,Arial,sans-serif;fill:#fff4e9}}.s{{fill:#f2cbd1;font-size:15px}}
{motion()}
</style>''']
    for level, palette in enumerate(PALETTE):
        for i, face in enumerate("tfs"):
            svg.append(gradient(face+str(level), *palette[2*i:2*i+2]))
    # Reuse identical blocks to keep the SVG small.
    for level, h in sorted({b[-2:] for b in blocks}):
        svg.append(f'<g id="day{level}-{h}">{block(SIDE,SIDE,h,level)}</g>')
    svg.append(f'''</defs>
<rect width="900" height="{height}" rx="18" fill="url(#bg)"/>
<rect width="900" height="{height}" rx="18" fill="url(#sky)"/>
<path d="M33 67H867V68H33Z" fill="url(#light)"/>
<path d="M32 43l9-17h12l-9 17Zm17 0 9-17h6l-9 17Z" fill="#ff936e"/>
<text x="76" y="43" font-size="23" font-weight="bold">{total:,} contributions</text>
<text class="s" x="865" y="42" text-anchor="end">{span}</text>
<g transform="translate(450 {centre}) scale(1 {TILT})"><g class="orbit">
<rect x="-389" y="-101" width="778" height="273" fill="#0d0919" opacity=".83" filter="url(#blur)"/>
<g transform="translate(-385 -133)">
<g class="side"><path fill="#1a1128" d="M0 0h266v17H0Z"/><path stroke="#a14a76" stroke-width="2" d="M0 10h266"/></g>
<g transform="translate(0 266)"><g class="front"><path fill="#2c1936" d="M0 0h770v17H0Z"/><path stroke="#ff915b" stroke-width="2" d="M0 10h770"/></g></g>
<rect width="770" height="266" fill="#2a182f" stroke="#be6080" stroke-width="1.5"/></g>''')
    # Draw far rows before near rows, from right to left within each row.
    for _, _, x, y, day, n, level, h in sorted(blocks):
        svg.append(f'<g><title>{day:%d %b} · {n}</title><use href="#day{level}-{h}" x="{x}" y="{y}"/></g>')
    previous = -3
    for day in days:
        week = (day-start).days // 7
        if (day == start or day.day == 1) and week-previous >= 2:
            svg.append(f'<g transform="translate({(week-10)*PITCH} 208)"><text class="label s" text-anchor="middle">{day:%b}</text></g>')
            previous = week
    svg.append(f'</g></g><g transform="translate(0 {height-31})"><text class="s" x="643">Less</text><text class="s" x="814">More</text>')
    for i in range(5):
        svg.append(f'<rect x="{689+24*i}" y="-13" width="16" height="14" rx="3" fill="url(#t{i})"/>')
    return "\n".join(svg + ["</g></svg>", ""])


if __name__ == "__main__":
    request = Request("https://github.com/users/Anshpriyadarshi/contributions",
                      headers={"User-Agent": "Anshpriyadarshi-profile", "Accept-Language": "en"})
    with urlopen(request, timeout=40) as response:
        result = render(parse_graph(response.read().decode("utf-8")))
    ET.fromstring(result)
    (Path(__file__).resolve().parents[1]/"assets/calendar.svg").write_text(result, encoding="utf-8")
