# AI 做 PPT 的 6 个 Skill · 对比分析报告

> 分析对象：`guizang-ppt-skill`、`GordenPPTSkill`、`html-ppt-skill`、`ppt-master`、`frontend-slides`、`beautiful-html-templates`
> 数据来源：各仓库 GitHub API 元信息 + README + SKILL.md + 完整文件树（2026-06-14 抓取）

## 一、一句话定位

这 6 个技能看似都在"用 AI 做 PPT"，但**输出物分成两大阵营**，这是最关键的判断维度：

| 阵营 | 输出 | 包含 | 适用 |
|---|---|---|---|
| **HTML deck 派** | 单文件网页 PPT | guizang、html-ppt-skill、frontend-slides、beautiful-html-templates | 浏览器演示 / 在线分享 / 截图录屏 |
| **原生 PPTX 派** | 真·可编辑 `.pptx` | ppt-master、GordenPPTSkill | 必须用 PowerPoint 打开、继续手工改、企业交付 |

**如果你最终要在 PowerPoint 里编辑和投屏，只能选后两个；如果只是做一场线下/线上分享，HTML 派表现力更强、交付更轻。**

## 二、全景速览表

| # | 仓库 | Stars | 主语言 | 输出物 | 模板/主题数 | 许可证 | 维护者 |
|---|---|---:|---|---|---|---|---|
| 1 | **ppt-master** | 27.3k | Python | **原生可编辑 PPTX**（SVG→DrawingML） | 6+ 套风格 | MIT | Hugo He |
| 2 | **frontend-slides** | 21.5k | JS/HTML | 单文件 HTML deck + PPT转换 | 12 预设 + 34 bold 模板 | MIT | @zarazhangrui |
| 3 | **guizang-ppt-skill** | 17.0k | HTML | 单文件 HTML deck | 2 风格(杂志/瑞士) × 9 主题 | **AGPL-3.0** | 歸藏 |
| 4 | **html-ppt-skill** | 6.0k | HTML | 静态 HTML deck | **36 主题 + 31 版式 + 47 动效** | MIT | lewis |
| 5 | **beautiful-html-templates** | 2.8k | HTML | **纯模板库**（34 套） | 34 套 | MIT | @zarazhangrui |
| 6 | **GordenPPTSkill** | 2.0k | Python | **原生 PPTX**（python-pptx 填模板） | **17 套中文 PPTX** | **非商业** | GordenSun |

> 注意：第 2 名 frontend-slides 和第 5 名 beautiful-html-templates 是**同一作者**，后者是前者的"模板补给库"。

## 三、逐个拆解

### 1️⃣ ppt-master · 真正能做出"可编辑 PPTX"的顶流

- **技术路径（核心差异化）**：`源文档 → Markdown → 多角色协作(Strategist/Executor) → 逐页手写 SVG → 后处理脚本 → 导出原生 DrawingML 形状的 .pptx`。每个元素都是 PowerPoint 里**可点击编辑的真形状/文本框/图表**，不是整页图片。
- **杀手级特性**：
  - **语音旁白**：把演讲备注 TTS 成音频，嵌进 PPTX，放幻灯片时会"自己朗读自己"（官方 Attention Is All You Need 演示就是这样）。
  - **原生动画/切换**：不是假的。
  - **套用你自己的 .pptx 模板**做 template-fill。
  - 支持 AI 生图（gpt-image-2）+ 网络搜图（Pexels/Pixabay/Openverse）双通道。
- **质量控制**：SKILL.md 里有 9 条"全局执行纪律"，强制逐页串行生成、每页重读 `spec_lock.md`、禁止脚本批量生成 SVG、禁止子代理代写——专门对抗长文档生成时的"每页都长一个样"坍塌。
- **代价**：明确要求 **Claude Opus + ~1M 上下文 + gpt-image-2** 才能到天花板；用便宜模型效果会差。仓库 780MB（含大量 example）。
- **一句话**：要交付"能在 PowerPoint 里继续改"的真 PPT，**唯一推荐**。

### 2️⃣ frontend-slides · "看图选风格"的体验派

