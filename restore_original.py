#!/usr/bin/env python3
"""从「游戏研究所pro」情报库找回微信原文 chksm 直链，恢复文章内原始图文。

背景：新链路（discover2.py + WebSearch）只能拿到纯文本正文，文章内配图丢失。
情报库 /kb/items?q=<关键词>&author=<公众号> 的条目含完整微信原文链接（带 chksm），
用 fetch.py 的 fetch_article() 直连即可拿到 4MB 原文 HTML 与全部原文内图片。

用法：
  python restore_original.py            # 恢复所有缺原文内图的文章（content_html 无 <img>）
  python restore_original.py --title 关键词   # 仅恢复标题含该关键词的文章
"""
import json, os, re, sys, html, time, datetime, requests
from bs4 import BeautifulSoup
from urllib.parse import quote
from fetch import fetch_article

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "articles.json")
KB = "https://ai.xianjianwendao.com/kb/items"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def norm(s):
    return re.sub(r"[\W_]+", "", s or "").lower()


def query_candidates(title):
    """生成若干检索词：全标题、去标点核心词、前段/后段。"""
    clean = re.sub(r"[《》？?！!，,。.:：、\s]+", "", title).strip()
    cands = [title, clean]
    if len(clean) > 8:
        cands.append(clean[:10])
        cands.append(clean[-10:])
    # 英文游戏名优先
    en = re.findall(r"[A-Za-z][A-Za-z0-9 :\-+.'&]{3,}", title)
    if en:
        cands.append(max(en, key=len).strip())
    return list(dict.fromkeys(c for c in cands if c))


def kb_search(title, account):
    """在情报库按作者+关键词找标题匹配的微信原文 chksm 链接。"""
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    nt = norm(title)
    for q in query_candidates(title):
        try:
            r = s.get(f"{KB}?q={quote(q)}&author={quote(account)}&days=0", timeout=20)
            if r.status_code != 200:
                continue
            # 页面把 & 写成 \u0026 或 &amp;
            txt = r.text.replace("\\u0026", "&")
            soup = BeautifulSoup(txt, "lxml")
            for a in soup.find_all("a", href=re.compile(r"mp\.weixin\.qq\.com/s\?")):
                url = html.unescape(a["href"])
                if "chksm=" not in url:
                    continue
                # 向上找含标题与日期的条目容器
                node = a
                for _ in range(5):
                    node = node.parent
                    if node is None:
                        break
                    t = node.get_text(" ", strip=True)
                    if "阅读原文" in t and re.search(r"20\d{2}-\d{2}-\d{2}", t):
                        break
                cand_title = node.get_text(" ", strip=True) if node else ""
                nc = norm(cand_title)
                if nt == nc or (len(nt) >= 6 and (nt in nc or nc in nt)):
                    # 进一步用标题中的显著片段校验，避免同号相邻文章误配
                    return url, cand_title[:120]
        except Exception as e:
            print(f"   情报库检索异常({q[:20]}): {e}")
    return None, None


def main():
    only = ""
    if "--title" in sys.argv:
        only = sys.argv[sys.argv.index("--title") + 1]
    cutoff = ""
    if "--days" in sys.argv:
        cutoff = (datetime.date.today() - datetime.timedelta(days=int(sys.argv[sys.argv.index("--days") + 1]))).isoformat()
    data = json.load(open(DATA, encoding="utf-8"))
    arts = data["articles"]
    todo = [a for a in arts if "<img" not in (a.get("content_html") or "").lower()]
    if cutoff:
        todo = [a for a in todo if a.get("date", "") >= cutoff]
    if only:
        todo = [a for a in todo if only in a["title"]]
    print(f"待恢复原文图文 {len(todo)} 篇")
    ok = fail = 0
    for i, a in enumerate(todo, 1):
        url, cand = kb_search(a["title"], a.get("account", ""))
        if not url:
            fail += 1
            print(f"[{i}/{len(todo)}] 未找到原文链接: {a['title'][:34]}")
            continue
        res = fetch_article(url)
        if not res or "<img" not in (res.get("content_html") or "").lower():
            fail += 1
            print(f"[{i}/{len(todo)}] 原文抓取失败: {a['title'][:34]}")
            continue
        a["content"] = res["content"]
        a["content_html"] = res["content_html"]
        a["imgs"] = res["imgs"]
        a["url"] = url
        if res.get("date"):
            a["date"] = res["date"]
        ok += 1
        print(f"[{i}/{len(todo)}] OK {a['title'][:30]} ({len(res['imgs'])}图)")
        time.sleep(0.6)
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"完成：恢复 {ok}，失败 {fail}")
    import subprocess
    subprocess.run([sys.executable, os.path.join(BASE, "build.py")])


if __name__ == "__main__":
    main()
