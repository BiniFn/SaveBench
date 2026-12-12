#!/usr/bin/env python3
"""Generate offline region suggestions from andshrew/PlayStation-Titles PS5_Titles.json."""
import json
import re
import sys
from collections import Counter

REGIONS = {code: region for region, codes in {
    "US": "US UP UM UT UB UA", "EU": "EU EP EM ET EB",
    "AS": "AS HA HT HP HB", "JP": "JP JA JB", "KR": "KR KP"
}.items() for code in codes.split()}
NON_GAME = re.compile(r"\b(soundtrack|art\s*book|bonus\s*content|demo|trial|beta|alpha|test build)\b|サウンドトラック|アートブック|ボーナスコンテンツ|体験版|原声带|试玩版|美术设定集", re.I | re.ASCII)
with open(sys.argv[1], encoding="utf-8") as f:
    data = json.load(f)
rows, ambiguous = {}, set()
for entry in data:
    title = (entry.get("titleId") or "").split("_")[0]
    concept = entry.get("conceptId")
    region = REGIONS.get(entry.get("region"))
    name = re.sub(r"[\t\r\n]", " ", entry.get("name") or "").strip()
    content = entry.get("contentId")
    if not (re.fullmatch(r"PPSA[0-9]{5}", title) and type(concept) is int and 0 < concept <= 9007199254740991 and region and name and content):
        continue
    if NON_GAME.search(name) or re.search(r"BETA|DEMO|TRIAL|ALPHA", content.split("-")[-1], re.I):
        continue
    row = (title, str(concept), region, name)
    if title in rows and rows[title][1:3] != row[1:3]:
        ambiguous.add(title)
    else:
        rows[title] = row
for title in ambiguous:
    rows.pop(title, None)
counts = Counter(row[1] for row in rows.values())
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    for title, row in sorted(rows.items()):
        if counts[row[1]] > 1:
            f.write("\t".join(row) + "\n")
