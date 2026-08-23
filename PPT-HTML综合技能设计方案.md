# 综合技能设计方案 · DeckForge（幻灯锻造）

> 一个支持 **HTML + PPTX 双输出**的综合 AI 做 PPT 技能，从 6 个开源 skill 提炼核心。
> 设计日期：2026-06-14｜拟用许可证：MIT｜主语言：中文

---

## 0. 一句话定位

**一份内容定义（content-spec），按场景自动路由到最优渲染引擎——要网页分享走 HTML 引擎，要职场交付走 PPTX 引擎（弱模型填模板 / 强模型手绘 SVG 二选一），还能把老 PPT 转成网页版。**

核心理念借鉴 6 个 skill 的最强点：

| 借鉴自 | 借什么 | 怎么用 |
|---|---|---|
| **ppt-master** | SVG→原生 PPTX 后处理脚本、spec_lock 内容锁、双通道配图 | fork 其 MIT 脚本作为 PPT SVG 路线引擎 |
| **guizang** | 强中间层思路、版式锁定、checklist 分级自检 | 学"严约束+Lint"思想，做 content-spec + 校验 |
| **html-ppt-skill** | token 驱动 CSS、iframe 隔离预览、动效系统 | 借 HTML 渲染的工程范式 |
| **frontend-slides** | 渐进式模板加载、零依赖单 HTML、PPT→Web 提取 | 借互转脚本 + 模板按需加载策略 |
| **GordenPPT** | python-pptx 无损填模板、出框检测、字号一致校验 | 学填模板路线的校验逻辑（**不搬其非商业模板**） |
| **beautiful-html-templates** | index.json 模板索引 + AGENTS.md 匹配范式 | 借模板库的组织方式 |

⚠️ **license 合规**：guizang(AGPL-3.0) 和 GordenPPT(非商业) 的**成品资产一律不直接搬**，只学架构思路并重写；ppt-master / frontend-slides / html-ppt-skill / beautiful-html-templates 均为 MIT，可 fork/适配。

---

## 1. 技能命名（候选，待你拍板）

| 候选 | 风格 | 说明 |
|---|---|---|
| **DeckForge（幻灯锻造）** | 推荐 | "锻造"体现双引擎淬炼，中英都顺口 |
| DeckStudio（幻灯工坊） | 稳重 | 工坊感，偏创意 |
| DualDeck（双擎幻灯） | 直白 | 直接点出双输出 |
| OneDeck（一稿双出） | 强调中间层 | 突出"一份定义两种输出" |

> 下文暂用 **DeckForge** 代称。

---

## 2. 核心架构：强中间层 content-spec

这是整个技能"真融合"的关键。**所有入口先生成统一的 `content-spec.md`，再由渲染引擎消费**——HTML 和 PPTX 不再各做各的，而是共享同一份内容定义。

```
源文档(PDF/DOCX/MD/口述)
        │
        ▼
┌─────────────────────────────┐
│  content-spec.md  (强中间层)  │  ← 一次定义：元信息+设计锁+页面节奏+逐页内容+素材清单
└─────────────────────────────┘
        │
   ┌────┴────┬─────────┬──────────┐
   ▼         ▼         ▼          ▼
HTML 引擎  SVG 路线  填模板路线  PPT→HTML
(暗色/     (强模型,  (弱模型,    (互转)
 麦肯锡)   原生PPTX) 商务PPTX)
```

### content-spec.md 格式范例

```markdown
---
title: 2026 Q3 业务复盘
subtitle: 增长、效率与下一阶段重点
author: XX
date: 2026-09-30
scene: business-report      # business-report | sharing | launch | proposal
audience: 管理层
style: mckinsey-clean       # dark-data | mckinsey-clean
output: pptx                # html | pptx
pptx_route: template-fill   # template-fill | svg（仅 output=pptx 时有效）
page_count: 10
---

## 设计锁 spec_lock
- 主色 #1A1A2E / 强调色 #E94560 / 中性灰 #6B7280
- 字体：标题 思源黑体 Bold｜正文 思源黑体 Regular｜数字 DIN
- 网格：12 列，页边距 64px，行高 1.5
- 图表：柱状为主，单色+强调色高亮关键值

## 页面节奏 rhythm
| # | 角色 | 版式 | 核心信息 |
|---|------|------|----------|
| 1 | anchor | cover | 标题+副标题 |
| 2 | breathing | agenda | 4 个议程 |
| 3 | dense | kpi-grid | 4 个核心 KPI |
| 5 | dense | chart-bar | Q1-Q3 营收趋势 |
| 10 | anchor | closing | 总结+下一步 |

## 逐页内容 pages

### P3 · 核心 KPI
- layout: kpi-grid
- kpis:
  - 营收 ¥3.2亿（+28% YoY）
  - 新增用户 12万（+45%）
  - 客户留存 92%（+3pp）
  - NPS 68（行业领先）

### P5 · 营收趋势
- layout: chart-bar
- data: data/revenue.csv
- highlight: Q3 创历史新高

## 素材清单 assets
- [ ] P1 hero：AI 生图，城市天际线商务感，16:9
- [ ] P5 图表：Q1-Q3 营收柱状，数据见 data/revenue.csv
- [ ] P7 流程图：业务闭环，SVG 矢量绘制
```

