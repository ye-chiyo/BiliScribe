---
name: BiliScribe
description: 证据双栏 · 主从深度阅览设计语言（午夜墨蓝暗色默认 / 暖象牙浅色 / 柔光羽化过渡）
colors:
  midnight-canvas: "#0A0C12"
  midnight-surface: "#12151E"
  midnight-surface-raised: "#181C28"
  midnight-surface-track: "#202536"
  midnight-ink: "#F5F2EB"
  midnight-ink-secondary: "#CBC9C3"
  midnight-ink-muted: "#9195A4"
  midnight-ink-subtle: "#656A7A"
  midnight-accent-gold: "#E6BC7B"
  midnight-cta-ink: "#111319"
  ivory-canvas: "#F6F4EE"
  ivory-surface: "#FFFFFF"
  ivory-surface-raised: "#F3F1EA"
  ivory-surface-track: "#E9E6DC"
  ivory-ink: "#191815"
  ivory-ink-secondary: "#3F3D38"
  ivory-ink-muted: "#69665E"
  ivory-ink-subtle: "#8C887E"
  ivory-accent-amber: "#9A5B13"
  ivory-cta-bg: "#141310"
  ivory-cta-ink: "#FAF8F2"
  verdict-credible-dark: "#4ADE80"
  verdict-credible-dot: "#30D158"
  verdict-credible-light: "#167942"
  verdict-credible-bg-light: "#E7F5ED"
  verdict-caution-dark: "#FBBF24"
  verdict-caution-dot: "#FF9F0A"
  verdict-caution-light: "#9E5A00"
  verdict-caution-bg-light: "#FDF2E1"
  verdict-false-dark: "#FF6E66"
  verdict-false-dot: "#FF453A"
  verdict-false-light: "#C92A2A"
  verdict-false-bg-light: "#FDEBEB"
typography:
  display:
    fontFamily: '"Songti SC", "STSong", "Noto Serif SC", "Source Han Serif SC", Georgia, serif'
    fontSize: "21.5px"
    fontWeight: 700
    lineHeight: 1.48
    letterSpacing: "0.008em"
  headline:
    fontFamily: '-apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif'
    fontSize: "20px"
    fontWeight: 680
    lineHeight: 1.38
    letterSpacing: "-0.018em"
  title:
    fontFamily: '-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif'
    fontSize: "13.5px"
    fontWeight: 630
    lineHeight: 1.42
    letterSpacing: "-0.01em"
  body:
    fontFamily: '-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif'
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.72
  label:
    fontFamily: '-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif'
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.4
  mono:
    fontFamily: 'ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace'
    fontSize: "11.5px"
    fontWeight: 600
    fontFeature: '"tnum"'
rounded:
  xs: "7px"
  sm: "9px"
  md: "13px"
  lg: "14px"
  xl: "20px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "20px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.midnight-ink}"
    textColor: "{colors.midnight-cta-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    height: "28px"
    padding: "0 14px"
  button-soft-pill:
    backgroundColor: "{colors.midnight-surface}"
    textColor: "{colors.midnight-ink-secondary}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    height: "30px"
    padding: "0 11px"
  button-soft-rect:
    backgroundColor: "{colors.midnight-surface-raised}"
    textColor: "{colors.midnight-ink-secondary}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    height: "30px"
    padding: "0 11px"
  card-stage:
    backgroundColor: "{colors.midnight-surface}"
    textColor: "{colors.midnight-ink}"
    rounded: "{rounded.xl}"
    padding: "20px 24px"
  badge-credible:
    textColor: "{colors.verdict-credible-dark}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "3.5px 10px"
  badge-caution:
    textColor: "{colors.verdict-caution-dark}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "3.5px 10px"
  badge-false:
    textColor: "{colors.verdict-false-dark}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "3.5px 10px"
  chip-timestamp:
    textColor: "{colors.midnight-accent-gold}"
    typography: "{typography.mono}"
    rounded: "{rounded.xs}"
    padding: "2.5px 8px"
---

