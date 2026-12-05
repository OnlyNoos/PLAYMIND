"""Diagnóstico rápido de fuentes de Steam para un appid:  python probe.py 620"""
import json
import re
import sys
import urllib.request as u

aid = sys.argv[1] if len(sys.argv) > 1 else "620"
H = {"User-Agent": "PLAYMIND-spike/0.1"}
for url in (f"https://store.steampowered.com/appreviews/{aid}?json=1&language=all&purchase_type=all&num_per_page=1&filter=all",
            f"https://store.steampowered.com/appreviews/{aid}?json=1&language=all&purchase_type=all&num_per_page=0"):
    try:
        raw = u.urlopen(u.Request(url, headers=H), timeout=10).read()
        print("OK", len(raw), json.loads(raw).get("query_summary"))
    except Exception as e:
        print("ERR", type(e).__name__, e, url[-40:])
html = u.urlopen(u.Request(f"https://store.steampowered.com/app/{aid}/?l=english",
                           headers={**H, "Cookie": "birthtime=0; lastagecheckage=1-0-1980; wants_mature_content=1"}),
                 timeout=10).read().decode("utf-8", "replace")
print("tooltips:", re.findall(r'data-tooltip-html="([^"]*?user reviews[^"]*?)"', html)[:3])
print("reviewCount:", re.findall(r'itemprop="reviewCount"[^>]*content="(\d+)"', html))
print("ratingValue:", re.findall(r'itemprop="ratingValue"[^>]*content="(\d+)"', html))
