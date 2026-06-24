# 分析模式执行步骤详表（v7.1 强制执行版）

> 本文档包含世界杯追踪器全部8种分析模式的详细执行步骤。由 `SKILL.md` 工作流路由至对应章节后加载使用。
>
> **🛑 v7.1 强制执行规则：所有模式在执行前必须先通过"预检清单"。任何🛑闸门未通过 = 分析立即中止。**

---

## 🔴 预检清单 (PRE-FLIGHT CHECKLIST) — 所有模式强制执行

> ⚠️ 在执行任何模式的具体步骤之前，必须先完成以下检查。
> 如果任何 🛑 项未通过，立即中止分析并回复用户具体原因。

```
[ ] GATE-0: references/ 目录可访问?       🛑 否→中止 "本地数据不可用"
[ ] GATE-1: 数据新鲜度 < 24h?              ⚠️ 超时→强制先WebSearch
[ ] 读取 references/2026-injuries.md       🛑 涉及球员分析且未读→中止 "未完成伤病检查"
[ ] 读取 references/2026-tournament-live.md ℹ️ 获取最新赛果基线
[ ] 读取 references/2026-teams-elo.json    🛑 预测模式且未读→中止 "缺少ELO数据"
```

**赛前分析/预测模式额外检查：**
```
[ ] GATE-2: WebSearch 获取赔率(≥2源)?     🛑 未做→降级标注 "仅ELO+Poisson"
[ ] GATE-3: 伤病名单已标注于输出中?         🛑 未标注→中止
[ ] GATE-5: MatchContext已组装?             ⚠️ 未组装→降级标注
[ ] GATE-6: ≥3个独立数据源参与融合?         🛑 少于3→中止 "数据源不足"
[ ] GATE-7: 输出含免责声明?                 ⚠️ 缺失→补全后输出
```

**可视化模式额外检查：**
```
[ ] GATE-9: SCULPT三步确认制?              🛑 跳过→中止
[ ] GATE-0: 图表数据来自references?         🛑 编造→中止
```

---

## 模式一：赛前分析

**当工作流路由到赛前分析时，按以下顺序执行：**

### Step 1：数据新鲜度检查 🛑 GATE-1

执行数据新鲜度检查流程，在输出中标注数据时效性。
**如果 data_cutoff 超过 24 小时 → 强制先执行 WebSearch 获取最新赛果/赔率。不可跳过。**

### Step 2：确定比赛信息

读取 `references/2026-schedule.md`，找到：
- 日期、组别、场馆、城市
- 确认比赛尚未开始

### Step 3：加载基础数据 + 伤病检查 🛑 GATE-3

> ⚠️ 此步骤为强制执行。跳过 = 分析中止。

同时读取以下文件获取基线数据：

```
(1) references/2026-teams.md — 两队基线数据：
    - 实力评级、核心球员、战术特点、优势、弱点、主帅
    - 注意：已标注 ~~删除线~~ 的球员为确认伤缺

(2) references/2026-injuries.md — 伤病详情：
    - 确认两队是否有新增伤缺
    - 评估伤病对战术的影响

(3) references/2026-new-rules.md — 新规则对比赛的影响：
    - 10秒换人离场 → 影响比赛末段战术
    - 5秒发球限制 → 加快节奏
    - 队长专属沟通 → 关注两队队长人选
```

### Step 4：联网搜索最新动态

使用 `WebSearch` 工具获取最新信息：

```
WebSearch(query="两队名称 世界杯 赛前 阵容 伤病 2026",
          query_keyword_groups=[
            "TeamA TeamB World Cup 2026 preview lineup",
            "球队A 球队B 世界杯 2026 最新阵容 伤病",
            "TeamA recent form 2026 World Cup"
          ],
          topic="news")
```

**搜索策略要点**：
- `query` 参数为主搜索意图
- `query_keyword_groups` 为中英多角度并行搜索（最多5组）
- `topic="news"` 确保时效性
- 如需更多角度，进行第二次搜索补充
- **搜索结果为空时**：更换关键词重试一次，仍为空则在报告中标注"暂无最新动态"

### Step 5：执行赛前分析

载入 `references/analysis-templates.md` 中的赛前分析模板。

结合以下信息来源生成完整报告：
1. `references/2026-teams.md` 中的球队基线数据（含伤病标记）
2. `references/2026-injuries.md` 中的伤病详情
3. `references/2026-new-rules.md` 中的规则影响
4. 联网搜索结果中的最新动态
5. `references/2026-schedule.md` 中的比赛和场馆信息

