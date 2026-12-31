---
name: BiliScribe
description: 方案 A · 冰川电光蓝满屏双页社论工作台（午夜墨蓝暗色默认 / 冰纸浅色 / 柔光羽化过渡）
colors:
  midnight-canvas: "#0A0C12"
  midnight-surface: "#12151E"
  midnight-surface-elev: "#171C2A"
  midnight-surface-card: "#1B2132"
  midnight-surface-track: "#252C40"
  midnight-ink: "#FFFFFF"
  midnight-ink-soft: "#F3F5FA"
  midnight-ink-secondary: "#DCE0EC"
  midnight-ink-muted: "#A5ADC2"
  midnight-ink-subtle: "#78809A"
  midnight-accent-blue: "#60A5FA"
  midnight-accent-blue-deep: "#3B82F6"
  midnight-accent-blue-bright: "#93C5FD"
  midnight-accent-teal: "#2DD4BF"
  midnight-accent-teal-bright: "#5EEAD4"
  midnight-cta-ink: "#FFFFFF"
  ice-canvas: "#F5F8FC"
  ice-surface: "#FFFFFF"
  ice-surface-raised: "#F1F5FA"
  ice-surface-track: "#DFE6F0"
  ice-ink: "#111827"
  ice-ink-secondary: "#374151"
  ice-ink-muted: "#64748B"
  ice-ink-subtle: "#8B96A8"
  ice-accent-blue: "#2563EB"
  ice-accent-teal: "#0F766E"
  ice-cta-bg: "#1D4ED8"
  ice-cta-ink: "#FFFFFF"
  verdict-credible-dark: "#4ADE80"
  verdict-credible-dot: "#34D399"
  verdict-credible-light: "#167942"
  verdict-credible-bg-light: "#E7F5ED"
  verdict-caution-dark: "#FB923C"
  verdict-caution-dot: "#F97316"
  verdict-caution-light: "#C2410C"
  verdict-caution-bg-light: "#FFF1E6"
  verdict-false-dark: "#FF7A73"
  verdict-false-dot: "#FF554D"
  verdict-false-light: "#C92A2A"
  verdict-false-bg-light: "#FDEBEB"
typography:
  display:
    fontFamily: '"Noto Serif SC", "Songti SC", "STSong", "Source Han Serif SC", Georgia, serif'
    fontSize: "29px"
    fontWeight: 700
    lineHeight: 1.50
    letterSpacing: "0.01em"
  headline:
    fontFamily: '"Noto Sans SC", -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", "Microsoft YaHei UI", sans-serif'
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.36
    letterSpacing: "-0.015em"
  title:
    fontFamily: '"Noto Sans SC", -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif'
    fontSize: "14.5px"
    fontWeight: 650
    lineHeight: 1.44
    letterSpacing: "-0.01em"
  body:
    fontFamily: '"Noto Sans SC", -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif'
    fontSize: "14.5px"
    fontWeight: 400
    lineHeight: 1.74
  label:
    fontFamily: '"Noto Sans SC", -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif'
    fontSize: "12.5px"
    fontWeight: 650
    lineHeight: 1.4
  mono:
    fontFamily: '"Cascadia Mono", ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace'
    fontSize: "12px"
    fontWeight: 650
    fontFeature: '"tnum"'
rounded:
  xs: "7px"
  sm: "9px"
  md: "14px"
  lg: "16px"
  xl: "22px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "22px"
  xl: "30px"
