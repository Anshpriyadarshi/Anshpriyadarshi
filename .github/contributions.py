"""Render the most recent 21 weeks of the public GitHub contribution graph."""
from datetime import date, timedelta
from html.parser import HTMLParser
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


def tint(color, factor):
    return "#" + "".join(f"{int(int(color[i:i+2],16)*factor):02x}" for i in (1,3,5))


def render(stats):
    end = max(stats)
    start = end - timedelta(days=140 + (end.weekday() + 1) % 7)
    days = [start + timedelta(days=i) for i in range((end-start).days+1)]
    counts = [stats[day][0] for day in days]
    peak = max(1, max(counts))
    total = sum(counts)
    first = start.strftime("%-d %b" if start.year == end.year else "%-d %b %Y")
    span = f"{first} – {end:%-d %b %Y}"
    colors = ["#50304d", "#935a90", "#d07189", "#ff9071", "#ffda98"]
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 328" role="img"><title>TOTAL GitHub contributions · DATES</title>
<defs><linearGradient id="bg" x2="1" y2="0.55"><stop stop-color="#251b39"/><stop offset="1" stop-color="#41213b"/></linearGradient>
<linearGradient id="light"><stop stop-color="#ff815f" stop-opacity=".04"/><stop offset=".55" stop-color="#ffac7b"/><stop offset="1" stop-color="#ff815f" stop-opacity=".04"/></linearGradient></defs>
<style>text{font-family:Inter,Arial,sans-serif;fill:#fff4e9} .s{fill:#efc7c9;font-size:15px} .base{stroke:#27172f;stroke-width:.45}
@keyframes up{from{transform:scaleY(.54)}to{transform:scaleY(1)}}
@media(prefers-reduced-motion:no-preference){.column{animation:up .66s ease-out backwards}}
</style><rect width="900" height="328" rx="18" fill="url(#bg)"/>
<path d="M33 67H867V68H33Z" fill="url(#light)"/>
<path d="M32 43l9-17h12l-9 17Zm17 0 9-17h6l-9 17Z" fill="#ff936e"/>
<text x="76" y="43" font-size="23" font-weight="bold">TOTAL contributions</text>
<text class="s" x="865" y="42" text-anchor="end">DATES</text>'''.replace("TOTAL", f"{total:,}").replace("DATES", span)]
    # Back faces first, then progressively closer rows.
    for d in range(7):
        for w in range(20, -1, -1):
            day = start + timedelta(days=w*7+d)
            if day > end:
                continue
            n, level = stats[day]
            x, y = 43+w*35+d*15, 156+d*16-w*2
            h = 3 + round(74*(n/peak)**.70)
            col = colors[level]
            svg.append(f'''<g transform="translate({x} {y})"><title>{day:%d %b} · {n}</title><g class="column" style="animation-delay:{w*35+d*15}ms">
<path class="base" fill="{tint(col,.6)}" d="M13 14l31-2v-{h}l-31 2Z"/>
<path class="base" fill="{tint(col,.8)}" d="M0 0l13 14v-{h}l-13-14Z"/>
<path class="base" fill="{col}" d="M0 -{h}l31-2 13 14-31 2Z"/></g></g>''')
    previous = -3
    for day in days:
        week = (day-start).days // 7
        if (day == start or day.day == 1) and week-previous >= 2:
            svg.append(f'<text class="s" x="{135+week*35}" y="{289-week*2}">{day:%b}</text>')
            previous = week
    svg.append('<text class="s" x="643" y="305">Less</text><text class="s" x="814" y="305">More</text>')
    for j, col in enumerate(colors):
        svg.append(f'<rect x="{689+24*j}" y="292" width="16" height="14" rx="3" fill="{col}"/>')
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    request = Request("https://github.com/users/Anshpriyadarshi/contributions",
                      headers={"User-Agent": "Anshpriyadarshi-profile", "Accept-Language": "en"})
    with urlopen(request, timeout=40) as response:
        result = render(parse_graph(response.read().decode("utf-8")))
    ET.fromstring(result)
    (Path(__file__).resolve().parents[1]/"assets/calendar.svg").write_text(result, encoding="utf-8")