输出结构严格遵循 `references/analysis-templates.md` 中的赛前分析模板（含示例片段与「2026新规则影响评估」结构化表格）。

> 输出粒度：2000-3500字，战术对位 ≥500字。

---

## 模式二：赛后分析

**当工作流路由到赛后分析时，按以下顺序执行：**

### Step 1：数据新鲜度检查

执行数据新鲜度检查流程。

### Step 2：确定比赛状态

通过 `references/2026-schedule.md` 确认该比赛日期，判断是否已结束。
- **日期无法精确判断时**：使用 WebSearch 确认比赛是否已进行

### Step 3：联网搜索比赛结果

```
WebSearch(query="球队A 球队B 世界杯 比分 战报 2026",
          query_keyword_groups=[
            "TeamA TeamB World Cup 2026 match report stats",
            "球队A 球队B 世界杯 数据统计 赛后分析",
            "TeamA vs TeamB World Cup player ratings"
          ],
          topic="news")
```

**搜索结果为空时**：更换关键词（如"TeamA 世界杯 战报"）重试一次，仍为空则在报告中标注"暂无详细赛后数据"。

### Step 4：执行赛后分析

载入 `references/analysis-templates.md` 中的赛后分析模板。

输出结构严格遵循 `references/analysis-templates.md` 中的赛后分析模板（含示例片段与「2026新规则相关判罚回顾」section）。

> 输出粒度：2500-4000字，球员评分 ≥5人。

---

## 模式三：实时追踪

**当工作流路由到实时追踪时，按以下顺序执行：**

### Step 1：数据新鲜度检查

执行数据新鲜度检查流程。

### Step 2：确定当日赛程

读取 `references/2026-schedule.md`，列出当日所有比赛。

### Step 3：联网搜索实时信息

```
WebSearch(query="2026世界杯 今天 比分 赛程",
          query_keyword_groups=[
            "World Cup 2026 live scores today",
            "2026世界杯 实时比分"
          ],
          topic="news")
```

### Step 4：输出实时报告

输出结构严格遵循 `references/analysis-templates.md` 中的实时追踪模板（含示例片段）。

> 输出粒度：800-1500字，赛程表优先用表格呈现。

---

## 模式四：淘汰赛路径/概率分析

**当工作流路由到路径/概率分析时，按以下顺序执行：**

### Step 1：数据新鲜度检查

执行数据新鲜度检查流程。特别注意：小组赛进行中时，排名预测需要结合实时积分。

### Step 2：加载对阵结构数据

读取以下文件：
```
(1) references/2026-knockout-bracket.md — 完整淘汰赛对阵树 + 小组位置映射表
(2) references/2026-teams.md — 两队小组信息和实力评估
(3) references/2026-schedule.md — 比赛日期和场馆
```

### Step 3：确定两队各排名下的淘汰赛路径

根据 `references/2026-knockout-bracket.md` 中的小组位置映射表：
- 列出两队在不同小组排名（1st/2nd/3rd）下各自的淘汰赛路径
- 标注各路径所属的半区（SF1侧/SF2侧）
- 识别两队路径的交叉点（最早可能在哪个阶段相遇）

### Step 4：联网获取概率参考数据

```
WebSearch(query="球队名 World Cup 2026 group market data finish first market",
          query_keyword_groups=[
            "TeamA World Cup 2026 group market data",
            "TeamB World Cup 2026 group market data",
            "2026 World Cup 球队A vs 球队B head to head"
          ],
          topic="news")
```

> 声明：市场数据仅作为概率参考的辅助输入，用于估算小组晋级可能性，不构成任何形式的交易建议或推荐。本技能不提供金融交易服务。

### Step 5：执行概率分析

载入 `references/analysis-templates.md` 中的路径/概率分析模板。

分析框架：
1. 小组排名概率分配 — 基于市场数据+实力对比+专家预测
2. 路径映射 — 将每种排名组合映射到淘汰赛相遇阶段
3. 场景概率计算 — P(场景) = P(排名A) × P(排名B) × P(双方均晋级到相遇轮次)
4. 政治/外部因素修正 — 如伊朗参赛不确定性
5. 总体汇总 — 各阶段相遇概率加总

> 输出粒度：3000-5000字，概率计算过程需透明展示。

---

## 模式四扩展：淘汰赛路径策略分析（v5.4）

**当工作流路由到路径策略分析时，按以下顺序执行：**

### Step 1：加载策略参考数据

```
(1) references/2026-knockout-path-strategy.md — 路径策略分析：
    - 半区强度分布 (SF1/SF2)
    - 各组排名→路径质量评级 (A/B/C/D)
    - 策略动机时间线
    - 第三轮风险预警场景

(2) references/2026-knockout-bracket.md — 淘汰赛对阵结构
```

