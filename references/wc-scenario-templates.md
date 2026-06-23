# 世界杯专属视觉模板库 (WC Visual Scenario Templates) v1.0

> **用途**: 内置SCULPT视觉生成引擎的6大世界杯专属模板 + 要素预设库
> **搭配**: 使用时配合 `2026-tournament-live.md` 和 `2026-teams.md` 获取真实数据
> **⚠️ 数据保真**: 所有具体数据（比分/进球者/年份/积分）必须从references提取，严禁编造

---

## 模板1：球员生涯数据宇宙 (Player Career Data Universe)

**触发词**: "数据宇宙"、"生涯数据图"、"球员数据可视化"、"XX的足球宇宙"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 球员3/4身像居中，周围环绕数据节点（进球数、助攻数、出场数、冠军数等）|
| **C** | `isometric bird's eye view, centered hero composition, data nodes orbiting around the central figure in geodesic pattern` |
| **U** | `isometric 3D infographic scene, dark cosmic background with subtle nebulae, glowing holographic data nodes, sci-fi sports analytics style` |
| **L** | `dramatic volumetric lighting from below, neon cyan and gold accent rim lights on data nodes, dark background with subtle atmospheric glow, 1:4 contrast ratio` |
| **P** | 球员姓名 + 国籍 + 关键数据标签（数字必须从references提取）→ `render text verbatim` |
| **T** | `PBR metallic data panels with roughness 0.3, holographic glass floating elements, carbon fiber base platform texture` |

**数据填充示例**（以Messi为例，数据必须从实际比赛结果更新）:
- 世界杯出场: X场 | 世界杯进球: X球 | 助攻: X | 国家队总进球: X | 参赛届数: 6

---

## 模板2：历史战绩地图 (Historical Record World Map)

**触发词**: "世界杯历史地图"、"夺冠地图"、"XX队世界杯历史"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 世界地图为主体，夺冠国家以金色标记标注，每届冠军旗帜+年份标签 |
| **C** | `top-down world map view, vintage cartographic projection, Atlantic-centered, championship nations highlighted with radiating markers` |
| **U** | `vintage atlas style, aged parchment texture with burned edges, hand-drawn map aesthetic, compass rose in corner, antique navigation chart` |
| **L** | `warm sepia ambient light, soft vignette on edges, subtle gold foil reflection on championship markers, 2700K color temperature` |
| **P** | 冠军国家名 + 夺冠年份 → `render text verbatim` |

**数据来源**: 世界杯历届冠军（从1930到2022）→ WebSearch或references核实

---

## 模板3：球队夺冠路径图 (Tournament Bracket Path)

**触发词**: "夺冠路径"、"bracket图"、"淘汰赛路径"、"对阵图"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 32格淘汰赛对阵树，当前球队/预测球队以高亮色标注，每一轮对应不同视觉权重 |
| **C** | `horizontal tournament bracket layout, 32-team tree expanding to champion, progressive line weights from R32 to Final, team color coded branches` |
| **U** | `ESPN broadcast graphics style, clean modern sports bracket, dark background with team color accents, dynamic energy lines` |
| **L** | `dramatic spotlight on champion position at center-right, progressive dimming toward early rounds, cool blue ambient base with warm gold champion glow` |
| **P** | 队名 + 轮次标签 + 比分预测 → `render text verbatim` |

**数据来源**: `2026-knockout-bracket.md` 对阵结构 + `prediction_engine.py` 预测结果

---

## 模板4：赛事信息海报 (Match/Event Poster)

**触发词**: "世界杯海报"、"赛事预告"、"比赛海报"、"XX vs XX海报"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 两队核心球员（1-2人/队）左右对峙或一前一后，中间为比赛信息 |
| **C** | `dynamic diagonal composition, two players in action poses facing off, cinematic Dutch angle, dramatic negative space for match info` |
| **U** | `modern sports poster design, high contrast, dynamic motion blur on action elements, FIFA World Cup 2026 brand aesthetic adaptation` |
| **L** | `split lighting: team color 1 from left (3200K warm), team color 2 from right (5600K cool), dramatic rim light separation, theatrical smoke atmosphere` |
| **P** | 比赛日期/时间/场馆 + 球队名 → `render text verbatim` |
| **T** | `PBR metallic trophy element, matte poster paper texture with slight grain, liquid metal team logos` |

**数据来源**: `2026-schedule.md` 获取比赛时间/场馆

---

## 模板5：球员卡片 (Player Trading Card)

**触发词**: "球员卡"、"球星档案"、"球员卡片"、"XX的卡片"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 球员正面半身像（比赛球衣），上方国旗徽章，下方姓名+号码 |
| **C** | `front-facing trading card composition, centered portrait with clean border margins, 2.5:3.5 card ratio, balanced typography hierarchy` |
| **U** | `premium sports trading card design, holographic foil accents on border and team logo, clean modern typography, collectible card aesthetic` |
| **L** | `studio portrait lighting, soft key light from front at 45°, subtle fill from below, clean catchlight in eyes, no harsh shadows` |
| **P** | 球员名 + 球衣号码 + 位置 + 国籍 + 俱乐部 → `render text verbatim` |
| **T** | `PBR card stock with slight texture (roughness 0.6), holographic foil reflective accents (metallic 1.0), matte finish on portrait area` |