# Design System: BiliScribe

## Overview

**Creative North Star: "证据双栏 · 主从深度阅览室（The Editorial Verdict Room）"**

BiliScribe 是面向 B 站视频的字幕提取与可选 AI 论点可信度核查工作台。本设计语言融合 **Apple 硬件级精密交互克制感** 与 **权威调查报告的社论阅读秩序**，服务于 `Operate + Read` 复合场景：让用户一进入结果页，就能在首屏瞬间看清三件事——**视频核心观点是什么、拆解分析了哪些论点、每条论点是否可信**——并在无手风琴折叠疲劳、无多层弹窗跳转的前提下完成原句与外部证据的核验。

界面摒弃营销着陆页与模板化“AI 卡片汤”（无营销 Hero、无悬浮假线框图、无全大写眉标、无零计数噪音胶囊、无 4px 彩色左边框）。页面默认以沉静专注的 **午夜墨蓝（Midnight Ink）** 深色模式启动，支持通过左上角一键柔光波切换至温润纸感的 **暖象牙（Warm Ivory Alabaster）** 浅色模式。

**Key Characteristics:**
- **首屏直击核心**：通栏观点裁决头 + 主从双栏阅览，左栏永久陈列全部论点真假，右栏随选中项即时展示理由、原字幕前后文与权威证据链。
- **纯字幕与 AI 核查严格隔离**：关闭「AI 核查」开关时，界面只呈现干净的原字幕与导出操作，**绝不出现任何观点、论点、可信度或裁决元素**。
- **精密物理动效**：顶部命令胶囊在输入态与运行态间原地变形；左栏采用 GPU 硬件加速的物理滑动高亮条与键盘 `↑ / ↓` 导航；深/浅主题切换采用恒定宽度柔光羽化波或等价无跳变过渡。
- **零构建轻量化**：保持原生 HTML / CSS / Vanilla JS 与自定义变量体系，不引入重型前端构建链。

---

## Colors

色彩体系分为 **午夜墨蓝（暗色，默认）** 与 **暖象牙（浅色）** 两套对称映射，统一用少量暖金/琥珀作焦点强调，将绿/琥珀/红严格保留给事实可信度裁决语义。

### Primary（品牌焦点与交互高亮）
- **温润鎏金 · Midnight Accent Gold** (`#E6BC7B`，暗色) / **暖琥珀墨 · Ivory Accent Amber** (`#9A5B13`，浅色)：用于焦点边框、时间戳胶囊文字、选中项右侧指示条、外部权威证据链接标题与原字幕高亮行。柔和底色分别采用 `rgba(230, 188, 123, 0.13)`（暗色）与 `rgba(154, 91, 19, 0.095)`（浅色）。
- **主行动按钮（Primary CTA）**：暗色下采用微渐变纸白（`linear-gradient(180deg, #F6F3EC 0%, #E3DDD2 100%)` 配深墨字 `#111319`）；浅色下采用微渐变深炭黑（`linear-gradient(180deg, #25231F 0%, #141310 100%)` 配暖白字 `#FAF8F2`），高反差但拒绝刺眼纯黑/纯白。

### Semantic（可信度三态裁决色）
- **可信 / 有证据支持（Credible）**：指示圆点 `#30D158`（浅色 `#28CD41`）；文字 `#4ADE80`（暗色）/ `#167942`（浅色）；浅底 `rgba(48, 209, 88, 0.13)` / `#E7F5ED`。
- **需限定 / 夸大 / 主页警示（Caution）**：指示圆点 `#FF9F0A`；文字 `#FBBF24`（暗色）/ `#9E5A00`（浅色）；浅底 `rgba(255, 159, 10, 0.14)` / `#FDF2E1`。
- **不可信 / 虚假（False）**：指示圆点 `#FF453A`（浅色 `#E53935`）；文字 `#FF6E66`（暗色）/ `#C92A2A`（浅色）；浅底 `rgba(255, 69, 58, 0.15)` / `#FDEBEB`。

