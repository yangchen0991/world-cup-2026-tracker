#!/usr/bin/env python3
"""
2026世界杯 — 48场ELO全量重算 (v8.0 Phase 1)
==============================================

基于48场完赛赛果，按ELO动态K因子规则全量重算所有48队ELO评级。

ELO更新规则 (来自 prediction_engine.py v7.1):
  - K_base = 30 (小组赛)
  - 净胜球>1时, K *= sqrt(goal_diff)
  - 平局: S_home=0.5, S_away=0.5
  - 主胜: S_home=1, S_away=0
  - 客胜: S_home=0, S_away=1
  - 主场加成: home +100, co_host +40

输出:
  1. references/2026-teams-elo-v2.json — 重算后的ELO评级
  2. .workbuddy/elo_update_log.json — 逐场更新日志

Author: HardyHeron | Version: 8.0.0 | Date: 2026-06-24
"""

import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

# ===================================================================
# 初始ELO评级 (从 2026-teams-elo.json 加载)
# ===================================================================

INITIAL_ELO_PATH = Path(__file__).resolve().parent.parent / "references" / "2026-teams-elo.json"


def load_initial_elo() -> Dict[str, float]:
    """加载初始ELO评级"""
    with open(INITIAL_ELO_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    teams = {}
    for name, info in data.get("teams", {}).items():
        teams[name] = float(info["elo"])
    # 名称映射 (ELO数据库使用法语名, 赛程使用英语名)
    alias_map = {
        "Côte d'Ivoire": "Ivory Coast",
        "Curaçao": "Curacao",
    }
    for original, alias in alias_map.items():
        if original in teams and alias not in teams:
            teams[alias] = teams[original]
    return teams


# ===================================================================
# 48场完赛数据 (复用 full_calibration_48.py 的 MATCHES_48)
# ===================================================================

# 格式: (match_id, home, away, hg, ag, venue_type, matchday, round_num, group)
MATCHES_48 = [
    (1, "Mexico", "South Africa", 2, 0, "home", 1, 1, "A"),
    (2, "South Korea", "Czechia", 2, 1, "neutral", 1, 1, "A"),
    (3, "Canada", "Bosnia & Herzegovina", 1, 1, "home", 2, 1, "B"),
    (4, "United States", "Paraguay", 4, 1, "home", 2, 1, "D"),
    (5, "Haiti", "Scotland", 0, 1, "neutral", 3, 1, "C"),
    (6, "Australia", "Turkey", 2, 0, "neutral", 3, 1, "D"),
    (7, "Brazil", "Morocco", 1, 1, "neutral", 3, 1, "C"),
    (8, "Qatar", "Switzerland", 1, 1, "neutral", 3, 1, "B"),
    (9, "Germany", "Curacao", 7, 1, "neutral", 4, 1, "E"),
    (10, "Netherlands", "Japan", 2, 2, "neutral", 4, 1, "F"),
    (11, "Ivory Coast", "Ecuador", 1, 0, "neutral", 4, 1, "E"),
    (12, "Sweden", "Tunisia", 5, 1, "neutral", 4, 1, "F"),
    (13, "Spain", "Cape Verde", 0, 0, "neutral", 5, 1, "H"),
    (14, "Belgium", "Egypt", 1, 1, "neutral", 5, 1, "G"),
    (15, "Saudi Arabia", "Uruguay", 1, 1, "neutral", 5, 1, "H"),
    (16, "Iran", "New Zealand", 2, 2, "neutral", 5, 1, "G"),
    (17, "France", "Senegal", 3, 1, "neutral", 6, 1, "I"),
    (18, "Iraq", "Norway", 1, 4, "neutral", 6, 1, "I"),
    (19, "Argentina", "Algeria", 3, 0, "neutral", 6, 1, "J"),
    (20, "Austria", "Jordan", 1, 1, "neutral", 6, 1, "J"),
    (21, "Portugal", "DR Congo", 1, 1, "neutral", 7, 1, "K"),
    (22, "England", "Croatia", 4, 2, "neutral", 7, 1, "L"),
    (23, "Ghana", "Panama", 1, 0, "neutral", 7, 1, "L"),
    (24, "Uzbekistan", "Colombia", 1, 3, "neutral", 7, 1, "K"),
    (25, "Czechia", "South Africa", 1, 1, "neutral", 8, 2, "A"),
    (26, "Switzerland", "Bosnia & Herzegovina", 4, 1, "neutral", 8, 2, "B"),
    (27, "Canada", "Qatar", 6, 0, "home", 8, 2, "B"),
    (28, "Mexico", "South Korea", 1, 0, "co_host", 8, 2, "A"),
    (29, "United States", "Australia", 2, 0, "home", 9, 2, "D"),
    (30, "Scotland", "Morocco", 0, 1, "neutral", 9, 2, "C"),
    (31, "Brazil", "Haiti", 3, 0, "neutral", 9, 2, "C"),
    (32, "Turkey", "Paraguay", 0, 1, "neutral", 9, 2, "D"),
    (33, "Netherlands", "Sweden", 5, 1, "neutral", 10, 2, "F"),
    (34, "Germany", "Ivory Coast", 2, 1, "neutral", 10, 2, "E"),
    (35, "Ecuador", "Curacao", 0, 0, "neutral", 10, 2, "E"),
    (36, "Japan", "Tunisia", 4, 0, "neutral", 10, 2, "F"),
    (37, "Spain", "Saudi Arabia", 4, 0, "neutral", 11, 2, "H"),
    (38, "Belgium", "Iran", 0, 0, "neutral", 11, 2, "G"),
    (39, "Uruguay", "Cape Verde", 2, 2, "neutral", 11, 2, "H"),
    (40, "New Zealand", "Egypt", 1, 3, "neutral", 11, 2, "G"),
    (41, "France", "Iraq", 3, 0, "neutral", 12, 2, "I"),
    (42, "Norway", "Senegal", 3, 2, "neutral", 12, 2, "I"),
    (43, "Argentina", "Austria", 2, 0, "neutral", 12, 2, "J"),
    (44, "Jordan", "Algeria", 1, 2, "neutral", 12, 2, "J"),
    (45, "Portugal", "Uzbekistan", 5, 0, "neutral", 13, 2, "K"),
    (46, "England", "Ghana", 0, 0, "neutral", 13, 2, "L"),
    (47, "Panama", "Croatia", 0, 1, "neutral", 13, 2, "L"),
    (48, "Colombia", "DR Congo", 0, 0, "neutral", 13, 2, "K"),
]


# ===================================================================
# ELO更新核心
# ===================================================================

def elo_expected(elo_a: float, elo_b: float, scale: float = 430.0) -> float:
    """ELO预期胜率 (v8.0: /430标度)"""
    return 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / scale))


