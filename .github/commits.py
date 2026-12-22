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
 <linearGradient id="panel" x2="1" y2=".45"><stop stop-color="#201a32"/><stop offset="1" stop-color="#301d36"/></linearGradient>
 <linearGradient id="sky" x2="0" y2="1"><stop stop-color="#44285e"/><stop offset=".48" stop-color="#ad4e70"/><stop offset=".83" stop-color="#fa8662"/><stop offset="1" stop-color="#ffc67d"/></linearGradient>
 <linearGradient id="shade"><stop stop-color="#251b39"/><stop offset=".45" stop-color="#341e37"/><stop offset=".58" stop-color="#41213e" stop-opacity=".95"/><stop offset=".77" stop-color="#42203c" stop-opacity="0"/></linearGradient>
 <linearGradient id="sun" x2="0" y2="1"><stop stop-color="#fff9d4"/><stop offset="1" stop-color="#ffad5d"/></linearGradient>
 <linearGradient id="dusk" x2="0" y2="1"><stop stop-color="#dc9fd7"/><stop offset="1" stop-color="#98629d"/></linearGradient>
 <linearGradient id="sunset" x2="0" y2="1"><stop stop-color="#ffcf90"/><stop offset=".95" stop-color="#ff775a"/></linearGradient>
 <clipPath id="header"><path d="M20 0H876Q896 0 896 20V152H0V20Q0 0 20 0Z"/></clipPath>
 <g id="coupe">
  <path fill="currentColor" d="M0-16L30-20L46-27Q66-34 86-20L106-16L118-9L120-3H6L0-8Z"/>
  <path fill="#201a32" d="M33-19L51-27H65L80-19ZM6-5H117V-2H6ZM31-14L56-15L39-8Z"/>
  <path fill="#fff8d8" d="M97-16L113-11L105-11Z"/><path d="M0-14H10" stroke="#ff563f" stroke-width="3"/>
  <path d="M-50-14H0" stroke="#ff8463" stroke-width="1.5" opacity=".6"/>
  <g fill="#1c1425" stroke="#d3bdd1"><circle cx="20" cy="-8" r="8"/><circle cx="91" cy="-8" r="8"/></g>
  <g fill="#c7bad3"><circle cx="20" cy="-8" r="4"/><circle cx="91" cy="-8" r="4"/></g>
 </g>
</defs>
<style>
text{{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums;fill:#fff3e3}}
.frame{{fill:url(#panel);stroke:#59354e}} .line{{stroke:#65405a;stroke-dasharray:4 5}}
.label{{fill:#ffd2b6;font-weight:600;font-size:15px;letter-spacing:1.6px}}
.big{{font-weight:700;letter-spacing:-1.6px;fill:#fff4e9;font-size:50px}}
.sub{{font-size:15px;fill:#efcbd0}} .caption{{font-size:15px;fill:#dfbdd0}}
.num{{font-weight:600;font-size:16px}} .active{{fill:#ffbf86}} .zero{{fill:#815a77}}
@keyframes rise{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
@keyframes race{{from{{transform:translateX(-385px)}}to{{transform:translateX(350px)}}}}
@media(prefers-reduced-motion:no-preference){{
 .bar{{transform-origin:0 342px;animation:rise .75s cubic-bezier(.2,.7,.25,1) backwards}}
 .far{{animation:race 5s linear -3.27s infinite}}
 .near{{animation:race 5s cubic-bezier(.55,.28,.5,.9) -2.42s infinite}}
}}
</style>
<rect class="frame" x="1" y="1" width="894" height="410" rx="19"/>
<g clip-path="url(#header)">
 <rect width="896" height="152" fill="url(#sky)"/>
 <g fill="#ffd391"><circle cx="757" cy="77" r="71" opacity=".1"/><circle cx="757" cy="77" r="56" opacity=".22"/><circle cx="757" cy="77" r="44" fill="url(#sun)"/></g>
 <path d="M640 54H730M680 62H749M779 47H831M789 41H818" stroke="#ffd6aa" stroke-width="1.4" opacity=".58"/>
 <path d="M565 28h2m68-7h2m-42 26h2m112-33h2m84 3h2m40 6h2m27 11h2" stroke="#fff1ca" stroke-width="2"/>
 <path fill="#a14a62" d="M530 134V74H620V92H643V69H659V81H681V94H701V83H716V96H733V88H749V101H782V86H797V70H813V93H862V62H896V134Z"/>
 <path fill="#673353" d="M553 133V65H579V55H599V91H624V75H639V101H661V87H674V61H695V103H715V92H728V108H762V98H778V108H808V72H822V51H843V81H858V62H878V93H896V133Z"/>
 <path d="M684 62V47M833 55V31M866 65V49" stroke="#673353" stroke-width="2"/>
 <path fill="#2c1b36" d="M510 135V85H579V96H603V82H628V102H646V93H659V109H690V88H705V107H726V102H744V115H769V105H786V93H798V81H816V104H838V74H857V82H875V50H896V135Z"/>
 <path stroke="#ffbb85" stroke-width="3" stroke-dasharray="3 6" opacity=".8" d="M616 90v15M624 98v13M679 66v14M690 75v11M697 94v14M733 108v8M804 86v19M811 96v17M827 58v24M836 62v10M844 79v26M852 88v19M882 59v24M889 68v19"/>
 <rect y="131" width="896" height="21" fill="#21172c"/>
 <path d="M500 131H896" stroke="#ff9066"/><path d="M490 141H896" stroke="#eaa476" stroke-opacity=".55" stroke-dasharray="18 17"/>
 <g class="far"><use href="#coupe" transform="translate(736 134) scale(.67)" color="#61d9f3"/></g>
 <g class="near"><use href="#coupe" transform="translate(627 148) scale(.82)" color="#ff6f34"/></g>
 <rect width="896" height="152" fill="url(#shade)"/>
</g>
<path d="M278 26V126" stroke="#ffc097" stroke-opacity=".32"/>
<path fill="none" stroke="#ffab78" stroke-width="2" d="M30 32h6m10 0h6m-6 0a5 5 0 1 1-10 0a5 5 0 1 1 10 0"/>
<text class="label" x="62" y="38">TOTAL COMMITS</text>
<text class="big" x="30" y="94">{total:,}</text>
<text class="sub" x="32" y="126">Public repositories · All time</text>
<g transform="translate(319 32) scale(.45)">
 <path d="M-4-25C-1-11-18-8-18 6A18 18 0 0 0 18 6C18-2 14-8 10-11Q11-3 6-2Q8-15-4-25Z" fill="#ff8966"/>
 <path d="M0 21C-10 18-9 10-2 3Q-2 9 1 9L5 4C11 13 7 19 0 21Z" fill="#ffe2a3"/>
</g>
<text class="label" x="340" y="38">CURRENT STREAK</text>
<text class="big" x="308" y="94">{streak:,}<tspan dx="10" font-size="25" letter-spacing="0" fill="#ffd08a">{unit}</tspan></text>
<text class="sub" x="310" y="126">{dates}</text>
<text x="30" y="190" font-size="19" font-weight="700">{recent:,} commit{"s" if recent != 1 else ""} in 14 days</text>
<text class="caption" x="866" y="189" text-anchor="end">{span(days[0],today)} · IST</text>
<path class="line" d="M30 236H866 M30 289H866 M30 342H866"/>''']
    for i, (day, n) in enumerate(zip(days, values)):
        x = 58 + 60*i
        height = max(5, round(106*n/high)) if n else 3
        y = 342-height
        active = first <= day <= last
        accent = " active" if active else ""
        fill = "sunset" if active else "dusk"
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