components:
  button-primary-blue:
    backgroundGradient: "linear-gradient(135deg, #60A5FA 0%, #3B82F6 52%, #2563EB 100%)"
    textColor: "{colors.midnight-cta-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    height: "48px"
    padding: "0 28px"
  page-switch-pill:
    activeGradient: "linear-gradient(135deg, #60A5FA 0%, #2563EB 100%)"
    activeTextColor: "{colors.midnight-cta-ink}"
    rounded: "{rounded.pill}"
    height: "32px"
  card-stage:
    backgroundColor: "{colors.midnight-surface}"
    textColor: "{colors.midnight-ink}"
    rounded: "{rounded.xl}"
    padding: "30px 36px 28px"
  verdict-stamp-caution:
    backgroundGradient: "linear-gradient(135deg, #FB923C 0%, #EA580C 100%)"
    textColor: "#FFFFFF"
    rounded: "{rounded.pill}"
    padding: "7px 15px"
  verdict-stamp-false:
    backgroundGradient: "linear-gradient(135deg, #FF7A73 0%, #EF4444 100%)"
    textColor: "#FFFFFF"
    rounded: "{rounded.pill}"
    padding: "7px 15px"
  verdict-stamp-credible:
    backgroundGradient: "linear-gradient(135deg, #4ADE80 0%, #22C55E 100%)"
    textColor: "#052010"
    rounded: "{rounded.pill}"
    padding: "7px 15px"
  chip-timestamp:
    textColor: "{colors.midnight-accent-blue-bright}"
    typography: "{typography.mono}"
    rounded: "{rounded.xs}"
    padding: "3.5px 9px"
---

# Design System: BiliScribe

## Overview

**Creative North Star: "方案 A · 冰川电光蓝满屏双页社论工作台（Luminous Editorial Verdict Workbench）"**

BiliScribe 是面向 B 站视频的字幕提取与可选 AI 论点可信度核查工作台。本设计语言定稿为 **方案 A（冰川电光蓝满屏版）**：在 Apple 社论极简秩序基础上，彻底消除窄卡片四周的大片无效留白，通过 **双页切换结构（「总览页 · Overview」 + 「分论点与证据页 · Claims & Evidence」）** 与 **高聚焦冷色社论色阶（冰川电光蓝 + 薄荷青信源色 + 实心三态裁决章）**，让用户首屏 1 秒锁定「视频主题 → 总体是否可信 → 核心主张是什么 → AI 核查总评」，再一键步入分论点与权威证据链的深度核验。

界面摒弃营销着陆页与模板化“AI 卡片汤”（无营销 Hero、无虚假线框图、无全大写眉标、无零计数噪音胶囊）。页面默认以沉静高聚焦的 **午夜墨蓝（Midnight Ink）** 深色模式启动，支持通过左上角一键柔光波切换至清爽高对比的 **冰纸浅色（Ice Paper Alabaster）** 模式。

**布局与结构参考原型：**
- 交互原型源码：`.scratch/ui-mockup/biliscribe-two-page-mockup.html`

**Key Characteristics:**
- **双页清晰分工（总览 / 分论点）**：顶栏提供高可见度冰川电光蓝双页切换胶囊。第 1 页「总览」专注社论级宏观结论，**不出现具体外部论据列表**；第 2 页「分论点」采用满屏主从双栏承接逐条裁决、原字幕高亮摘录与外部权威证据链。
- **消除大片留白 & 强主题聚焦**：第 1 页单卡拉宽至满屏舒适阅读比例（最大宽度 `1120px–1180px`），视频标题置顶醒目呈现，下方以「裁决横幅 → 电光蓝核心主张聚焦盒 → 语义高亮核查总评 → 三栏横向内容总结 → 电光蓝主按钮」形成紧密的满屏阅读节奏。
- **纯字幕与 AI 核查严格隔离**：关闭「AI 核查」开关时，隐藏「总览 / 分论点」双页切换与全部观点/裁决/论据界面，只呈现干净的原字幕流与导出操作。
- **零构建轻量化**：保持原生 HTML / CSS / Vanilla JS 与 CSS Custom Properties，不引入重型前端构建链。

---

## Colors

色彩体系以 **午夜墨蓝（暗色，默认）** 为核心基准，辅以对称的 **冰纸浅色（Ice Paper）** 映射。暗色模式下采用清晰分明的四阶功能色分工，去除刺眼柠檬黄，让重点信息第一时间跳脱出来：

