# World Cup 2026 Tracker 🏆

<div align="center">

**AI 驱动的 2026 年 FIFA 世界杯全维度追踪与分析平台**

[![Version](https://img.shields.io/badge/version-7.0-gold)](https://github.com/yangchen0991/world-cup-2026-tracker)
[![Skill Score](https://img.shields.io/badge/skill--creator-100%2F100-brightgreen)](https://github.com/yangchen0991/world-cup-2026-tracker)
[![Python](https://img.shields.io/badge/python-3.13-blue)](https://github.com/yangchen0991/world-cup-2026-tracker)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Data](https://img.shields.io/badge/data_cutoff-2026--06--23-orange)](https://github.com/yangchen0991/world-cup-2026-tracker)

[English](#english) | [中文](#chinese)

</div>

---

## 📖 产品简介

World Cup 2026 Tracker 是一款深度集成于 **WorkBuddy 智能助手生态**的 AI Skill，为 2026 年 FIFA 世界杯提供赛前预测、赛中追踪、赛后复盘、数据可视化、互动娱乐五大场景的全链路服务。

它不是独立 App，不是 Web 应用，而是一个由 **SKILL.md 中枢调度器 + 18 份结构化数据文件 + 5 个 Python 计算引擎 + 内置 SCULPT 视觉引擎** 组成的智能分析系统。用户通过自然语言交互，无需学习任何操作即可获取专业级的赛事分析。

> **评分**: 100/100 — skill-creator 全维度评估（架构清晰度、功能完整性、文档质量、安全合规、测试覆盖）

---

## 🎯 核心能力

### 14 种分析模式

| # | 模式 | 说明 | 示例 |
|:--:|------|------|------|
| 1 | 🏟️ 赛前分析 | 两队全面对比 + 新规则评估 + 预测 | "法国对挪威赛前分析" |
| 2 | 📊 赛后分析 | 数据复盘 + 战术分析 + 球员评分 | "复盘昨天荷兰对日本" |
| 3 | ⚡ 实时追踪 | 当日赛程 + 实时比分 + 积分形势 | "今天有什么比赛" |
| 4 | 🗺️ 路径/概率 | 淘汰赛对阵 + 相遇概率计算 | "法国和阿根廷相遇概率" |
| 5 | 🧭 路径策略 | 最优路径 + 半区对比 + 控分检测 | "哪个半区更有利" |
| 6 | 📈 小组积分 | 实时积分榜 + 出线条件分析 | "A组积分榜" |
| 7 | 🎲 加权预测 | 4层8源融合 + 动态权重 + 蒙特卡洛 | "预测这场比分概率" |
| 8 | 🎯 条件场景 | 红牌/天气/动机场景树 | "如果法国被罚下一人" |
| 9 | 📋 规则查询 | Tie-Breaker + 第三名晋级 + 对阵 | "小组同分怎么排名" |
| 10 | 🎨 数据可视化 | 内置 SCULPT 引擎 + 6大视觉模板 | "生成梅西数据宇宙" |
| 11 | 🧩 互动工具 | 赛程追踪器 + 竞猜记分板 | "打开赛程追踪器" |
| 12 | 🧠 趣味测试 | 球迷类型 + 本命球队 + 知识问答 | "测测你是哪种球迷" |
| 13 | 🎭 玩梗整活 | AI解说 + 裁判模拟 + 海报生成 | "AI解说这场比赛" |
| 14 | 🔍 实用工具 | 球员速查 + 球队聚合 + 观赛提醒 | "哈兰德资料速查" |

---

## 🧮 预测引擎 v6.0

### 架构：4 层 8 源融合

```
┌──────────────────────────────────────────┐
│          L1: 市场数据 (~46%)               │
│  Pinnacle 18.9% | Bet365 15.7% | WillHill 12.6% │
│  → Shin 去水法精确还原真实隐含概率 (1e-10) │
├──────────────────────────────────────────┤
│          L2: 统计模型 (~27%)               │
│  Opta 15.7% | 538 SPI 12.6% | ELO-xG 6.5%│
│  → 蒙特卡洛模拟 + Dixon-Coles 泊松       │
├──────────────────────────────────────────┤
│          L3: 数学基础 (~11%)               │
│  Poisson + Monte Carlo + Isotonic 校准    │
│  → PAVA 保序回归 + 幂律 lambda 映射      │
├──────────────────────────────────────────┤
│          L4: 历史对照 (~7%)                │
│  赔率-赛果历史数据库                       │
├──────────────────────────────────────────┤
│  多维因素注入: 环境 + 体能 + 赛程 + 动机    │
└──────────────────────────────────────────┘
```

### 五项核心数学升级

| # | 升级 | 问题 | 方案 | 效果 |
|:--:|------|------|------|------|
| A | **Dixon-Coles τ 修正** | 独立泊松低估 0-0/1-1 ~15% | τ 因子 ρ=-0.13, 引入进球负依赖 | 0-0 +19.5%, 1-1 +13% |
| B | **ELO 标度校准** | /400 过度自信 (葡萄牙 90.5%→实际打平) | /500 标度 + 贝叶斯收缩 k=10 | 强队胜率 -4.6pp |
| C | **Isotonic Regression** | 概率不诚实 (70%信心对应实际?%) | PAVA 算法保序回归校准层 | 均势场平局 +30pp |
| D | **Shin 去水法** | 旧实现固定步长精度不足 | 二分法收敛 1e-10, ≤100 次迭代 | 强队场景平局 +0.56pp |
| E | **幂律 λ 映射** | 弱队 lambda 严重低估 | λ = 2.5 × p^0.85 (次线性) | 弱队 lambda +40% |

### 动态权重系统

每场比赛后自动调整各数据源权重：

```
W_i(t+1) = W_i(t) × (1 - α × |Bias_i(t)|) × Confidence_i(t)

约束: 最小 2% | 最大 50% | 共识保护 >70% | 层级结构性加成
```

### 校准追踪

| 节点 | 场次 | 方向正确率 | 平局检出率 | Brier |
|------|:---:|:--------:|:--------:|:---:|
| v5.1 | 12 | 50.0% | 0% | 0.595 |
| v5.1.1 | 20 | 55.0% | 50% | — |
| v5.2.1 | 24 | 54.2% | 55.6% | — |
| v6.0.1 | 28 | 53.6% | 54.5% | — |

---

## 📦 项目结构

```
world-cup-2026-tracker/
│
├── SKILL.md                            # 中枢调度中心 (v7.0, ~600行)
├── _user_meta.json                     # 技能元数据
│
├── references/                         # 18 份结构化数据文件
│   ├── 2026-teams.md                   # 48 强球队完整档案
│   ├── 2026-schedule.md                # 104 场完整赛程 + 16 场馆
│   ├── 2026-injuries.md                # 51 人伤缺 + 赛事期间追踪
│   ├── 2026-tournament-live.md         # 40 场赛果 + 积分 + 红黄牌
│   ├── 2026-new-rules.md               # 9 项新规则详解
│   ├── 2026-complete-guide.md          # 全面赛程指南 (~800 行, 7 章)
│   ├── 2026-knockout-bracket.md        # 淘汰赛全路径对阵树
│   ├── 2026-knockout-path-strategy.md  # 路径策略 + 半区强度分析
│   ├── 2026-prediction-methodology.md  # 4 层 8 源预测方法论
│   ├── 2026-prediction-extension-analysis.md  # 多维因素扩展分析 (44KB)
│   ├── 2026-teams-elo.json             # 48 队完整 ELO 数据库
│   ├── 2026-live-odds.json             # 30+ 场次实时赔率
│   ├── venue-environment.csv           # 16 场馆海拔/温湿度/草皮数据
│   ├── analysis-templates.md           # 6 类分析输出模板
│   ├── workflow-details.md             # 7 种模式分步执行指令
│   ├── wc-scenario-templates.md        # SCULPT 6 大视觉模板 (v7.0)
│   ├── wc-fun-content.md               # 趣味测试题库 + 解说模板 (v7.0)
│   └── changelog.md                    # v3.0 → v7.0 完整版本历史
│
├── scripts/                            # 5 个 Python 计算引擎
│   ├── prediction_engine.py            # 核心预测引擎 (2412 行, v6.0)
│   ├── weight_optimizer.py             # 动态权重优化器 (513 行)
│   ├── calibration_analysis.py         # 赛后校准分析 (419 行)
│   ├── path_analyzer.py                # 路径策略分析器 (557 行)
│   ├── batch_predict.py                # 批量预测工具
│   └── test_engine.py                  # 核心 API 单元测试 (29 项)
│
└── docs/                               # 开发文档
    ├── PRD-world-cup-2026-tracker-v7.0.md     # 完整产品需求文档 (13 章)
    ├── DESIGN-SYSTEM.md                       # 前端设计系统规范 (13 章)
    ├── CROSS-REFERENCE.md                     # 资产 → PRD 交叉对照手册
    └── zhihu-article-world-cup-2026-tracker.md # 知乎深度解析长文
```

---

## 🎨 设计系统

深色体育数据看板美学 — 30+ 色值完整色彩系统，4 种输出媒介统一设计语言。

| 媒介 | 格式 | 用途 |
|------|------|------|
| 结构化报告 | Markdown | 赛前/赛后/预测分析 |
| 内联 Widget | HTML/SVG (show_widget) | 趣味测试、记分板、计算器 |
| 独立页面 | 完整 HTML5 | 数据看板、赛程追踪器 |
| 视觉输出 | SCULPT 提示词 (→ ImageGen) | 海报、球员卡、数据图 |

**色彩**: `#0A0E17` 深空蓝黑底 · `#F2A900` 世界杯金 · `#00C853` 草地绿 · `#FF1744` 红牌红 · `#2196F3` 数据蓝  
**字体**: Inter (正文) + JetBrains Mono (数据)  
**无障碍**: WCAG AA/AAA 全验证通过

---

## 🚀 快速开始

### 安装

```bash
# 克隆仓库
git clone https://github.com/yangchen0991/world-cup-2026-tracker.git

# 安装到 WorkBuddy (用户级)
REDSKILL_ALLOW_UNSIGNED_BUNDLE=1 redskill install world-cup-2026-tracker
```

### 预测引擎 CLI

```bash
# 完整预测（含赔率）
python scripts/prediction_engine.py "法国" "挪威" --odds 1.45,4.50,7.00

# 仅统计模型（无赔率）
python scripts/prediction_engine.py "阿根廷" "阿尔及利亚"

# 运行测试
python scripts/test_engine.py
```

### 在 WorkBuddy 中使用

直接在对话框输入自然语言：

- "法国对挪威赛前分析"
- "A组积分榜"
- "梅西数据宇宙"  
- "测测你是哪种球迷"
- "法国夺冠路径图"

系统自动路由到对应分析模式并生成结构化报告。

---

## 📊 数据覆盖

| 维度 | 覆盖范围 |
|------|----------|
| 球队 | 48 支 (12 组 × 4 队) |
| 赛程 | 104 场 (72 小组 + 32 淘汰赛) |
| 场馆 | 16 座 (美/墨/加) |
| 伤病 | 51 人追踪 + 赛事期间实时更新 |
| 规则 | 9 项新规 + Tie-Breaker 7 步 + 495 种第三名组合 |
| 赔率 | 30+ 场次 Pinnacle/Bet365/WillHill |
| ELO | 48 队完整数据库 |
| 测试 | 29 项单元测试，100% 通过 |

---

## 📐 开发文档

| 文档 | 说明 |
|------|------|
| [完整 PRD](docs/PRD-world-cup-2026-tracker-v7.0.md) | 13 章产品需求文档 |
| [前端设计系统](docs/DESIGN-SYSTEM.md) | 色彩/排版/组件/交互完整规范 |
| [资产交叉对照](docs/CROSS-REFERENCE.md) | 18 Ref + 5 Script → PRD 逐项映射 |
| [知乎深度解析](docs/zhihu-article-world-cup-2026-tracker.md) | 5200 字技术深度文章 |

---

## ⚠️ 免责声明

- 所有赛果预测和概率估算均基于公开数据的模型计算，**仅供参考，不构成任何形式的博彩建议**
- 娱乐功能（AI 解说、裁判模拟）标注"仅为娱乐目的"
- 数据来源：FIFA.com、AP News、ESPN、各类学术文献

---

## 📄 许可证

MIT License

---

<div align="center">

**Built with AI · Driven by Data · Powered by WorkBuddy**

⭐ 如果这个项目对你有用，欢迎 Star

</div>