### Neutral（双主题画布与层次）
- **午夜墨蓝（暗色默认 `data-theme="dark"`）**：画布 `#0A0C12` → 主舞台卡片 `#12151E` → 次级面板/内嵌框 `#181C28` → 轨道/进度槽 `#202536`；文字层级 `#F5F2EB`（主墨白）→ `#CBC9C3`（正文）→ `#9195A4`（次要说明）→ `#656A7A`（弱提示）；细线 `rgba(255, 255, 255, 0.078)`，强调线 `rgba(255, 255, 255, 0.155)`。
- **暖象牙（浅色 `data-theme="light"`）**：画布 `#F6F4EE` → 主舞台卡片 `#FFFFFF` → 次级面板 `#F3F1EA` → 轨道 `#E9E6DC`；文字层级 `#191815` → `#3F3D38` → `#69665E` → `#8C887E`；细线 `rgba(25, 24, 21, 0.075)`，强调线 `rgba(25, 24, 21, 0.15)`。

### Named Rules
- **The Verdict-Only Color Rule.** 红、黄、绿三色仅用于表达论点可信度、连接状态点与开关激活态，不得用于普通装饰标签或无状态按钮。
- **The Zero-Flash Default Dark Rule.** 默认主题恒为 `dark`；必须在 `<head>` 渲染前同步读取 `localStorage`（如 `biliscribe_theme_pref`）写入 `document.documentElement.dataset.theme`，彻底杜绝白屏闪烁。
- **The Zero-Count Silence Rule.** 筛选胶囊与分布条中，数量为 `0` 的裁决类别必须隐藏，绝不渲染 `虚假信息 · 0` 这类无效视觉噪音。

---

## Typography

**Display Font (Core Thesis Only):** `"Songti SC", "STSong", "Noto Serif SC", "Source Han Serif SC", Georgia, serif`
**Body & UI Font:** `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif`
**Mono Font (Timestamps & Counters):** `ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, monospace`

**Character:** 仅在顶栏通幅的「视频核心观点」大引语上使用高质感中文衬线体，赋予结论以社论权威感；其余全部交互控件、论点列表与正文说明统一使用清晰克制的系统无衬线体，时间戳与统计数字强制开启 `font-variant-numeric: tabular-nums`（`.tnum`）以保证纵向对齐与动态计数不抖动。

### Hierarchy
- **Display（视频核心观点）**：`700` 字重、`21.5px`、`line-height: 1.48`、`letter-spacing: 0.008em`，衬线体，用全角双引号包裹，承担整页第一视觉锚点。
- **Headline（右栏论点主标题）**：`680` 字重、`20px`、`line-height: 1.38`、`letter-spacing: -0.018em`，无衬线。
- **Title（视频标题 / 区块标题 / 左栏论点行标题）**：`600–660` 字重、`13.5px`、`line-height: 1.42`。
- **Body（拆解理由与原字幕正文）**：`400` 字重、`13.5px–14px`、`line-height: 1.62–1.72`，单行阅读宽度控制在易扫读范围内。
- **Label（状态徽章 / 按钮 / 区块小标题）**：`550–640` 字重、`11.5px–12.5px`，绝不使用无意义的全大写英文眉标。
- **Mono（时间戳 `MM:SS` / 域名 / 日志）**：`600` 字重、`11px–12px`、等宽数字对齐。

### Named Rules
- **The One-Serif Rule.** 全页只有「视频核心观点」使用衬线体，其余一切标题与按钮坚持无衬线，防止版面风格散乱。
- **The Tabular Digits Rule.** 所有分数（如 `5/5`）、置信度百分比（`74%`）、时间戳（`00:11`）与检索次数必须启用 `tabular-nums`。

---

## Layout

整体采用 **「吸顶毛玻璃命令顶栏 + 居中最大宽度 `1280px` 主舞台」** 结构，主舞台纵向仅由两层组成，最大化首屏有效信息密度：