### 1. Canvas & Surfaces（丰富层次，拒绝黑上压黑）
- **午夜画布 (`--bg`)**：`#0A0C12`（叠加独立 GPU 层的微弱电光蓝 `rgba(59,130,246,0.13)` 与薄荷青 `rgba(45,212,191,0.08)` 顶部环境微光）
- **主舞台卡片 (`--surface`)**：`linear-gradient(180deg, #151925 0%, #11141D 100%)`（基色 `#12151E`）
- **次级抬升表面 (`--surface-elev`)**：`#171C2A`（用于 AI 核查总评盒、原字幕对照盒、左栏分论点行）
- **内嵌独立卡片 (`--surface-card`)**：`#1B2132`（用于三栏内容总结卡片、外部权威论据卡片）
- **进度槽轨道 (`--surface-track`)**：`#252C40`
- **文字层级**：纯白主标题 `#FFFFFF` → 柔白大字 `#F3F5FA` → 清晰正文 `#DCE0EC` → 次要说明 `#A5ADC2` → 弱元信息 `#78809A`
- **干净卡片顶缘**：主舞台卡片不额外叠加彩色装饰横条，依靠 `1px` 顶部光学高光（`inset 0 1px 0 rgba(255,255,255,0.11)`）与柔和细描边勾勒克制边缘。

### 2. Primary Glacier Electric Blue Focus（核心主张、主行动与选中焦点）
- **冰川电光蓝（CSS token `--gold` / `--gold-deep` / `--gold-bright` 兼容映射）**：`#60A5FA` / `#3B82F6` / `#93C5FD`
- **电光蓝主行动按钮 & 顶栏激活胶囊**：`linear-gradient(135deg, #60A5FA 0%, #3B82F6 52%, #2563EB 100%)` 配纯白字 `#FFFFFF` 与外发光 `0 8px 26px rgba(59, 130, 246, 0.42)`
- **核心主张聚焦盒**：底色 `linear-gradient(135deg, rgba(59, 130, 246, 0.17) 0%, rgba(96, 165, 250, 0.06) 55%, rgba(24, 29, 44, 0.88) 100%)`，描边 `1px solid rgba(96, 165, 250, 0.42)`，顶部配实心电光蓝标签胶囊「视频核心主张」
- **原字幕命中句高亮**：电光蓝左竖条 `inset 3px 0 0 #60A5FA` + 渐变蓝底 `rgba(59, 130, 246, 0.24 → 0.09)` + 实心电光蓝时间戳反白标签（`#3B82F6` 底 + `#FFFFFF` 字）
- **左栏选中分论点右侧竖条**：`4px` 电光蓝发光指示条（`box-shadow: 0 0 12px rgba(59, 130, 246, 0.72)`）。

### 3. Editorial Mint-Teal（视频溯源、章节序号与外部权威信源）
- **薄荷青信源色 (`--cyan` / `--cyan-bright`)**：`#2DD4BF` / `#5EEAD4`；柔底 `rgba(45, 212, 191, 0.14)`；描边 `rgba(45, 212, 191, 0.36)`
- **严格用途限定**：仅用于 B 站 BV 号高亮、字幕来源/ASR 溯源胶囊、「视频内容总结」章节编号（`01/02/03`）、「查看上下文全文 →」链接、以及外部权威论据卡片的**标题、边框微光与 `↗` 外链按钮**，从视觉上清晰区分“主界面操作焦点（电光蓝）”、“客观信源与导航（薄荷青）”和“红橘绿事实裁决”。

### 4. High-Vibrancy Tri-State Verdict Semantics（三态裁决色）
- **可信 / 有证据支持（Credible）**：实心章 `linear-gradient(135deg, #4ADE80, #22C55E)` 配 `#052010` 字；轻量胶囊文字 `#6EE7B7`、圆点 `#34D399`、底色 `rgba(48, 209, 88, 0.17)`、描边 `rgba(74, 222, 128, 0.44)`
- **需限定 / 夸大（Caution · 暖橘珊瑚）**：实心章 `linear-gradient(135deg, #FB923C, #EA580C)` 配 `#FFFFFF` 字；轻量胶囊文字 `#FED7AA`、圆点 `#F97316`、底色 `rgba(249, 115, 22, 0.17)`、描边 `rgba(251, 146, 60, 0.44)`
- **不可信 / 虚假（False）**：实心章 `linear-gradient(135deg, #FF7A73, #EF4444)` 配 `#FFFFFF` 字；轻量胶囊文字 `#FCA5A5`、圆点 `#FF554D`、底色 `rgba(255, 69, 58, 0.18)`、描边 `rgba(255, 107, 99, 0.48)`
- **语义氛围底（Verdict Hero Wash）**：总览页顶部的整片裁决横幅、第 2 页右栏顶部的当前论点裁决头，以及左栏选中项均根据其自身裁决状态注入低饱和语义渐变底色与同色描边，使风险等级一望即知。