def update_elo(home_elo: float, away_elo: float, hg: int, ag: int,
               venue: str = "neutral", k_base: float = 30.0) -> Tuple[float, float, Dict]:
    """
    ELO动态K因子更新

    Returns:
        (new_home_elo, new_away_elo, update_log)
    """
    # 主场加成
    if venue == "home":
        boost = 100
    elif venue == "co_host":
        boost = 40
    else:
        boost = 0

    adjusted_home = home_elo + boost

    # 预期
    exp_home = elo_expected(adjusted_home, away_elo)
    exp_away = 1.0 - exp_home

    # 实际
    if hg > ag:
        s_home, s_away = 1.0, 0.0
        result = "home"
    elif hg < ag:
        s_home, s_away = 0.0, 1.0
        result = "away"
    else:
        s_home, s_away = 0.5, 0.5
        result = "draw"

    # 动态K (净胜球因子)
    goal_diff = abs(hg - ag)
    goal_factor = math.sqrt(goal_diff) if goal_diff > 1 else 1.0
    k = k_base * goal_factor

    # 更新
    new_home = home_elo + k * (s_home - exp_home)
    new_away = away_elo + k * (s_away - exp_away)

    return new_home, new_away, {
        "home_old": round(home_elo, 1),
        "away_old": round(away_elo, 1),
        "home_new": round(new_home, 1),
        "away_new": round(new_away, 1),
        "delta_home": round(new_home - home_elo, 1),
        "delta_away": round(new_away - away_elo, 1),
        "k_used": round(k, 1),
        "goal_factor": round(goal_factor, 2),
        "exp_home": round(exp_home, 3),
        "s_home": s_home,
        "result": result,
        "score": f"{hg}-{ag}",
        "venue": venue,
    }


