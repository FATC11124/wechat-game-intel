# 游戏行业公众号文章存档

每日抓取三个游戏行业公众号的文章（标题 + 正文全文），存档到本仓库并通过 GitHub Pages 展示。

**在线看板**：https://fatc11124.github.io/wechat-game-intel/

## 追踪的公众号

| 公众号 | biz | 专栏页 |
|---|---|---|
| 金角游戏 | `MzU2ODg0NzI5NQ==` | jintiankansha.me/column/GIkaMUzAIf |
| 王董的新游戏 | `Mzg5MTcwMTI5Nw==` | jintiankansha.me/column/yiKLO5DWpr |
| 游戏吗喽说 | `MzkyMDcyNTEyNA==` | jintiankansha.com/column/v3FazHbU0B |

## 目录结构

- `index.html` — GitHub Pages 看板首页
- `data/articles.json` — 全部文章数据（标题/日期/正文/图片/来源链接）
- `data/discovered2.json` — 专栏页发现结果（标题+相对时间+封面+biz）
- `data/fetched2.json` — agent 用 WebSearch 取回的正文（可追溯）
- `discover2.py` — 备用发现链路：从今天看啥专栏页发现文章标题
- `fetch2.py` — 把 WebSearch 正文合并进 articles.json 并重建看板
- `discover.py` / `fetch.py` — 旧链路（元宝/搜狗发现 + 微信直连抓全文），因搜狗持续 captcha 已弃用
- `build.py` — 用文章数据生成 index.html

## 抓取链路（当前：②+③ 组合方案，自动化已切换）

背景：2026-12 起搜狗 `so.qq.com` / 元宝对发现请求持续 captcha 拦截，且微信原文链接必须带 `chksm` 才能直连读全文（缺 chksm 返回"环境异常"）。因此改为不依赖原文链接的组合方案。**2026-12-22 已将每日 automation 的 prompt 从旧 `discover.py` 切换到本链路，结束了连续 12 天的空转。**

1. **发现**（脚本，无风控）：`python discover2.py --days 1` 抓三个专栏页，解析出当天文章的标题 + 相对时间 + 封面 + biz，与 articles.json 按标题去重。
   - 空时间的条目（如「游戏吗喽说」）会从标题 `YYYYMMDD` 前缀还原真实日期，避免历史文章被误判为当天新文。
2. **取正文**（agent 在环）：agent 逐篇用 WebSearch 精确标题搜索取回正文全文，写入 `data/fetched2.json`。微信原文正文通过搜索结果中的 WeChat 来源取得；取不到的用权威媒体（腾讯网/网易/搜狐）报道正文替代并标注来源。取不到的条目不写入，避免空壳卡片。
3. **入库 + 构建**（脚本）：`python fetch2.py` 把正文合并进 `data/articles.json`，自动调用 `build.py` 重建 `index.html`。
4. **发布**：git commit + push，GitHub Pages 自动更新。

> 注：WebSearch 是 agent 工具，本地 Python 无法直接调用，因此第 2 步需要 agent 参与，无法纯脚本无人值守。这是绕开元宝/搜狗风控的务实取舍：看板保留全文存档，但"阅读原文"改为来源链接而非微信原文直链。

## 定时

每天 18:00 由 WorkBuddy automation 触发。