### 5. Ice Paper Light Theme（对称浅色映射 `data-theme="light"`）
- 画布 `#F5F8FC` → 主舞台卡片 `#FFFFFF` → 次级表面 `#F1F5FA` → 轨道 `#DFE6F0`；文字 `#111827` / `#374151` / `#64748B`；主聚焦色映射为钴蓝 `#2563EB`（主 CTA 与激活双页切换采用 `#3B82F6 → #1D4ED8` 配纯白字 `#FFFFFF`）；外部信源映射为深松石青 `#0F766E`；三态裁决色对应 `#167942` / `#C2410C` / `#C92A2A` 与浅底 `#E7F5ED` / `#FFF1E6` / `#FDEBEB`。

### Named Rules
- **The Role-Separated Accent Rule.** 冰川电光蓝仅用于主焦点/核心主张/主按钮/选中态；薄荷青/深青仅用于视频与外部信源锚点；红橘绿仅用于事实可信度裁决与开关激活态，严禁互相串用。
- **The Zero-Flash Default Dark Rule.** 默认主题恒为 `dark`；必须在 `<head>` 渲染前同步读取 `localStorage`（`biliscribe_theme_pref`）写入 `document.documentElement.dataset.theme`，杜绝白屏闪烁。
- **The Zero-Count Silence Rule.** 筛选胶囊与分布光谱条中，数量为 `0` 的裁决类别必须隐藏，绝不渲染 `不可信 · 0` 等噪音胶囊。

---

## Typography

**Display Font (Core Claim Quote Only):** `"Noto Serif SC", "Songti SC", "STSong", "Source Han Serif SC", Georgia, serif`
**Body & UI Font:** `"Noto Sans SC", -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Microsoft YaHei UI", sans-serif`
**Mono Font (Timestamps, Domains & Counters):** `"Cascadia Mono", ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace`

### Hierarchy
- **Display（视频核心主张大引语）**：`700` 字重、`28px–30px`、`line-height: 1.50`、纯白 `#FFFFFF`、全角双引号包裹，置于电光蓝聚焦盒内作为总览页第一视觉锚点。
- **Headline（视频标题 / 右栏分论点主标题）**：`700` 字重、`20px–22px`、`line-height: 1.36`、无衬线纯白。
- **Title（总结卡片标题 / 左栏分论点标题 / 外部证据标题）**：`650–700` 字重、`14.5px–15px`、`line-height: 1.42–1.44`。
- **Body（AI 核查总评 / 核查理由 / 原字幕与证据摘要）**：`400` 字重、`13.5px–15px`、`line-height: 1.64–1.78`。
- **Mono（时间戳 `MM:SS` / 综合可信度 / 域名）**：`650–800` 字重、`11.5px–12.5px`，强制启用 `font-variant-numeric: tabular-nums`（`.tnum`）。

### Named Rules
- **The One-Serif Rule.** 全站仅「视频核心主张」大引语使用中文衬线体，其余一切标题、正文与按钮坚持现代无衬线。
- **The Unambiguous Copy Rule.** 严禁并列使用语义重叠的「视频总观点」与「主观点总结」；固定区分 **「视频核心主张」**（UP 主原立场）与 **「AI 核查总评」**（AI 查证后的综合评判）。

---

## Layout

整体采用 **「吸顶毛玻璃命令顶栏（62px）+ 双页切换主舞台（最大宽度 `1200px–1280px`）」** 结构：

