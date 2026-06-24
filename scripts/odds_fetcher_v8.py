#!/usr/bin/env python3
"""
2026世界杯 — 实时博彩8源融合管道 v8.0 (Phase 4)
==================================================

扩展自 odds_fetcher.py v7.1, 新增:
  1. 8源实时赔率采集查询模板 (Betfair/William Hill/Ladbrokes/Unibet/Sky Bet/Betway/BoyleSports/Paddy Power)
  2. 按ELO差桶自动应用最优L1权重 (来自 weight_optimizer_v8.py)
  3. 与引擎ELO+Poisson融合, 输出最终概率
  4. 剩余56场比赛的赔率采集清单生成

核心改进:
  - 不再是简单的"查询模板", 而是完整的融合管道
  - 集成 2026-weight-config-v8.json (Phase 2产物)
  - 集成 2026-teams-elo-v2.json (Phase 1产物)
  - 集成 2026-motivation-factors-r3.json (Phase 3产物)

使用:
  # 生成R3赔率采集清单
  python scripts/odds_fetcher_v8.py --generate-checklist

  # 融合已知赔率 + 引擎预测 (示例)
  python scripts/odds_fetcher_v8.py --match "Canada" "Switzerland" --odds 2.50 3.14 3.50

Author: HardyHeron | Version: 8.0.0 | Date: 2026-06-24
"""

import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from full_calibration_48 import (
    elo_to_probs, poisson_predict, dixon_coles_tau_adjust,
    brier_score, shin_devig
)
from elo_full_update import load_initial_elo


# ===================================================================
# 8源博彩配置
# ===================================================================

BOOKMAKERS_8 = [
    {"id": "pinnacle", "name": "Pinnacle", "tier": 1, "weight_base": 0.20,
     "search_pattern": "Pinnacle {home} vs {away} odds World Cup 2026"},
    {"id": "bet365", "name": "Bet365", "tier": 1, "weight_base": 0.18,
     "search_pattern": "Bet365 {home} vs {away} odds World Cup 2026"},
    {"id": "william_hill", "name": "William Hill", "tier": 1, "weight_base": 0.15,
     "search_pattern": "William Hill {home} vs {away} World Cup 2026 odds"},
    {"id": "ladbrokes", "name": "Ladbrokes", "tier": 2, "weight_base": 0.10,
     "search_pattern": "Ladbrokes {home} {away} World Cup 2026 betting"},
    {"id": "unibet", "name": "Unibet", "tier": 2, "weight_base": 0.10,
     "search_pattern": "Unibet {home} vs {away} World Cup 2026"},
    {"id": "sky_bet", "name": "Sky Bet", "tier": 2, "weight_base": 0.09,
     "search_pattern": "Sky Bet {home} {away} World Cup odds"},
    {"id": "betway", "name": "Betway", "tier": 2, "weight_base": 0.09,
     "search_pattern": "Betway {home} vs {away} World Cup 2026"},
    {"id": "boylesports", "name": "BoyleSports", "tier": 2, "weight_base": 0.09,
     "search_pattern": "BoyleSports {home} {away} World Cup"},
]


# ===================================================================
# 加载v2 ELO + 权重配置
# ===================================================================

def load_v2_elo() -> Dict[str, float]:
    path = Path(__file__).resolve().parent.parent / "references" / "2026-teams-elo-v2.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {name: float(info["elo"]) for name, info in data.get("teams", {}).items()}
    return load_initial_elo()


def load_weight_config() -> Dict:
    path = Path(__file__).resolve().parent.parent / "references" / "2026-weight-config-v8.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"buckets": {}, "default": {"w_odds": 0.0}}


def load_motivation_factors() -> Dict:
    path = Path(__file__).resolve().parent.parent / "references" / "2026-motivation-factors-r3.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"groups": {}}


# ===================================================================
# ELO差桶分类
# ===================================================================

def get_elo_bucket(elo_gap: float) -> str:
    if elo_gap < 100:
        return "0-100"
    elif elo_gap < 200:
        return "100-200"
    elif elo_gap < 300:
        return "200-300"
    else:
        return "300+"


# ===================================================================
# 完整融合预测管道 (引擎 + 博彩 + 动机因子)
# ===================================================================