- **核心理念**："Show, don't tell"——**不让用户用语言描述审美，而是生成 3 个可视化预览让他挑**。这对非设计人员极友好。
- **预览策略（工程亮点）**：渐进式加载——先读 `STYLE_PRESETS.md` 安全预设 + bold 模板压缩索引 `selection-index.json` + 候选的 `preview.md` 小卡片，**只在用户最终选定后**才加载那一个模板的完整 `design.md`。省 token 又防 context 爆炸。
- **能力**：零依赖单 HTML、16:9 固定舞台、PPT→Web 转换（保留图片/文字）、一键 Vercel 部署、Playwright 导 PDF、anti-AI-slop 风格主张。
- **形态**：打包成 **Claude Code 插件**（`/frontend-slides:frontend-slides`），也可被 Codex/Kimi/Gemini CLI 等读取 SKILL.md 使用。
- **一句话**：不确定想要什么风格、想"边看边选"的 HTML 分享党首选。

### 3️⃣ guizang-ppt-skill · 设计师品味的瑞士风/杂志风

- **核心差异化**：**美学锚点极强、纪律极严**。两套风格定位清晰——Style A 电子杂志（像 Monocle 贴上代码）+ Style B 瑞士国际主义（Vignelli/Helvetica）。
- **瑞士风的"硬约束"是卖点**：22 个具名锁定版式（S01–S22，不准自创）、4 套锚点色（IKB/柠檬黄/柠檬绿/安全橙）、**禁止自定义 hex**（"保护美学比给自由更重要"）、16 列网格、无阴影无圆角无渐变。
- **配套校验器**：`scripts/validate-swiss-deck.mjs` 脚本拦住居中标题、实验版式、SVG 内写字、图片脱离槽位等——**带 Lint 的 PPT 生成**，独此一家。
- **额外能力**：Codex 配图流程（纪实照/信息图/流程图）、多平台封面（公众号 21:9、小红书 3:4、视频号横版）、截图再设计、按 B 切低性能静态模式。
- **注意**：**AGPL-3.0**（传染性开源，商用要谨慎）；强调"不适合大段表格/培训课件/多人协作"。
- **一句话**：要"高级感、有设计师味道"的线下分享/发布会 PPT，品味天花板。

### 4️⃣ html-ppt-skill · 数量与功能最全的 HTML 工具箱

- **核心差异化**：**资源数量碾压**——36 主题 + 15 套完整 deck + 31 单页版式 + 27 CSS 动效 + 20 个 Canvas FX（粒子爆炸/烟花/矩阵雨/力导向知识图谱/神经网络脉冲…）。
- **演讲者模式（亮点）**：按 `S` 弹出独立窗口，4 个磁吸卡片（当前页 / 下一页预览 / **逐字稿** / 计时器），两窗口 BroadcastChannel 同步，预览是 iframe 实渲保证像素一致。还自带"逐字稿三条黄金法则"（150–300 字/页、口语化、加粗关键词当提示信号）。
- **设计哲学**：token 驱动（`base.css` 一改全 deck 重排）、iframe 隔离预览、零构建纯静态、中英一等民。
- **一句话**：要**选项最多、特效最炫、要带逐字稿讲一场技术分享**，选它。

### 5️⃣ beautiful-html-templates · 纯模板库（不是独立 skill）

- **定位**：**34 套 HTML 模板的素材库**，本身没有 skill 工作流引擎，靠根目录 `AGENTS.md` + `index.json` 指导 agent 如何"读索引 → 匹配需求 → clone 模板 → 改内容"。
- **关系**：是 frontend-slides 的 `bold-template-pack` 的上游来源，可被任何 coding agent 直接消费（README 直接说"把这段话发给 agent"）。
- **模板质量**：每套带 3 张截图（封面/中页/尾页）展示不同版式适配能力，风格偏 editorial/neo-brutalism/retro 等有辨识度的方向。
- **一句话**：想要**大量现成高颜值 HTML 模板自己挑**，或给 frontend-slides 当弹药库。

### 6️⃣ GordenPPTSkill · 中国宝宝体质的"填模板"派

- **技术路径**：`python-pptx` 在**真实设计师 PPTX 模板**上做**无损文字替换**——只改文字不动排版/配色/字号，自带按文本框尺寸的**出框检测**和**同级标题字号一致校验**。
- **核心差异化**：内置 **17 套手工打磨的中文 PPTX 模板**（麦肯锡风、数据可视化、年终总结、商务提案…），信息密度高、商务质感，"更适合中国宝宝"。**模型兼容性好**，DeepSeek/小米 Mimo/国产模型都能跑（因为它不依赖强模型手写 SVG）。
- **自动更新机制**：技能像软件一样能 `apply_update.py` 增量 pull 新模板。
- **注意**：**非商业使用**（模板来自第三方设计师），商用需授权；模板高度依赖微软雅黑字体。
- **一句话**：**国产模型 + 中文商务汇报/年终总结/述职竞聘**，且接受非商用限制，性价比之选。