### 顶栏结构（62px sticky glass）
```
[Logo][深/浅光波]   [ B站视频链接输入框 | 参数▾ | AI核查开关 | 开始 ]   [总览 | 分论点 N] [历史][登录][引擎]
```
- 仅在 **AI 核查结果态** 显示「总览 / 分论点 N」电光蓝双页切换胶囊；在空闲态、运行态或纯字幕模式下隐藏该双页切换胶囊。
- 当任务启动运行后，居中命令胶囊保持原地变形为实时进度胶囊（4 柱律动条 + 阶段 + `search_web` 实时检索词 + 进度百分比 + 取消按钮 + 底部 `2px` 渐进光轨）。

### 第 1 页：总览页 · Overview（满屏单卡社论视图，不展示外部论据列表）
```
+===========================================================================+
| 视频标题（20px 粗白）· UP主 · 时长 · 外部来源数          [B站AI字幕 / ASR溯源] |
+---------------------------------------------------------------------------+
| [实心裁决章] 一句话明确回答“是否可信”                     [ 63% 综合可信度 ] |  ① 整片裁决横幅
| [━━━━━━━━━━━━ 发光三色分布光谱条 ━━━━━━━━━━━━]                              |     (语义渐变底)
| [可信 2 (40%)] [需限定 2 (40%)] [不可信 1 (20%)]        共拆解 5 条核心分论点 |
+---------------------------------------------------------------------------+
| [视频核心主张]（实心电光蓝标签）                                             |  ② 电光蓝聚焦盒
| “醒目中文衬线体视频核心主张大引语（29px 纯白）”                               |
+---------------------------------------------------------------------------+
| ● AI 核查总评                                                              |  ③ 核查总评块
| 精炼判断说明，支持对“成立点/失实点/限定前提”进行语义色柔底高亮                 |
+---------------------------------------------------------------------------+
| ● 视频内容总结                                                             |  ④ 三栏横向 Bento
| [ 01  00:42–04:55 ]   [ 02  04:56–09:20 ]   [ 03  09:21–14:28 ]           |     (映射 key_points)
| 技术路线拆解 + 简述     量产窗口与成本推演      产业链格局预判                 |
+---------------------------------------------------------------------------+
| 提示：逐条查看 5 条分论点裁决、原字幕定位与 11 份论据    [查看分论点与查证论据 →] |  电光蓝发光主按钮
+===========================================================================+
```
- **导出与原字幕快捷操作**（`原字幕全文 / 复制核查包 / 导出 MD / 导出 HTML`）可克制收纳在视频信息行右侧或卡片顶部工具区，不喧宾夺主。

### 第 2 页：分论点与证据页 · Claims & Evidence（筛选栏 + 满屏主从双栏）
```
[全部 5] [● 不可信 1] [● 需限定 2] [● 可信 2]                 按风险优先级排序 [↑][↓] 切换
+----------------------------------+----------------------------------------+
| 分论点索引                   5/5 | +------------------------------------+ |
| +------------------------------+ | | [实心不可信章] 分论点 01/05 [原视频06:14]| |
| | [不可信]              [06:14]|┃| | 分论点主标题（22px 纯白）             | |
| | 分论点标题                    |┃| | 完整核查理由 + [可信度评估 ━━━ 18%]   | |
| | ━━━ 18%               3条论据 |┃| +------------------------------------+ |
| +------------------------------+ | ● 原字幕时间戳摘录      查看上下文全文 → |
| | [需限定]              [03:42]| | [ 06:08  前一句上下文                  ] |
| | 其余论点等高铺满无底端空洞     | | [[06:14] “电光蓝高亮命中句（左蓝条+蓝底）” ] |
| +------------------------------+ | [ 06:21  后一句上下文                  ] |
| ...                              | ● 外部权威论据 · 3 条                   |
| -------------------------------- | [ 薄荷青标题 + [↗] · 核心释义 · 蓝调域名 ] |
| 已放行合理修辞 / 过渡表述    2条▾ | [ 若为站点根主页挂暖橘色“仅站点主页”警示 ] |
+----------------------------------+----------------------------------------+
```
- **左栏比例**：`396px minmax(0, 1fr)`（间距 `18px`）；左栏采用 `flex: 1` 均衡铺满或舒适滚动，确保常规 3–6 条分论点时**底部无大片空洞**；底部折叠收纳「已放行合理修辞 / 过渡表述」。
- **响应式断点**：
  - `≤ 1080px`：第 1 页「视频内容总结」三栏转为单列或双列；第 2 页主从双栏转为上下堆叠（左栏取消 sticky）。
  - `≤ 760px`：顶栏精简为两列，双页切换胶囊吸顶置于主舞台顶部，移动端底栏提供历史/登录/引擎入口。

