# 2026 World Cup Tracker — 前端设计系统完整规范

> **文档版本**: v1.0 | **对应技能版本**: v7.0 | **编制日期**: 2026-06-23  
> **设计编排**: WorkBuddy 智能设计助手 (基于 ardot-design-assistant)  
> **设计理念**: 2026世界杯竞技美学 × 数据驱动设计 × 全球化多模态输出  
> **适用环境**: 深色IDE主题 (WorkBuddy Light Theme 适配)

---

## 目录

1. [设计概览](#一设计概览)
2. [色彩系统](#二色彩系统)
3. [排版系统](#三排版系统)
4. [图标与图形语言](#四图标与图形语言)
5. [四大输出媒介设计](#五四大输出媒介设计)
6. [组件库](#六组件库)
7. [布局系统](#七布局系统)
8. [交互规范](#八交互规范)
9. [动效与过渡](#九动效与过渡)
10. [无障碍设计](#十无障碍设计)
11. [设计令牌](#十一设计令牌)
12. [响应式策略](#十二响应式策略)
13. [质量检查清单](#十三质量检查清单)

---

## 一、设计概览

### 1.1 设计哲学

**三根支柱**:

| 支柱 | 关键词 | 设计表现 |
|------|--------|----------|
| 🏟️ **竞技张力** | 动感、对抗、速度 | 斜角构图、动态渐变、粗重字体、高对比 |
| 📊 **数据可信** | 精确、透明、结构化 | 等宽数字、概率区间、来源标注、表格化 |
| 🌍 **全球共鸣** | 多国旗、时区感知、包容 | Unicode国旗、本地化时间、中英双语 |

### 1.2 四大输出媒介矩阵

```
                    ┌──────────────────────────┐
                    │    结构化文本报告          │
                    │    (Markdown)             │
                    │    赛前/赛后/预测/路径     │
                    └──────────┬───────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
┌───────▼────────┐  ┌─────────▼─────────┐  ┌─────────▼──────────┐
│  Widget内联UI  │  │  独立HTML页面      │  │  SCULPT视觉输出     │
│  (show_widget) │  │  (outputs/*.html)  │  │  (ImageGen提示词)   │
│  测试/记分板   │  │  看板/追踪器/PRD   │  │  海报/卡片/数据图   │
└────────────────┘  └───────────────────┘  └────────────────────┘
```

### 1.3 设计原则

1. **数据优先 (Data First)** — 数据是主角，装饰是配角。每个像素必须服务信息传递
2. **深色优先 (Dark Native)** — WorkBuddy IDE默认浅色主题，但我们采用深色数据看板风格确保数据可读性
3. **渐进呈现 (Progressive Disclosure)** — 核心结论前置，详细数据按需展开
4. **一致性优于个性 (Coherent > Unique)** — 跨媒介统一设计语言，国旗emoji、数据格式、用词统一
5. **性能优先 (Performance First)** — Widget零外部依赖，HTML页面自包含

---

## 二、色彩系统

### 2.1 主色调色板

```
                    DARK THEME (主要使用)
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  背景层                 卡片层              强调层          │
│  ┌──────────┐         ┌──────────┐       ┌──────────┐     │
│  │ #0A0E17  │ ───────→│ #131A2B  │──────→│ #F2A900  │     │
│  │ 深空蓝黑  │         │ 深石板蓝  │       │ 世界杯金  │     │
│  │ 主背景   │         │ 卡片/面板 │       │ CTA/冠军  │     │
│  └──────────┘         └──────────┘       └──────────┘     │
│                                              │              │
│                          ┌──────────┐  ┌─────┴─────┐      │
│                          │ #1E2D3D  │  │           │      │
│                          │ 暗海军蓝  │  │  语义色彩  │      │
│                          │ 分隔线   │  │           │      │
│                          └──────────┘  └─────┬─────┘      │
│                                        ┌──────┼──────┐    │
│                                   #00C853  #FF1744 #2196F3│
│                                   草地绿    红牌红  数据蓝 │
│                                   胜/晋级   负/伤   平/链  │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 完整色值表

| Token名称 | Hex | RGB | HSL | 用途 |
|-----------|-----|-----|-----|------|
| `--bg-primary` | `#0A0E17` | 10,14,23 | 220°/39%/6% | 页面主背景 |
| `--bg-secondary` | `#0D1220` | 13,18,32 | 222°/42%/9% | 区域背景 |
| `--bg-card` | `#131A2B` | 19,26,43 | 222°/39%/12% | 卡片背景 |
| `--bg-card-hover` | `#182236` | 24,34,54 | 220°/38%/15% | 卡片悬停 |
| `--bg-input` | `#1A2338` | 26,35,56 | 222°/37%/16% | 输入框背景 |
| `--border-subtle` | `#1E2D3D` | 30,45,61 | 211°/34%/18% | 细分隔线 |
| `--border-default` | `#2A3A4E` | 42,58,78 | 213°/30%/24% | 默认边框 |
| `--border-emphasis` | `#3D5068` | 61,80,104 | 213°/26%/32% | 强调边框 |
| `--text-primary` | `#E8ECF1` | 232,236,241 | 213°/26%/94% | 主文字 |
| `--text-secondary` | `#8899AA` | 136,153,170 | 210°/17%/60% | 次文字 |
| `--text-tertiary` | `#5A6A7E` | 90,106,126 | 213°/17%/42% | 辅助文字 |
| `--text-disabled` | `#3D4A5C` | 61,74,92 | 215°/20%/30% | 禁用文字 |
| `--accent-gold` | `#F2A900` | 242,169,0 | 42°/100%/47% | 冠军金/CTA |
| `--accent-gold-light` | `#FFC940` | 255,201,64 | 43°/100%/63% | 金色浅变 |
| `--accent-green` | `#00C853` | 0,200,83 | 145°/100%/39% | 胜/晋级/正面 |
| `--accent-green-bg` | `#002A12` | 0,42,18 | 146°/100%/8% | 绿色背景 |
| `--accent-red` | `#FF1744` | 255,23,68 | 348°/100%/55% | 负/伤/淘汰 |
| `--accent-red-bg` | `#2A0010` | 42,0,16 | 337°/100%/8% | 红色背景 |
| `--accent-blue` | `#2196F3` | 33,150,243 | 207°/90%/54% | 平局/信息/链接 |
| `--accent-blue-bg` | `#001A2A` | 0,26,42 | 203°/100%/8% | 蓝色背景 |
| `--accent-orange` | `#FF9100` | 255,145,0 | 34°/100%/50% | 警告/待确认 |
| `--chart-1` | `#F2A900` | — | — | 图表色1 (金) |
| `--chart-2` | `#00C853` | — | — | 图表色2 (绿) |
| `--chart-3` | `#2196F3` | — | — | 图表色3 (蓝) |
| `--chart-4` | `#FF1744` | — | — | 图表色4 (红) |
| `--chart-5` | `#9C27B0` | — | — | 图表色5 (紫) |
| `--chart-6` | `#FF9100` | — | — | 图表色6 (橙) |

### 2.3 语义色彩映射

| 语义 | 文字色 | 背景色 | 边框色 | 使用场景 |
|------|--------|--------|--------|----------|
| 胜利/晋级 | `--accent-green` | `--accent-green-bg` | `#00C85333` | 胜率标签、晋级标记、正面数据 |
| 失败/淘汰 | `--accent-red` | `--accent-red-bg` | `#FF174433` | 伤缺标记、淘汰标记、负面数据 |
| 平局/中性 | `--accent-blue` | `--accent-blue-bg` | `#2196F333` | 平局标签、信息提示 |
| 冠军/高亮 | `--accent-gold` | `#F2A90015` | `#F2A90040` | 冠军标记、CTA按钮、重点数据 |
| 警告/待定 | `--accent-orange` | `#FF910015` | `#FF910040` | 伤疑状态、待确认数据 |
| 默认/普通 | `--text-primary` | `--bg-card` | `--border-default` | 通用数据展示 |

### 2.4 梯度系统

```css
/* 主渐变: 深空背景 → 用于页面背景和大型区域 */
--gradient-hero: linear-gradient(180deg, #0A0E17 0%, #131A2B 50%, #0D1220 100%);

/* 金色渐变: 冠军/高亮 → 用于奖杯、冠军标记、重点卡片边框 */
--gradient-gold: linear-gradient(135deg, #F2A900 0%, #FFC940 50%, #F2A900 100%);

/* 激活渐变: 动态内容 → 用于进度条、活跃状态 */
--gradient-active: linear-gradient(90deg, #00C853 0%, #2196F3 100%);

/* 危险渐变: 淘汰/伤缺 → 用于伤缺标记、淘汰路径 */
--gradient-danger: linear-gradient(90deg, #FF1744 0%, #FF5252 100%);

/* 数据辉光: 用于数字高亮 */
--glow-gold: 0 0 20px rgba(242, 169, 0, 0.3);
--glow-green: 0 0 20px rgba(0, 200, 83, 0.3);
--glow-blue: 0 0 20px rgba(33, 150, 243, 0.3);
```

---

## 三、排版系统

### 3.1 字体族

```css
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif;
--font-mono: 'JetBrains Mono', 'Cascadia Code', 'Fira Code', 'Consolas', 'Courier New', monospace;
--font-flag: system-ui, 'Segoe UI Emoji', 'Apple Color Emoji', 'Noto Color Emoji', sans-serif;
```

### 3.2 字号阶梯

| 层级 | Token | 大小 | 行高 | 字重 | 用途 |
|:----:|-------|:----:|:----:|:----:|------|
| H0 | `--text-hero` | 48px | 1.1 | 900 | 数据看板超大字（进球数等） |
| H1 | `--text-h1` | 32px | 1.2 | 800 | 页面主标题 |
| H2 | `--text-h2` | 24px | 1.3 | 700 | 区块标题 |
| H3 | `--text-h3` | 18px | 1.4 | 600 | 卡片标题 |
| H4 | `--text-h4` | 16px | 1.4 | 600 | 子标题 |
| Body L | `--text-body-lg` | 16px | 1.6 | 400 | 正文（大屏） |
| Body | `--text-body` | 14px | 1.6 | 400 | 正文 |
| Body S | `--text-body-sm` | 13px | 1.5 | 400 | 辅助正文 |
| Data L | `--text-data-lg` | 24px | 1.2 | 600 | 大数字（概率/积分） |
| Data | `--text-data` | 18px | 1.3 | 500 | 中数字 |
| Data S | `--text-data-sm` | 14px | 1.3 | 500 | 小数字 |
| Code | `--text-code` | 13px | 1.5 | 400 | 代码/ELO/概率值 |
| Caption | `--text-caption` | 12px | 1.4 | 400 | 注释/来源 |
| Label | `--text-label` | 11px | 1.3 | 600 | 标签/徽章 |
| Flag | `--text-flag` | 24px | 1 | 400 | 国旗emoji |

### 3.3 排版节奏

```css
/* 垂直节奏: 4px基准 */
--space-1: 4px;
--space-2: 8px;
--space-3: 12px;
--space-4: 16px;
--space-5: 20px;
--space-6: 24px;
--space-8: 32px;
--space-10: 40px;
--space-12: 48px;
--space-16: 64px;
--space-20: 80px;

/* 圆角 */
--radius-sm: 4px;    /* 小标签/徽章 */
--radius-md: 8px;    /* 按钮/输入框 */
--radius-lg: 12px;   /* 卡片 */
--radius-xl: 16px;   /* 大型面板 */
--radius-full: 9999px; /* 胶囊/圆环 */

/* 阴影 (深色主题) */
--shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.3);
--shadow-md: 0 4px 12px rgba(0, 0, 0, 0.4);
--shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.5);
--shadow-xl: 0 16px 48px rgba(0, 0, 0, 0.6);
--shadow-glow-gold: 0 0 30px rgba(242, 169, 0, 0.15);
```

---

## 四、图标与图形语言

### 4.1 国旗系统

**统一使用Unicode Regional Indicator符号**:

```
🇲🇽 🇿🇦 🇰🇷 🇨🇿 🇨🇦 🇧🇦 🇶🇦 🇨🇭 🇧🇷 🇲🇦 🏴󠁧󠁢󠁳󠁣󠁴󠁿 🇭🇹 
🇺🇸 🇵🇾 🇦🇺 🇹🇷 🇩🇪 🇨🇮 🇪🇨 🇨🇼 🇳🇱 🇯🇵 🇸🇪 🇹🇳 
🇪🇸 🇨🇻 🇸🇦 🇺🇾 🇧🇪 🇪🇬 🇮🇷 🇳🇿 🇫🇷 🇸🇳 🇮🇶 🇳🇴 
🇦🇷 🇩🇿 🇦🇹 🇯🇴 🇵🇹 🇨🇩 🇺🇿 🇨🇴 🏴󠁧󠁢󠁥󠁮󠁧󠁿 🇭🇷 🇬🇭 🇵🇦
```

**规范**: 
- 尺寸: `--text-flag` (24px)
- 间距: 国旗与队名间加 `--space-1` (4px)
- 垂直对齐: `vertical-align: -0.125em`

### 4.2 状态图标语义

| 图标 | 含义 | 色值 | 场景 |
|:----:|------|------|------|
| ✅ | 已确认/已晋级 | `--accent-green` | 比赛结果确认/球队晋级 |
| 🔴 | 严重/伤缺 | `--accent-red` | 赛季报销伤病/淘汰 |
| 🟡 | 存疑/待确认 | `--accent-orange` | 出战存疑/待更新 |
| ⚡ | 赛事期间新增 | `--accent-orange` | 比赛日新发生伤情 |
| ⭐ | 新增/亮点 | `--accent-gold` | v7.0新功能/里程碑 |
| 🤝 | 平局 | `--accent-blue` | 比赛平局 |
| 📊 | 数据驱动 | `--accent-blue` | 数据来源标注 |
| ⚠️ | 警告/注意 | `--accent-orange` | 数据缺失/不确定 |
| 🏆 | 冠军 | `--accent-gold` | 冠军标记 |
| 🥇🥈🥉 | 优先级 | 继承上下文 | 数据源优先级 |

### 4.3 SVG图形规范

**通用规则**:
- viewBox: `0 0 680 {height}` (Widget内联)
- 描边: 2px基准，语义化颜色
- 填充: 优先使用半透明 (`fill-opacity: 0.15`)
- 数据标签: JetBrains Mono 12px
- 网格线: `stroke="#1E2D3D" stroke-width="1" stroke-dasharray="4,4"`

**图表类型与配色**:

| 图表类型 | 适用场景 | 色板 |
|----------|----------|------|
| 概率条形图 | 胜/平/负概率 | 绿/蓝/红 |
| 权重饼图 | 数据源占比 | `chart-1`~`chart-6` |
| 淘汰赛树 | 对阵结构 | 队色+金色冠军线 |
| 积分柱状图 | 小组积分对比 | 各队国旗色系 |
| 时间线 | 比赛日程 | 金银渐变色阶 |
| ELO折线图 | 实力变化 | `--accent-gold` 主线 |

---

## 五、四大输出媒介设计

### 5.1 结构化文本报告 (Markdown)

**设计目标**: 在对话窗口中呈现结构清晰、信息密度高的长篇分析报告。

**格式规范**:

```markdown
# {标题} — 使用H1，Emoji开头 + 中文描述

> **关键信息栏**: 引用块，灰色底色，放置比赛信息/数据来源/时效声明

---

## 一、{一级板块} — 中文数字序号

### {二级板块} — 带Emoji图标前缀

| 表头1 | 表头2 | 表头3 | 表头4 | 表头5 |
|:-----:|:-----:|:-----:|:-----:|------|
| 居中对齐 | 居中对齐 | 居中对齐 | 居中对齐 | 左对齐 |
| **粗体** | `代码` | 🌍国旗 | 数字 | 文字 |

### 数据卡片（引用块变体）

> **{标签}**: {数值} | **{标签2}**: {数值2} | **{标签3}**: {数值3}

---

> ⚠️ **声明**: 概率声明/数据来源/时效性标注
```

**篇幅控制**:
| 报告类型 | 字数 | 最大表格列数 | 最大章节 |
|----------|:---:|:----------:|:------:|
| 赛前分析 | 2000-3500 | 6 | 6 |
| 赛后分析 | 2500-4000 | 6 | 6 |
| 实时追踪 | 800-1500 | 8 | 4 |
| 路径概率 | 3000-5000 | 8 | 6 |
| 积分追踪 | 1000-2000 | 6 | 4 |
| 预测报告 | 1500-3000 | 8 | 7 |
| 条件场景 | 800-1500 | 5 | 4 |

### 5.2 Widget内联UI (show_widget)

**设计目标**: 在对话卡片内呈现轻量交互，零外部依赖，即时响应。

**HTML模板骨架**:
```html
<div class="wc-widget" style="...">
  <div class="wc-widget-header">
    <span class="wc-widget-icon">🎯</span>
    <span class="wc-widget-title">{标题}</span>
  </div>
  <div class="wc-widget-body">
    <!-- 交互内容 -->
  </div>
  <div class="wc-widget-footer">
    <span class="wc-widget-source">📊 数据: references截止{日期}</span>
  </div>
</div>
```

**Widget CSS基础变量**:
```css
.wc-widget {
  --bg: #131A2B;
  --card-bg: #1A2338;
  --border: #2A3A4E;
  --text: #E8ECF1;
  --text-secondary: #8899AA;
  --accent: #F2A900;
  --green: #00C853;
  --red: #FF1744;
  --blue: #2196F3;
  --radius: 8px;
  --font: 'Inter', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  
  background: var(--bg);
  border-radius: 12px;
  padding: 20px;
  font-family: var(--font);
  color: var(--text);
  max-width: 680px;
  box-shadow: 0 4px 24px rgba(0,0,0,0.3);
}
```

**Widget类型模板**:

#### A. 交互问卷 (趣味测试)
```html
<!-- 单选题 -->
<button class="wc-option" onclick="select(this, 'A')" data-value="A">
  <span class="wc-option-letter">A</span>
  <span class="wc-option-text">{选项文字}</span>
</button>

<!-- 进度条 -->
<div class="wc-progress">
  <div class="wc-progress-bar" style="width: 40%"></div>
  <span class="wc-progress-text">2/5</span>
</div>

<!-- 结果卡片 -->
<div class="wc-result-card">
  <div class="wc-result-emoji">🧠</div>
  <h3 class="wc-result-title">战术分析师</h3>
  <p class="wc-result-desc">{描述文字}</p>
</div>
```

**Widget按钮样式**:
```css
.wc-option {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 14px 16px;
  background: #1A2338;
  border: 1px solid #2A3A4E;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  color: #E8ECF1;
  font-size: 14px;
  text-align: left;
}
.wc-option:hover {
  border-color: #F2A900;
  background: #1F2B42;
}
.wc-option.selected {
  border-color: #F2A900;
  background: rgba(242,169,0,0.1);
}
.wc-option-letter {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  background: #2A3A4E;
  font-weight: 700;
  font-size: 12px;
  color: #8899AA;
}
.wc-option.selected .wc-option-letter {
  background: #F2A900;
  color: #0A0E17;
}
```

#### B. 数据记分板
```html
<div class="wc-scoreboard">
  <div class="wc-team">
    <span class="wc-flag">🇫🇷</span>
    <span class="wc-name">法国</span>
  </div>
  <div class="wc-score">
    <span class="wc-score-home">3</span>
    <span class="wc-score-divider">-</span>
    <span class="wc-score-away">1</span>
  </div>
  <div class="wc-team">
    <span class="wc-flag">🇸🇳</span>
    <span class="wc-name">塞内加尔</span>
  </div>
</div>
```

**记分板样式**:
```css
.wc-scoreboard {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24px;
  background: linear-gradient(135deg, #1A2338 0%, #0D1220 100%);
  border-radius: 12px;
  border: 1px solid #2A3A4E;
}
.wc-score {
  font-family: 'JetBrains Mono', monospace;
  font-size: 36px;
  font-weight: 700;
}
.wc-score-home { color: #00C853; }
.wc-score-away { color: #FF1744; }
.wc-score-divider { color: #8899AA; margin: 0 8px; }
```

### 5.3 独立HTML页面

**设计目标**: 复杂数据看板和追踪器，全屏沉浸式体验，支持浏览器独立打开。

**页面结构模板**:
```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>WC2026 {功能名} — {日期}</title>
  <meta name="description" content="2026世界杯{功能描述}">
  <style>
    /* 自包含CSS — 无外部依赖 */
    :root { /* 完整设计令牌 */ }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', 'PingFang SC', 'Microsoft YaHei', sans-serif;
      background: var(--bg-primary);
      color: var(--text-primary);
      min-height: 100vh;
    }
  </style>
</head>
<body>
  <!-- 顶部导航栏 -->
  <header class="app-header">...</header>
  
  <!-- 主体内容 -->
  <main class="app-main">
    <!-- 左侧面板 / 工具栏 -->
    <aside class="app-sidebar">...</aside>
    
    <!-- 中央内容区 -->
    <section class="app-content">...</section>
    
    <!-- 右侧详情面板 -->
    <aside class="app-detail">...</aside>
  </main>
  
  <!-- 底部状态栏 -->
  <footer class="app-footer">...</footer>
  
  <script>
    // 自包含JS — 无框架依赖
    // 数据驱动渲染
  </script>
</body>
</html>
```

**页面类型与布局**:

| 页面类型 | 布局 | 关键特点 |
|----------|------|----------|
| 预测汇总 | 顶部摘要 + 表格 + 图表网格 | 数据密集型，一屏看全 |
| 数据看板 | 12格小组矩阵 + 路径图 | 信息架构可视化 |
| 赛程追踪器 | 时间线 + 筛选器 | 时间维度主导 |
| 球员资料 | 左侧头像卡片 + 右侧数据 | 人物档案模式 |
| 知识问答 | 居中卡片 + 进度条 | 单任务聚焦 |

### 5.4 SCULPT视觉输出 (ImageGen提示词)

**设计目标**: 将数据转化为专业级视觉图像（海报/数据图/球员卡），通过GPT Image 2生成。

**SCULPT框架世界杯专属参数**:

| SCULPT层 | 参数空间 |
|----------|----------|
| S-Subject | 球员3/4身像、奖杯特写、球场俯拍、数据节点 |
| C-Composition | 鸟瞰等角投影/英雄居中/斜角对角线/对阵树 |
| U-Universe | isometric infographic / vintage atlas / ESPN broadcast / trading card / dark dashboard UI |
| L-Light | 金色小时光/球场聚光灯/影棚rim light/暗底辉光/双色split lighting |
| P-Print | 球员名"包裹"+ render text verbatim |
| T-Texture | PBR金属/全息箔/羊皮纸/草地微细节/磨砂卡片 |

**6大视觉模板速查**: 详见 `references/wc-scenario-templates.md`

**三阶段确认制**（绝对红线）:
```
需求拆解 → 中文SCULPT规划图展示 → 用户确认 → 输出最终英文提示词
```

---

## 六、组件库

### 6.1 数据组件

#### A. ProbabilityBar (概率条形图)

```
┌──────────────────────────────────────────────────────┐
│  主胜  ████████████████████████████░░░░░░░░░  67.8%  │
│  平局  ████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░  20.3%  │
│  客胜  ████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  11.9%  │
└──────────────────────────────────────────────────────┘
```

**实现**: CSS flexbox + 百分比宽度，三色渐变
```css
.wc-probability-bar { display: flex; height: 28px; border-radius: 4px; overflow: hidden; }
.wc-probability-bar .home { background: #00C853; }
.wc-probability-bar .draw { background: #2196F3; }
.wc-probability-bar .away { background: #FF1744; }
```

#### B. DataSourceTable (数据源权重表)

| 层级 | 数据源 | 预测 (胜/平/负) | 权重 | 趋势 |
|:----:|--------|:------------:|:---:|:---:|
| L1 | Pinnacle | 68%/20%/12% | 18.9% | ↑ |
| L1 | Bet365 | 66%/21%/13% | 15.7% | → |
| L2 | Opta | 65%/22%/13% | 15.7% | ↓ |

**样式**: 紧凑表格，层级列用tag徽章区分
```css
.wc-tier-badge {
  display: inline-block; padding: 2px 8px; border-radius: 4px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.5px;
}
.wc-tier-l1 { background: rgba(242,169,0,0.15); color: #F2A900; }
.wc-tier-l2 { background: rgba(33,150,243,0.15); color: #2196F3; }
.wc-tier-l3 { background: rgba(156,39,176,0.15); color: #9C27B0; }
.wc-tier-l4 { background: rgba(136,153,170,0.15); color: #8899AA; }
```

#### C. StandingsTable (积分榜)

```
┌────┬──────┬──┬──┬──┬──┬──┬──┬────┬──┐
│ #  │ 球队  │场│胜│平│负│进│失│净胜│分│
├────┼──────┼──┼──┼──┼──┼──┼──┼────┼──┤
│ 1  │🇫🇷法国│ 2│ 2│ 0│ 0│ 6│ 1│ +5 │ 6│✅
│ 2  │🇳🇴挪威│ 2│ 2│ 0│ 0│ 7│ 3│ +4 │ 6│✅
│ 3  │🇸🇳塞内│ 2│ 0│ 0│ 2│ 3│ 6│ -3 │ 0│
│ 4  │🇮🇶伊拉克│2│ 0│ 0│ 2│ 1│ 7│ -6 │ 0│🔴
└────┴──────┴──┴──┴──┴──┴──┴──┴────┴──┘
```

#### D. KnockoutBracket (淘汰赛对阵树)

```
                          🏆 Final (7/19)
                               │
              ┌────────────────┴────────────────┐
              │                                  │
         SF1 (7/14)                         SF2 (7/15)
              │                                  │
      ┌───────┴───────┐                  ┌───────┴───────┐
      │               │                  │               │
   QF1 (7/9)      QF2 (7/10)        QF3 (7/11)      QF4 (7/11)
      │               │                  │               │
   ┌──┴──┐        ┌──┴──┐           ┌──┴──┐        ┌──┴──┐
   │     │        │     │           │     │        │     │
 R16-A R16-B   R16-C R16-D       R16-E R16-F   R16-G R16-H
```

**实现**: 绝对定位 + CSS连线 + 国旗标记
```css
.wc-bracket {
  display: grid;
  grid-template-columns: 180px 60px 180px 60px 180px 60px 180px;
  gap: 8px;
  overflow-x: auto;
}
.wc-bracket-match {
  background: #131A2B;
  border: 1px solid #2A3A4E;
  border-radius: 8px;
  padding: 10px;
  font-size: 13px;
}
.wc-bracket-connector {
  display: flex; align-items: center; justify-content: center;
}
.wc-bracket-line {
  width: 100%; height: 2px;
  background: linear-gradient(90deg, #2A3A4E, #F2A900);
}
```

### 6.2 状态组件

#### A. StatusBadge (状态徽章)

```
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│ ✅ 已晋级  │  │ 🔴 已淘汰  │  │ 🟡 存疑   │  │ 🤝 平局   │  │ ⚡ 进行中  │
│ bg-green  │  │ bg-red    │  │ bg-orange │  │ bg-blue   │  │ bg-gold   │
└──────────┘  └──────────┘  └──────────┘  └──────────┘  └──────────┘
```

#### B. ConfidenceIndicator (置信度指示器)

```
置信度: HIGH (0.82)  ████████████░░░░  82%
        中等         高
```

### 6.3 交互组件 (Widget专用)

#### A. 选项按钮
已定义在 §5.2-A

#### B. 进度条
```css
.wc-progress-track { height: 6px; background: #1E2D3D; border-radius: 3px; }
.wc-progress-fill { height: 100%; background: linear-gradient(90deg, #F2A900, #FFC940); border-radius: 3px; transition: width 0.3s; }
```

#### C. 结果卡片 (测试结果)
```css
.wc-result-card {
  text-align: center; padding: 32px 24px;
  background: linear-gradient(135deg, #1A2338, #131A2B);
  border: 1px solid #F2A90033;
  border-radius: 12px;
  animation: fadeInUp 0.5s ease;
}
```

#### D. 计分器 (竞猜)
```css
.wc-counter {
  display: flex; align-items: center; gap: 8px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 48px; font-weight: 900;
  color: #F2A900;
  text-shadow: 0 0 30px rgba(242,169,0,0.3);
}
```

### 6.4 装饰组件

#### A. Divider (分隔线)

```
━━━━━━━━━━━━━━━━━━━━━  🏆 ━━━━━━━━━━━━━━━━━━━━━  (带图标)
─────────────────────────────────────────────────  (纯线)
· · · · · · · · · · · · · · · · · · · · · · · ·  (点线)
```

#### B. SectionHeader (区块标题)
```
┌─ ⚽ 赛前分析 ─────────────────────────────────┐
│                                                 │
```

---

## 七、布局系统

### 7.1 文本报告布局（Markdown）

```
┌─────────────────────────────────────────────────┐
│  📊 数据基准: references截止{日期}              │  ← 时效性声明
├─────────────────────────────────────────────────┤
│  # {标题}                                       │  ← H1 主标题
│  > 比赛信息 | 日期 | 组别 | 场馆                 │  ← 关键信息栏
├─────────────────────────────────────────────────┤
│  ## 一、{一级板块}                              │
│  [段落文本 ~200字]                              │
│  ### {二级板块}                                 │
│  [表格 6列×N行]                                 │
│  > 数据卡片引用                                 │
├─────────────────────────────────────────────────┤
│  > ⚠️ 声明: 概率/来源/时效                       │  ← 底部声明
└─────────────────────────────────────────────────┘
```

### 7.2 Widget布局

```
┌──────────────────────────────────────────┐
│  🎯 Widget标题                   [关闭]  │  ← Header
├──────────────────────────────────────────┤
│                                          │
│  [交互内容区]                             │  ← Body
│  选项 / 记分板 / 图表 / 计算结果          │    (flexible)
│                                          │
├──────────────────────────────────────────┤
│  📊 数据: references截止{日期}            │  ← Footer
└──────────────────────────────────────────┘
最大宽度: 680px | 最小高度: 120px
```

### 7.3 HTML页面布局

```
┌─────────────────────────────────────────────────────────────┐
│  ⚽ WC2026 {标题}          [导航] [搜索] [设置]              │ ← App Header
├──────────┬──────────────────────────────────┬───────────────┤
│          │                                  │               │
│  侧边栏   │         主内容区                  │   详情面板     │
│          │                                  │               │
│  导航    │   ┌──────────────────────┐      │   选中项目     │
│  筛选器   │   │                      │      │   详细信息     │
│  图例    │   │    数据看板/表格       │      │               │
│          │   │                      │      │               │
│          │   └──────────────────────┘      │               │
│          │                                  │               │
├──────────┴──────────────────────────────────┴───────────────┤
│  📊 数据截止: {日期} | ⚡ 自动刷新: {间隔} | 🌐 数据来源   │ ← App Footer
└─────────────────────────────────────────────────────────────┘

三栏布局: 240px | 1fr | 300px
单栏(移动): 100% 堆叠
```

### 7.4 网格系统

```css
/* 12列网格 (HTML页面) */
.wc-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 16px; }
.wc-col-3 { grid-column: span 3; }   /* 25% */
.wc-col-4 { grid-column: span 4; }   /* 33% */
.wc-col-6 { grid-column: span 6; }   /* 50% */
.wc-col-8 { grid-column: span 8; }   /* 66% */
.wc-col-12 { grid-column: span 12; } /* 100% */

/* Widget内使用flex */
.wc-flex-row { display: flex; gap: 12px; }
.wc-flex-col { display: flex; flex-direction: column; gap: 8px; }
.wc-flex-between { display: flex; justify-content: space-between; align-items: center; }
```

---

## 八、交互规范

### 8.1 状态管理

| 状态 | 视觉表现 | 适用组件 |
|------|----------|----------|
| **默认** | `--bg-card` + `--border-default` | 卡片/按钮/输入框 |
| **悬停** | `--bg-card-hover` + `--border-emphasis` | 可点击元素 |
| **激活/选中** | `--accent-gold` 边框 + 10%填充 | 选项/标签/导航 |
| **禁用** | `opacity: 0.4` + `cursor: not-allowed` | 不可用操作 |
| **加载** | 骨架屏脉冲动画 | 数据加载中 |
| **错误** | `--accent-red` 边框 + 错误文字 | 输入验证失败 |
| **成功** | `--accent-green` 边框 + 绿色标记 | 操作成功反馈 |

### 8.2 交互反馈

```css
/* 过渡基准 */
--transition-fast: 0.15s ease;    /* 悬停/选中 */
--transition-normal: 0.25s ease;  /* 展开/收起 */
--transition-slow: 0.4s ease;     /* 页面过渡 */

/* 点击区域最小尺寸 */
--touch-target: 44px;  /* 移动端按钮最小尺寸 */
--touch-target-sm: 36px; /* 桌面端紧凑按钮 */
```

### 8.3 Widget交互模式

#### 测试问卷流程
```
[开始] → [Q1 选中A] → [Q2 选中C] → ... → [Q5 选中B]
   │                                              │
   └──────────────── 实时进度条 ──────────────────┘
                                                  │
                                          [计算结果] → [结果卡片动画]
```

#### 记分板交互
```
[查看积分] → [选择小组] → [积分表展示]
                              │
                     [点击球队] → [球队详情卡片]
                              │
                     [出线条件计算] → [条件展示面板]
```

---

## 九、动效与过渡

### 9.1 动效原则

- **功能性优先**: 动效服务于信息传递，不纯粹装饰
- **快速响应**: ≤300ms完成，不阻塞交互
- **渐进增强**: 不支持动效的环境优雅降级
- **减少动画偏好**: 尊重 `prefers-reduced-motion`

### 9.2 关键动画

```css
/* 淡入上移 — 卡片/结果出现 */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

/* 脉冲 — 加载骨架屏 */
@keyframes shimmer {
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}

/* 数字滚动 — 记分板 */
@keyframes countUp {
  from { opacity: 0; transform: translateY(100%); }
  to { opacity: 1; transform: translateY(0); }
}

/* 辉光呼吸 — 冠军标记 */
@keyframes glowPulse {
  0%, 100% { box-shadow: 0 0 20px rgba(242,169,0,0.2); }
  50% { box-shadow: 0 0 40px rgba(242,169,0,0.4); }
}

/* 进度条填充 */
@keyframes fillBar {
  from { width: 0; }
}
```

### 9.3 骨架屏

```css
.wc-skeleton {
  background: linear-gradient(90deg, #1A2338 25%, #243044 50%, #1A2338 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
  border-radius: 4px;
}
```

---

## 十、无障碍设计

### 10.1 色彩对比度

| 组合 | 对比度 | WCAG等级 | 状态 |
|------|:-----:|:--------:|:---:|
| `#E8ECF1` on `#0A0E17` | 15.1:1 | AAA ✅ | 主文字/背景 |
| `#8899AA` on `#0A0E17` | 6.8:1 | AA ✅ | 次文字/背景 |
| `#F2A900` on `#0A0E17` | 8.7:1 | AAA ✅ | 金色/背景 |
| `#00C853` on `#0A0E17` | 5.8:1 | AA ✅ | 绿色/背景 |
| `#FF1744` on `#0A0E17` | 5.2:1 | AA ✅ | 红色/背景 |
| `#2196F3` on `#0A0E17` | 5.8:1 | AA ✅ | 蓝色/背景 |

### 10.2 键盘导航

- Tab顺序: 逻辑DOM顺序
- 焦点可见: `outline: 2px solid #F2A900; outline-offset: 2px;`
- 跳过链接: 页面顶部提供"跳转到主要内容"
- ARIA标签: 图标按钮提供 `aria-label`

### 10.3 屏幕阅读器

```html
<!-- 表格 -->
<table role="table" aria-label="A组积分榜">
  <thead role="rowgroup">
    <tr role="row">
      <th role="columnheader" scope="col">排名</th>
      ...
    </tr>
  </thead>
</table>

<!-- 图表 -->
<div role="img" aria-label="法国胜率67.8%，平局20.3%，客胜11.9%">
  <!-- SVG chart -->
</div>

<!-- 动态内容 -->
<div aria-live="polite" aria-atomic="true">
  <!-- 实时比分更新区域 -->
</div>
```

---

## 十一、设计令牌

### 11.1 CSS自定义属性完整集

```css
:root {
  /* === 色彩 === */
  --wc-bg-primary: #0A0E17;
  --wc-bg-secondary: #0D1220;
  --wc-bg-card: #131A2B;
  --wc-bg-card-hover: #182236;
  --wc-bg-input: #1A2338;
  --wc-border-subtle: #1E2D3D;
  --wc-border-default: #2A3A4E;
  --wc-border-emphasis: #3D5068;
  --wc-text-primary: #E8ECF1;
  --wc-text-secondary: #8899AA;
  --wc-text-tertiary: #5A6A7E;
  --wc-text-disabled: #3D4A5C;
  --wc-accent-gold: #F2A900;
  --wc-accent-gold-light: #FFC940;
  --wc-accent-green: #00C853;
  --wc-accent-green-bg: #002A12;
  --wc-accent-red: #FF1744;
  --wc-accent-red-bg: #2A0010;
  --wc-accent-blue: #2196F3;
  --wc-accent-blue-bg: #001A2A;
  --wc-accent-orange: #FF9100;
  
  /* === 排版 === */
  --wc-font-sans: 'Inter', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  --wc-font-mono: 'JetBrains Mono', 'Consolas', monospace;
  --wc-font-flag: system-ui, 'Segoe UI Emoji', sans-serif;
  --wc-text-hero: 48px;
  --wc-text-h1: 32px;
  --wc-text-h2: 24px;
  --wc-text-h3: 18px;
  --wc-text-body: 14px;
  --wc-text-data: 18px;
  --wc-text-code: 13px;
  --wc-text-caption: 12px;
  --wc-text-label: 11px;
  
  /* === 间距 === */
  --wc-space-1: 4px;
  --wc-space-2: 8px;
  --wc-space-3: 12px;
  --wc-space-4: 16px;
  --wc-space-5: 20px;
  --wc-space-6: 24px;
  --wc-space-8: 32px;
  --wc-space-10: 40px;
  --wc-space-12: 48px;
  
  /* === 圆角 === */
  --wc-radius-sm: 4px;
  --wc-radius-md: 8px;
  --wc-radius-lg: 12px;
  --wc-radius-xl: 16px;
  --wc-radius-full: 9999px;
  
  /* === 阴影 === */
  --wc-shadow-sm: 0 1px 2px rgba(0,0,0,0.3);
  --wc-shadow-md: 0 4px 12px rgba(0,0,0,0.4);
  --wc-shadow-lg: 0 8px 24px rgba(0,0,0,0.5);
  --wc-shadow-glow-gold: 0 0 30px rgba(242,169,0,0.15);
  
  /* === 动效 === */
  --wc-transition-fast: 0.15s ease;
  --wc-transition-normal: 0.25s ease;
  --wc-transition-slow: 0.4s ease;
  
  /* === 层级 === */
  --wc-z-dropdown: 100;
  --wc-z-sticky: 200;
  --wc-z-modal: 300;
  --wc-z-toast: 400;
}
```

### 11.2 设计令牌JSON（供JS引用）

```json
{
  "colors": {
    "bg_primary": "#0A0E17",
    "bg_card": "#131A2B",
    "accent_gold": "#F2A900",
    "accent_green": "#00C853",
    "accent_red": "#FF1744",
    "accent_blue": "#2196F3"
  },
  "typography": {
    "font_sans": "'Inter', 'PingFang SC', 'Microsoft YaHei', sans-serif",
    "font_mono": "'JetBrains Mono', 'Consolas', monospace",
    "size_h1": "32px",
    "size_body": "14px",
    "size_data": "18px"
  },
  "spacing": {
    "unit": 4,
    "xs": 4,
    "sm": 8,
    "md": 16,
    "lg": 24,
    "xl": 32
  },
  "breakpoints": {
    "mobile": 768,
    "tablet": 1024,
    "desktop": 1440
  }
}
```

---

## 十二、响应式策略

### 12.1 断点定义

```css
/* Mobile First 策略 */
/* 默认: 移动端 (< 768px) — 单列堆叠 */

@media (min-width: 768px) {
  /* 平板 — 2列网格，侧边栏显示 */
}

@media (min-width: 1024px) {
  /* 桌面 — 3-4列网格，完整三栏布局 */
}

@media (min-width: 1440px) {
  /* 大屏 — 更宽松间距，更大字体 */
}
```

### 12.2 组件级响应式

| 组件 | Mobile (<768px) | Tablet (768-1024px) | Desktop (>1024px) |
|------|----------------|---------------------|-------------------|
| ProbabilityBar | 高度20px，文字14px | 高度24px，文字16px | 高度28px，文字18px |
| StandingsTable | 横向滚动 | 正常宽度 | 正常宽度+宽间距 |
| KnockoutBracket | 纵向树 + 折叠 | 横向滚动 | 完整展示 |
| 测试问卷 | 全宽选项 | 居中500px | 居中600px |
| 记分板 | 垂直布局 | 水平布局 | 水平+大号数字 |
| 数据看板 | 12格=1列 | 12格=3×4 | 12格=4×3+侧面板 |

### 12.3 Widget响应式

Widget统一使用 `max-width: 680px; width: 100%;`，通过内部flex布局自适应。不设媒体查询断点——Widget始终在对话卡片内渲染，宽度由容器决定。

---

## 十三、质量检查清单

### 13.1 设计一致性检查

- [ ] 所有国旗使用Unicode Regional Indicator（无图片国旗）
- [ ] 数据数字使用等宽字体 `--font-mono`
- [ ] 概率值保留1位小数（如67.8%）
- [ ] 卡片使用 `--wc-bg-card` + `--wc-radius-lg`
- [ ] 分隔线使用 `--wc-border-subtle`
- [ ] 来源声明出现在每份输出底部
- [ ] 娱乐内容标注"仅为娱乐目的"声明

### 13.2 无障碍检查

- [ ] 所有文字/背景对满足WCAG AA (≥4.5:1)
- [ ] 所有交互元素有visible focus indicator
- [ ] 表格有正确的 `<th scope>` 属性
- [ ] 图标有 `aria-label` 或替代文字
- [ ] 动态内容使用 `aria-live` 区域

### 13.3 性能检查

- [ ] Widget零外部依赖
- [ ] HTML页面自包含（或引用国内CDN镜像）
- [ ] 表格超过20行考虑分页
- [ ] SVG内联不使用外部图片引用
- [ ] 动画时长 ≤300ms

### 13.4 跨媒介检查

- [ ] Markdown报告在对话窗口中格式正确
- [ ] Widget在show_widget中渲染正常
- [ ] HTML页面在Chrome/Firefox/Edge中一致
- [ ] SCULPT提示词在GPT Image 2中可执行
- [ ] 移动端触摸目标 ≥44px

---

> **配套文档**:
> - `PRD-world-cup-2026-tracker-v7.0.md` — 完整产品需求文档
> - `SKILL.md` — 技能运行时主指令 (v7.0)
> - `references/wc-scenario-templates.md` — SCULPT视觉模板库
> - `references/wc-fun-content.md` — 趣味测试+整活内容库
>
> *设计所有权: HardyHeron | 编制: WorkBuddy 智能设计助手 | 设计体系: Apple Liquid Glass 暗色体育竞技美学*