## 四、横向对比矩阵

| 维度 | ppt-master | GordenPPT | frontend-slides | guizang | html-ppt-skill | beautiful-templates |
|---|---|---|---|---|---|---|
| **输出** | 原生 PPTX | 原生 PPTX | HTML | HTML | HTML | HTML(库) |
| **可二次编辑** | ✅ PowerPoint | ✅ PowerPoint | ❌ 改代码 | ❌ 改代码 | ❌ 改代码 | ❌ 改代码 |
| **设计自由度** | 高(手绘SVG) | 受限(填模板) | 高(自定义) | **严约束**(美学锁定) | 中(选主题/版式) | 中(选模板) |
| **风格数量** | 6+ | 17(中文) | 12+34 | 9 | **36+31+47** | 34 |
| **配图能力** | AI生图+搜图 | 无 | 无 | Codex配图 | 无 | 无 |
| **语音/逐字稿** | ✅ TTS旁白 | ❌ | ❌ | ❌ | ✅ 演讲者模式 | ❌ |
| **PPT互转** | 可套用模板 | 模板即PPT | ✅ PPT→Web | ❌ | ❌ | ❌ |
| **质量控制** | 9条纪律+spec_lock | 出框检测+字号校验 | progressive loading | **Lint校验器** | iframe隔离 | index匹配 |
| **模型要求** | Claude Opus(高) | 任意(低) | 中 | 中 | 中 | 低 |
| **模型/数据本地** | 数据本地 | 数据本地 | 数据本地 | 数据本地 | 数据本地 | 数据本地 |
| **许可证** | MIT | ⚠️非商业 | MIT | ⚠️AGPL-3.0 | MIT | MIT |

## 五、按场景选型建议

| 你的场景 | 首选 | 次选 | 理由 |
|---|---|---|---|
| 必须交付**可在 PowerPoint 编辑**的真 PPT | **ppt-master** | GordenPPTSkill | 只有这两个出原生 PPTX |
| **中文商务汇报/年终总结/述职**，用国产模型 | **GordenPPTSkill** | ppt-master | 中文模板现成、模型要求低、信息密度高 |
| 做一场**线下/线上分享**，要高级感设计品味 | **guizang-ppt-skill** | frontend-slides | 瑞士风/杂志风美学天花板 |
| **不知道想要什么风格**，想边看边选 | **frontend-slides** | html-ppt-skill | "看图选风格"体验最好 |
| **技术分享**，要带逐字稿/演讲者模式 | **html-ppt-skill** | frontend-slides | 演讲者模式 + 47 种动效 |
| 要**选项最多最炫**、特效拉满 | **html-ppt-skill** | — | 36 主题+20 Canvas FX |
| 想要**大量现成 HTML 模板**自取 | **beautiful-html-templates** | frontend-slides | 34 套纯素材库 |
| **企业商用、要规避许可风险** | ppt-master / frontend-slides / html-ppt-skill | — | 都是 MIT；**避开** AGPL 的 guizang 和非商业的 GordenPPT |
| 想要**AI 配音/自动朗读**的演示 | **ppt-master** | — | 独家 TTS 旁白 |

## 六、综合结论

1. **两阵营分野是第一决策点**：要 `.pptx` → ppt-master（顶配）或 GordenPPT（中文商用性价比）；要网页 deck → 其余四个。
2. **设计哲学各不相同**：
   - ppt-master = 强纪律 + 手绘 SVG + 强模型，追求"真能用"的天花板；
   - guizang = 强约束 + Lint 校验，追求"高级品味"的下限保障；
   - frontend-slides = 渐进加载 + 看图选风，追求"零设计门槛"的体验；
   - html-ppt-skill = 数量堆料 + 演讲者模式，追求"功能最全"；
   - GordenPPT = 无损填模板，追求"国产模型也能出商务成品"。
3. **许可证红线**：商用环境避开 guizang（AGPL-3.0 传染）和 GordenPPTSkill（非商业）。
4. **作者生态**：frontend-slides + beautiful-html-templates 是同一作者的"引擎 + 弹药库"组合，可以配套用。

> **如果只能装一个**：要 PPTX 选 **ppt-master**，要 HTML deck 看重品味选 **guizang**、看重体验选 **frontend-slides**、看重功能全选 **html-ppt-skill**。