**为什么是 .md 而不是 .json**：md 对 agent 最友好（可读可改可 diff），agent 生成和迭代成本最低；渲染器用轻量解析即可。

---

## 3. 目录结构

```
deck-forge/
├── SKILL.md                         # 主入口：分场景路由 + 统一工作流
├── README.md
├── LICENSE                          # MIT
├── VERSION
│
├── core/                            # 强中间层（所有引擎共享）
│   ├── content-spec-schema.md       # content-spec 格式规范 + 范例
│   ├── spec-lock-guide.md           # 设计锁（配色/字体/网格）规范
│   ├── checklist.md                 # P0/P1 质量检查清单（分级）
│   └── scene-routing.md             # 场景→输出/路线 路由规则
│
├── html-engine/                     # HTML 渲染引擎
│   ├── base.css                     # token 系统（颜色/字号/间距变量）
│   ├── runtime.js                   # 横向翻页/键盘/索引（零依赖）
│   ├── layouts/                     # 版式骨架（cover/agenda/kpi/chart/...）
│   │   ├── cover.html
│   │   ├── kpi-grid.html
│   │   ├── chart-bar.html
│   │   └── ...
│   ├── templates/                   # 精选主题（5-8 套）
│   │   ├── dark-data/               # 暗色数据科技风
│   │   │   ├── theme.css
│   │   │   └── preview.md
│   │   ├── mckinsey-clean/          # 极简商务/麦肯锡风
│   │   ├── dark-dashboard/
│   │   ├── minimal-corp/
│   │   └── ...
│   └── render.py                    # content-spec → HTML 渲染器
│
├── pptx-engine/                     # PPTX 双路引擎
│   ├── svg-route/                   # 路线 A：SVG→原生可编辑 PPTX
│   │   ├── scripts/                 # fork/适配自 ppt-master（MIT）
│   │   │   ├── svg_to_pptx.py       # SVG→DrawingML 后处理
│   │   │   ├── source_to_md.py      # 源文档→MD
│   │   │   └── image_gen.py         # AI 生图
│   │   └── page-templates/          # SVG 页面骨架
│   ├── template-fill-route/         # 路线 B：python-pptx 填真实模板
│   │   ├── scripts/
│   │   │   ├── build_pptx.py        # 模板+edits→PPTX
│   │   │   ├── capacity_check.py    # 出框检测（学 GordenPPT）
│   │   │   └── font_consistency.py  # 同级标题字号一致校验
│   │   ├── templates/               # 仅免费可商用 PPTX 模板（CC0/自制）
│   │   │   ├── INDEX.md
│   │   │   └── ...
│   │   └── edits-schema.md          # edits.json 格式规范
│   └── router.md                    # 何时走 SVG / 何时走填模板 的决策树
│
├── shared/                          # 共享素材层
│   ├── image/                       # 配图双通道
│   │   ├── image_gen.py             # AI 生图（OpenAI/gpt-image 等）
│   │   ├── image_search.py          # 网络搜图（Pexels/Pixabay/Openverse）
│   │   └── image-guide.md           # 配图类型/比例/授权规则
│   ├── assets/                      # 图标（Tabler/Lucide）/字体/背景
│   └── fonts/                       # 思源黑体/DIN 等免费字体
│
├── converter/                       # 签名功能：PPT→HTML 互转
│   ├── pptx_to_html.py              # 学 frontend-slides 的 extract-pptx.py
│   └── guide.md
│
└── examples/                        # 示例项目（每个含 content-spec + 成品）
    ├── q3-report/                   # 商务汇报（PPTX 填模板路线）
    ├── tech-sharing/                # 技术分享（HTML 暗色数据风）
    └── product-launch/              # 发布会（PPTX SVG 路线）
```

