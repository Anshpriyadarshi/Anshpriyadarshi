"""Render public GitHub commit totals, daily streak and 14-day history."""
from collections import Counter
from datetime import datetime, timedelta
from json import load
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

USER = "Anshpriyadarshi"
IST = ZoneInfo("Asia/Kolkata")
DAY = timedelta(days=1)


def current_streak(counts, today):
    # Give the author until midnight IST to continue yesterday's streak.
    last = today if counts.get(today, 0) else today - DAY
    cursor = last
    while counts.get(cursor, 0):
        cursor -= DAY
    return (last - cursor).days, last


def fetch(today):
    """Restart the search if GitHub times out or returns partial results."""
    for attempt, page_size in enumerate((100, 80, 60, 50)):
        try:
            return search(today, page_size)
        except (URLError, TimeoutError, IncompleteSearch):
            if attempt == 3:
                raise
            sleep(3 * 2**attempt)


class IncompleteSearch(RuntimeError):
    pass


def search(today, page_size):
    """Use the all-time search total and page back until the streak has a gap."""
    base_query = f"author:{USER} is:public"
    query = base_query
    total = None
    seen = {}
    page = 1
    while True:
        params = urlencode({"q": query, "sort": "author-date", "order": "desc",
                            "per_page": page_size, "page": page})
        req = Request("https://api.github.com/search/commits?" + params,
                      headers={"Accept": "application/vnd.github+json",
                               "User-Agent": "Anshpriyadarshi-profile-chart"})
        with urlopen(req, timeout=45) as response:
            data = load(response)
        if data["incomplete_results"]:
            raise IncompleteSearch("Incomplete search. Keep the previous chart.")
        if total is None:
            total = data["total_count"]
        for row in data["items"]:
            if row["repository"]["private"]:
                raise RuntimeError("Expected public results only.")
            stamp = row["commit"]["author"]["date"]
            date = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            seen[row["sha"]] = date.astimezone(IST)
        counts = Counter(stamp.date() for stamp in seen.values())
        length, last = current_streak(counts, today)
        cutoff = min(today - 13*DAY, last - length*DAY)
        if page*page_size >= data["total_count"] or (seen and min(counts) < cutoff):
            return total, counts
        if page == 10:
            # Continue by date if a long streak exceeds a search window.
            until = min(seen.values()).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
            next_query = f"{base_query} author-date:<={until}"
            if next_query == query:
                raise RuntimeError("Could not page back through commits.")
            query, page = next_query, 1
        else:
            page += 1


def span(first, last):
    fmt = "%d %b" if first.year == last.year else "%d %b %Y"
    return f"{first.strftime(fmt)} – {last:%d %b %Y}"


def render(today, total, counts):
    days = [today - i*DAY for i in reversed(range(14))]
    values = [counts.get(day, 0) for day in days]
    high = max(1, max(values))
    recent = sum(values)
    streak, last = current_streak(counts, today)
    first = last - (streak-1)*DAY
    unit = "day" if streak == 1 else "days"
    dates = span(first, last) if streak > 1 else (last.strftime("%d %b %Y") if streak else "No active streak")
    summary = ", ".join(f"{day:%d %b} {n}" for day, n in zip(days, values))
    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 896 412" width="896" height="412" role="img" aria-labelledby="title desc">
<title id="title">{total:,} public commits · {streak} {unit} in the current streak</title>
<desc id="desc">Public commits indexed by GitHub, grouped by author date in India time. {recent} in the last 14 days. {summary}.</desc>
<defs>
 <linearGradient id="header" x1="0" x2="1" y1="0" y2=".25">
  <stop stop-color="#101d36"/><stop offset=".52" stop-color="#152542"/><stop offset="1" stop-color="#103139"/>
 </linearGradient>
 <linearGradient id="blue" x2="0" y2="1"><stop stop-color="#769bfa"/><stop offset="1" stop-color="#456bd5"/></linearGradient>
 <linearGradient id="mint" x2="0" y2="1"><stop stop-color="#46d6be"/><stop offset="1" stop-color="#109688"/></linearGradient>
