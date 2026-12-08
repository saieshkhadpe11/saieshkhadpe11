from collections import defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from math import log2
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = {}
        self.counts = {}
        self.tooltip = None
        self.label = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in attrs.get("class", "").split():
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip":
            self.tooltip = attrs.get("for")
            self.label = []

    def handle_data(self, data):
        if self.tooltip:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tooltip:
            match = re.match(r"\s*(No|[\d,]+) contributions? on\s", "".join(self.label))
            if match:
                value = match[1]
                self.counts[self.tooltip] = 0 if value == "No" else int(value.replace(",", ""))
            self.tooltip = None

    def days(self):
        result = sorted((day, self.counts[key]) for key, day in self.dates.items())
        if not 350 <= len(result) <= 380 or any(
            end[0] - start[0] != timedelta(days=1)
            for start, end in zip(result, result[1:])
        ):
            raise ValueError("GitHub returned an incomplete contribution calendar.")
        return result


def block(x, y, height, active):
    top = y - height
    colors = ("#76f5ff", "#176780", "#2ca9ba") if active else (
        "#263746", "#101c28", "#1b2a36"
    )
    return (
        f'<path fill="{colors[1]}" d="M{x-6} {top+3}l6 3v{height}l-6 -3z"/>'
        f'<path fill="{colors[2]}" d="M{x} {top+6}l6 -3v{height}l-6 3z"/>'
        f'<path fill="{colors[0]}" d="M{x} {top}l6 3l-6 3l-6 -3z"/>'
    )


def render(days):
    first = days[0][0]
    week_zero = first - timedelta(days=(first.weekday() + 1) % 7)
    weekly = defaultdict(int)
    blocks = []
    for day, count in days:
        week, weekday = divmod((day - week_zero).days, 7)
        weekly[week] += count
        height = min(48, round(5 + 8 * log2(count + 1))) if count else 2
        blocks.append(block(68 + week * 14 - weekday * 7,
                            120 + week * 2 + weekday * 7, height, count > 0))

    peak = max(weekly.values()) or 1
    bars = []
    for week, count in weekly.items():
        height = round(count / peak * 52)
        if count:
            height = max(2, height)
        bars.append(f'<rect x="{34 + week * 15}" y="{389 - height}" '
                    f'width="10" height="{height}" rx="2" fill="url(#bars)"/>')

    total = sum(count for _, count in days)
    period = f'{first:%d %b %Y} – {days[-1][0]:%d %b %Y}'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="424" viewBox="0 0 880 424" role="img" aria-labelledby="title desc">
  <title id="title">GitHub contribution activity</title>
  <desc id="desc">{total:,} public contributions from {period}. Daily isometric columns and weekly totals.</desc>
  <defs>
    <linearGradient id="bars" x2="0" y2="1" gradientUnits="objectBoundingBox">
      <stop stop-color="#71eeff"/><stop offset="1" stop-color="#164c68"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="878" height="422" rx="22" fill="#0b121c" stroke="#344656"/>
  <g font-family="system-ui, sans-serif">
    <text x="34" y="47" fill="#e8f2f8" font-size="25" font-weight="650">Contribution calendar</text>
    <text x="34" y="73" fill="#a0b4c5" font-size="13">{period}</text>
    <text x="845" y="47" text-anchor="end" fill="#76f5ff" font-size="25" font-weight="650">{total:,}</text>
    <text x="845" y="73" text-anchor="end" fill="#a0b4c5" font-size="13">Public contributions</text>
    <text x="34" y="321" fill="#a0b4c5" font-size="13">Contributions per week</text>
  </g>
  <path d="M34 390H845" stroke="#344656"/>
  {''.join(blocks)}
  {''.join(bars)}
</svg>
'''


def main():
    login = sys.argv[1]
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", login):
        raise ValueError("Expected a GitHub login.")
    request = Request(f"https://github.com/users/{login}/contributions",
                      headers={"Accept-Language": "en-US", "User-Agent": "profile-activity-renderer"})
    with urlopen(request, timeout=30) as response:
        html = response.read().decode("utf-8")
    parser = CalendarParser()
    parser.feed(html)
    output = Path(__file__).resolve().parents[1] / "assets" / "activity.svg"
    output.write_bytes(render(parser.days()).encode("utf-8"))


if __name__ == "__main__":
    main()
