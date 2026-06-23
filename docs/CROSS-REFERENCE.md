# 2026 World Cup Tracker — 完整资产与PRD交叉对照手册

> **目的**: 将 `references/` 全部18份数据文件、`scripts/` 全部5份代码引擎，与 PRD 的13个章节逐一映射，建立「需求→数据→代码」三位一体的可追溯体系。
> **版本**: v1.0 | **对应PRD**: `docs/PRD-world-cup-2026-tracker-v7.0.md` §1-§13 | **编制日期**: 2026-06-23
> **技能版本**: v7.0 (100/100)

---

## 目录

- [第一部分：References → PRD 映射](#第一部分references--prd-映射)
- [第二部分：Scripts → PRD 映射](#第二部分scripts--prd-映射)
- [第三部分：SKILL.md 调度中心 → PRD 映射](#第三部分skillmd-调度中心--prd-映射)
- [第四部分：完整资产清单](#第四部分完整资产清单)

---

## 第一部分：References → PRD 映射

### 对照总表

| Ref # | 文件名 | 类型 | 规模 | 首次对应 PRD 章节 | 配用脚本 | 配套 Ref |
|:-----:|--------|:---:|:---:|-------------------|:--------:|:--------:|
| R01 | `2026-teams.md` | MD | 大 | §一·1.2目标用户、§三·3.2赛前分析、§五·5.2数据架构 | prediction_engine.py | R02,R03,R14 |
| R02 | `2026-schedule.md` | MD | 中 | §一·1.1产品概述、§三·3.3实时追踪、§八·8.2互动工具 | — | R06,R08 |
| R03 | `2026-injuries.md` | MD | 中 | §二·2.2模块清单、§三·3.2赛前分析、§十·10.1质量红线 | — | R01,R14 |
| R04 | `2026-tournament-live.md` | MD | 大 | §三·3.3实时追踪、§三·3.4赛后分析、§五·5.1数据金字塔 | calibration_analysis.py | R01,R03 |
| R05 | `2026-new-rules.md` | MD | 小 | §三·3.2赛前分析§2026新规则影响评估、§三·3.10规则查询 | — | R06 |
| R06 | `2026-complete-guide.md` | MD | 大 | §三·3.10规则查询、§三·3.4路径分析、§五·5.2数据架构 | path_analyzer.py | R02,R05,R07,R08 |
| R07 | `2026-knockout-bracket.md` | MD | 中 | §三·3.4路径/概率分析、§七·6.4淘汰赛树组件 | path_analyzer.py | R06,R08 |
| R08 | `2026-knockout-path-strategy.md` | MD | 中 | §三·3.6路径策略分析、§七·6.4淘汰赛树组件 | path_analyzer.py | R06,R07 |
| R09 | `2026-prediction-methodology.md` | MD | 大 | §四·4.1预测引擎体系、§四·4.2五项数学升级 | prediction_engine.py | R11,R12,R16 |
| R10 | `2026-prediction-extension-analysis.md` | MD | 大 | §四·4.3动态权重、§十一·11.3技术债务 | calibration_analysis.py | R09 |
| R11 | `2026-teams-elo.json` | JSON | 大 | §四·4.1引擎架构 L2:ELO-xG、§五·5.2数据资产 | prediction_engine.py | R09 |
| R12 | `2026-live-odds.json` | JSON | 大 | §四·4.1引擎架构 L1:博彩源、§五·5.2数据资产 | prediction_engine.py, weight_optimizer.py | R09 |
| R13 | `venue-environment.csv` | CSV | 小 | §四·4.1多维因素注入层、§五·5.2数据资产 | prediction_engine.py (get_venue_context) | R09 |
| R14 | `analysis-templates.md` | MD | 中 | §三·3.2-3.11 (全部14种模式输出格式)、§五·5.3输出粒度 | — | R01,R15 |
| R15 | `workflow-details.md` | MD | 大 | §三·3.1-3.11 (14模式执行步骤)、§二·2.3文件组织 | — | R14,SKILL.md |
| R16 | `wc-scenario-templates.md` | MD | 中 | §三·3.11数据可视化(模式9)、§七·5.4 SCULPT视觉输出 | — (内置SCULPT引擎) | R15 |
| R17 | `wc-fun-content.md` | MD | 中 | §三·3.11趣味测试/玩梗整活(模式11-12) | — | R15 |
| R18 | `changelog.md` | MD | 小 | §十一·11.1版本历史、§十三·C文档版本历史 | — | — |

---

### R01 — `2026-teams.md` (48强球队资料库)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-teams.md` |
| **规模** | 大文件（48支球队完整档案，含首轮赛果） |
| **数据截止** | 2026-06-20（赛事第12比赛日，32场完赛） |
| **数据来源** | FIFA官方最终名单 × Yahoo Sports × ESPN × APWin |

**数据结构**: 
- 首轮赛果速查表（24场）
- 4层梯队: 夺冠热门(S级) / 传统强队 / 中坚力量 / 新军与挑战者
- 每队含: 实力评级、荣誉、主帅、核心球员(5-8人)、伤缺标记(`~~删除线~~`)、战术、优势、弱点、R1赛果

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §一·1.2 目标用户 | 提供「硬核球迷」「数据分析师」所需的球队基线数据 |
| §二·2.2 模块清单 | 标注为「48队基线数据文件」 |
| §三·3.2 赛前分析 (模式1) | Step 3 强制读取：两队实力评级、战术、核心球员、弱点 |
| §三·3.4 赛后分析 (模式2) | 赛后更新：将赛果追加至 teams.md 各队R1字段 |
| §五·5.1 数据金字塔 | L1 引用层——结构数据 |
| §十·10.1 质量红线 | 「不得在未读取 references 情况下声称球员状态良好」 |

**配套脚本**: `prediction_engine.py` — 通过 `TeamProfile` 数据类加载每队的 ELO/xG/form_score/squad_value/injury_impact

**配套Ref**: R02(赛程)、R03(伤病)、R14(分析模板)

---

### R02 — `2026-schedule.md` (完整赛程表)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-schedule.md` |
| **规模** | 中等文件（104场比赛 + 16场馆 + 时区表） |
| **数据截止** | R1完赛，后续轮次为预排赛程 |

**数据结构**:
- 16个主办城市及场馆（含 FIFA 官方容量）
- 时区转换说明（ET/CT/PT/CST → 北京时间）
- 小组赛第一轮（24场，含赛果）
- 小组赛第二轮、第三轮（预排）

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §一·1.1 产品概述 | 支撑「一站式数据中心」的赛程维度 |
| §三·3.3 实时追踪 (模式3) | 当日赛程查询 → 读取 schedules.md 定位比赛 |
| §三·3.2 赛前分析 (模式1) | Step 2: 确定比赛日期/组别/场馆/城市 |
| §八·8.2 互动工具 (模式10) | 赛程追踪器 Widget 的数据底座 |
| §十二·12.1 运维检查清单 | 「赛程数据是否与官方一致」 |

**配套Ref**: R06(complete-guide.md §三 含更完整赛程+北京时间)、R13(venue-environment.csv 场馆环境)

---

### R03 — `2026-injuries.md` (伤病退出名单)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-injuries.md` |
| **规模** | 中等文件（51人伤缺追踪） |
| **数据截止** | 2026-06-23（第15比赛日） |
| **数据来源** | 20+个来源交叉验证（FIFA官方 + ESPN + Reuters + 球队官宣等） |

**数据结构**:
- 赛事期间新增伤病（20+条，按日期排列）
- 赛前确认伤缺（49人，按球队排列，`~~删除线~~`标记）
- 状态四色标注: 🔴=赛季报销 / 🟡=存疑 / ✅=已复出 / ⚡=赛事期间新增
- 每条含: 球员、球队、位置、伤病详情、发生时间、状态、来源

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §二·2.2 模块清单 | 标注为「49人确认伤缺 + 赛事期间伤病追踪」 |
| §三·3.2 赛前分析 (模式1) | Step 3 强制读取——检查两队是否有新增伤缺 |
| §三·3.4 赛后分析 (模式2) | 赛后更新——将比赛日新增伤情记录到本章 |
| §七·6.2 状态组件 | StausBadge 设计来源于伤病状态四色标注 |
| §十·10.1 质量红线 | 「不得忽略伤病标记直接分析伤缺球员」 |
| §十二·12.1 运维检查清单 | 「是否有新增赛间伤病」 |

**配套Ref**: R01(teams.md 的伤病标记引用此文件详情)、R14(tournament-live.md 含赛事期间伤病)

---

### R04 — `2026-tournament-live.md` (赛事实时数据)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-tournament-live.md` |
| **规模** | 大文件（40场赛果详情 + 积分 + 红黄牌 + 里程碑 + 伤病） |
| **更新频率** | 每日（每场比赛后同步） |

**数据结构**:
- 逐场赛果详情: 比分、进球者/助攻、红黄牌、VAR事件、观众人数、里程碑
- 12组小组积分表（A-H组R2完成）
- 赛事期间伤病追踪（与 R03 同步但侧重比赛日新增）
- 红黄牌统计（8张红牌详情）
- 赛事里程碑（球队首胜/帽子戏法/纪录等）

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.3 实时追踪 (模式3) | 实时比分的本地基线，WebSearch 补充 |
| §三·3.4 赛后分析 (模式2) | 赛果数据的主文件——所有赛后报告的数据来源 |
| §三·3.7 小组积分追踪 (模式5) | 积分表数据源，出线条件计算基础 |
| §五·5.1 数据金字塔 | L1 引用层——赛事实时数据 |
| §九·9.3 娱乐模拟声明 | 红黄牌生成器的「真实赛事数据」来源 |
| §十二·12.1 每日运维 | 每日必更新文件，与官方交叉验证 |

**配套脚本**: `calibration_analysis.py` — 赛果数据作为校准分析的ground truth

**配套Ref**: R01(teams.md)、R03(injuries.md)、R06(complete-guide.md)

---

### R05 — `2026-new-rules.md` (9项新规则)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-new-rules.md` |
| **规模** | 小文件（9条规则 + 战术影响分析） |

**数据结构**: 9项新规则逐条详解，含规则原文、战术影响、实际案例

**9项规则**: 10秒换人离场 / 5秒发球限时 / 队长专属沟通权 / 医疗1分钟离场 / VAR扩展(第二黄+角球) / GK 8秒持球 / 脑震荡额外换人 / SAOT半自动越位 / 冷却暂停

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.2 赛前分析 (模式1) | Step 3 强制读取 + 输出模板「2026新规则影响评估」结构化表格 |
| §三·3.4 赛后分析 (模式2) | 「新规则相关判罚回顾」段落 |
| §三·3.10 规则查询 (模式8) | 作为 `complete-guide.md` 的规则补充层 |

**配套Ref**: R06(complete-guide.md §四 含红黄牌停赛/Fair Play规则)

---

### R06 — `2026-complete-guide.md` (完整比赛指南)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-complete-guide.md` |
| **规模** | 大文件（~800行，7个核心章节） |
| **数据来源** | FIFA.com 官方 × worldcuplocaltime.com × soccergraph.com 交叉验证 |
| **编译时间** | 2026-06-19 |

**七大章节**:
1. **赛事概览**: 48队/12组/104场/16场馆/决赛信息
2. **12个小组完整分组**: 按种子排列
3. **完整赛程（104场）**: 含时区换算 + 北京时间 + 场次编号
4. **小组排名 Tie-Breaker**: 7步递推规则（积分→净胜球→进球→相互战绩→Fair Play→FIFA排名→抽签）+ 公平竞赛分计算 + 红黄牌处理
5. **淘汰赛规则**: R32对阵结构 + 半区分配(SF1/SF2) + 红黄牌清零(QF后)
6. **最佳第三名晋级规则**: 495种组合的4×4×4×4×4×3筛选机制 + 晋级概率速查
7. **各排名→路径速查表**: A-L组 第1/2/3名所有可能路径

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §一·1.1 产品概述 | 赛事概览（48队/104场/决赛） |
| §三·3.10 规则查询 (模式8) | **首要数据源**——Tie-Breaker、第三名晋级、对阵结构、半区分配 |
| §三·3.4 路径/概率分析 (模式4) | 各排名→路径速查表（§七）+ 淘汰赛对阵（§五） |
| §三·3.3 实时追踪 (模式3) | 完整赛程表 + 时区换算 |
| §五·5.2 数据架构 | §5.2 标注为「FIFA官方交叉验证的第一权威源」 |

**SKILL.md路由**: 
- 询问"出线规则/同分/Tie-Breaker" → 直接路由到 `complete-guide.md §四`
- 询问"淘汰赛对阵/R32/半区" → 路由到 `complete-guide.md §五`
- 询问"第三名怎么晋级/12进8" → 路由到 `complete-guide.md §四.3-四.4`
- 询问"X组第1打谁" → 路由到 `complete-guide.md §七`

**配套脚本**: `path_analyzer.py` — 对阵结构 + ELO数据 → 路径质量评估

**配套Ref**: R02(赛程)、R05(新规则)、R07(对阵树)、R08(路径策略)

---

### R07 — `2026-knockout-bracket.md` (淘汰赛对阵树)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-knockout-bracket.md` |
| **规模** | 中等文件（R32→Final 全对阵树 + 小组位置映射） |

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.4 路径/概率分析 (模式4) | 对阵结构数据源 → 计算相遇概率的路径映射基础 |
| §七·6.4 组件库 → KnockoutBracket | 淘汰赛对阵树的视觉组件设计参考 |
| §二·2.2 模块清单 | 标注为「淘汰赛全路径对阵树+小组映射表」 |

**配套脚本**: `path_analyzer.py` — 读取对阵结构，分配 `PathInfo.r32_match/r16_label/qf_label/sf_half`

**配套Ref**: R06(complete-guide.md §五 淘汰赛规则)、R08(路径策略分析)

---

### R08 — `2026-knockout-path-strategy.md` (路径策略分析)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-knockout-path-strategy.md` |
| **规模** | 中等文件（半区结构 + 路径质量A/B/C/D评级 + 策略动机时间线） |

**核心内容**:
- SF1 半区: 西班牙(2172)、英格兰(2042)、荷兰(1959)、德国(1910)
- SF2 半区: 法国(2062)、阿根廷(2113)、哥伦比亚(1998)、巴西(1978)、葡萄牙(1976)
- 各组排名→路径质量评级 (A/B/C/D)
- 策略动机评估: 当前轮次 × 路径质量差异 × 动机时间线
- 第三轮风险预警

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.6 路径策略分析 (模式4扩展) | **直接内容来源**——半区对比/路径评级/动机风险 |
| §七·6.4 组件库 → KnockoutBracket | 对阵树组件的淘汰赛路径连线设计参考 |
| §十一·11.3 技术债务 TD-3 | 「蒙特卡洛模拟次数固定，未按比赛重要性调整」关联此策略文件 |

**配套脚本**: `path_analyzer.py` — 策略理论 → 可执行代码（PathQuality + 评级算法）

**配套Ref**: R07(对阵结构)、R06(complete-guide.md §五)

---

### R09 — `2026-prediction-methodology.md` (预测方法论)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-prediction-methodology.md` |
| **规模** | 大文件（4层8源架构 + 权重公式 + 偏差修正 + 文献引用） |

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §四·4.1 预测引擎体系 | **直接理论来源**——4层8源架构设计、融合公式推导 |
| §四·4.2 五项数学升级 | 每项升级的数学原理和文献引用 |
| §四·4.3 动态权重系统 | 权重调整公式、层级结构性加成(TierBonus)、覆盖降级策略 |
| §十三·B 参考文献 | 文献列表来自此处 |

**配套脚本**: `prediction_engine.py` — 理论 → 代码实现的完整映射

**配套Ref**: R11(ELO数据库)、R12(赔率数据库)、R13(场馆环境)

---

### R10 — `2026-prediction-extension-analysis.md` (多维扩展分析报告)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-prediction-extension-analysis.md` |
| **规模** | 大文件（44KB，深入的多维因素影响分析） |

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §四·4.3 动态权重 | 权重优化的理论基础和历史偏差分析 |
| §十一·11.3 技术债务 | 为 TD-1(ELO静态化)、TD-2(赔率覆盖不足) 提供诊断依据 |

**配套脚本**: `calibration_analysis.py` — 分析结论可用于校准参数调整

---

### R11 — `2026-teams-elo.json` (48队ELO数据库)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-teams-elo.json` |
| **格式** | JSON |
| **规模** | 大文件（48队完整ELO数据） |

**数据结构**: 每队含 `elo_rating` / `elo_3m_ago` / `win_streak` / `loss_streak` 等字段

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §四·4.1 引擎架构 L2:ELO-xG (6.5%) | ELO基线数据来源——`/500`标度 + 贝叶斯收缩的前置输入 |
| §五·5.2 数据资产文件 | 标注为「48队完整ELO数据库」 |
| §十一·11.3 技术债务 TD-1 | 「ELO数据库静态化」问题——暂无赛事期间实时更新机制 |

**配用脚本**: `prediction_engine.py` — `TeamProfile.elo_rating` 从 .json 加载
```python
# prediction_engine.py §StatisticalPrediction
elo_diff = (home_profile.elo_rating - away_profile.elo_rating) / 500  # v6.0 B标度校准
```

**配套Ref**: R09(方法论)、R08(路径策略中的ELO对比)

---

### R12 — `2026-live-odds.json` (实时赔率数据库)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/2026-live-odds.json` |
| **格式** | JSON |
| **规模** | 大文件（30+场次赔率数据） |

**数据结构**: 每场含 Pinnacle/Bet365/William Hill 三家赔率（1×2）

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §四·4.1 引擎架构 L1:博彩源 (~46%) | Pinnacle(18.9%) + Bet365(15.7%) + WillHill(12.6%) 的原始数据 |
| §五·5.2 数据资产文件 | 标注为「30+场次实时赔率」 |
| §十一·11.3 技术债务 TD-2 | 「赔率覆盖不足」——小组赛仅30+场次有数据，多数比赛缺失 |

**配用脚本**: `prediction_engine.py` — `OddsData` 数据类 + `_shin_debias()` 精确去水 + `_proportional_normalize()` 比例归一化
```python
# prediction_engine.py §Shin 去水法
odds_1x2 = self._load_odds(match_id)  # 从 R12 加载
implied_probs = self._shin_debias(odds_1x2)  # 二分法收敛到 1e-10
```

**配套Ref**: R09(方法论§L1博彩源)

---

### R13 — `venue-environment.csv` (16场馆环境数据)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/venue-environment.csv` |
| **格式** | CSV |
| **规模** | 小文件（16行 × 多列） |

**数据结构**: 每场馆含 `altitude` / `avg_temp_june` / `avg_humidity` / `wind_speed` / `grass_type` / `is_indoor`

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §四·4.1 多维因素注入层 | MatchContext 的环境/场地维度的数据来源 |
| §五·5.2 数据资产文件 | 标注为「16场馆: 海拔/温度/湿度/风速/草皮/室内」 |
| §三·3.9 条件场景分析 (模式7) | 「如果比赛在阿兹台克(海拔2250m)」→ 读取 `venue-environment.csv` |

**配套脚本**: `prediction_engine.py` — `get_venue_context()` 方法
```python
# prediction_engine.py §场馆上下文
ctx = get_venue_context("Estadio Azteca")  # 海拔: 2250m, 室内: False
match_context.altitude = ctx.altitude
```

**配套Ref**: R02(赛程表中标注每场比赛的场馆)

---

### R14 — `analysis-templates.md` (分析报告模板)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/analysis-templates.md` |
| **规模** | 中等文件（6类模板 + 示例片段 + 输出粒度表） |

**6类模板**: 赛前分析 / 赛后分析 / 实时追踪 / 路径概率 / 积分追踪 / 加权预测

**每类模板含**: 完整 Markdown 结构 + 高质量示例片段（作为 AI 输出深度的校准参考）

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.2 赛前分析 (模式1) | 输出结构严格遵循赛前模板（含§2026新规则影响评估表格） |
| §三·3.4 赛后分析 (模式2) | 输出结构遵循赛后模板 |
| §三·3.6 路径策略 (模式4扩展) | 输出结构遵循路径分析模板 |
| §三·3.7 积分追踪 (模式5) | 输出结构遵循积分模板 |
| §三·3.8 加权预测 (模式6) | 输出结构遵循预测模板 |
| §五·5.3 输出粒度表 | 各模式篇幅/表格/章节约束 |
| §十·10.4 每份报告必须包含 | 基于模板中的输出质量要求 |

**配套Ref**: R15(workflow-details.md 的每一步都指向 templates 的对应模板)

---

### R15 — `workflow-details.md` (分析模式执行步骤)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/workflow-details.md` |
| **规模** | 大文件（8种模式的分步执行指令） |
| **版本** | v6.0 |

**包含的7种模式**:
1. 模式一: 赛前分析 (6 Steps)
2. 模式二: 赛后分析 (6 Steps)
3. 模式三: 实时追踪 (5 Steps)
4. 模式四: 路径/概率分析 (7 Steps)
5. 模式四扩展: 路径策略分析 (5 Steps)
6. 模式五: 小组积分追踪 (5 Steps)
7. 模式六: 加权多源预测 (7 Steps)
8. 模式七: 条件场景分析 (5 Steps)

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.1-3.9 (模式1-7) | **直接执行指令来源**——每个 Step 定义了该模式的具体操作序列 |
| §二·2.2 模块清单 | 标注为「7种模式分步执行」 |
| §二·2.3 工作流路由 | SKILL.md 工作流路由图中「加载 workflow-details.md §模式N」 |

**SKILL.md调用方式**:
```
路由确定 → 加载 workflow-details.md §模式N
  └── Step 1: 数据新鲜度检查
  └── Step 2: 确定比赛信息 → 读取 schedule.md
  └── Step N: 联网搜索 + 模板渲染
```

**配套Ref**: R14(templates.md — 最终输出模板)、SKILL.md(路由分发中心)

---

### R16 — `wc-scenario-templates.md` (SCULPT视觉模板库)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/wc-scenario-templates.md` |
| **规模** | 中等文件（6大世界杯专属模板 + SCULPT要素预设） |
| **版本** | v7.0 新增 |

**6大模板**:
1. 球员生涯宇宙 — `isometric infographic, dark cosmic background, glowing data nodes`
2. 历史战绩地图 — `vintage atlas style, parchment texture, aged paper, compass rose`
3. 球队夺冠路径图 — `clean tournament bracket, ESPN broadcast graphics style`
4. 赛事信息海报 — `modern sports poster, dramatic contrast, dynamic motion blur`
5. 球员卡片 — `trading card design, holographic foil accents`
6. 数据仪表盘 — `dark dashboard UI, glowing neon data lines, minimalist German design`

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.11 数据可视化 (模式9) | **直接内容来源**——SCULPT模板定义+要素预设库 |
| §七·5.4 SCULPT视觉输出 | 6大模板的完整视觉参数——S/C/U/L/P/T 逐层定义 |
| §七·6.2 状态组件 → StatusBadge | 模板中使用的视觉元素在此定义 |

**SKILL.md 内置SCULPT引擎调用流程**:
```
用户触发数据可视化 → 匹配模板 → SCULPT诊断 → 输出中文规划图 → 用户确认 → 英文提示词
```

**配套Ref**: R15(workflow-details.md)、SKILL.md(§内置视觉生成引擎)

---

### R17 — `wc-fun-content.md` (趣味内容库)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/wc-fun-content.md` |
| **规模** | 中等文件（4套测试题库 + AI解说模板 + 整活素材库） |
| **版本** | v7.0 新增 |

**内容分类**:
- 4套趣味测试: 球迷类型(→"战术分析师"/"氛围组达人"等6型)、本命球队匹配器(基于偏好映射)、足球人格测试(心理维度)、世界杯知识问答(难中易三级)
- AI解说模板: 赛后娱乐解说词结构
- 整活素材库: 裁判判罚场景、红黄牌生成器数据提取规则

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §三·3.11 趣味测试 (模式11) | **题库来源**——4套测试的内容定义 |
| §三·3.11 玩梗整活 (模式12) | **素材来源**——解说模板+裁判场景+红黄牌规则 |
| §八·8.2 Widget分类 | 轻量测试 → show_widget 内联HTML（交互问卷） |
| §九·9.3 娱乐模拟声明 | 所有娱乐输出的声明来源于此 |

**SKILL.md 趣味测试路由**:
```
提到"测试/哪种/本命/人格/匹配/问答" → 加载 wc-fun-content.md
  └── 匹配题库 → show_widget内联HTML交互问卷
```

**配套Ref**: R15(workflow-details.md)、SKILL.md(§趣味测试+玩梗整活)

---

### R18 — `changelog.md` (版本历史)

| 属性 | 详情 |
|------|------|
| **完整路径** | `references/changelog.md` |
| **规模** | 小文件（v3.0 → v7.0 完整版本历史） |

**PRD映射**:
| PRD章节 | 映射关系 |
|----------|----------|
| §十一·11.1 已完成里程碑 | **时间线来源**——各版本日期和关键交付 |
| §十三·C 文档版本历史 | PRD自身的版本追溯格式参考 |
| §十二·12.3 版本升级规范 | 「变更后同步更新 changelog.md」 |

---

## 第二部分：Scripts → PRD 映射

### 对照总表

| Scr # | 文件名 | 行数 | 版本 | 对应 PRD 章节 | 配套 Refs |
|:-----:|--------|:---:|:---:|--------------|:---------:|
| S01 | `prediction_engine.py` | 2412 | v6.0 | §四·4.1-4.3 (预测引擎体系全3节) + §六·6.2 (技术栈) | R09,R11,R12,R13 |
| S02 | `weight_optimizer.py` | 513 | v4.0 | §四·4.3 (动态权重系统) + §十·10.3 (持续校准) | R12 |
| S03 | `calibration_analysis.py` | 419 | v1.0 | §四·4.4 (校准追踪) + §十·10.3 (持续校准) | R04,R09,R10 |
| S04 | `path_analyzer.py` | 557 | v1.0 | §三·3.4-3.6 (路径/概率/策略) + §六·6.2 | R06,R07,R08,R11 |
| S05 | `test_engine.py` | ~300 | v1.0 | §六·6.2 (测试体系) + §十·10.2 (29项测试) | S01 |

---

### S01 — `prediction_engine.py` (核心预测引擎 v6.0)

| 属性 | 详情 |
|------|------|
| **完整路径** | `scripts/prediction_engine.py` |
| **规模** | 2412行 — 项目最大的代码文件 |
| **版本** | v6.0 (含全部5项数学升级) |

**完整类/函数清单**:

| 类别 | 名称 | 行 | PRD映射 |
|------|------|:--:|----------|
| **数据模型** | `TeamProfile` | ~43 | §四·4.1 L2:ELO-xG函数输入 |
| | `MatchContext` | ~70 | §四·4.1 多维因素注入层 |
| | `OddsData` | — | §四·4.1 L1:博彩源 |
| | `SourceWeight` | — | §四·4.3 动态权重 |
| | `WeightMatrix` | — | §四·4.3 权重矩阵 |
| **校准器** | `DrawCalibrator` | — | §四·4.2 §4.2 (贝叶斯先验) |
| | `DrawCalibrator.beta_prior` | — | §四·4.2 A: Beta(34,78), 后验平局率30.4% |
| | `IsotonicCalibrator` | — | §四·4.2 C: PAVA保序回归 |
| **统计预测** | `StatisticalPrediction` | — | §四·4.1 L2:ELO-xG |
| | `StatisticalPrediction._dixon_coles_tau()` | — | §四·4.2 A: τ修正 ρ=-0.13 |
| | `StatisticalPrediction._elo_to_prob()` | — | §四·4.2 B: /500标度+贝叶斯收缩 |
| **主引擎** | `PredictionEngine` | — | §四·4.1 主引擎 |
| | `PredictionEngine.predict()` | — | §四·4.1 主预测接口 |
| | `PredictionEngine._shin_debias()` | — | §四·4.2 D: 二分法1e-10精确去水 |
| | `PredictionEngine._monte_carlo_simulation()` | — | §四·4.2 E: 幂律λ=2.5×p^0.85 |
| | `PredictionEngine._proportional_normalize()` | — | §四·4.1 赔率去水·比例归一化 |
| | `PredictionEngine._compute_isotonic_calibration()` | — | §四·4.2 C: Isotonic校准 |
| **工具函数** | `compute_host_boost()` | — | §四·4.1 东道主三级梯度(Tier1/2/3) |
| | `classify_motivation()` | — | §三·3.9 条件场景(动机维度) |
| | `get_venue_context()` | — | §四·4.1 场馆环境查询(读取venue-environment.csv) |
| | `create_default_weight_matrix()` | — | §四·4.3 默认8源权重 (和=1.0) |
| | `quick_predict()` | — | §四·4.1 快速预测CLI接口 |

**v6.0 升级标记（代码中）**:
```python
# A. Dixon-Coles tau — §_dixon_coles_tau() 方法
# B. ELO标度 /400→/500 — /500 除法
# C. Isotonic校准 — IsotonicCalibrator 类
# D. Shin去水 — 二分法替代固定步长
# E. 幂律lambda — 2.5×p^0.85 映射
```

**配套Ref**: R09(方法论)、R11(ELO)、R12(赔率)、R13(场馆)

**CLI调用示例**:
```bash
python prediction_engine.py "法国" "挪威" --odds 1.45,4.50,7.00
python prediction_engine.py "阿根廷" "阿尔及利亚"  # 无赔率 → 仅统计模型
```

**测试覆盖**: `test_engine.py` → 29项测试，100%通过率
- `TestHostBoost` (4项) — 东道主三级梯度
- `TestWeightMatrix` (5项) — 权重和=1.0 / 边界检查
- `TestOddsProcessing` (5项) — Shin去水 / 比例归一化
- `TestMonteCarlo` (5项) — 10k采样一致性
- `TestEdgeCases` (5项) — 零概率/NaN/边界
- `TestStatisticalPrediction` (5项) — Dixon-Coles / ELO校准

---

### S02 — `weight_optimizer.py` (动态权重优化器 v4.0)

| 属性 | 详情 |
|------|------|
| **完整路径** | `scripts/weight_optimizer.py` |
| **规模** | 513行 |
| **版本** | v4.0 |

**核心类/函数**:

| 类/函数 | 行 ~ | PRD映射 |
|---------|:---:|----------|
| `PredictionRecord` (数据类) | ~32 | §四·4.4 校准追踪——每场预测记录 |
| `SourcePerformance` (数据类) | ~47 | §四·4.3 W_i(t+1) 公式的分母数据 |
| `WeightOptimizer` (主类) | — | §四·4.3 动态权重系统主逻辑 |
| `WeightOptimizer.update_weights()` | — | §四·4.3 核心公式: `W_new = W_base × (1-α×|Bias|)` |
| `WeightOptimizer.time_decay()` | — | §四·4.3 γ=0.85 时间衰减 |
| `WeightOptimizer.outlier_detection()` | — | §四·4.3 离群检测(5项功能之一) |
| `WeightOptimizer.tier_bonus()` | — | §四·4.3 层级结构性加成 |
| `WeightOptimizer.consensus_protection()` | — | §四·4.3 L1权重>70%→自动降至30% |

**关键参数**:
```python
GAMMA = 0.85       # §4.3: 时间衰减因子
ALPHA = 0.3        # §4.3: 偏差惩罚
MIN_WEIGHT = 0.02  # §4.3: 最小权重
MAX_WEIGHT = 0.50  # §4.3: 最大权重
CONSENSUS_THRESHOLD = 0.70  # §4.3: 共识保护阈值
```

**配套Ref**: R12(赔率数据，用于Brier计算)

**PRD引用**: §四·4.3 动态权重系统、§十·10.3 持续校准机制、§十二·12.1 每日运维

---

### S03 — `calibration_analysis.py` (赛后校准分析 v1.0)

| 属性 | 详情 |
|------|------|
| **完整路径** | `scripts/calibration_analysis.py` |
| **规模** | 419行 |
| **版本** | v1.0 |
| **硬编码** | 12场完赛数据（MATCHES 列表） |

**核心输出** (5项):
1. 逐场 Brier Score 分析 — §四·4.4 校准追踪表
2. 各数据源偏差度量 — §四·4.4 ELO-xG RMSE=0.629, Poisson RMSE=0.616
3. 贝叶斯平局校准更新 — §四·4.2 DrawCalibrator Beta(34,78)
4. 权重调整建议 — §四·4.3 赛后自动调权
5. 系统性问题诊断 — §十·10.3 持续校准机制

**PRD映射**:
| PRD章节 | 代码行 |
|----------|--------|
| §四·4.4 校准追踪 | `MATCHES` 列表 → 逐场Brier计算 |
| §十·10.3 持续校准 | `run_calibration()` → 自动更新 `.workbuddy/calibration_analysis.json` |

**配套Ref**: R04(tournament-live.md 赛果ground truth)、R09(方法论)、R10(扩展分析)

---

### S04 — `path_analyzer.py` (路径策略分析器 v1.0)

| 属性 | 详情 |
|------|------|
| **完整路径** | `scripts/path_analyzer.py` |
| **规模** | 557行 |
| **版本** | v1.0 |

**核心类/函数**:

| 类/函数 | PRD映射 |
|---------|----------|
| `PathInfo` (数据类) | §三·3.4 路径/概率——含 group/rank/r32_match/r16/qf/sf_half |
| `PathQuality` (数据类) | §三·3.6 路径策略——A/B/C/D 评级 + 理由 |
| `HalfStrength` (数据类) | §三·3.6 半区对比——SF1/SF2 ELO总和 |
| `StrategyAnalysis` (数据类) | §三·3.6 策略动机——风险/机会/建议 |
| `PathStrategyAnalyzer` (主类) | 路径质量评估 + 策略引擎 |
| `PathStrategyAnalyzer.evaluate_paths()` | §三·3.4 全部路径遍历评估 |
| `PathStrategyAnalyzer.compare_halves()` | §三·3.6 SF1 vs SF2 半区对比 |
| `PathStrategyAnalyzer.detect_strategy()` | §三·3.6 动机检测——控分/避开强队 |

**配套Ref**: R06(complete-guide.md §五/§七 对阵结构)、R07(knockout-bracket.md)、R08(path-strategy.md)、R11(ELO数据库)

---

### S05 — `test_engine.py` (核心API单元测试)

| 属性 | 详情 |
|------|------|
| **完整路径** | `scripts/test_engine.py` |
| **规模** | ~300行，29项测试，100%通过 |

**测试类与覆盖**:

| 测试类 | 测试数 | 覆盖的 PRD 章节 | 覆盖的 S01 函数 |
|--------|:-----:|----------------|----------------|
| `TestHostBoost` | 4 | §四·4.1 东道主三级梯度 | `compute_host_boost()` |
| `TestWeightMatrix` | 5 | §四·4.3 权重约束(和=1.0) | `create_default_weight_matrix()` |
| `TestOddsProcessing` | 5 | §四·4.2 D: Shin去水 | `_shin_debias()` |
| `TestMonteCarlo` | 5 | §四·4.2 E: 幂律lambda | `_monte_carlo_simulation()` |
| `TestEdgeCases` | 5 | §十·10.2 边界测试 | `predict()` 异常输入 |
| `TestStatisticalPrediction` | 5 | §四·4.2 A+B: Dixon-Coles + ELO校准 | `StatisticalPrediction` |

**PRD映射**: §六·6.2 技术栈(测试行)、§十·10.2 测试体系(完整测试清单)

**配套脚本**: S01(prediction_engine.py 的全部公开 API)

---

## 第三部分：SKILL.md 调度中心 → PRD 映射

`SKILL.md` (v7.0, ~540行) 是系统的**中枢调度中心**，不直接包含数据或计算逻辑，而是：

1. **触发范围与限制** (§触发范围与限制) → PRD §一·1.4 产品边界
2. **14种分析模式定义** (§核心能力) → PRD §三·3.1-3.11 核心功能详述
3. **模式冲突优先级裁决** (§模式冲突优先级) → PRD §二·2.1 路由决策层
4. **工作流路由图** (§工作流路由) → PRD §二·2.1 路由决策层
5. **内置SCULPT引擎** (§内置视觉生成引擎) → PRD §七·5.4 SCULPT视觉输出
6. **数据新鲜度检查** (§数据新鲜度检查) → PRD §十二·12.1 每日运维
7. **搜索策略** (§搜索策略) → PRD §五·5.2 搜索规范
8. **容错与降级** (§容错与降级策略) → PRD §五·5.3 降级优先级
9. **输出质量标准** (§输出质量标准) → PRD §十·10.1 质量红线
10. **安全策略** (§安全性) → PRD §九·安全与合规体系
11. **23条核心原则** (§核心原则) → PRD 全部13章

### SKILL.md 路由分发线与 References 的精确对应

```
用户请求
  │
  ├── "积分榜/排名/出线" → [模式5] → workflow-details.md §模式五
  │                                          → complete-guide.md §四
  │                                          → tournament-live.md (积分数据)
  │
  ├── "赛前/前瞻" → [模式1] → workflow-details.md §模式一
  │                         → teams.md + injuries.md + new-rules.md
  │                         → schedule.md (比赛信息)
  │
  ├── "预测/胜率" → [预测引擎] → workflow-details.md §模式六
  │                           → prediction_engine.py (Python计算)
  │                           → teams-elo.json + live-odds.json
  │                           → prediction-methodology.md
  │
  ├── "相遇概率/淘汰赛路径" → [模式4] → workflow-details.md §模式四
  │                                   → path_analyzer.py
  │                                   → knockout-bracket.md + path-strategy.md
  │                                   → complete-guide.md §五/§七
  │
  ├── "最优路径/半区/控分" → [模式4扩展] → workflow-details.md §模式四扩展
  │                                      → path_analyzer.py
  │                                      → knockout-path-strategy.md
  │
  ├── "出线规则/Tie-Breaker" → [模式8] → complete-guide.md §四
  │
  ├── "淘汰赛对阵/R32/半区" → [模式8] → complete-guide.md §五
  │
  ├── "海报/可视化/数据图" → [模式9] → 内置SCULPT引擎
  │                                  → wc-scenario-templates.md
  │
  ├── "测试/本命/人格" → [模式11] → wc-fun-content.md
  │                               → show_widget 内联HTML
  │
  ├── "解说/裁判/整活" → [模式12] → wc-fun-content.md
  │                               → 娱乐模拟声明
  │
  └── "球员资料/提醒" → [模式13] → teams.md + 联网搜索
```

---

## 第四部分：完整资产清单

### 4.1 文件树（含规模标注）

```
world-cup-2026-tracker/
│
├── SKILL.md                          [540行] 中枢调度中心 (v7.0)
├── _user_meta.json                   [20行]  技能元数据
│
├── references/                       ~200KB  18份数据引用文件
│   ├── 2026-teams.md                 [大]    48强球队资料库 (v2.0)
│   ├── 2026-schedule.md              [中]    104场完整赛程
│   ├── 2026-injuries.md              [中]    51人伤缺追踪
│   ├── 2026-tournament-live.md       [大]    40场赛果+积分+红黄牌
│   ├── 2026-new-rules.md             [小]    9项新规则详解
│   ├── 2026-complete-guide.md        [大]    全面比赛指南 (~800行, 7章)
│   ├── 2026-knockout-bracket.md      [中]    淘汰赛对阵树
│   ├── 2026-knockout-path-strategy.md[中]    路径策略分析
│   ├── 2026-prediction-methodology.md[大]    预测方法论
│   ├── 2026-prediction-extension-analysis.md [大] 44KB多维扩展分析
│   ├── 2026-teams-elo.json           [大]    48队ELO数据库
│   ├── 2026-live-odds.json           [大]    30+场次实时赔率
│   ├── venue-environment.csv         [小]    16场馆环境数据
│   ├── analysis-templates.md         [中]    6类分析输出模板
│   ├── workflow-details.md           [大]    7种模式分步执行指令
│   ├── wc-scenario-templates.md      [中]    SCULPT 6大视觉模板 (v7.0)
│   ├── wc-fun-content.md             [中]    趣味测试题库+解说模板 (v7.0)
│   └── changelog.md                  [小]    完整版本历史
│
├── scripts/                          ~4000行 5份Python计算引擎
│   ├── prediction_engine.py          [2412行] 核心预测引擎 (v6.0)
│   ├── weight_optimizer.py           [513行]  动态权重优化器 (v4.0)
│   ├── calibration_analysis.py       [419行]  赛后校准分析 (v1.0)
│   ├── path_analyzer.py              [557行]  路径策略分析器 (v1.0)
│   └── test_engine.py                [~300行] 核心API单元测试 (29项)
│
├── docs/                             (v7.0新建) 开发文档
│   ├── PRD-world-cup-2026-tracker-v7.0.md  [~580行] 完整PRD
│   ├── DESIGN-SYSTEM.md                    [~680行] 前端设计系统
│   └── CROSS-REFERENCE.md                  [本文档] 资产→PRD交叉对照
│
├── outputs/                           HTML产物
│   └── *.html                        预测汇总/数据看板
│
└── .workbuddy/                        运行时状态
    ├── memory/                        项目记忆(按日)
    ├── prediction_state.json          预测状态持久化
    └── calibration_analysis.json      校准分析输出
```

### 4.2 数据流全景图（Refs → Scripts → PRD 三层关联）

```
┌─────────────────────────────────────────────────────────────────────┐
│                          PRD 13章                                   │
│  §一 产品概述  §二 系统架构  §三 14种模式  §四 预测引擎             │
│  §五 数据架构  §六 技术架构  §七 前端设计  §八 交互Widget           │
│  §九 安全合规  §十 质量保障  §十一 路线图   §十二 运维  §十三 附录  │
└──────┬───────────────────────────────────┬──────────────────────────┘
       │                                   │
       ▼                                   ▼
┌──────────────────┐              ┌──────────────────┐
│  References (18) │──────────────│  Scripts (5)     │
│                  │  数据供给     │                  │
│  R01 teams.md    │─────┐        │  S01 prediction_ │
│  R02 schedule.md │     │        │      engine.py   │
│  R03 injuries.md │     │        │      (2412行)    │
│  R04 tournament  │     │        │  S02 weight_     │
│     -live.md     │     │        │      optimizer.py│
│  R05 new-rules   │     ├───────→│  S03 calibration │
│  R06 complete    │     │        │      _analysis.py│
│     -guide.md    │     │        │  S04 path_       │
│  R07 knockout    │     │        │      analyzer.py │
│     -bracket.md  │     │        │  S05 test_       │
│  R08 path-       │     │        │      engine.py   │
│     strategy.md  │     │        └────────┬─────────┘
│  R09 methodology │     │                 │ 计算输出
│  R10 extension   │     │                 ▼
│  R11 elo.json    │     │        ┌──────────────────┐
│  R12 odds.json   │     │        │  .workbuddy/     │
│  R13 venue.csv   │     │        │  prediction_     │
│  R14 templates   │     │        │  state.json      │
│  R15 workflow    │─────┘        │  calibration_    │
│  R16 wc-scenario │              │  analysis.json   │
│  R17 wc-fun      │              └──────────────────┘
│  R18 changelog   │
└──────────────────┘
```

### 4.3 资产统计

| 维度 | 数值 |
|------|:---:|
| References 总数 | 18份 |
| References 格式分布 | 15 MD + 2 JSON + 1 CSV |
| References 总规模 | ~200KB |
| Scripts 总数 | 5份 |
| Scripts 总行数 | ~4200行 |
| Scripts 测试覆盖 | 29项, 100%通过 |
| 最大单文件 | prediction_engine.py (2412行) |
| 最大引用文件 | 2026-complete-guide.md (~800行) |
| 功能模式 | 14种 (9基础 + 5新增v7.0) |
| 数学升级 | 5项 (v6.0) |
| 核心原则 | 23条 (SKILL.md) |
| PRD覆盖章节 | 13章 |
| 设计系统覆盖 | 13章 |

---

> **配套文档**:
> - `PRD-world-cup-2026-tracker-v7.0.md` — 完整产品需求文档 (13章)
> - `DESIGN-SYSTEM.md` — 前端设计系统完整规范 (13章)
> - `SKILL.md` — 技能运行时主指令 (v7.0)
>
> *本文档建立了「需求→数据→代码」三位一体的完整追溯链，PRD 中任意章节均可追溯到其依赖的 Refs 和 Scripts。*