---

## Elevation, Motion & Components

### Elevation & GPU Layer Rules
- 采用 **顶部光学高光（`inset 0 1px 0 rgba(255,255,255,0.11)`）+ 深邃环境阴影 + `1px` 细环**，严禁使用 `background-attachment: fixed`；环境微光放在独立的 `position: fixed; inset: 0; contain: strict; transform: translateZ(0)` 层。

### Theme Toggle & Page Switch Transitions
- **深/浅主题柔边圆波过渡（Feathered Radial Wave）**：继续保留 `@property --wave-r` 驱动的 `820ms` 恒定 `260px` 柔边圆波过渡、`html.vt-running` 冻结策略与 `prefers-reduced-motion: reduce` 瞬切降级。
- **双页切换过渡（总览 ↔ 分论点）**：切换时执行轻量 `220ms` 淡入微位移（`translate3d(0, 6px, 0) → 0`），并同步更新顶栏电光蓝胶囊激活态与 URL hash/state（如支持键盘快捷键或浏览回退体验更佳）；点击总览页底部「查看分论点与查证论据 →」平滑切换至第 2 页并滚回顶部。

### Master-Detail & Evidence Preservation Rules
- 保留左栏物理滑动选中态与 `↑ / ↓` 键盘导航、右栏 `260ms` 轻量切换过渡。
- 保留外部权威证据链接的 `仅站点主页，非具体原文` 琥珀警示标签、非时间来源（如 `标题` / `简介`）静态不可点规则、ASR 触发时的真实模型/设备/时间戳溯源徽章，以及历史记录/完整原字幕右侧弹簧抽屉与设置弹窗草稿隔离。
- 保留「Button Micro-Motion Matrix」（主 CTA 光学扫光、复制对勾弹入、下载箭头微移、iOS 开关按压挤压、证据卡片 `↗` 45° 推出、危险按钮低饱和告警红微光），全部仅驱动 GPU 属性并尊重 `prefers-reduced-motion: reduce`。

---

## Do's and Don'ts

### Do:
- **Do** 严格遵守总览页 4 块核心结构 + 底部电光蓝主按钮，绝不在总览页堆砌具体外部证据卡片。
- **Do** 保持总览页与分论点页满屏舒适比例、清晰文字对比度与色阶区分，消除大片死白/死黑空洞。
- **Do** 在后端旧历史报告缺少新增字段时优雅降级（如 `thesis_statement` 回退至 `verdict_title`、`key_points` 为空时隐藏三栏总结块或回退至精炼要点），不破坏历史记录渲染。
- **Do** 在纯字幕模式与 AI 核查模式之间保持彻底隔离：AI 开关关闭时，页面不得出现任何「总览 / 分论点」切换、观点主张、可信度光谱条或裁决徽章。

### Don't:
- **Don't** 混用概念重叠的「视频总观点」与「主观点总结」标签；统一使用「视频核心主张」与「AI 核查总评」。
- **Don't** 添加营销型 Hero 标语、装饰性多余图标、全大写英文眉标、Emoji 替代矢量图标或计数为 `0` 的裁决胶囊。
- **Don't** 破坏 `AGENTS.md` 中的工程边界（包括本地 ASR 可选依赖懒加载、网络/登录/限流错误不自动回退 ASR、字幕归属权校验、纯前端零构建静态栈）。
