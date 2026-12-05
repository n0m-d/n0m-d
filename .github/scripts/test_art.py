"""Smoke test: the banner renders to valid SVG from fake data. Run: python3 .github/scripts/test_art.py"""
import random, xml.etree.ElementTree as ET
import art

rnd = random.Random(1)
weeks = [[rnd.randint(0, 3)] * 3] + [[rnd.randint(0, 12) for _ in range(7)] for _ in range(51)] + [[0, 5]]  # partial first/last weeks
for data in (weeks, [[0] * 7] * 53):  # busy year, and an empty one (no divide-by-zero)
    root = ET.fromstring(art.render(data))
    assert root.tag.endswith("svg") and root.get("viewBox") == f"0 0 {art.W} {art.H}"
print("ok")
