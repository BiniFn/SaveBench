"""Bundle title-to-concept mappings and trusted cover URLs, never image bytes."""
import json
import re
import sys
from urllib.parse import urlsplit

with open(sys.argv[1], encoding="utf-8") as f:
    games = json.load(f)
index = {}
for game in games:
    concept = game.get("conceptId")
    name = game.get("name")
    region = game.get("region", "")
    cover = game.get("cover")
    if isinstance(cover, str):
        try:
            u = urlsplit(cover)
            if (u.scheme != "https" or u.netloc != "image.api.playstation.com"
                    or not u.path.startswith("/vulcan/") or u.fragment):
                cover = None
        except ValueError:
            cover = None
    else:
        cover = None
    if (type(concept) is not int or concept <= 0 or not isinstance(name, str)
            or not name.strip() or len(name) > 300):
        continue
    locale = {"UP":"en-US", "EP":"en-GB", "JP":"ja-JP", "HP":"en-HK",
              "KP":"ko-KR"}.get(region, "en-US")
    for title in [game.get("titleId"), *game.get("allTitleIds", [])]:
        if isinstance(title, str) and re.fullmatch(r"PPSA[0-9]{5}", title):
            row = {"concept":str(concept), "name":name, "locale":locale}
            if cover:
                row["cover"] = cover
            # Prefer a primary title-ID match over an alternate edition mapping.
            if title == game.get("titleId") or title not in index:
                index[title] = row
if not index:
    raise SystemExit("No usable game cover catalogue entries")
with open(sys.argv[2], "w", encoding="utf-8") as f:
    json.dump(index, f, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
print(f"Bundled {len(index)} title-to-concept mappings")
