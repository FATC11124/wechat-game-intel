#!/usr/bin/env python3
"""给 articles.json 中缺少正文配图（imgs 为空）的文章回填图片。

优先级：
1. url 指向的转载页正文图（网易 / 腾讯新闻 / 每经 / ZAKER 等）
2. 正文里出现的 Google Play / App Store 链接对应的商店截图
3. 专栏页封面 img 兜底（至少让正文不空）

仅补 imgs 字段，不改动正文文字；build.py 负责把 imgs 渲染进看板。
"""
import json, re, os, sys, datetime, requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "articles.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
COLUMN_HOSTS = ("jintiankansha.me", "jintiankansha.com")

BAD_IMG = re.compile(r"(avatar|logo|icon|qrcode|qr_code|erweima|blank|placeholder|spacer|loading|emoji|favicon|share|wx_head)", re.I)
SMALL_GP = re.compile(r"=w(\d+)-h(\d+)-rw")


def get(url, timeout=15):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.encoding = r.apparent_encoding or "utf-8"
    return r


def clean_urls(seq, limit=8):
    out, seen = [], set()
    for u in seq:
        if not u or not u.startswith("http"):
            continue
        if BAD_IMG.search(u) or u.lower().endswith((".svg", ".gif", ".ico")):
            continue
        m = SMALL_GP.search(u)
        if m and (int(m.group(1)) < 120 or int(m.group(2)) < 120):
            continue
        key = u.split("?")[0]
        if key in seen:
            continue
        seen.add(key)
        out.append(u)
        if len(out) >= limit:
            break
    return out


def from_repost(url):
    """从转载页正文容器提取图片。"""
    if not url or any(h in url for h in COLUMN_HOSTS):
        return []
    try:
        r = get(url)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, "lxml")
        selectors = [
            "#content", ".post_body", ".post_body_text", "#article-content",
            ".content-article", ".article-content", ".article_content",
            ".rich_media_content", ".text", "#artibody", ".main-content",
            "article", ".detail-content", ".news-content",
        ]
        node = None
        for sel in selectors:
            node = soup.select_one(sel)
            if node and len(node.find_all("img")) >= 2:
                break
            node = None
        if node is None:
            node = soup.body or soup
        imgs = []
        for im in node.find_all("img"):
            u = im.get("data-src") or im.get("src") or im.get("original") or ""
            if u.startswith("//"):
                u = "https:" + u
            # 网易正文图常以 nimg.ws.126.net/?url=... 代理，直接还原原图
            if "nimg.ws.126.net/?url=" in u:
                from urllib.parse import unquote, parse_qs
                inner = parse_qs(urlparse(u).query).get("url", [""])[0]
                if inner.startswith("http"):
                    u = inner
            imgs.append(u)
        return clean_urls(imgs, limit=8)
    except Exception as e:
        print(f"   转载页抓取失败: {e}")
        return []


def from_store_links(text):
    """提取正文里的 Google Play / App Store 链接并抓取商店截图。"""
    gp = re.findall(r"https?://play\.google\.com/store/apps/details\?id=[A-Za-z0-9_.]+", text)
    ap = re.findall(r"https?://apps\.apple\.com/[a-z-]+/app/[A-Za-z0-9-]+/id\d+", text)
    out, seen = [], set()
    for u in dict.fromkeys(gp + ap):
        try:
            r = get(u, timeout=18)
            if r.status_code != 200:
                continue
            urls = re.findall(r"https?://[^\"'\\ <>]+", r.text)
            if "play.google.com" in u:
                cands = [x for x in urls if "play-lh.googleusercontent.com/" in x
                         and re.search(r"=w\d+-h\d+-rw", x)]
                # 按图片 hash 去重，每款取最多 2 张
                uniq, s2 = [], set()
                for x in cands:
                    k = x.split("=")[0]
                    if k not in s2:
                        s2.add(k)
                        uniq.append(x)
                cands = uniq[:2]
            else:
                cands = [x for x in urls if re.search(r"is\d-ssl\.mzstatic\.com/image/thumb/", x)
                         and re.search(r"/\d+x\d+bb\.(?:jpg|png|webp)", x)
                         and "Icon" not in x and "Placeholder" not in x]
                uniq, s2 = [], set()
                for x in cands:
                    k = x.rsplit("/", 1)[0]
                    if k not in s2:
                        s2.add(k)
                        uniq.append(x)
                cands = uniq[:2]
            for x in cands:
                k = x.split("?")[0]
                if k not in seen:
                    seen.add(k)
                    out.append(x)
        except Exception as e:
            print(f"   商店页抓取失败 {u[:60]}: {e}")
        if len(out) >= 8:
            break
    return out[:8]


