#!/usr/bin/env python3
"""把 agent 用 WebSearch 取回的正文落到 articles.json（②+③ 方案的入库器）。

设计：WebSearch 是 agent 工具，Python 脚本无法直接调用。因此分两步：
  1. agent 读 data/fresh.json，逐篇 WebSearch 取正文，写入 data/fetched2.json
     （格式见下方 SAMPLE）
  2. 本脚本读 fetched2.json，合并进 articles.json，然后调用 build.py 重建看板。

fetched2.json 样例：
[
  {
    "title": "七互娱再出手，拟投2000万布局新兴科技",
    "account": "金角游戏",
    "date": "2026-12-16",
    "url": "https://www.nbd.com.cn/articles/2026-12-15/4679167.html",
    "source": "每日经济新闻（转载）",
    "content": "正文全文...",
    "note": "微信原文不可直读，采用权威媒体报道正文"
  }
]
"""
import json, os, sys, subprocess
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
ARTICLES = os.path.join(BASE, "data", "articles.json")
FETCHED = os.path.join(BASE, "data", "fetched2.json")


def norm(s):
    import re
    return re.sub(r"[\W_]+", "", s or "").lower()


def main():
    if not os.path.exists(FETCHED):
        print(f"缺少 {FETCHED}：需先由 agent 用 WebSearch 生成")
        sys.exit(1)
    with open(ARTICLES, encoding="utf-8") as f:
        data = json.load(f)
    with open(FETCHED, encoding="utf-8") as f:
        fetched = json.load(f)

    # 从发现结果构建 title -> 封面图 映射，供新文章自动补图
    img_map = {}
    for fn in ("discovered2_today.json", "discovered2_live.json"):
        p = os.path.join(BASE, "data", fn)
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                for x in json.load(f):
                    u = x.get("img", "")
                    if u and "qpic.cn" in u:
                        img_map[norm(x.get("title"))] = u
        except Exception:
            pass

    arts = data["articles"]
    existing = {norm(a.get("title")) for a in arts}
    added, skipped = 0, 0
    for it in fetched:
        title = it.get("title", "").strip()
        if not title or not it.get("content"):
            print(f"跳过(无正文): {title[:30]}")
            skipped += 1
            continue
        if norm(title) in existing:
            print(f"跳过(已存在): {title[:30]}")
            skipped += 1
            continue
        content = it["content"].strip()
        # 正文按句/段切成 <p>，不引入外部 HTML（安全）
        paras = "".join(
            f"<p>{_esc(p)}</p>" for p in content.split("\n") if p.strip()
        )
        note = it.get("note", "")
        note_html = f"<p class='srcnote'>来源：{_esc(it.get('source','网络检索'))}{(' · '+_esc(note)) if note else ''}</p>"
        arts.append({
            "title": title,
            "author": it.get("account", ""),
            "date": it.get("date", date.today().isoformat()),
            "img": it.get("img") or img_map.get(norm(title), ""),
            "url": it.get("url", ""),
            "biz": it.get("biz", ""),
            "account": it.get("account", ""),
            "content": content,
            "content_html": note_html + paras,
            "imgs": [],
            "fetched": True,
        })
        existing.add(norm(title))
        added += 1
        print(f"入库: {title[:36]} ({len(content)}字)")

    with open(ARTICLES, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"完成：新增 {added}，跳过 {skipped}，总计 {len(arts)} 篇")
    if added:
        # 优先从情报库找回微信原文 chksm 直链，恢复原文内完整图文（含图片顺序）
        subprocess.run([sys.executable, os.path.join(BASE, "restore_original.py"), "--days", "3"])
        # 仍未拿到原文图的条目，再用转载页/商店截图兜底
        subprocess.run([sys.executable, os.path.join(BASE, "backfill_body_imgs.py"), "--days", "3"])
    subprocess.run([sys.executable, os.path.join(BASE, "build.py")])


def _esc(s):
    import html
    return html.escape(s or "", quote=True)


if __name__ == "__main__":
    main()
