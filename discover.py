#!/usr/bin/env python3
"""从元宝搜索(weixin_article tab)发现指定公众号的文章链接。

用法:
  python discover.py --query "王董的新游戏" --biz "Mzg5MTcwMTI5Nw==" --out links.json
  python discover.py --all --out links.json
"""
import argparse, json, re, sys, time, urllib.parse, requests

SO_URL = "https://so.qq.com/isearch"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ACCOUNTS = [
    {"name": "金角游戏", "biz": "MzU2ODg0NzI5NQ==", "query": "金角游戏"},
    {"name": "王董的新游戏", "biz": "Mzg5MTcwMTI5Nw==", "query": "王董的新游戏"},
    {"name": "游戏吗喽说", "biz": "", "query": "游戏吗喽说"},
]


def discover(query, biz="", timeout=30):
    url = SO_URL + "?" + urllib.parse.urlencode({"tab": "weixin_article", "query": query})
    r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout)
    r.encoding = "utf-8"
    html = r.text
    if "SourceVerifyCode" in html or ("验证码" in html and len(html) < 20000):
        return {"error": "captcha", "query": query, "articles": []}

    # 元宝把结果嵌在双重转义 JSON; 提取 __biz/mid/idx/sn 四元组
    items = re.findall(
        r"__biz=([A-Za-z0-9=]+)(?:\\u0026|&|\\u0026)mid=(\d+)"
        r"(?:\\u0026|&|\\u0026)idx=(\d+)(?:\\u0026|&|\\u0026)sn=([a-f0-9]+)",
        html,
    )
    articles, seen = [], set()
    for art_biz, mid, idx, sn in items:
        if biz and art_biz != biz:
            continue
        jump = f"https://mp.weixin.qq.com/s?__biz={art_biz}&mid={mid}&idx={idx}&sn={sn}"
        if jump in seen:
            continue
        seen.add(jump)
        articles.append({"title": "", "author": "", "date": "", "img": "",
                         "url": jump, "biz": art_biz})
    return {"error": "", "query": query, "biz": biz, "articles": articles}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query"); ap.add_argument("--biz", default="")
    ap.add_argument("--all", action="store_true"); ap.add_argument("--out", default="-")
    ap.add_argument("--delay", type=float, default=5.0)
    args = ap.parse_args()
    results = []
    targets = ACCOUNTS if args.all else [{"name": args.query or "", "biz": args.biz, "query": args.query or ""}]
    for acc in targets:
        res = discover(acc["query"], acc.get("biz", ""))
        res["name"] = acc["name"]
        results.append(res)
        sys.stderr.write(f"[{acc['name']}] {len(res['articles'])} 篇" + (" (验证码拦截)" if res["error"] == "captcha" else "") + "\n")
        time.sleep(args.delay)
    out = json.dumps(results, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(out)
    else:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out)
        sys.stderr.write(f"已写入 {args.out}\n")


if __name__ == "__main__":
    main()
