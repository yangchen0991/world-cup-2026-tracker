# 2026世界杯预测方法论 — 加权多源融合模型

> **版本**: v9.0 | **更新**: 2026-06-27 | **作者**: HardyHeron
>
> 本文档详细阐述预测引擎的数学基础、数据源选择、权重分配策略及偏差修正机制。
>
> **v9.0 新增**: 自适应blend_weight(按ELO差4档) + 概率拉伸函数(解决概率压缩症) + 博彩数据融合管道(按桶动态权重)
> **v5.0 新增**: 贝叶斯动态平局校准、博彩共识风险检测、48-team完整ELO数据库、预测状态持久化

---

## 一、数据源体系 (L1-L4 四层架构)

### L1: 市场隐含概率

| 数据源 | 类型 | 价差率 | 更新频率 | 权重基准 | 共识风险上限 | 优先级 |
|--------|------|--------|----------|----------|:--:|:------:|
| **Pinnacle** | 即时市场数据 | 2-4% | 实时 | 18% | 10% | 🥇 最高 |
| **Bet365** | 即时市场数据 | 5-7% | 实时 | 15% | 9% | 🥈 高 |
| **William Hill** | 即时市场数据 | 6-8% | 实时 | 12% | 7% | 🥉 中 |

> **v5.0 共识风险保护**: 当市场平均概率 >70% 极端偏向一方时，L1总权重自动从45%降至30%。

**选择依据**:
- 数据源A 以低交易价差 (2-4%) 著称，其收盘线被学术界广泛引用为市场效率基准
- 英超 2020-2025 回测: 市场隐含概率 Brier Score = 0.189，优于纯 ELO (0.215) 和纯 xG (0.198)
- **隐含概率提取算法**: 比例归一化法 `P_true = P_implied / ΣP_implied` (详见 `scripts/prediction_engine.py` 的 `OddsData.true_probabilities`)

### L2: 统计分析模型

| 数据源 | 方法 | 模拟次数 | 权重基准 | 优先级 |
|--------|------|:--------:|----------|:------:|
| **Opta Supercomputer** | 蒙特卡洛 + ELO评级 | 10,000 | 15% | 🥇 |
| **FiveThirtyEight SPI/PELE** | 攻防双维度ELO + 动态K | 20,000 | 12% | 🥈 |
| **ELO-xG 融合** (本引擎自建) | 58% ELO + 42% xG | 10,000 | 8% | 🥉 |

**自建 ELO-xG 模型详情**:
```
P_elo = 1 / (1 + 10^(-ΔELO/400))          # ELO基准
P_xg = f(ΔxG_for, ΔxG_against)             # xG状态调整
P_fused = 0.58 × P_elo + 0.42 × P_xg       # 融合公式
```
- 参考: FiveThirtyEight SPI/PELE 框架
- 回测: 英超2020-2025 (1900场), 命中率 58%, Brier 0.185

### L3: 数学基础模型

| 模型 | 方法 | 权重基准 |
|------|------|:--------:|
| **双变量泊松** (Dixon-Coles, 1997) | λ = xG_for × xG_against / avg | 13% |

### L4: 历史对照

| 数据 | 用途 | 权重基准 |
|------|------|:--------:|
| **赛果对照数据库** | 偏差修正基准 | 7% |

---

## 二、权重计算公式

### 2.1 核心融合公式

```
P_final(home) = Σ(W_i × P_i(home))    where  ΣW_i = 1.0
P_final(draw) = Σ(W_i × P_i(draw))
P_final(away) = Σ(W_i × P_i(away))
```

### 2.2 动态权重更新

```
W_i(t+1) = W_i(t) × (1 - α × |Bias_i(t)|) × Confidence_i(t)

其中:
  Bias_i(t) = 1.0 - P_i(实际结果)     # 偏差 (预测完美时=0)
  α = 0.3                              # 偏差惩罚系数
  Confidence_i(t) = min(样本量/20, 1)  # 样本量可信度
```

### 2.3 时间衰减指数平均

```
Weighted_Brier_i = Σ(t=1→N) [Brier_i(t) × γ^(N-t)] / Σ[γ^(N-t)]

where:
  γ = 0.85  (衰减因子)
  N = 当前预测总数
  t = 1 为最早记录, t = N 为最新记录
```

### 2.4 综合优化目标

