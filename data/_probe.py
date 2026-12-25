import requests, html, re
from urllib.parse import quote
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"}
r = requests.get("https://ai.xianjianwendao.com/kb/items?q=" + quote("可玩广告") + "&author=" + quote("金角游戏") + "&days=0", headers=UA, timeout=20)
s = BeautifulSoup(r.text.replace("\\u0026", "&"), "lxml")
for a in s.find_all("a", href=re.compile(r"mp\.weixin\.qq\.com/s\?")):
    node = a
    for _ in range(5):
        node = node.parent
        if node and "阅读原文" in node.get_text(" ", strip=True):
            break
    t = node.get_text(" ", strip=True) if node else ""
    if "点点、三七都在加码" in t:
        url = html.unescape(a["href"])
        rr = requests.get(url, headers=UA, timeout=30)
        s2 = BeautifulSoup(rr.text, "lxml")
        h = s2.select_one("#activity-name")
        c = s2.select_one("#js_content")
        print("TITLE:", h.get_text(strip=True) if h else None)
        print("CONTENT LEN:", len(c.get_text(" ", strip=True)) if c else None)
        print("IMGS:", len(c.select("img")) if c else None)
        if c:
            print("CONTENT HEAD:", c.get_text(" ", strip=True)[:250])
        import sys
        sys.path.insert(0, ".")
        from fetch import fetch_article
        res = fetch_article(url)
        print("FETCH_ARTICLE:", bool(res), len(res["imgs"]) if res else 0)
        for im in c.select("img")[:5]:
            print("  IMG:", (im.get("data-src") or im.get("src") or "")[:140])
        break
