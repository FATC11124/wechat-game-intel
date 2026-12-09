# 游戏行业公众号文章存档

每日自动抓取三个游戏行业公众号的文章（标题 + 图文全文），存档到本仓库并通过 GitHub Pages 展示。

**在线看板**：https://fatc11124.github.io/wechat-game-intel/

## 追踪的公众号

| 公众号 | biz | 专栏页 |
|---|---|---|
| 金角游戏 | 待定位 | 待定位 |
| 王董的新游戏 | `Mzg5MTcwMTI5Nw==` | jintiankansha.me/column/yiKLO5DWpr |
| 游戏吗喽说 | 待定位 | 待定位 |

## 目录结构

- `index.html` — GitHub Pages 看板首页
- `data/articles.json` — 全部文章数据（标题/日期/正文/图片/原文链接）
- `discover.py` — 从元宝搜索发现文章链接（按 biz 过滤）
- `build.py` — 用文章数据生成 index.html

## 抓取链路

1. **发现**：`discover.py` 访问元宝搜索公众号 tab，解析文章链接，按 biz 过滤
2. **抓取**：AI agent 用 WebFetch 逐篇打开微信原文，提取标题/日期/正文/图片（Python 直连微信会触发"环境异常"验证，必须用 WebFetch）
3. **入库**：追加到 `data/articles.json`
4. **构建**：`python build.py` 重新生成 `index.html`
5. **发布**：git commit + push，GitHub Pages 自动更新

## 定时

每天 18:00 由 WorkBuddy automation 触发。