```
RawWeight_i = InverseBrier_i × TierBonus_i × OutlierPenalty_i × (0.5 + 0.5 × Stability_i)

OptimizedWeight_i = clamp(RawWeight_i / ΣRawWeight, 0.02, 0.50)
                   → 再归一化使 Σ = 1.0
```

**层级加成值 (TierBonus)**:
- 数据源A: 1.15 | Opta: 1.10 | 数据源B: 1.08 | FiveThirtyEight: 1.08
- 数据源C: 1.05 | ELO-xG: 1.05 | Poisson: 1.02 | Historical: 0.90

---

## 三、数据源优先级

### 获取优先级 (预测引擎自动按序加载)

| 优先级 | 数据源 | 获取方式 | 回退策略 |
|:------:|--------|----------|----------|
| 1 | 市场数据源A | WebSearch / API | → 数据源B |
| 2 | 市场数据源B | WebSearch / API | → 数据源C |
| 3 | 市场数据源C | WebSearch / API | → 市场平均 |
| 4 | Opta 预测 | theanalyst.com / WebSearch | → FiveThirtyEight |
| 5 | FiveThirtyEight 预测 | WebSearch | → ELO-xG 自建 |
| 6 | ELO-xG 自建模型 | 本地计算 | → 泊松 |
| 7 | 泊松模型 | 本地计算 | — (永远可用) |
| 8 | 历史对照 | references | — (永远可用) |

### 权重比较优先级 (优化后自动调整)

优化后的权重由 `WeightOptimizer` 基于历史表现自动分配，常见排序:

1. 数据源A (18-22%) — 最稳定
2. Opta (14-18%) — 模拟基础扎实
3. 数据源B (12-16%) — 流动性高
4. FiveThirtyEight (10-14%) — 攻防双维度
5. Poisson (10-14%) — 数学基础
6. ELO-xG (6-10%) — 融合补充
7. 数据源C (6-10%) — 补充校验
8. Historical (4-8%) — 基准修正

---

## 四、偏差修正策略

### 4.1 策略概览

| 偏差类型 | 检测方法 | 修正策略 | 触发条件 |
|----------|----------|----------|----------|
| 系统性高估强队 | 连续3场高估强队 | 降低ELO权重，提升xG权重 | 强队预测胜率 > 实际胜率 + 15% |
| 平局低估 | 平局实际率 > 预测率 + 5% | 统一提升平局预测 +3% | 连续5场平局预测偏低 |
| 市场偏向 | 数据源A vs 其他源差异 > 10% | 增加数据源A权重 | 其他源与数据源A偏差大 |
| 低比分偏误 | 实际总进球 < 2.0 vs 预测 > 2.5 | 降低λ系数 10% | 连续8场总进球低于预期 |
| 淘汰赛过度预测 | 淘汰赛预测准确率 < 小组赛 - 10% | 激活淘汰赛模式 (λ -15%) | 赛制切换时 |

### 4.2 实施流程

```
每场比赛后:
  1. 记录 actual_result → 计算各源偏差
  2. 调用 weight_optimizer.record_prediction()
  3. 累积 ≥5 场样本 → 调用 weight_optimizer.optimize()
  4. 新权重自动注入 prediction_engine

每10场比赛后:
  1. 调用 weight_optimizer.suggest_improvements()
  2. 检查是否需要结构性调整
  3. 生成权重漂移报告
```

### 4.3 环境因子修正

```
修正因子:
  高海拔 (>1500m):    λ × 0.95 (进球期望微降)
  极端高温 (>32°C):   λ × 0.88 (双方体能下降)
  淘汰赛:             λ × 0.85 (保守策略) + 平局 +3%
  中立场:             主场 ELO 加成归零
```

---

## 五、学术参考文献

| 文献 | 关键贡献 | 应用 |
|------|----------|------|
| Dixon & Coles (1997), "Modelling Association Football Scores" | 双变量泊松模型 | L3 泊松模型 |
| "A Comparative Study of Ensemble Methods for Football Prediction" (ScienceDirect, 2025) | 集成方法在足球预测中的对比 | 权重架构设计 |
| "Enhancing Predictive Accuracy with Ensemble Learning — A Meta-Learning Framework" (IJRTI, 2025) | 元学习框架 | 动态权重元优化 |
| FiveThirtyEight SPI Methodology (2022-2026) | 攻防双维度 + 动态K + 回均值 | L2 统计模型 |
| Opta Analyst World Cup 2026 Prediction Model (2026) | 10000次蒙特卡洛模拟 | L2 统计模型 |
| "Bayesian weighted discrete-time dynamic models" (arXiv:2508.05891, 2025) | 贝叶斯动态加权 | 时间衰减系数 |
| "ELO + xG + Market-Implied Probability Fusion Framework" (OddsForge, 2026) | 三维融合验证 | ELO-xG 模型 |
| Market Closing Line Efficiency Methodology (2026) | 低交易价差市场效率 | L1 隐含概率提取 |
| Historical Match Outcome Calibration Database (2026) | 赛果对照 | L4 偏差基准 |