### Step 2：确定分析范围

- 如果提到特定小组（如"F组"），锁定该组的3种排名路径
- 如果比较两个排名（如"F1 vs F2"），直接对比
- 如果问"半区分析"，输出SF1/SF2全景对比

### Step 3：执行路径策略分析

核心输出：

1. 目标排名 → 路径映射
   - R32对手、R16路径、QF路径、所属半区

2. 路径质量评级（基于以下因子）
   - R32对手ELO预估
   - 所在半区强队密度
   - QF前最可能遇到的理论最强对手

3. 策略动机评估
   - 当前是第几轮？第一轮→无动机，第三轮→需预警
   - 不同排名间的路径质量差异是否 ≥2级

### Step 4：输出分析报告

```
## 淘汰赛路径策略分析

### 路径对比（以F组为例）
| | F1（小组第一） | F2（小组第二） |
|------|:--:|:--:|
| R32对手 | C2 | C1（≈巴西） |
| 半区 | SF1 | SF2 |
| 路径评级 | B级 | D级 |
| 结论 | 远优于F2 | R32即碰巴西 |

### 半区全景
SF1: 西班牙(2172) 英格兰(2042) 德国(1910) 荷兰(1959)
SF2: 阿根廷(2113) 法国(2062) 哥伦比亚(1998) 巴西(1978) 葡萄牙(1976)

### 策略建议
- F1远优于F2（R32难度天壤之别）
- 当前为第一轮：不存在控分动机
- 若第三轮出现"可选F1/F2"的情况→预警标记
```

> 输出粒度：1000-2000字

---

## 模式五：小组积分追踪（v3.0）

**当工作流路由到小组积分追踪时，按以下顺序执行：**

### Step 1：数据新鲜度检查

执行数据新鲜度检查流程。

### Step 2：确定目标小组

- 如果提到特定组别（如"A组""Group A"），锁定该组
- 如果只问"积分榜"未指定组别，默认展示所有已开赛小组的积分形势

### Step 3：加载小组赛程

读取 `references/2026-schedule.md`，提取目标小组的6场小组赛及其日期和状态。

### Step 4：联网获取实时积分

```
WebSearch(query="2026世界杯 X组 积分榜 实时",
          query_keyword_groups=[
            "World Cup 2026 Group X standings live",
            "2026世界杯 X组 积分 排名",
            "FIFA World Cup 2026 Group X results table"
          ],
          topic="news")
```

### Step 5：输出积分追踪报告

输出结构严格遵循 `references/analysis-templates.md` 中的小组积分追踪模板（含示例片段与出线分析）。

> 输出粒度：1000-2000字，积分榜用表格展示，出线分析涵盖所有4队。

---

## 模式六：加权多源预测引擎

**当工作流路由到预测引擎时，按以下顺序执行：**

### 预测引擎架构

```
多源加权融合预测引擎 v6.0
├── L1 市场数据 (权重 ~46%)
│   ├── Pinnacle 19% — 精确Shin去水(二分法1e-10)
│   ├── Bet365 16%
│   └── WillHill 13%
├── L2 统计模型 (权重 ~27%)
│   ├── Opta 16%
│   ├── 538 SPI 13%
│   └── ELO-xG 7% (/500标度+贝叶斯收缩)
├── L3 数学基础 (权重 ~11%)
│   ├── Dixon-Coles tau修正泊松 (ρ=-0.13)
│   ├── 蒙特卡洛 10000次 (幂律lambda 2.5×p^0.85)
│   └── Isotonic Regression 概率校准层 (PAVA)
├── L4 历史对照 (权重 ~7%)
│   └── 赔率-赛果校准DB
├── 多维因素注入层
│   └── MatchContext → 环境+体能+赛程+动机
└── 融合输出
    └── P_final = Σ(W_i × P_i_context_adjusted)
```

### Step 1：读取方法论与权重配置

```
(1) references/2026-prediction-methodology.md — 完整方法论
(2) references/2026-teams.md — 球队ELO评级、xG数据基线
(3) references/2026-teams-elo.json — 完整ELO数据库
(4) references/2026-live-odds.json — 实时赔率数据库
```

### 🔴 Step 1.5：组装 MatchContext (v7.1 新增 — 必须执行)

> ⚠️ **v7.1 强制要求**: MatchContext 组装必须在 Step 2 之前完成。环境/赛程/体能/动机四维数据注入是预测的基线要求, 不是可选步骤。