**体积控制**：核心 + 5-8 套模板 + fork 的脚本 ≈ 30-50MB，达成"中等体量"。模板/字体按需加载，首启快。

---

## 4. SKILL.md 工作流（分场景显式入口）

### 4 个显式入口

| 入口 | 触发说法 | 走哪条路 |
|---|---|---|
| **A. HTML 分享/演讲** | "做个技术分享/线下分享网页 PPT" | HTML 引擎（暗色数据风/麦肯锡风） |
| **B. 商务汇报 PPT** | "做个年终总结/季度复盘/述职 PPT" | PPTX **填模板路线**（弱模型友好） |
| **C. 高自由度 PPT** | "做个发布会级/设计感强的 PPT" | PPTX **SVG 路线**（需强模型） |
| **D. PPT 转网页** | "把这个 PPT 转成网页版" | converter（PPT→HTML） |

### 统一工作流（A/B/C 共享前 3 步）

```
Step 1 · 需求澄清（动手前必做）
  └─ 7 问清单：场景/受众/时长/素材/配图需求/风格/硬约束
     → 多 agent 通用：用普通对话问，不依赖 Ask Question 工具

Step 2 · 生成 content-spec.md（强中间层 —— 核心步骤）
  └─ 先定设计锁 spec_lock → 再排页面节奏 rhythm → 最后填逐页内容
     → 这一步不分 HTML/PPTX，统一产出

Step 3 ·（可选）配图双通道
  └─ 读 content-spec 的 assets 清单
     AI 生图（产品/场景/信息图） + 网络搜图（纪实/人物/通用）
     → 按页面比例生成/检索

Step 4 · 路由渲染（按入口分流）
  ├─ 入口 A → html-engine/render.py
  ├─ 入口 B → pptx-engine/template-fill-route/build_pptx.py
  └─ 入口 C → pptx-engine/svg-route/（手写 SVG→后处理）

Step 5 · 质量自检（中等纪律）
  └─ 对照 checklist.md：
     P0（必过）：内容完整/无错别字/图片落位/配色合规
     P1（建议）：版式不撞/字号一致/留白合理
     关键校验：填模板路线跑出框检测；SVG 路线跑版式合法校验

Step 6 · 预览交付
  └─ HTML 浏览器打开；PPTX 用 PowerPoint 打开
```

### 入口 D（PPT→HTML 互转）独立流程

```
1. pptx_to_html.py 提取文字/图片/备注
2. 反向生成 content-spec.md（复用中间层！）
3. 让用户选 HTML 风格
4. html-engine 渲染
```

> 互转能复用 content-spec 中间层，是"强中间层"架构的额外红利。

---

## 5. PPT 双路路由决策树（pptx-engine/router.md）

```
用户要 PPTX 输出
    │
    ├─ 当前模型是强模型（Opus/GPT-5 级）且要高自由度/发布会级？
    │     └─ YES → SVG 路线（手绘每页 SVG → fork 的后处理脚本 → 原生 PPTX）
    │
    ├─ 商务汇报/年终总结/述职，要信息密度高、模型是中端或国产？
    │     └─ YES → 填模板路线（选免费模板 → edits.json → python-pptx 填充 → 出框检测）
    │
    └─ 用户自带公司 .pptx 模板？
          └─ YES → 填模板路线（用户模板为主，套 content-spec 内容）
```

**两条路线共享**：content-spec 输入、配图双通道、spec_lock 设计锁、checklist 自检。

---

## 6. HTML 引擎细节

- **2 个主风格**（你选的）：
  - `dark-data`：暗色背景 + 大数字 + dashboard 感（数据汇报/科技发布）
  - `mckinsey-clean`：白底 + 高信息密度 + 表格图表友好（职场汇报/复盘）
- **扩展到 5-8 套**：在两个主风格基础上派生变体（dark-dashboard / minimal-corp / 等），预留 `templates/` 扩展接口
- **工程范式**（借 html-ppt-skill）：
  - `base.css` token 驱动，换主题只改变量
  - `layouts/` 版式骨架，可直接粘贴
  - `runtime.js` 零依赖横向翻页（键盘/滚轮/触屏/ESC 索引）
  - iframe 隔离做风格预览

---

## 7. 配图双通道（shared/image/）