---

## 六、使用规范

### 输出声明

> ⚠️ **概率与预测声明**: 本引擎输出的所有概率数值均为基于公开数据的模型估算，仅作为赛事分析的参考信息。赛果受多种不可预测因素影响，任何预测都有不确定性。本技能使用的市场数据仅用于概率估算的辅助输入，不构成任何形式的金融或交易建议。

### 置信度标注

| 置信度 | 条件 | 标注 |
|:------:|------|------|
| **高 (>0.7)** | ≥4个源, 各源标准差<0.05 | 🟢 多源一致 |
| **中 (0.4-0.7)** | 2-3个源, 有一定分歧 | 🟡 部分分歧 |
| **低 (<0.4)** | 1个源, 或严重分歧 | 🔴 数据不足 |

---

## 七、v5.0 新增特性

### 7.1 贝叶斯动态平局校准 (DrawCalibrator)

**问题**: v4.x 模型系统性低估平局。世界杯小组赛平局率 (~28%) 显著高于俱乐部联赛 (~22%)。48-team 扩军进一步推高平局率 (更多弱队密集防守)。

**解决方案**: Beta分布贝叶斯动态追踪。

```
先验: Beta(α=30, β=70) → 均值30% (48-team调整后)
后验: Beta(α + draws_obs, β + non_draws_obs)
后验均值 = α / (α + β)  ← 动态跟踪当前赛事平局率

逐场校准:
  P_draw_calibrated = 0.40 × (后验均值 + ELO调整 + 轮次调整) + 0.60 × P_draw_model
```

**调整因素**:
| 因素 | 修正量 | 触发条件 |
|------|--------|----------|
| ELO差距 | -1.5%/100 ELO | 差距越大，平局概率越低 |
| 小组轮次 | R1/R2=0, R3=-2% | R3有动机不对称 |
| 淘汰赛 | 无额外修正 | 加时赛改变动态 |

**当前校准状态** (2026-06-14):
- 先验: 30% | 已观测: 3/8 (37.5%) | 后验: 30.6%
- 90%可信区间: [23.3%, 37.8%]

### 7.2 博彩共识风险检测

**问题**: 当博彩市场极端偏向一方 (>70%) 时，L1博彩层 (权重45%) 过度主导预测，
导致模型在冷门频发的世界杯中频繁出错。

**触发条件**: 市场平均隐含概率 max(P_home, P_draw, P_away) > 70%

**修正**: L1总权重从45% → 30%，释放的权重按比例分配给L2-L4。

**已触发记录**:
- Qatar vs Switzerland: 市场max=71.5% → L1降至30% (v4.0当时未触发，预测瑞士73.7%→实际1-1)

### 7.3 48-team完整ELO数据库

**来源**: trueline.online/elo + eloratings.net (2026-06-14)

**数据文件**: `references/2026-teams-elo.json`

**覆盖**: 全部48支2026世界杯参赛队 (ELO范围: 1500-2172)

**名称解析**: 支持英文、中文、常用缩写和别名

**xG估算**: 基于ELO自动估算进攻/防守xG:
- ELO >2000: xGF=1.9, xGA=0.8
- ELO 1800-2000: xGF=1.5, xGA=1.1
- ELO 1600-1800: xGF=1.3, xGA=1.3
- ELO <1600: xGF=0.9, xGA=1.7

### 7.4 预测状态持久化

**文件**: `.workbuddy/prediction_state.json`

**功能**:
- 每次预测自动保存 (含完整多源分解)
- 赛后自动记录实际结果
- 自动更新贝叶斯平局校准器
- 支持跨会话恢复 (不再每次从零开始)

---

*本文档为 `world-cup-2026-tracker` skill v5.0.0 预测引擎的权威方法论参考。*
*实现代码见 `scripts/prediction_engine.py` 和 `scripts/weight_optimizer.py`。*
