#!/usr/bin/env python3
"""Draws the relief at the top of the profile README: a year of GitHub contributions, weeks along the front, weekdays in depth, Monday first.

The sentence gives the total of the contribution graph of the profile. Height and colour follow log10(1 + contributions of the day),
averaged with the days around it, without what GitHub counts again for a second copy of a repository (excluded.json).
The daily counts come from GitHub's GraphQL API (GITHUB_TOKEN) or from a local file: [{"date": "2026-12-28", "count": 8}, ...].
Standard library only.

    GITHUB_TOKEN=... python3 build_activity.py --login LOGIN --out activity.svg
    python3 build_activity.py --data calendar.json --out activity.svg
"""
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import urllib.request

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  weeks { contributionDays { date contributionCount } } } } } }"""
WIDTH, HEIGHT, MARGIN = 846, 420, 28
GROUND, INK = "#f7cdc4", "#4a0f22"
RAMP = ("#f9dcd4", "#f4aa9c", "#e4604f", "#b01f3a", "#5d0f2c", "#2b0818")  # from an empty day to the highest point
FONT = "Futura,'Century Gothic','Avenir Next','Trebuchet MS',sans-serif"
STEPS = 2, 3                                         # facets per week, facets per weekday
BLUR = .85                                           # reach of the average, in weeks and in weekdays
TURN, TILT, EYE = math.radians(-24), math.radians(27), 17
LENGTH, DEPTH, DECADE = 11.2, 4.6, 1.62              # size of the year, of the week, and of a tenfold rise


# Numbers

def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body, {"Authorization": f"bearer {token}", "User-Agent": "activity-panel"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    if answer.get("errors"):
        raise SystemExit(f"GitHub refused the query: {answer['errors'][0].get('message')}")
    weeks = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {day["date"]: day["contributionCount"] for week in weeks for day in week["contributionDays"]}


def subtract(days, excluded):
    """Stops when a day holds less than what must be removed: the calendar read is then not the one excluded.json was made for."""
    short = [d for d, n in days.items() if excluded.get(d, 0) > n]
    if short:
        raise ValueError(f"{len(short)} days hold fewer contributions than excluded.json removes, the first on {min(short)}")
    return {d: n - excluded.get(d, 0) for d, n in sorted(days.items())}


def heights(days):
    """The surface, [along the weeks][across the weekdays]. Days before the first or after the last date weigh nothing."""
    first = dt.date.fromisoformat(min(days)).weekday()
    known = {divmod(first + i, 7): math.log10(1 + n) for i, (_, n) in enumerate(sorted(days.items()))}
    weeks = max(known)[0] + 1

    def level(w, d):
        near = [(math.exp(-((a - w) ** 2 + (b - d) ** 2) / BLUR ** 2), known[a, b])
                for a in range(int(w) - 2, int(w) + 4) for b in range(7) if (a, b) in known]
        return sum(g * z for g, z in near) / sum(g for g, _ in near)

    return [[level(i / STEPS[0], j / STEPS[1]) for j in range(6 * STEPS[1] + 1)] for i in range((weeks - 1) * STEPS[0] + 1)]


def months(days):
    """(first day of the month, its place along the weeks, from 0 to 1) for each month that starts in the window."""
    dates = [dt.date.fromisoformat(d) for d in sorted(days)]
    first = dates[0].weekday()
    last = (len(dates) + first - 1) // 7
    return [(d, min((first + i) / 7 / last, 1)) for i, d in enumerate(dates) if d.day == 1]


# Drawing

def view(u, v, z):
    """Place in the year u and in the week v, from 0 to 1, and height z, seen in perspective. The page axis y goes down."""
    x, y, h = (u - .5) * LENGTH, (v - .5) * DEPTH, z * DECADE
    x, y = x * math.cos(TURN) - y * math.sin(TURN), x * math.sin(TURN) + y * math.cos(TURN)
    k = EYE / (EYE + y * math.cos(TILT) - h * math.sin(TILT))
    return x * k, -(y * math.sin(TILT) + h * math.cos(TILT)) * k


def shade(t):
    t = min(max(t, 0), 1) * (len(RAMP) - 1)
    i = min(int(t), len(RAMP) - 2)
    a, b = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in RAMP[i:i + 2])
    return "#" + "".join(f"{round(p + (q - p) * (t - i)):02x}" for p, q in zip(a, b))


def line(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def panel(days, total):
    z = heights(days)
    nu, nv = len(z) - 1, len(z[0]) - 1
    top = [[view(i / nu, j / nv, z[i][j]) for j in range(nv + 1)] for i in range(nu + 1)]
    foot = [view(0, 0, 0), view(1, 0, 0)]            # the ground under the front edge
    xs, ys = zip(*foot, *(p for row in top for p in row))
    room = 20                                        # below it, for the names of the months
    scale = min((WIDTH - 2 * MARGIN) / (max(xs) - min(xs)), (HEIGHT - 2 * MARGIN - room) / (max(ys) - min(ys)))
    left, up = (WIDTH - scale * (max(xs) + min(xs))) / 2, (HEIGHT - room - scale * (max(ys) + min(ys))) / 2

    def page(p):
        return left + scale * p[0], up + scale * p[1]

    top, foot = [[page(p) for p in row] for row in top], [page(p) for p in foot]
    highest = max(map(max, z)) or 1
    facets = []
    for i in range(nu):                              # the eye is past the last week and in front of Monday:
        for j in reversed(range(nv)):                # this order goes from far to near
            corners = z[i][j], z[i + 1][j], z[i + 1][j + 1], z[i][j + 1]
            slope = corners[1] + corners[2] - corners[0] - corners[3]
            outline = line([top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]])
            facets.append(f'<path d="{outline}z" fill="{shade(sum(corners) / 4 / highest + slope / 10)}"/>')
    ticks, names, initials = [], [], []              # initials replace the names on a phone
    for day, u in months(days):
        x, y = page(view(u, 0, 0))
        ticks.append(f"M{x:.1f} {y:.1f}l-3 8")
        name = f"{day:%b}"
        names.append(f'<text x="{x - 4:.1f}" y="{y + 22:.1f}">{name}</text>')
        initials.append(f'<text x="{x - 4:.1f}" y="{y + 33:.1f}">{name[0]}</text>')
    x, y, dates = 1.5 * MARGIN, HEIGHT - MARGIN, sorted(days)  # the corner under the front edge is always empty
    names.append(f'<text class="total" x="{x:.0f}" y="{y}">{total:,} contributions in the last year</text>')
    initials.append(f'<text class="total" x="{x:.0f}" y="{y - 32}">{total:,} contributions</text><text class="total" x="{x:.0f}" y="{y}">in the last year</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">'
            f"<title>GitHub contributions, {dates[0]} to {dates[-1]}</title>"
            f"<style>text{{font:14px {FONT};fill:{INK};text-anchor:middle}}.total{{font-size:20px;text-anchor:start}}"
            ".narrow{display:none}.narrow text{font-size:27px}"
            "@media(max-width:500px){.wide{display:none}.narrow{display:inline}}</style>"
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{GROUND}"/>'
            f'<g stroke="{INK}" stroke-width=".45" stroke-opacity=".55" stroke-linejoin="round">{"".join(facets)}</g>'
            f'<path d="{line(foot)}{"".join(ticks)}" fill="none" stroke="{INK}"/>'
            f'<g class="wide">{"".join(names)}</g><g class="narrow">{"".join(initials)}</g></svg>\n')


def draw(days, excluded):
    return panel(subtract(days, excluded), sum(days.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--login", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    parser.add_argument("--data", help="local JSON file, instead of the API")
    parser.add_argument("--out", default="activity.svg")
    args = parser.parse_args()
    if args.data:
        days = {day["date"]: day["count"] for day in json.loads(pathlib.Path(args.data).read_text())}
    else:
        days = fetch(args.login, os.environ["GITHUB_TOKEN"])
    excluded = json.loads(pathlib.Path(__file__).with_name("excluded.json").read_text())
    pathlib.Path(args.out).write_text(draw(days, excluded), encoding="utf-8")


if __name__ == "__main__":
    main()
