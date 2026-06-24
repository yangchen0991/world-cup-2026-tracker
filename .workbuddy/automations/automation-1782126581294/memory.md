# 世界杯每日赛前预测 — 自动化执行记录

## 2026-06-23 执行摘要
- **时间**: 2026-06-23 15:08 GMT+8
- **目标日期**: 6/23 (K/L组第二轮, 4场比赛)
- **预测引擎**: v6.0
- **产出**: outputs/wc2026-predictions-2026-06-23.html
- **状态**: ✅ 完成

### 4场比赛预测摘要
| # | 对阵 | 引擎预期 | 主胜/平/客 | 市场最有赔率 |
|:-:|------|:--:|:--:|------|
| 45 | 🇵🇹葡萄牙 vs 🇺🇿乌兹别克 | Portugal | 51.9%/25.2%/22.8% | 1.22/7.80/19.00 |
| 46 | 🏴󠁧󠁢󠁥󠁮󠁧󠁿英格兰 vs 🇬🇭加纳 | England | 62.7%/21.7%/15.6% | 1.24/7.20/16.50 |
| 47 | 🇵🇦巴拿马 vs 🇭🇷克罗地亚 | Croatia | 29.8%/26.4%/43.8% | 7.40/4.30/1.57 |
| 48 | 🇨🇴哥伦比亚 vs 🇨🇩民主刚果 | Colombia | 63.0%/21.4%/15.5% | 暂无赔率 |

### 注意事项
- 哥伦比亚vs民主刚果: fa-cupfinals.co.uk显示"Odds coming soon"，已标注"暂无实时赔率"
- 引擎普遍给弱势方更高的胜率（vs市场），平局预测也显著高于市场——这是v6.0特征
- 修复bug: batch_predict.py get_target_date()在Windows上%-m/%-d不支持，改用f"{month}/{day}"

## 2026-06-24 执行摘要
- **时间**: 2026-06-24 10:56 GMT+8
- **目标日期**: 6/24 (A/B/C组第三轮, 6场比赛同时开赛)
- **预测引擎**: v6.0
- **产出**: outputs/wc2026-predictions-2026-06-24.html
- **状态**: ✅ 完成

### 6场比赛预测摘要
| # | 对阵 | 引擎预期 | 主胜/平/客 | 市场赔率(最有) | 置信度 |
|:-:|------|:--:|:--:|------|:--:|
| 49 | 🇨🇦加拿大 vs 🇨🇭瑞士 | Canada | 39.5%/27.7%/32.8% | 3.25/3.00/2.25 | MEDIUM |
| 50 | 🇶🇦卡塔尔 vs 🇧🇦波黑 | Qatar | 39.3%/28.6%/32.1% | 6.50/4.80/1.43 | MEDIUM |
| 51 | 🏴󠁧󠁢󠁳󠁣󠁴󠁿苏格兰 vs 🇧🇷巴西 | Brazil | 24.9%/24.4%/50.7% | 7.50/4.80/1.36 | LOW |
| 52 | 🇲🇦摩洛哥 vs 🇭🇹海地 | Morocco | 57.6%/24.1%/18.3% | 1.25/5.75/11.00 | LOW |
| 53 | 🇲🇽墨西哥 vs 🇨🇿捷克 | Mexico | 46.5%/26.9%/26.6% | 1.91/3.90/3.70 | MEDIUM |
| 54 | 🇰🇷韩国 vs 🇿🇦南非 | South Korea | 53.4%/24.8%/21.7% | 1.67/3.80/5.25 | MEDIUM |

### 赔率来源覆盖
- Scotland vs Brazil: fa-cupfinals.co.uk (12家博彩商) + CupIndex Shin去水
- Morocco vs Haiti: worldcup-odds.com (8家博彩商)
- Canada vs Switzerland: SportsbookGuys (6家博彩商: BetMGM/DraftKings/FanDuel/Caesars/BetRivers/Fanatics)
- Qatar vs Bosnia: FanDuel/SportsLine (1家)
- Mexico vs Czechia: FanDuel/SportsLine (1家)
- South Korea vs South Africa: ESPN/DraftKings (1家)

### 注意事项
- 引擎vs市场最大分歧: Qatar vs Bosnia（引擎39.3%卡塔尔胜 vs 市场~14%）
- 引擎vs市场第2分歧: Canada vs Switzerland（引擎39.5%加拿大胜 vs 市场~28%）
- 苏格兰vs巴西: 引擎平局24.4% vs CupIndex Shin去水19%，引擎v6.0特征（平局系统性上调）
- A组末轮是本届首个"6场同日"比赛日，淘汰命运同时决定
