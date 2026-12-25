#!/usr/bin/env python3
"""用 data/articles.json 生成 index.html 看板。"""
import json, html, datetime, os

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "articles.json")

ACC_META = {
    "王董的新游戏": {"color": "#2563eb", "desc": "SLG / 休闲 puzzle 新品测试汇总"},
    "金角游戏": {"color": "#dc2626", "desc": "爆款拆解与系统复盘"},
    "游戏吗喽说": {"color": "#059669", "desc": "游戏行业观察"},
}


def esc(s):
    return html.escape(s or "", quote=True)


def clean_wechat_html(s):
    """清洗微信原文 HTML 的有害内联样式。

    微信正文根节点常带 style="visibility:hidden; opacity:0"，靠站内 JS 才显示。
    存档后没有那段 JS，正文会永久隐藏（看板卡片正文空白的根因）。
    这里统一剥掉隐藏/固定高度等样式，让正文在离线看板正常可见。
    """
    if not s:
        return s
    import re as _re
    s = _re.sub(r'(?:visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?)\s*;?', '', s)
    # 去掉 style 属性里残留的空值/多余分号
    s = _re.sub(r'style="\s*"', '', s)
    s = _re.sub(r'style="((?:\s*;)+)"', '', s)
    return s


def render_article(a):
    # 优先用原文 HTML（图文混排），否则降级为纯文本
    body = clean_wechat_html(a.get("content_html", ""))
    if not body:
        paras = "".join(f"<p>{esc(line)}</p>" for line in a.get("content", "").split("\n") if line.strip())
        imgs = a.get("imgs", [])
        if not imgs and a.get("img"):
            imgs = [a["img"]]
        img_html = "".join(
            f'<img src="{esc(u)}" loading="lazy" referrerpolicy="no-referrer" alt="">'
            for u in imgs if u
        )
        body = img_html + paras
    # 纯文本入库的文章（content_html 无 <img>）：渲染回填的正文配图组
    elif "<img" not in body.lower():
        imgs = a.get("imgs") or ([a["img"]] if a.get("img") else [])
        imgs = [u for u in imgs if u][:6]
        if imgs:
            gallery = "".join(
                f'<a href="{esc(u)}" target="_blank" rel="noopener">'
                f'<img src="{esc(u)}" loading="lazy" referrerpolicy="no-referrer" alt=""></a>'
                for u in imgs
            )
            body = f'<div class="gallery">{gallery}</div>' + body
    fetched = "已抓取" if a.get("fetched") else "待抓取"
    badge_cls = "ok" if a.get("fetched") else "pending"
    cover = a.get("img", "")
    cover_html = (
        f'<img class="cover" src="{esc(cover)}" loading="lazy" referrerpolicy="no-referrer" alt="">'
        if cover else ""
    )
    return f"""<article class="card">
  <div class="card-head">
    <span class="date">{esc(a.get('date',''))}</span>
    <span class="badge {badge_cls}">{fetched}</span>
  </div>
  {cover_html}
  <h3>{esc(a.get('title',''))}</h3>
  <div class="body">{body}</div>
  <a class="src" href="{esc(a.get('url',''))}" target="_blank" rel="noopener">阅读原文 →</a>
</article>"""



def main():
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    articles = data.get("articles", [])
    accounts = data.get("accounts", [])

    sections = []
    for acc in accounts:
        name = acc["name"]
        meta = ACC_META.get(name, {"color": "#64748b", "desc": ""})
        arts = [a for a in articles if a.get("account") == name]
        arts.sort(key=lambda x: x.get("date", ""), reverse=True)
        status = "已定位" if acc.get("biz") else "待定位"
        cards = "".join(render_article(a) for a in arts) or '<p class="empty">暂无文章</p>'
        sections.append(f"""<section class="acct" style="--accent:{meta['color']}">
  <div class="acct-head">
    <h2>{esc(name)}</h2>
    <span class="status">{status}</span>
  </div>
  <p class="acct-desc">{esc(meta['desc'])}</p>
  <div class="grid">{cards}</div>
</section>""")

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>游戏行业公众号文章存档</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;font-family:-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f6f7f9;color:#1f2937;line-height:1.7}}
header{{background:#111827;color:#fff;padding:28px 24px}}
header h1{{margin:0 0 6px;font-size:22px}}
header p{{margin:0;color:#9ca3af;font-size:13px}}
main{{max-width:1200px;margin:0 auto;padding:24px}}
.acct{{margin-bottom:40px;background:#fff;border-radius:12px;padding:24px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.acct-head{{display:flex;align-items:center;gap:12px;border-left:4px solid var(--accent);padding-left:12px}}
.acct-head h2{{margin:0;font-size:19px}}
.status{{font-size:12px;padding:2px 10px;border-radius:20px;background:#eef2ff;color:#4338ca}}
.acct-desc{{color:#6b7280;font-size:13px;margin:8px 0 20px;padding-left:16px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}}
.card{{border:1px solid #e5e7eb;border-radius:10px;padding:16px;background:#fff}}
.card-head{{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#6b7280}}
.badge{{padding:1px 8px;border-radius:10px;font-size:11px}}
.badge.ok{{background:#dcfce7;color:#166534}}
.badge.pending{{background:#fef3c7;color:#92400e}}
.card h3{{font-size:15px;margin:10px 0;line-height:1.5}}
.cover{{display:block;width:100%;height:160px;object-fit:cover;border-radius:6px;margin:10px 0 0;background:#f3f4f6}}
.body{{font-size:13px;color:#374151;white-space:normal}}
.body img{{max-width:100%;height:auto;border-radius:4px;margin:6px 0}}
.gallery{{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;margin:10px 0 12px}}
.gallery a{{display:block;overflow:hidden;border-radius:4px;background:#f3f4f6}}
.gallery img{{display:block;width:100%;height:150px;object-fit:cover;border-radius:4px;margin:0}}
.body p{{margin:6px 0}}
.src{{display:inline-block;margin-top:12px;font-size:13px;color:var(--accent);text-decoration:none}}
.src:hover{{text-decoration:underline}}
.empty{{color:#9ca3af}}
footer{{text-align:center;color:#9ca3af;font-size:12px;padding:24px}}
</style></head><body>
<header><h1>游戏行业公众号文章存档</h1>
<p>金角游戏 / 王董的新游戏 / 游戏吗喽说 · 每日 18:00 自动更新 · 最后构建 {now}</p></header>
<main>{''.join(sections)}</main>
<footer>数据来源：微信公众号原文 · 每日自动抓取存档</footer>
</body></html>"""
    with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"已生成 index.html，共 {len(articles)} 篇文章")


if __name__ == "__main__":
    main()
