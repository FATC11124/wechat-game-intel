#!/usr/bin/env python3
"""添加微信文章完整链接到 articles.json（自动去重）。

用法:
  python add.py <公众号名> "<url1>" "<url2>" ...
链接必须带 chksm 参数。去重键为 mid+idx+sn。
"""
import sys, json, os, re

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "articles.json")


def get_biz(url):
    m = re.search(r"[?&]__biz=([^&]+)", url)
    return m.group(1) if m else ""


def key(u):
    m = re.search(r"mid=(\d+)&idx=(\d+)&sn=([0-9a-f]+)", u)
    return m.groups() if m else (u.split("#")[0],)


def main():
    if len(sys.argv) < 3:
        print("用法: python add.py <公众号名> <url1> [url2 ...]")
        return
    account = sys.argv[1]
    urls = sys.argv[2:]
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    arts = d["articles"]
    ekeys = {key(a["url"]) for a in arts}
    added = 0
    for u in urls:
        u = u.strip()
        if not u.startswith("http"):
            continue
        k = key(u)
        if k in ekeys:
            print("跳过(已存在):", u[:70])
            continue
        arts.append({
            "title": "", "author": "", "date": "", "img": "",
            "url": u, "biz": get_biz(u), "account": account,
            "content": "", "content_html": "", "imgs": [], "fetched": False,
        })
        ekeys.add(k)
        added += 1
        print("添加:", u[:70])
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print(f"新增 {added} 篇，总计 {len(arts)} 篇")


if __name__ == "__main__":
    main()