def from_game_titles(text):
    """从正文书名号里的英文游戏名检索 Google Play，精确匹配标题后抓截图。"""
    names = re.findall(r"《([^》]{3,45})》", text)
    en_names = [n.strip() for n in names if re.fullmatch(r"[A-Za-z0-9 :\-+.'&!]+", n.strip())]
    out, seen = [], set()
    for q in dict.fromkeys(en_names[:4]):
        try:
            u = "https://play.google.com/store/search?q=" + requests.utils.quote(q) + "&c=apps"
            r = get(u, timeout=18)
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "lxml")
            pid, card = None, ""
            for a in soup.select('a[href*="/store/apps/details?id="]'):
                href = a.get("href", "")
                m = re.search(r"id=([A-Za-z0-9_.]+)", href)
                if not m:
                    continue
                t = a.get_text(" ", strip=True)
                if q.lower() in t.lower():
                    pid, card = m.group(1), t
                    break
            if not pid:
                continue
            print(f"   命中游戏 {q} -> {pid} ({card[:45]})")
            r2 = get(f"https://play.google.com/store/apps/details?id={pid}", timeout=18)
            if r2.status_code != 200:
                continue
            urls = re.findall(r"https?://[^\"'\\ <>]+", r2.text)
            cands = [x for x in urls if "play-lh.googleusercontent.com/" in x
                     and re.search(r"=w\d+-h\d+-rw", x)]
            uniq, s2 = [], set()
            for x in cands:
                k = x.split("=")[0]
                if k not in s2:
                    s2.add(k)
                    uniq.append(x)
            for x in uniq[:2]:
                k = x.split("?")[0]
                if k not in seen:
                    seen.add(k)
                    out.append(x)
        except Exception as e:
            print(f"   游戏名检索失败 {q}: {e}")
        if len(out) >= 4:
            break
    return out


def main():
    days = None
    if "--days" in sys.argv:
        days = int(sys.argv[sys.argv.index("--days") + 1])
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat() if days else ""
    data = json.load(open(DATA, encoding="utf-8"))
    arts = data["articles"]
    filled = 0
    for a in arts:
        had = bool(a.get("imgs"))
        # --days N 时，仅增强最近 N 天的单封面兜底文章；完全无 imgs 的仍全量补
        if had and cutoff and a.get("date", "") < cutoff:
            continue
        # 已有真实配图（>1 张）的跳过；仅封面兜底 1 张的继续尝试补真实图
        if had and (len(a["imgs"]) > 1 or a["imgs"][0] != a.get("img")):
            continue
        text = (a.get("content") or "") + "\n" + re.sub(r"<[^>]+>", " ", a.get("content_html") or "")
        imgs = [] if had else from_repost(a.get("url", ""))
        if len(imgs) < 2:
            for u in from_store_links(text):
                if u not in imgs:
                    imgs.append(u)
        if len(imgs) < 2:
            for u in from_game_titles(text):
                if u not in imgs:
                    imgs.append(u)
        if had and imgs:
            imgs = imgs + [u for u in a["imgs"] if u not in imgs]
        # 兜底：至少把封面作为正文首图（保持正文不空白）
        if not imgs and a.get("img"):
            imgs = [a["img"]]
        if imgs:
            a["imgs"] = clean_urls(imgs, limit=8)
            filled += 1
            print(f"[{a['date']}] {a['title'][:32]} -> {len(imgs[:8])} 张")
        else:
            print(f"[{a['date']}] {a['title'][:32]} -> 无图")
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    total = sum(1 for a in arts if a.get("imgs"))
    multi = sum(1 for a in arts if len(a.get("imgs", [])) > 1)
    print(f"本轮补齐/增强 {filled} 篇；现有正文图 {total}/{len(arts)}，多图文章 {multi} 篇")


if __name__ == "__main__":
    main()