</defs>
<style>
text{{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums;fill:#162942}}
.frame{{fill:#fbfcfe;stroke:#dce5f0}} .line{{stroke:#dce5f0;stroke-dasharray:4 5}}
.label{{fill:#cedaea;font-weight:600;font-size:15px;letter-spacing:1.6px}}
.big{{font-weight:700;letter-spacing:-1.6px;fill:#f8fbff;font-size:50px}}
.sub{{font-size:15px;fill:#bfcee3}} .caption{{font-size:15px;fill:#566981}}
.num{{font-weight:600;font-size:16px}} .active{{fill:#08796c}} .zero{{fill:#cdd8e7}}
@media(prefers-color-scheme:dark){{
 .frame{{fill:#101925;stroke:#29374c}} .line{{stroke:#29374c}} text{{fill:#e6eefb}}
 .caption{{fill:#aebed5}} .active{{fill:#65dfc7}} .zero{{fill:#445269}}
}}
@keyframes rise{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
@keyframes trace{{from{{stroke-dashoffset:1}}to{{stroke-dashoffset:0}}}}
@media(prefers-reduced-motion:no-preference){{
 .bar{{transform-origin:0 342px;animation:rise .75s cubic-bezier(.2,.7,.25,1) backwards}}
 .trace{{stroke-dasharray:1;animation:trace 1.35s ease-out both}}
}}
</style>
<rect class="frame" x="1" y="1" width="894" height="410" rx="19"/>
<path fill="url(#header)" d="M20 0H876Q896 0 896 20V152H0V20Q0 0 20 0"/>
<path d="M448 26V126" stroke="#fff" stroke-opacity=".16"/>
<text class="label" x="32" y="38">TOTAL COMMITS</text>
<text class="big" x="30" y="94">{total:,}</text>
<text class="sub" x="32" y="126">Public repositories · All time</text>
<g fill="none" stroke="#96baff" stroke-width="3.5" stroke-linecap="round">
 <circle cx="369" cy="76" r="41" fill="#213960" stroke="none"/>
 <path class="trace" pathLength="1" d="M356 96V56M356 86C356 72 382 84 382 65"/>
 <g fill="#213960"><circle cx="356" cy="56" r="5"/><circle cx="356" cy="96" r="5"/><circle cx="382" cy="60" r="5"/></g>
</g>
<text class="label" x="480" y="38">CURRENT STREAK</text>
<text class="big" x="478" y="94">{streak:,}<tspan dx="10" font-size="25" letter-spacing="0" fill="#7de9d4">{unit}</tspan></text>
<text class="sub" x="480" y="126">{dates}</text>
<g transform="translate(817 76)">
 <circle r="41" fill="#164349"/>
 <path d="M-4-25C-1-11-18-8-18 6A18 18 0 0 0 18 6C18-2 14-8 10-11Q11-3 6-2Q8-15-4-25Z" fill="#79e8d2"/>
 <path d="M0 21C-10 18-9 10-2 3Q-2 9 1 9L5 4C11 13 7 19 0 21Z" fill="#164349"/>
</g>
<text x="30" y="190" font-size="19" font-weight="700">{recent:,} commit{"s" if recent != 1 else ""} in 14 days</text>
<text class="caption" x="866" y="189" text-anchor="end">{span(days[0],today)} · IST</text>
<path class="line" d="M30 236H866 M30 289H866 M30 342H866"/>''']
    for i, (day, n) in enumerate(zip(days, values)):
        x = 58 + 60*i
        height = max(5, round(106*n/high)) if n else 3
        y = 342-height
        active = first <= day <= last
        accent = " active" if active else ""
        fill = "mint" if active else "blue"
        style = f'class="bar" fill="url(#{fill})" style="animation-delay:{i*60}ms"' if n else 'class="zero"'
        svg.append(f'''<g text-anchor="middle">
<rect {style} x="{x-16}" y="{y}" width="32" height="{height}" rx="{min(5,height/2)}"/>
<text class="num{accent}" x="{x}" y="{y-10}">{n}</text>
<text class="caption" x="{x}" y="367">{day:%a}</text>
<text class="num{accent}" x="{x}" y="390">{day:%d}</text>
</g>''')
    return "\n".join(svg+["</svg>",""])


if __name__ == "__main__":
    today = datetime.now(IST).date()
    chart = render(today, *fetch(today))
    (Path(__file__).resolve().parents[1] / "daily-commits.svg").write_text(chart, encoding="utf-8")
