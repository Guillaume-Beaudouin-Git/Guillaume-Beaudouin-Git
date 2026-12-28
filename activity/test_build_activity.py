"""Quick checks of the numbers and of the drawing: python3 -m unittest, from this folder."""
import datetime as dt
import math
import re
import unittest
import xml.dom.minidom

import build_activity as b


def calendar(first, counts):
    start = dt.date.fromisoformat(first)
    return {(start + dt.timedelta(i)).isoformat(): n for i, n in enumerate(counts)}


class Numbers(unittest.TestCase):
    def test_subtract(self):
        self.assertEqual(b.subtract({"2026-01-04": 5, "2026-01-05": 2}, {"2026-01-04": 5, "2020-01-01": 9}), {"2026-01-04": 0, "2026-01-05": 2})
        with self.assertRaises(ValueError):
            b.subtract({"2026-01-04": 1}, {"2026-01-04": 2})

    def test_days_outside_the_window_weigh_nothing(self):  # so a constant year is flat up to both ends, even when they fall in mid-week
        for first in ("2026-01-05", "2026-01-08", "2026-01-11"):
            for row in b.heights(calendar(first, [9] * 366)):
                for z in row:
                    self.assertAlmostEqual(z, 1)

    def test_the_highest_point_is_above_the_busiest_day(self):  # 5 January 2026 is a Monday; day 100 is the Wednesday of week 14
        z = b.heights(calendar("2026-01-05", [0] * 100 + [99] + [0] * 265))
        i, j = max(((i, j) for i in range(len(z)) for j in range(len(z[0]))), key=lambda p: z[p[0]][p[1]])
        self.assertEqual((i / b.STEPS[0], j / b.STEPS[1]), divmod(100, 7))

    def test_months(self):
        names, places = zip(*((f"{d:%b}", u) for d, u in b.months(calendar("2025-12-28", [0] * 366))))
        self.assertEqual(" ".join(names), "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec")
        self.assertAlmostEqual(places[0], 10 / 7 / 53)  # 1 January is ten days after the first Monday drawn, out of 53 weeks


class Drawing(unittest.TestCase):
    def setUp(self):
        year = [round(20 * (1 + math.sin(i / 9)) * (i % 7)) for i in range(366)]
        self.panels = [b.panel(calendar(first, counts), 9126) for first in ("2025-12-28", "2026-01-01", "2026-02-15", "2027-03-31")
                       for counts in (year, [0] * 366, [0] * 365 + [900])]

    def test_valid_xml(self):
        for svg in self.panels:
            xml.dom.minidom.parseString(svg)

    def test_everything_fits_in_the_frame(self):
        for svg in self.panels:
            for d in re.findall(r' d="([^"]+)"', svg):
                for x, y in re.findall(r"[ML](-?[\d.]+) (-?[\d.]+)", d):
                    self.assertTrue(b.MARGIN - 1 < float(x) < b.WIDTH - b.MARGIN + 1 and b.MARGIN - 1 < float(y) < b.HEIGHT - b.MARGIN + 1, (x, y))

    def test_the_total_is_the_one_of_the_profile(self):
        days = calendar("2025-12-28", [30] * 366)
        self.assertIn(">10,980 contributions in the last year<", b.draw(days, {"2026-05-23": 20}))
        self.assertNotEqual(b.draw(days, {"2026-05-23": 20}), b.draw(days, {}))

    def test_near_facets_are_drawn_over_far_ones(self):  # on flat ground, far is high on the page
        svg = b.panel(calendar("2025-12-28", [0] * 366), 0)
        heights = [sum(float(y) for y in re.findall(r" (-?[\d.]+)", d)) for d in re.findall(r'<path d="([^"]+)z" fill', svg)]
        self.assertEqual((heights[0], heights[-1]), (min(heights), max(heights)))

    def test_the_total_and_the_months_are_the_only_texts_and_do_not_touch(self):
        for svg in self.panels:
            wide, narrow = re.findall(r'<g class="(?:wide|narrow)">(.*?)</g>', svg)
            self.assertEqual(svg.count("<text"), wide.count("<text") + narrow.count("<text"))
            self.assertIn(">9,126 contributions in the last year</text>", wide)
            self.assertIn(">9,126 contributions</text>", narrow)
            for group, lines, step, length, height in ((wide, 1, 34, 350, 20), (narrow, 2, 28, 280, 60)):
                texts = [(float(x), float(y), s) for x, y, s in re.findall(r'<text[^>]* x="([\d.]+)" y="([\d.]+)">([^<]+)</text>', group)]
                months, total = texts[:-lines], texts[-1]
                self.assertIn(len(months), (12, 13))
                self.assertTrue(all(q[0] - p[0] > step for p, q in zip(months, months[1:])))
                self.assertTrue(all(y < total[1] - height or x - step / 2 > total[0] + length for x, y, _ in months))
            self.assertEqual(set(re.findall(r'y="[\d.]+">([A-Z][a-z]+)</text>', wide)), set("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()))


if __name__ == "__main__":
    unittest.main()