```
+-------------------------------------------------------------------------+
| [Logo][深/浅光波]     [ 粘贴链接 | 参数▾ | AI核查开关 | 开始 ]    [历史][引擎] |  60px sticky glass
+-------------------------------------------------------------------------+
| 视频元信息条（标题 · UP主 · 时长 · 字幕来源/ASR溯源）       [原字幕][核查包][MD][HTML] |
| [整片裁决徽章]  “视频核心观点（衬线体）”           |  5/5 基本成立           |  Banner (1fr : 316px)
|                一句话总判定标题                    |  [可信度分布光谱条]      |
+--------------------------------------------------+----------------------+
| 已分析论点与可信度（404px sticky）  | 深度裁决与证据台（minmax(0, 1fr)）      |
| [全部 5][需限定 2][可信 3]          | [裁决结论]                 [原视频 00:11] |
| ┌──────────────────────────────┐  | 论点主标题 + 完整核查理由               |
| │ [需限定]               [00:11]│┃ | [可信度评估条 ━━━━━━━━━━━ 74%]         |
| │ 论点标题 · 迷你置信条 · 证据数 │┃ | 原字幕上下文对照（前一句 / 高亮本句 / 后一句）|
| └──────────────────────────────┘  | 外部权威证据链（标题 · 摘要 · 域名 · 主页警示）|
| ··· 其余论点永久同屏可见            |                                       |
| [v] 已放行合理修辞 / 包装表述 (2)   |                                       |
+-----------------------------------+-------------------------------------+
```

- **容器与留白节奏**：主舞台 `max-width: 1280px`，水平内边距 `24px`，顶部间距 `18px`，主区块间统一 `16px` 栅格间隙。
- **主从比例**：观点横幅内左文右表为 `minmax(0, 1fr) 316px`（间距 `26px`）；下方主从双栏为 `404px minmax(0, 1fr)`（左栏 `position: sticky; top: 76px`）。
- **纯字幕模式布局**：当「AI 核查」关闭时，观点横幅与主从双栏整块替换为单一干净的 `.pure-stage` 容器（视频信息 + 关键词检索框 + 下载/复制/一键升级 AI 核查 + 带时间戳纯字幕列表）。
- **响应式断点**：
  - `≤ 1020px`：观点横幅转为单列（右侧评估区改为上边框分隔）；主从双栏转为上下堆叠（左栏取消 sticky）；运行态四步条改为 `2 × 2`。
  - `≤ 760px`：顶栏精简为两列，主舞台左右内边距收紧至 `14px`。

---

## Elevation & Depth

本系统采用 **「顶部光学高光（Specular Top Edge）+ 克制环境深阴影 + 极细 1px 轮廓环」** 的硬件分层语言，而非扁平无界或过重模糊阴影。

### Shadow Vocabulary
- **Specular Highlight (`--spec`)**：暗色 `inset 0 1px 0 rgba(255, 255, 255, 0.085)`；浅色 `inset 0 1px 0 rgba(255, 255, 255, 0.98)`——赋予每张主卡片玻璃/金属顶面反光质感。
- **Elevation Sm (`--shadow-sm`)**：用于顶栏胶囊与轻按钮；暗色 `var(--spec), 0 2px 6px rgba(0,0,0,0.34), 0 0 0 1px rgba(255,255,255,0.07)`，浅色 `var(--spec), 0 1px 3px rgba(20,18,12,0.045), 0 0 0 1px rgba(25,24,21,0.055)`。
- **Elevation Md (`--shadow-md`)**：用于主舞台三大核心容器（观点横幅、左栏论点索引、右栏深读台）；暗色 `var(--spec), 0 18px 44px rgba(0,0,0,0.48), 0 0 0 1px rgba(255,255,255,0.08)`，浅色 `var(--spec), 0 12px 32px rgba(25,22,14,0.065), 0 1px 3px rgba(25,24,21,0.04), 0 0 0 1px rgba(25,24,21,0.055)`。
- **Elevation Pop (`--shadow-pop`)**：用于参数弹出层、侧滑抽屉与设置弹窗，提供更强的悬浮层次分离。
- **语义顶光线**：观点横幅顶缘嵌一条 `2px` 渐隐微光线（可信为绿色、高风险为红色），替代俗套的 `4px` 彩色左边框。