```
MatchContext 组装清单 (按优先级):

1. 场馆环境基线 (必填):
   - 读取 references/venue-environment.csv
   - 匹配 venue 列 → 提取 altitude/temperature/humidity/wind/turf/indoor
   - 赋值: MatchContext(altitude=..., temperature=..., humidity=..., wind_speed=..., turf_type=..., is_indoor=...)

2. 休息天数 (必填):
   - 从 references/2026-schedule.md 计算两队上一次比赛的间隔天数
   - 赋值: MatchContext(rest_days_home=..., rest_days_away=...)
   - 警告阈值: rest_days < 3 → 疲劳惩罚触发

3. 旅行距离 (推荐):
   - 查表 references/travel-distance-matrix.csv
   - 获取两队从上一场场馆到本场场馆的旅行距离
   - 赋值: MatchContext(travel_distance_home=..., travel_distance_away=...)

4. 实时天气 (强烈推荐, 仅极端条件触发覆写):
   WebSearch(query="{场馆城市} {日期} weather forecast temperature humidity",
             topic="news")
   → 提取温度/降水/风速 → 覆写 ctx.temperature / ctx.precipitation_mmh
   → 仅在 temperature>35°C / precipitation>5mm/h / wind>25km/h 时触发

5. 小组出线形势 (小组赛第2轮起):
   - 读取 references/2026-tournament-live.md 获取当前小组积分
   - 判断两队出线动机: "已确定晋级" / "赢球确保晋级" / "必须赢球" / "已淘汰"
   - 赋值: MatchContext(home_points=..., away_points=..., group_round=...)
```

### Step 2：联网获取实时市场数据 (v7.1 增强 — 博彩优先级)

> 🔴 **v7.1 强制**: 赔率数据是预测精度的最大单一因子。WebSearch 获取赔率后必须:
> 1. 交叉验证至少2个来源
> 2. 记录赔率时间 (开盘/临场)
> 3. 若WebSearch失败: **标注博彩数据缺失**, 降级至"仅ELO+Poisson模式", 并明确告知用户预测精度受限
> 4. v7.1 Phase 2: 可使用 `scripts/odds_fetcher.py query --home "{主队}" --away "{客队}"` 生成标准化搜索查询

```
WebSearch(query="TeamA TeamB odds betting World Cup 2026",
          query_keyword_groups=[
            "TeamA vs TeamB odds World Cup 2026",
            "TeamA TeamB closing implied probability 2026 World Cup",
            "球队A 球队B 赔率 世界杯 2026"
          ],
          topic="news")
```

### Step 3：获取比赛场馆环境数据

两步获取：

1. 预设场地环境：从 `references/venue-environment.csv` 读取场馆的海拔/温度/湿度/风速/草皮/室内等基线数据
2. 实时天气补充（仅极端天气预警或用户明确要求时）：
```
WebSearch(query="{城市名} {日期} weather forecast temperature humidity rain", topic="news")
→ 从搜索结果提取实时温度/降水概率 → 覆写 ctx.temperature / ctx.precipitation_mmh
```

### Step 4：执行本地预测计算 (v7.1 — 注入 MatchContext)

```bash
python scripts/prediction_engine.py "法国" "挪威" --odds 1.45,4.50,7.00 \
       --venue "Stade de France" --rest-days-home 4 --rest-days-away 3 \
       --temp 22 --altitude 35
```

引擎自动执行:
1. ELO-xG 融合预测 — 58% ELO基准(/500标度+贝叶斯收缩) + 42% xG调整
2. Dixon-Coles 泊松模型 — tau修正(ρ=-0.13) 解决低比分平局低估
3. 精确Shin去水 — 二分法求解, 1e-10精度, 还原非对称抽水
4. 蒙特卡洛模拟 — 10,000次, 幂律lambda映射(2.5×p^0.85), 生成 Top 5 比分概率
5. Isotonic校准 — PAVA拟合, 预测概率 vs 实际频率对齐 (样本≥20场时激活)
6. 多源加权融合 — 动态权重 × 各源预测 → 归一化输出
7. **v7.1: MatchContext多维注入** — 环境(海拔/温度/风速) × 赛程(休息天数/旅行距离) × 体能(疲劳修正) × 动机(出线形势)

### Step 5：加载并应用动态权重

```bash
python scripts/weight_optimizer.py report .workbuddy/prediction_state.json
```

自动应用：时间加权 Brier Score (γ=0.85)、离群检测与惩罚、稳定性评分修正、数据源层级结构性加成

### Step 6：输出完整预测报告