def full_fused_predict(home: str, away: str, venue: str,
                       odds_8source: List[Dict] = None,
                       group: str = None) -> Dict:
    """
    v8.0完整融合预测

    Args:
        home, away: 球队名
        venue: "home"/"co_host"/"neutral"
        odds_8source: 8源赔率列表 [{"source": "pinnacle", "h": 2.5, "d": 3.1, "a": 3.5}, ...]
        group: 小组名 (用于动机因子)

    Returns:
        完整预测结果 + 各源contribution + 权重配置
    """
    elo = load_v2_elo()
    weight_config = load_weight_config()
    motivation = load_motivation_factors()

    if home not in elo or away not in elo:
        return {"error": f"球队不在ELO数据库: {home} / {away}"}

    home_elo = elo[home]
    away_elo = elo[away]
    elo_gap = abs(home_elo - away_elo)
    bucket = get_elo_bucket(elo_gap)

    # 引擎各源预测
    elo_h, elo_d, elo_a = elo_to_probs(home_elo, away_elo, venue)
    pois_h, pois_d, pois_a, top_scores = poisson_predict(home_elo, away_elo, venue)
    pois_h, pois_d, pois_a = dixon_coles_tau_adjust(pois_h, pois_d, pois_a)

    # 引擎融合 (ELO 0.45 + Poisson 0.55)
    eng_h = 0.45 * elo_h + 0.55 * pois_h
    eng_d = 0.45 * elo_d + 0.55 * pois_d
    eng_a = 0.45 * elo_a + 0.55 * pois_a
    total = eng_h + eng_d + eng_a
    eng_h /= total; eng_d /= total; eng_a /= total

    # v8.0 自适应DrawCalibrator
    if elo_gap < 100: prior = 0.25
    elif elo_gap < 200: prior = 0.30
    elif elo_gap < 300: prior = 0.32
    else: prior = 0.35
    blend = 0.50
    eng_d = blend * eng_d + (1 - blend) * prior
    total = eng_h + eng_d + eng_a
    eng_h /= total; eng_d /= total; eng_a /= total

    # 博彩融合
    odds_h = odds_d = odds_a = None
    contributions = {
        "ELO": {"h": round(elo_h, 4), "d": round(elo_d, 4), "a": round(elo_a, 4)},
        "Poisson": {"h": round(pois_h, 4), "d": round(pois_d, 4), "a": round(pois_a, 4)},
        "Engine_Fused": {"h": round(eng_h, 4), "d": round(eng_d, 4), "a": round(eng_a, 4)},
    }

    if odds_8source:
        # 多源去水后取均值
        all_h, all_d, all_a = [], [], []
        for o in odds_8source:
            if all(k in o for k in ["h", "d", "a"]):
                ph, pd, pa = shin_devig(o["h"], o["d"], o["a"])
                all_h.append(ph); all_d.append(pd); all_a.append(pa)
                contributions[f"Odds_{o.get('source', 'unknown')}"] = {
                    "h": round(ph, 4), "d": round(pd, 4), "a": round(pa, 4),
                    "raw_odds": f"{o['h']}/{o['d']}/{o['a']}"
                }

        if all_h:
            odds_h = sum(all_h) / len(all_h)
            odds_d = sum(all_d) / len(all_d)
            odds_a = sum(all_a) / len(all_a)
            contributions["Odds_Average"] = {
                "h": round(odds_h, 4), "d": round(odds_d, 4), "a": round(odds_a, 4),
                "sources_count": len(all_h)
            }

    # 应用ELO差桶权重
    bucket_config = weight_config.get("buckets", {}).get(bucket, {})
    w_odds = bucket_config.get("w_odds", 0.0)

    if w_odds > 0 and odds_h is not None:
        final_h = w_odds * odds_h + (1 - w_odds) * eng_h
        final_d = w_odds * odds_d + (1 - w_odds) * eng_d
        final_a = w_odds * odds_a + (1 - w_odds) * eng_a
    else:
        final_h, final_d, final_a = eng_h, eng_d, eng_a

    # 归一化
    total = final_h + final_d + final_a
    final_h /= total; final_d /= total; final_a /= total

    # 动机因子修正 (R3专用)
    motivation_factor = 1.0
    motivation_detail = None
    if group and group in motivation.get("groups", {}):
        teams_data = motivation["groups"][group].get("teams", {})
        home_mot = teams_data.get(home, {}).get("factor", 1.0)
        away_mot = teams_data.get(away, {}).get("factor", 1.0)
        motivation_factor = home_mot / away_mot if away_mot > 0 else 1.0
        motivation_detail = {
            "home_factor": home_mot,
            "away_factor": away_mot,
            "ratio": round(motivation_factor, 3),
        }

        # 应用动机因子: 高动机球队的胜率提升
        # 简化: 主胜 * motivation_factor, 客胜 / motivation_factor, 重新归一化
        if motivation_factor > 1.0:
            # 主队动机更高
            boost = (motivation_factor - 1.0) * 0.5  # 半量修正
            final_h *= (1 + boost)
            final_a *= (1 - boost * 0.5)
        elif motivation_factor < 1.0:
            # 客队动机更高
            boost = (1.0 - motivation_factor) * 0.5
            final_h *= (1 - boost * 0.5)
            final_a *= (1 + boost)

        total = final_h + final_d + final_a
        final_h /= total; final_d /= total; final_a /= total

    return {
        "home": home, "away": away,
        "home_elo": home_elo, "away_elo": away_elo,
        "elo_gap": round(elo_gap, 1),
        "elo_bucket": bucket,
        "weight_config": {
            "w_odds": w_odds,
            "w_engine": 1 - w_odds,
            "bucket": bucket,
        },
        "prediction": {
            "home_win": round(final_h, 4),
            "draw": round(final_d, 4),
            "away_win": round(final_a, 4),
        },
        "motivation": motivation_detail,
        "top_scores": [(s, round(p, 4)) for s, p in top_scores[:5]],
        "contributions": contributions,
    }