### Named Rules
- **The GPU Ambient Layer Rule.** 页面背景微光必须放在独立的 `position: fixed; inset: 0; contain: strict; transform: translateZ(0)` 非交互层中，**严禁在 `body` 上使用 `background-attachment: fixed`**（避免 View Transitions 与滚动时触发整页 CPU 重绘卡顿）。

---

## Shapes

采用同心递增的柔和圆角体系，所有嵌套容器遵循外大内小的视觉同心原则：
- **主舞台卡片 / 侧滑抽屉 / 弹窗**：`20px`
- **命令参数弹出层**：`18px`
- **内嵌上下文盒（原字幕对照块）**：`14px`
- **论点索引行 / 滑动高亮板 / 权威证据卡片**：`13px`
- **矩形操作按钮 / 筛选芯片**：`8px–9px`
- **时间戳胶囊**：`7px`
- **顶栏命令胶囊 / 状态徽章 / iOS 开关 / 主题切换按钮**：全胶囊 `999px`
- **品牌图标底框**：Apple Squircle 比例 `28px × 28px`，`border-radius: 8.5px`

---

## Components

### Top-Left Circular Wave Theme Toggle（标志性动效组件）
左上角固定紧贴品牌标识，一键切换深/浅主题，内嵌预挂载双图标（月亮 / 太阳纯 CSS `scale + rotate + opacity` 切换，**点击时零 `innerHTML` 重建**）。
- **默认主题过渡（柔边圆波 · Feathered Radial Wave）**：
  - 使用 CSS Houdini 注册属性 `@property --wave-r { syntax: '<length>'; inherits: true; initial-value: 0px; }` 驱动 `::view-transition-new(root)` 的 `radial-gradient` 蒙版。
  - 从按钮中心 `(var(--vx), var(--vy))` 匀速扩张至 `maxR + 280px`，保持 **恒定 `260px` 宽度的丝绒柔光羽化带**，时长 `820ms`，缓动 `cubic-bezier(0.32, 0.08, 0.36, 0.96)`，彻底消除生硬刀切边缘与中后段突然闪白/闪黑。
  - 截帧与过渡期间对 `html` 挂 `.vt-running` 冻结内部元素 CSS `transition`（仅让两张静态 GPU 纹理合成），过渡结束在 `vt.finished` 中清理并触发按钮外圈 `520ms` 轻盈涟漪回响。
  - 备选合规过渡（均经实机验证）：**呼吸融化**（`480ms` Apple 交叉溶变）、**斜向光幕**（`135°` 柔边线性面积扫过 `720ms`）、**匀速圆波**（28 帧 `smoothstep` 面积平方根补偿 `clip-path`）。
  - 严格尊重 `prefers-reduced-motion: reduce`（降级为瞬切无动画）。

### Expandable Command Capsule & Live Progress Morph（顶栏命令胶囊）
- **空闲输入态**：高度 `38px` 全胶囊，单行承载「B 站链接输入框 + `MD · ASR ▾` 紧凑参数弹层触发器 + 分隔线 + `AI 核查` iOS 物理开关 + 主行动按钮」。点击参数触发器以弹簧缩放（`260ms cubic-bezier(0.22, 1, 0.36, 1)`）展开格式芯片、自动 ASR 回退与严格度设置，平时不占用任何画布高度。
- **运行态变形**：启动提取/核查后，胶囊原地变形为实时进度胶囊：左侧 4 柱律动条 + 当前阶段 + 等宽 `search_web` 实时检索词 + 进度百分比 + 取消按钮 + 底部 `2px` 渐进光轨。主舞台同步切入四阶段卡片与实时日志流。