# ===================================================================
# 主流程
# ===================================================================

def run_full_elo_update():
    """全量重算48场ELO"""
    print("=" * 70)
    print("  48场ELO全量重算 (v8.0 Phase 1)")
    print("=" * 70)

    # 加载初始ELO
    elo = load_initial_elo()
    print(f"\n初始ELO加载完成: {len(elo)}支球队")
    print(f"  最高: {max(elo, key=elo.get)} = {max(elo.values()):.0f}")
    print(f"  最低: {min(elo, key=elo.get)} = {min(elo.values()):.0f}")

    # 逐场更新
    update_log = []
    for (mid, home, away, hg, ag, venue, md, rnd, grp) in MATCHES_48:
        if home not in elo or away not in elo:
            print(f"  ⚠️ #{mid} {home} vs {away} — 球队不在ELO数据库中, 跳过")
            continue

        h_old = elo[home]
        a_old = elo[away]
        h_new, a_new, log = update_elo(h_old, a_old, hg, ag, venue)
        elo[home] = h_new
        elo[away] = a_new

        log.update({
            "match_id": mid,
            "home_team": home,
            "away_team": away,
            "matchday": md,
            "round": rnd,
            "group": grp,
        })
        update_log.append(log)

    # 排序输出
    sorted_elo = sorted(elo.items(), key=lambda x: x[1], reverse=True)

    print(f"\n48场更新完成。ELO变化最大的球队:")
    deltas = []
    initial = load_initial_elo()
    for name, new_elo in elo.items():
        old = initial.get(name, new_elo)
        deltas.append((name, old, new_elo, new_elo - old))
    deltas.sort(key=lambda x: abs(x[3]), reverse=True)

    print(f"  {'球队':<30} {'旧ELO':>8} {'新ELO':>8} {'Δ':>8}")
    for name, old, new, delta in deltas[:15]:
        sign = "+" if delta > 0 else ""
        print(f"  {name:<30} {old:>8.0f} {new:>8.0f} {sign}{delta:>7.1f}")

    # 输出文件
    base = Path(__file__).resolve().parent.parent
    refs = base / "references"
    refs.mkdir(parents=True, exist_ok=True)

    # v2 ELO JSON
    v2_path = refs / "2026-teams-elo-v2.json"
    v2_data = {
        "version": "8.0.0",
        "source": "Full recalibration from 48 matches (2026-06-24)",
        "base_source": "trueline.online/elo + eloratings.net (initial)",
        "fetched_at": datetime.now().isoformat(),
        "method": "ELO dynamic K-factor: K=30*sqrt(goal_diff), /430 scale, home+100/co_host+40",
        "matches_processed": len(update_log),
        "teams": {}
    }
    for name, rating in sorted_elo:
        v2_data["teams"][name] = {
            "elo": round(rating, 1),
            "initial_elo": round(initial.get(name, rating), 1),
            "delta": round(rating - initial.get(name, rating), 1),
        }
    with open(v2_path, "w", encoding="utf-8") as f:
        json.dump(v2_data, f, ensure_ascii=False, indent=2)
    print(f"\n✅ v2 ELO已保存: {v2_path}")

    # 更新日志
    log_path = base / ".workbuddy" / "elo_update_log.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now().isoformat(),
            "matches_processed": len(update_log),
            "top_movers": [{"team": d[0], "old": d[1], "new": d[2], "delta": d[3]}
                          for d in deltas[:10]],
            "all_updates": update_log,
        }, f, ensure_ascii=False, indent=2)
    print(f"✅ 更新日志已保存: {log_path}")

    return elo, update_log


if __name__ == "__main__":
    elo, log = run_full_elo_update()
    print(f"\n{'='*70}")
    print(f"  Phase 1 完成 — 48场ELO全量重算成功")
    print(f"{'='*70}")
