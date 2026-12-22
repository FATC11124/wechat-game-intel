#!/usr/bin/env python3
"""备用发现链路：从「今天看啥」专栏页发现文章（不依赖元宝/搜狗风控）。

专栏页可稳定拿到：标题 + 相对时间 + 封面(mmbiz) + biz，但原文链接被隐藏。
因此本脚本只负责「发现标题」，正文交给 fetch2.py（走 WebSearch）补齐。

用法：
  python discover2.py                    # 抓全部账号，写 data/discovered2.json
  python discover2.py --days 3           # 只保留最近 N 天的文章
"""
import argparse, datetime, json, os, re, sys, time, urllib.parse
import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.abspath(__file__))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ACCOUNTS = [
    {"name": "金角游戏", "biz": "MzU2ODg0NzI5NQ==",
     "column": "https://www.jintiankansha.me/column/GIkaMUzAIf"},
    {"name": "王董的新游戏", "biz": "Mzg5MTcwMTI5Nw==",
     "column": "https://www.jintiankansha.me/column/yiKLO5DWpr"},
    {"name": "游戏吗喽说", "biz": "MzkyMDcyNTEyNA==",
     "column": "https://www.jintiankansha.com/column/v3FazHbU0B"},
]


def parse_date(time_text, today, title=""):
    """把 '22 小时前'/'昨天'/'3 天前'/'2026-12-15' 转成 YYYY-MM-DD。

    注意：部分专栏页（如「游戏吗喽说」）条目没有相对时间（time_text 为空），
    若一律当作今天，会把标题带历史日期的老文章误判为当天新文。
    因此空时间时优先从标题开头的 YYYYMMDD 提取真实日期。
    """
    t = (time_text or "").strip()
    if re.search(r"\d+\s*分钟前|\d+\s*小时前|刚刚", t):
        return today.isoformat()
    if "昨天" in t:
        return (today - datetime.timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\s*天前", t)
    if m:
        return (today - datetime.timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"(\d+)\s*周前", t)
    if m:
        return (today - datetime.timedelta(weeks=int(m.group(1)))).isoformat()
    m = re.search(r"(\d+)\s*月前", t)
    if m:
        return (today - datetime.timedelta(days=30 * int(m.group(1)))).isoformat()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"(\d{1,2})月(\d{1,2})日", t)
    if m:
        return f"{today.year}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    # 空时间：从标题 YYYYMMDD 前缀还原真实日期（如「20260601本周新游...」）
    m = re.match(r"(\d{4})(\d{2})(\d{2})", title or "")
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return today.isoformat()


def discover_column(acc, timeout=25):
    r = requests.get(acc["column"], headers={"User-Agent": UA}, timeout=timeout)
    r.encoding = "utf-8"
    if "column-topic" not in r.text:
        raise RuntimeError("专栏页无 column-topic 条目（可能改版或拦截）")
    soup = BeautifulSoup(r.text, "lxml")
    today = datetime.date.today()
    out = []
    for it in soup.select(".column-topic"):
        title_el = it.select_one(".hide-content")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title:
            continue
        img_el = it.select_one(".column-topic-image img")
        img = img_el.get("src", "") if img_el else ""
        # 时间直接藏在条目文本里的 "N 小时前/昨天/N 天前"
        full_text = it.get_text(" ", strip=True)
        tm = re.search(r"(\d+\s*(?:小时|分钟)前|昨天|\d+\s*天前|\d+\s*周前|\d+\s*月前|\d{4}-\d{1,2}-\d{1,2})", full_text)
        time_text = tm.group(1) if tm else ""
        head = it.select_one(".column-topic-author img")
        biz = ""
        if head:
            m = re.search(r"weixin/head/([^?]+)", head.get("src", ""))
            if m:
                biz = urllib.parse.unquote(m.group(1))
        out.append({
            "title": title,
            "account": acc["name"],
            "biz": biz or acc["biz"],
            "date": parse_date(time_text, today, title),
            "time_text": time_text,
            "img": img,
            "column": acc["column"],
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0, help="只保留最近 N 天（0=全部）")
    ap.add_argument("--out", default=os.path.join(BASE, "data", "discovered2.json"))
    ap.add_argument("--delay", type=float, default=3.0)
    args = ap.parse_args()

    all_items = []
    for acc in ACCOUNTS:
        try:
            items = discover_column(acc)
            print(f"[{acc['name']}] {len(items)} 篇", file=sys.stderr)
            all_items.extend(items)
        except Exception as e:
            print(f"[{acc['name']}] 失败: {e}", file=sys.stderr)
        time.sleep(args.delay)

    if args.days > 0:
        cutoff = (datetime.date.today() - datetime.timedelta(days=args.days - 1)).isoformat()
        all_items = [a for a in all_items if a["date"] >= cutoff]

    seen, uniq = set(), []
    for a in all_items:
        k = (a["title"], a["biz"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(a)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(uniq, f, ensure_ascii=False, indent=2)
    print(f"已写入 {args.out}，共 {len(uniq)} 篇", file=sys.stderr)


if __name__ == "__main__":
    main()