### Executive Thesis Banner & Credibility Spectrum（核心观点横幅）
- 顶部元信息条展示视频标题、UP 主、时长、字幕来源/真实 ASR 溯源胶囊（含真实模型、设备与时间戳来源），以及 `原字幕全文 / 复制核查包 / 导出 MD / 导出 HTML` 快捷操作。
- 主体左区展示整片裁决徽章、衬线体核心观点大引语与一句话总判定标题（`verdict_title`）；右区展示大号等宽分数、多段圆角可信度光谱条（仅渲染非零项）、结论摘要与引擎/检索统计。

### Master-Detail Argument Index（左栏永久论点索引）
- 顶置非零动态筛选胶囊（`全部` / `不可信` / `需限定/夸大` / `可信`）与 `↑ ↓ 切换` 键盘提示。
- **物理滑动高亮条（`.sliding-pill`）**：采用独立绝对定位层通过 GPU `transform: translate3d(0, offsetTop, 0)` 与 `height`（`300ms cubic-bezier(0.22, 1, 0.36, 1)`）在各论点行间平滑滑行，右侧附 `3px` 焦点色指示竖条；切换论点时原地更新不重建左栏 DOM。
- 每行固定展示：裁决徽章 + 等宽 `MM:SS` 时间戳胶囊 + 论点标题 + 迷你置信度色条 + 权威证据条数。
- 底部折叠收纳 **「已放行合理修辞 / 包装表述」**，非时间来源（如 `标题` / `简介`）渲染为不可点击静态灰底标签。

### Deep Reader Pane（右栏深度裁决与证据台）
- 切换论点时触发 `260ms` 轻量微淡入上浮（`translate3d(0, 7px, 0) → 0`），首次首屏加载不做淡入延迟。
- 纵向固定三段结构：**① 裁决结论、论点主标题、核查理由与可信度进度条** → **② 原字幕上下文对照盒**（自动定位该句及前后各一句，命中句以柔金底+描边高亮，右上提供「查看完整原字幕」侧滑抽屉入口）→ **③ 外部权威证据链**（卡片式外链，若为站点根主页自动挂琥珀色 `仅站点主页，非具体原文` 警示标签）。

### Pure Subtitle Stage（纯字幕隔离舞台）
- 当「AI 核查」关闭时渲染，仅包含视频信息、原字幕实时关键词搜索框、文件下载与复制按钮、可选「对此字幕启动 AI 核查」手动升级按钮以及带时间戳的原字幕流。

### Slide-Over Sheets & Settings Modal（侧滑抽屉与设置弹窗）
- 历史记录与完整原字幕采用右侧 `390px` 悬浮圆角抽屉（`20px` 圆角、`360ms` 弹簧滑入，不挤压主双栏宽度）。
- 本地引擎与外观设置弹窗严格保留草稿隔离（点取消彻底回滚）、按引擎显隐对应表单项（如 `dsh` Profile 与 `--patch` 提示、只读沙箱说明）与实时连接测试。