- **AI 生图** `image_gen.py`：产品场景/信息图/流程图/UI 情景图（OpenAI gpt-image 等，需 API key）
- **网络搜图** `image_search.py`：纪实照/人物/通用素材（Pexels/Pixabay/Openverse，零配置可用，配 key 质量更高）
- **授权规则**（学 ppt-master）：默认质量优先，CC0/Public Domain/Pexels 无署名优先；需署名的自动加 credit
- **比例绑定**：读 content-spec 的 image_slot，按 16:9/21:9/16:10 落位生成

---

## 8. 质量控制（中等纪律）

- `core/checklist.md` 分级：
  - **P0 必过**：内容完整、无错别字、图片正确落位、配色符合 spec_lock
  - **P1 建议**：版式不撞车、同级字号一致、留白合理、节奏 anchor/dense/breathing 交替
- **关键校验脚本**：
  - 填模板路线：`capacity_check.py`（出框检测）+ `font_consistency.py`（字号一致）
  - SVG 路线：版式合法性校验（学 guizang 的 validate 思路，精简版）
- **内容锁**：渲染前每页重读 spec_lock，防长文档生成时风格漂移（学 ppt-master，精简版）

---

## 9. 多 agent 通用化

- **不依赖任何平台特有命令**（不用 `/xxx`），靠 SKILL.md 关键词触发
- **需求澄清用普通对话**，不假设有 Ask Question 工具（兼容 Codex/Cursor/Kimi/Gemini CLI）
- **安装方式多样**：
  - `git clone` 到 `~/.claude/skills/`（Claude Code）
  - 发 repo 链接给任意 coding agent，让它读 SKILL.md
  - 可选打包 `.claude-plugin/marketplace.json`（Claude Code 插件市场，加分项）
- **脚本统一 Python 3**（ppt-master/frontend-slides 都是 Python，生态一致）

---

## 10. 实施路线图（分 4 阶段，可独立验证）

### 阶段 1：地基（强中间层 + HTML 引擎）— 先跑通最轻的一侧
- [ ] 写 `core/content-spec-schema.md` + 范例
- [ ] 写 `core/spec-lock-guide.md` + `core/checklist.md`
- [ ] 实现 `html-engine/`：base.css + runtime.js + 2 个主风格模板 + 6-8 个版式
- [ ] 写 `html-engine/render.py`：content-spec → HTML
- [ ] **验证**：用一篇 MD 生成暗色数据风 HTML deck，浏览器打开正常

### 阶段 2：PPT 填模板路线（弱模型友好侧）
- [ ] 收集/自制 3-5 套免费可商用 PPTX 模板（CC0 源）
- [ ] 实现 `build_pptx.py` + `capacity_check.py` + `font_consistency.py`
- [ ] 写 `edits-schema.md`
- [ ] **验证**：同一份 content-spec，导出可编辑 PPTX，PowerPoint 打开无破损

### 阶段 3：PPT SVG 路线（强模型侧）
- [ ] fork ppt-master 的 `svg_to_pptx.py` 等后处理脚本（MIT，注明来源）
- [ ] 精简：去掉 TTS 旁白等不要的功能，保留核心 SVG→DrawingML
- [ ] 写 `router.md` 决策树
- [ ] **验证**：发布会级 PPT，PowerPoint 里每个元素可点选编辑

### 阶段 4：签名功能 + 收尾
- [ ] 实现 `converter/pptx_to_html.py`（学 frontend-slides，反向生成 content-spec）
- [ ] 接入配图双通道
- [ ] 完善 SKILL.md 分场景入口 + examples/
- [ ] 写 README + LICENSE(MIT) + VERSION
- [ ] **验证**：4 个入口各跑通一个完整示例

---

## 11. 风险与对策

| 风险 | 对策 |
|---|---|
| 免费可商用 PPTX 模板难找高质量中文商务款 | 主推"用户自带模板"路线；自制 2-3 套兜底 |
| SVG 路线 fork ppt-master 后维护成本 | 只 fork 核心脚本，明确标注版本来源，定期同步上游 |
| content-spec 中间层增加复杂度 | 用 md 格式保持轻量；渲染器解析器写薄一点 |
| 多 agent 通用导致功能受限 | 核心流程纯 SKILL.md + Python，平台特有能力作为可选增强 |

---

## 12. 待你拍板的 3 件事

1. **技能名**：DeckForge / DeckStudio / DualDeck / OneDeck / 自定义？
2. **是否现在就开始实施**：还是先评审本方案？
3. **实施节奏**：4 阶段全做，还是先做阶段 1+2（HTML + 填模板，覆盖 80% 场景）跑起来再补 SVG 路线？
