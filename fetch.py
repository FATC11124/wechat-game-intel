#!/usr/bin/env python3
"""抓取微信文章全文（标题/日期/正文/图片），增量入库到 articles.json。

关键：必须用完整 URL（含 chksm 参数）。缺 chksm 会被微信判"环境异常"。
Python 直连完整 URL 即可拿到 4MB 完整 HTML，无需浏览器渲染。

用法:
  python fetch.py              # 抓取 articles.json 中 fetched=false 的文章
  python fetch.py --force      # 强制重抓所有文章
"""
import argparse, json, os, re, time
import requests
from bs4 import BeautifulSoup

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "articles.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
MAX_PER_RUN = 20


def fetch_article(url, timeout=30):
    """返回 (title, date, content, imgs) 或 None（失败）"""
    if "chksm=" not in url:
        return None  # 缺 chksm 必被拦
    r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout)
    r.encoding = "utf-8"
    html = r.text
    if "环境异常" in html or "js_content" not in html:
        return None
    soup = BeautifulSoup(html, "lxml")
    h = soup.select_one("#activity-name")
    title = h.get_text(strip=True) if h else ""
    # 日期
    date = ""
    m = re.search(r'var ct = "(\d+)"', html) or re.search(r'publish_time"\s*:\s*"([^"]+)"', html)
    if m:
        try:
            import datetime
            date = datetime.datetime.fromtimestamp(int(m.group(1))).strftime("%Y-%m-%d")
        except Exception:
            date = m.group(1)
    if not date:
        dm = soup.select_one("#publish_time")
        if dm:
            date = dm.get_text(strip=True)
    # 正文：同时保存纯文本与原始 HTML（HTML 保留图文混排顺序）
    c = soup.select_one("#js_content")
    content = c.get_text("\n", strip=True) if c else ""
    content_html = ""
    if c:
        # 把 data-src 转成 src，保证看板能直接显示图片
        for im in c.select("img"):
            ds = im.get("data-src")
            if ds:
                im["src"] = ds
            im["loading"] = "lazy"
            im["referrerpolicy"] = "no-referrer"
            im.attrs.pop("data-src", None)
        content_html = str(c)
    # 图片
    imgs = []
    if c:
        for i in c.select("img"):
            u = i.get("data-src") or i.get("src")
            if u and "qpic.cn" in u and u not in imgs:
                imgs.append(u)
    if not title or not content:
        return None
    return {"title": title, "date": date, "content": content,
            "content_html": content_html, "imgs": imgs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--max", type=int, default=MAX_PER_RUN)
    args = ap.parse_args()

    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    arts = data["articles"]
    todo = [a for a in arts if args.force or not a.get("fetched")]
    todo = todo[:args.max]
    print(f"待抓 {len(todo)} 篇")

    ok = fail = 0
    for i, a in enumerate(todo, 1):
        res = fetch_article(a["url"])
        if res:
            a.update(res); a["fetched"] = True
            ok += 1
            print(f"[{i}/{len(todo)}] OK {a['title'][:30]} ({len(res['content'])}字/{len(res['imgs'])}图)")
        else:
            fail += 1
            print(f"[{i}/{len(todo)}] FAIL {a['url'][:60]}")
        time.sleep(1.5)  # 温和限速

    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"完成：成功 {ok}，失败 {fail}")
    import subprocess
    subprocess.run(["python", os.path.join(BASE, "build.py")])


if __name__ == "__main__":
    main()