### Button Micro-Motion Matrix（契合主题的按钮语义化动效矩阵）
所有按钮必须具备与自身职责及「午夜墨蓝 × 鎏金 / 暖象牙 × 琥珀」社论精密质感相契合的专属微动效，全部仅驱动 GPU 友好属性（`transform` / `opacity` / `border-color` / `background-color`），共享弹簧曲线 `cubic-bezier(0.22, 1, 0.36, 1)` 与按压曲线 `cubic-bezier(0.32, 0.72, 0, 1)`，并在 `prefers-reduced-motion: reduce` 下自动静默降级：
- **主行动 CTA（开始核查 / 提取字幕 / 升级核查）**：Hover 时表面斜向掠过一道极克制的低透明光学扫光（specular sheen，约 `14%–18%` 亮度、`520ms`）并微浮 `translateY(-1px)`；按下 `scale(0.965)` 干脆反馈并弹簧回弹。
- **左上角深/浅主题按钮**：预挂载日月双图标做 `75°` 弹簧旋切交叉（`420ms`），全屏完成 `820ms` 柔边圆波后在按钮外缘释放一圈轻盈鎏金/琥珀涟漪回响（`520ms`）。
- **复制类按钮（复制核查包 / 复制全文）**：点击后图标平滑切换为「✓ 对勾」弹簧弹入（`scale(0.6 → 1)`），按钮切换至克制翠绿确认态停留约 `1.6s` 后柔和复原。
- **导出与下载按钮（导出 MD / 导出 HTML / 下载字幕）**：Hover 时下载箭头向下微移 `2px` 形成方向引导，点击触发轻盈落位微弹反馈。
- **顶栏参数触发器 & 折叠按钮（`MD · ASR ▾` / 已放行合理修辞）**：指示箭头随开合做 `180°` 弹簧旋转（`240ms`）；参数弹层以 `transform-origin: top center` 弹簧缩放垂落；折叠区以 `grid-template-rows: 0fr → 1fr` 无跳变展开。
- **iOS 开关（AI 核查 / 自动 ASR 回退）**：按住期间圆形滑块发生横向物理挤压延展（`18px → 22px`），松手弹簧滑入目标位。
- **筛选胶囊 & 格式芯片（全部 / 不可信 / 需限定 / 可信 / 格式项）**：点击伴随 `scale(0.95 → 1)` 微弹阻尼与底色墨水感平滑切换。
- **导航与面板呼出按钮（历史 / 原字幕全文 / 引擎设置 / 扫码登录）**：Hover 时顶部光学高光线微亮、对应图标轻移 `1.5px`，按下 `scale(0.97)` 呼出弹簧抽屉或居中弹窗。
- **时间戳胶囊（`MM:SS`）与外部证据卡片**：时间戳 Hover 时暖金/琥珀底色微升温并上浮 `0.5px`，定位原字幕时在命中句触发一次 `650ms` 暖金描边呼吸脉冲；外部证据卡片 Hover 时右上角 `↗` 箭头沿 `45°` 推出 `translate3d(2px, -2px, 0)`，外框渐亮为焦点微线。
- **危险/取消按钮（取消任务 / 清空历史 / 删除记录）**：平时保持克制中性灰，Hover 时边界与文字柔和透出低饱和告警红微光，点击干脆收束避免误触焦虑。

---

## Do's and Don'ts

### Do:
- **Do** 保持默认暗色（`data-theme="dark"`），并让用户在首屏无需滚动即可看清「视频核心观点」「分析了哪些论点」「每个论点是否可信」。
- **Do** 在纯字幕模式与 AI 核查模式之间保持彻底隔离：AI 开关关闭时，页面中不得出现任何观点总结、论点列表或风险徽章。
- **Do** 为所有按钮按压提供轻盈触感反馈（`scale(0.97)`，`150ms cubic-bezier(0.32, 0.72, 0, 1)`），为列表切换提供物理滑动高亮条与 `↑ / ↓` 键盘导航。
- **Do** 对所有数值、百分比、时间戳开启 `tabular-nums`，并确保 `prefers-reduced-motion: reduce` 下关闭所有位移动画与视图过渡。
- **Do** 保持外部证据链接的 `仅站点主页，非具体原文` 警示标签、非时间标签静态不可点，以及 ASR 触发时的真实模型/设备/时间戳溯源展示。

### Don't:
- **Don't** 添加营销型 Hero 标语、虚假 3D 线框卡片、页脚多栏功能介绍块或与核心任务无关的装饰徽章。
- **Don't** 使用全大写追踪眉标（ALL-CAPS eyebrow）、`4px` 彩色左边框卡片汤、Emoji 代替矢量图标，或渲染计数为 `0` 的裁决胶囊。
- **Don't** 在深/浅主题切换中使用未经面积补偿的硬边 `clip-path: circle()` 或 `background-attachment: fixed`，也不要在切换回调里同步重建 DOM 或放任数百个元素的 CSS `transition` 并发卡帧。
- **Don't** 让主页的「AI 核查」临时开关静默覆写持久化配置文件中的默认开关状态。
- **Don't** 为了微调样式引入 React/Tailwind/Webpack 等重型前端构建链；保持当前轻量原生静态栈。