**数据来源**: `2026-teams.md` 获取球员信息

---

## 模板6：数据仪表盘 (Data Dashboard)

**触发词**: "数据看板"、"小组形势图"、"积分仪表盘"、"世界杯数据"

| SCULPT | 预设值 |
|--------|--------|
| **S** | 12宫格小组积分矩阵 + 淘汰赛路径预览，实时数据以动态进度条/圆环呈现 |
| **C** | `grid layout: 12 group panels in 4x3 matrix, knockout bracket preview on right side, data hierarchy from group stage → knockout` |
| **U** | `dark dashboard UI, sleek German minimalist design, glowing neon cyan and amber data lines, futuristic sports analytics control room` |
| **L** | `dark ambient room lighting, self-illuminated screens with cyan/amber glow, subtle blue backlight behind the display panels` |
| **P** | 组名 + 队名 + 积分/净胜球/进球 → `render text verbatim` |
| **T** | `PBR brushed aluminum dashboard frame, matte glass display panels, subtle carbon fiber background texture` |

**数据来源**: `2026-tournament-live.md` 实时积分榜

---

## SCULPT 要素预设库 (Preset Library)

### [U] 风格关键词库

| 类型 | 英文关键词 |
|------|-----------|
| 数据可视化 | `isometric infographic, dark sci-fi analytics, glowing holographic UI, cyberpunk data center` |
| 复古地图 | `vintage atlas, parchment texture, antique navigation, hand-drawn cartography, sepia toned` |
| 体育海报 | `modern sports poster, dramatic composition, ESPN broadcast graphics, dynamic action frozen` |
| 球员卡片 | `trading card design, holographic foil, collectible premium, clean typography` |
| 仪表盘 | `dark dashboard, minimalist German design, neon data lines, futuristic control room` |
| 摄影写实 | `photorealistic, shot on Canon R5 85mm f/1.2, shallow depth of field, natural skin texture` |

### [C] 构图关键词库

| 类型 | 英文关键词 |
|------|-----------|
| 鸟瞰 | `bird's eye view, top-down, isometric projection, 45-degree angled overhead` |
| 居中英雄 | `centered hero composition, symmetrical framing, negative space for text` |
| 对角冲突 | `diagonal composition, Dutch angle, dynamic imbalance, action freeze frame` |
| Bracket | `tournament bracket layout, progressive tree structure, horizontal bracket flow` |
| 网格 | `grid layout, 4x3 matrix, card-based design, modular panels` |

### [L] 光影关键词库

| 类型 | 英文关键词 |
|------|-----------|
| 体育场 | `stadium floodlights from above, dramatic god rays through stadium roof, pitch lighting` |
| 演播室 | `studio portrait lighting, 3-point light setup, softbox key at 45°, hair light separation` |
| 赛博 | `volumetric neon glow, cyan and amber split lighting, dark ambient with self-illuminated elements` |
| 复古 | `warm sepia ambient, golden hour window light, 2700K color temperature, soft vignette` |
| 戏剧 | `high contrast ratio 1:4, dramatic rim light, theatrical smoke atmosphere, single spotlight` |

### [T] 材质关键词库

| 类型 | 英文关键词 |
|------|-----------|
| 金属 | `PBR brushed metal roughness 0.3, polished gold reflective surface, anodized aluminum` |
| 玻璃 | `frosted glass with diffuse scattering, holographic transparent panels, matte glass display` |
| 纸张 | `matte card stock slight tooth texture, aged parchment with creases, glossy magazine cover` |
| 碳纤维 | `carbon fiber weave pattern subtle gloss, dark composite material` |
| 草地 | `natural grass micro-detail, individual blade visibility, morning dew specular highlights` |

---

## 英文提示词组装规范

### 黄金顺序 (Golden Order)
```
[环境/背景] → [主体] → [构图/视角] → [光影设计] → [色彩结构] → [材质/PBR] → [风格/流派] → [文字渲染] → [质量参数]
```

### 禁止项
- ❌ `masterpiece, ultra HD, best quality, high resolution, 8k` → 全部删除
- ❌ 中文描述（除P模块中 `""` 包裹的渲染文字外）
- ❌ 长篇连贯语法 → 使用逗号分隔的短标记
- ❌ 编造数据 → 所有数字必须来自references

### 必要项
- ✅ 写实类场景包含 `photorealistic`
- ✅ P模块文字用 `""` 包裹 + `render text verbatim`
- ✅ 密集文字场景末尾加 `quality: "high"`
