#!/usr/bin/env python3
"""从今天看啥专栏页（含分页）抓封面图，回填 articles.json 的 img 字段。"""
import requests, re, json, time, datetime
from bs4 import BeautifulSoup
from collections import defaultdict

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
ACCOUNTS = [
    ("金角游戏", "https://www.jintiankansha.me/column/GIkaMUzAIf"),
    ("王董的新游戏", "https://www.jintiankansha.me/column/yiKLO5DWpr"),
    ("游戏吗喽说", "https://www.jintiankansha.com/column/v3FazHbU0B"),
]


def norm(s):
    return re.sub(r"[\W_]+", "", s or "").lower()


def parse_date(t, today):
    t = t or ""
    if re.search(r"\d+\s*分钟前|\d+\s*小时前|刚刚", t):
        return today.isoformat()
    if "昨天" in t:
        return (today - datetime.timedelta(days=1)).isoformat()
    for unit, mult in [("天", 1), ("周", 7), ("月", 30)]:
        m = re.search(r"(\d+)\s*" + unit + r"前", t)
        if m:
            return (today - datetime.timedelta(days=int(m.group(1)) * mult)).isoformat()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


def main():
    path = "data/articles.json"
    data = json.load(open(path, encoding="utf-8"))
    arts = data["articles"]
    by_title = defaultdict(list)
    for a in arts:
        by_title[norm(a["title"])].append(a)

    today = datetime.date.today()
    pool = {}
    for name, url in ACCOUNTS:
        for pg in range(1, 31):
            u = url if pg == 1 else url + f"?page={pg}"
            try:
                r = requests.get(u, headers={"User-Agent": UA}, timeout=20)
                r.encoding = "utf-8"
                if "column-topic" not in r.text:
                    print(f"[{name} p{pg}] 无条目，停止")
                    break
                soup = BeautifulSoup(r.text, "lxml")
                items = soup.select(".column-topic")
                cnt = 0
                for it in items:
                    te = it.select_one(".hide-content")
                    if not te:
                        continue
                    title = te.get_text(strip=True)
                    im = it.select_one(".column-topic-image img")
                    img = (im.get("src", "") if im else "")
                    if not img or "qpic.cn" not in img:
                        continue
                    full = it.get_text(" ", strip=True)
                    tm = re.search(
                        r"(\d+\s*(?:小时|分钟)前|昨天|\d+\s*天前|\d+\s*周前|\d+\s*月前|\d{4}-\d{1,2}-\d{1,2})",
                        full,
                    )
                    dt = parse_date(tm.group(1) if tm else "", today)
                    pool.setdefault(norm(title), []).append((dt, img))
                    cnt += 1
                print(f"[{name} p{pg}] {len(items)}条, 带图{cnt}")
                if len(items) < 20:
                    break
            except Exception as e:
                print(f"[{name} p{pg}] 失败: {e}")
                break
            time.sleep(0.8)

    print("图库唯一标题:", len(pool))
    filled = 0
    for a in arts:
        if a.get("img"):
            continue
        k = norm(a["title"])
        cands = pool.get(k, [])
        if not cands:
            continue
        match = [img for dt, img in cands if dt and dt == a.get("date")]
        if match:
            u = match[0]
        elif len(by_title[k]) == 1:
            u = cands[0][1]
        else:
            continue
        a["img"] = u
        filled += 1
    print("专栏页封面回填", filled, "篇")
    # 专栏页未收录的老文章：从正文 HTML 提取首张横图（或首图）作封面兜底
    fallback = 0
    for a in arts:
        if a.get("img"):
            continue
        soup = BeautifulSoup(a.get("content_html") or "", "lxml")
        imgs = [im for im in soup.find_all("img")
                if (im.get("src") or "").startswith("http") and "qpic.cn" in (im.get("src") or "")]
        if not imgs:
            continue
        wide = [im for im in imgs
                if float(im.get("data-ratio") or 0) >= 1.5]
        a["img"] = (wide or imgs)[0]["src"]
        fallback += 1
    print("正文配图兜底", fallback, "篇")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("本轮回填", filled, "篇；现有img:", sum(1 for a in arts if a.get("img")), "/", len(arts))


if __name__ == "__main__":
    main()