```
## 加权多源预测报告：{主队} vs {客队}

### 数据源一览
| 层级 | 数据源 | 预测 (胜/平/负) | 当前权重 |
|------|--------|----------------|----------|
| L1 | Pinnacle | 68%/20%/12% | 18.2% |
| L1 | Bet365 | 66%/21%/13% | 14.8% |
| ... | ... | ... | ... |

### 融合预测结果
| 结果 | 概率 | 置信区间 |
|------|:----:|----------|
| 主胜 | **67.8%** | 65.2% - 70.4% |
| 平局 | 20.3% | 18.1% - 22.5% |
| 客胜 | 11.9% | 10.2% - 13.6% |

### 蒙特卡洛模拟 (10,000次)
| 排名 | 比分 | 概率 |
|:----:|------|:----:|
| 1 | 2-1 | 11.2% |
| 2 | 2-0 | 9.8% |
| ... | ... | ... |

### 多维因子归因
| 因子 | 主队 | 客队 | 净影响 |
|------|:----:|:----:|:------:|
| ELO动量 | +33 | -20 | → 主队 |
| 休息天数 | 4天 | 3天 | → 主队(轻微) |
| ... | ... | ... | ... |

### 条件场景分析
| 场景 | 主胜 | 平局 | 客胜 |
|------|:----:|:----:|:----:|
| 基线(无红牌) | 67.8% | 20.3% | 11.9% |
| 主队红牌 | 37.8% | 30.3% | 31.9% |
| 客队红牌 | 82.8% | 12.3% | 4.9% |

### 权重贡献分析
[各源对最终预测的贡献明细]

### 置信度评估
- 综合置信度: HIGH (0.82)
- 数据源一致性: 高 (标准差 0.023)
- 数据源覆盖: 8/8 源可用

### 偏差修正状态
- 上次优化: {日期}
- 系统偏差: -2.3%
- 建议: 维持当前权重配置

---
> 概率声明：本预测基于公开数据的模型估算，仅供参考。
> 市场数据仅用作概率计算辅助输入，不构成交易建议。
```

> 输出粒度：1500-3000字（完整）；500-800字（仅概率）。所有预测标注"基于模型估算，仅供参考"。

### 预测引擎安全与合规

| 规则 | 说明 |
|------|------|
| 不构成交易建议 | 市场数据仅用于概率估算 |
| 概率声明 | 标注"基于模型估算，仅供参考" |
| 来源透明 | 明确标注各数据源及权重 |
| 不确定性标注 | 置信度评级必须注明 |
| 回退声明 | 数据源不完整时降级输出 |

---

## 模式七：条件场景分析（v5.0）

**当工作流路由到条件场景分析时，按以下顺序执行：**

### Step 1：确定场景变量

从用户请求中识别条件变量：

| 变量类型 | 示例问题 | MatchContext 对应字段 |
|----------|----------|----------------------|
| 红牌 | "如果法国被罚下一人" | `red_card_scenario="home"` |
| 天气 | "如果明天下雨" | `precipitation_mmh > 5` |
| 场地 | "如果在阿兹台克球场踢" | `get_venue_context("Estadio Azteca")` |
| 休息 | "如果只休息了2天" | `rest_days_home=2` |
| 出线动机 | "如果是生死战" | `home_points=3, group_round=3` |

### Step 2：构建场景 MatchContext

根据变量构建对应的 MatchContext 对象，注入 predict()：

```python
ctx = MatchContext(red_card_scenario="home", temperature=32, altitude=2250)
result = engine.predict(match_context=ctx)
```

### Step 3：输出场景分析报告

输出结构：
- 基线预测 vs 场景预测对比表
- 关键因子变化归因
- 场景概率评估
- 置信度调整说明

> 输出粒度：800-1500字，核心是对比表和因子归因。

### 与预测引擎模式的关系

- 条件场景分析是预测引擎模式的增强层，不独立运行
- 必须先有基线预测（`predict()`），再进行场景注入（`predict(match_context=ctx)`）

---

## 通用球队分析（无具体比赛）

当只询问某球队（如"分析一下挪威队"）时：

1. 执行数据新鲜度检查
2. 从 `references/2026-teams.md` 获取基线数据
3. 从 `references/2026-injuries.md` 检查伤病
4. 使用 WebSearch 获取最新动态
5. 输出：实力评级、核心球员（标注伤缺）、战术特点、近期状态、小组形势、预期表现

**队名模糊处理**：如果用户使用的队名无法在 references 中直接匹配，使用 WebSearch 进行模糊匹配，匹配成功则继续，否则询问确认。