# ===================================================================
# 生成R3赔率采集清单
# ===================================================================

def generate_odds_checklist() -> Dict:
    """为剩余56场生成8源赔率采集清单"""
    # R3 12组24场 + R32 16场 + R16 8场 + QF 4场 + SF 2场 + Final 1场 = 55场 (淘汰赛对阵未定)
    # 此处仅生成R3的24场
    r3_matches = [
        ("A", "Mexico", "Czechia", "co_host"),
        ("A", "South Korea", "South Africa", "neutral"),
        ("B", "Canada", "Switzerland", "home"),
        ("B", "Bosnia & Herzegovina", "Qatar", "neutral"),
        ("C", "Scotland", "Brazil", "neutral"),
        ("C", "Morocco", "Haiti", "neutral"),
        ("D", "Turkey", "United States", "neutral"),
        ("D", "Australia", "Paraguay", "neutral"),
        ("E", "Curacao", "Ivory Coast", "neutral"),
        ("E", "Ecuador", "Germany", "neutral"),
        ("F", "Japan", "Sweden", "neutral"),
        ("F", "Netherlands", "Tunisia", "neutral"),
        ("G", "New Zealand", "Egypt", "neutral"),
        ("G", "Belgium", "Iran", "neutral"),
        ("H", "Cape Verde", "Saudi Arabia", "neutral"),
        ("H", "Uruguay", "Spain", "neutral"),
        ("I", "France", "Norway", "neutral"),
        ("I", "Senegal", "Iraq", "neutral"),
        ("J", "Argentina", "Jordan", "neutral"),
        ("J", "Austria", "Algeria", "neutral"),
        ("K", "Colombia", "Portugal", "neutral"),
        ("K", "DR Congo", "Uzbekistan", "neutral"),
        ("L", "Croatia", "Ghana", "neutral"),
        ("L", "England", "Panama", "neutral"),
    ]

    checklist = {
        "version": "8.0.0",
        "generated_at": datetime.now().isoformat(),
        "description": "R3 24场比赛8源赔率采集清单 — 供WebSearch批量采集使用",
        "bookmakers": [b["id"] for b in BOOKMAKERS_8],
        "matches": [],
    }

    elo = load_v2_elo()
    for group, home, away, venue in r3_matches:
        if home in elo and away in elo:
            gap = abs(elo[home] - elo[away])
            bucket = get_elo_bucket(gap)
            w_config = load_weight_config().get("buckets", {}).get(bucket, {})
        else:
            gap = None; bucket = "unknown"; w_config = {}

        search_queries = []
        for bm in BOOKMAKERS_8:
            search_queries.append({
                "source": bm["id"],
                "query": bm["search_pattern"].format(home=home, away=away),
            })

        checklist["matches"].append({
            "group": group,
            "home": home,
            "away": away,
            "venue": venue,
            "elo_gap": round(gap, 1) if gap else None,
            "elo_bucket": bucket,
            "optimal_w_odds": w_config.get("w_odds", 0.0),
            "search_queries": search_queries,
        })

    return checklist


# ===================================================================
# CLI
# ===================================================================

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="v8.0 实时博彩融合管道")
    parser.add_argument("--generate-checklist", action="store_true", help="生成R3赔率采集清单")
    parser.add_argument("--match", nargs=2, metavar=("HOME", "AWAY"), help="单场预测")
    parser.add_argument("--odds", nargs=3, type=float, metavar=("H", "D", "A"), help="单源赔率")
    parser.add_argument("--group", help="小组名(用于动机因子)")
    args = parser.parse_args()

    if args.generate_checklist:
        checklist = generate_odds_checklist()
        out_path = Path(__file__).resolve().parent.parent / "references" / "2026-odds-checklist-r3.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(checklist, f, ensure_ascii=False, indent=2)
        print(f"✅ R3赔率采集清单已生成: {out_path}")
        print(f"   {len(checklist['matches'])}场比赛 × 8源 = {len(checklist['matches'])*8}条查询")
        print(f"\n各场最优博彩权重:")
        for m in checklist["matches"]:
            print(f"  {m['group']} {m['home']} vs {m['away']}: ELO差={m['elo_gap']} 桶={m['elo_bucket']} w_odds={m['optimal_w_odds']:.0%}")

    elif args.match:
        home, away = args.match
        odds_list = []
        if args.odds:
            h, d, a = args.odds
            odds_list = [{"source": "manual", "h": h, "d": d, "a": a}]

        result = full_fused_predict(home, away, "neutral", odds_list, args.group)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    else:
        parser.print_help()
