#!/usr/bin/env python3
"""
2026世界杯 — R3动机因子概率化计算器 (v8.0 Phase 3)
======================================================

基于小组出线形势，逐队计算R3动机因子(0.3~1.5连续值)。

动机因子规则:
  - 已出线 (6分或已锁定前2): 0.5~0.7 (轮休/保头名)
  - 已淘汰 (0分且无第三名希望): 0.3~0.5 (无欲无求)
  - 不败即出线 (≥4分): 1.0~1.2 (稳守)
  - 必胜才出线 (3分需追前2): 1.3~1.5 (破釜沉舟)
  - 争第三名 (3分有第三名希望): 1.1~1.3 (求生)
  - 已锁定头名: 0.5 (大幅轮休)

计算依据:
  1. 当前积分 + 净胜球 + 进球
  2. 末轮对手积分
  3. 同组其他场次结果对出线的影响
  4. 历史世界杯第三名晋级阈值(~3分)

输出:
  references/2026-motivation-factors-r3.json — 12组24队的动机因子

Author: HardyHeron | Version: 8.0.0 | Date: 2026-06-24
"""

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple


# ===================================================================
# 12组R2赛后积分榜 (从 tournament-live.md 提取)
# 格式: group -> [{team, p, gd, gf, ga}]
# ===================================================================

GROUP_STANDINGS = {
    "A": [
        {"team": "Mexico", "p": 6, "gd": 3, "gf": 3, "ga": 0},
        {"team": "South Korea", "p": 3, "gd": 0, "gf": 2, "ga": 2},
        {"team": "Czechia", "p": 1, "gd": -1, "gf": 2, "ga": 3},
        {"team": "South Africa", "p": 1, "gd": -2, "gf": 1, "ga": 3},
    ],
    "B": [
        {"team": "Switzerland", "p": 4, "gd": 3, "gf": 5, "ga": 2},
        {"team": "Canada", "p": 4, "gd": 6, "gf": 7, "ga": 1},
        {"team": "Bosnia & Herzegovina", "p": 1, "gd": -3, "gf": 2, "ga": 5},
        {"team": "Qatar", "p": 1, "gd": -6, "gf": 1, "ga": 7},
    ],
    "C": [
        {"team": "Morocco", "p": 4, "gd": 1, "gf": 2, "ga": 1},
        {"team": "Brazil", "p": 4, "gd": 3, "gf": 4, "ga": 1},
        {"team": "Scotland", "p": 3, "gd": 0, "gf": 1, "ga": 1},
        {"team": "Haiti", "p": 0, "gd": -4, "gf": 0, "ga": 4},
    ],
    "D": [
        {"team": "United States", "p": 6, "gd": 5, "gf": 6, "ga": 1},
        {"team": "Australia", "p": 3, "gd": 0, "gf": 2, "ga": 2},
        {"team": "Paraguay", "p": 3, "gd": -2, "gf": 2, "ga": 4},
        {"team": "Turkey", "p": 0, "gd": -3, "gf": 0, "ga": 3},
    ],
    "E": [
        {"team": "Germany", "p": 6, "gd": 7, "gf": 9, "ga": 2},
        {"team": "Ivory Coast", "p": 3, "gd": 0, "gf": 2, "ga": 2},
        {"team": "Curacao", "p": 1, "gd": -6, "gf": 1, "ga": 7},
        {"team": "Ecuador", "p": 1, "gd": -1, "gf": 0, "ga": 1},
    ],
    "F": [
        {"team": "Netherlands", "p": 4, "gd": 4, "gf": 7, "ga": 3},
        {"team": "Japan", "p": 4, "gd": 4, "gf": 6, "ga": 2},
        {"team": "Sweden", "p": 3, "gd": 0, "gf": 6, "ga": 6},
        {"team": "Tunisia", "p": 0, "gd": -8, "gf": 1, "ga": 9},
    ],
    "G": [
        {"team": "Egypt", "p": 4, "gd": 2, "gf": 4, "ga": 2},
        {"team": "Belgium", "p": 2, "gd": 0, "gf": 1, "ga": 1},
        {"team": "Iran", "p": 2, "gd": 0, "gf": 2, "ga": 2},
        {"team": "New Zealand", "p": 1, "gd": -2, "gf": 3, "ga": 5},
    ],
    "H": [
        {"team": "Spain", "p": 4, "gd": 4, "gf": 4, "ga": 0},
        {"team": "Cape Verde", "p": 2, "gd": 0, "gf": 2, "ga": 2},
        {"team": "Uruguay", "p": 2, "gd": 0, "gf": 3, "ga": 3},
        {"team": "Saudi Arabia", "p": 1, "gd": -4, "gf": 1, "ga": 5},
    ],
    "I": [
        {"team": "France", "p": 6, "gd": 5, "gf": 6, "ga": 1},
        {"team": "Norway", "p": 6, "gd": 4, "gf": 7, "ga": 3},
        {"team": "Senegal", "p": 0, "gd": -3, "gf": 3, "ga": 6},
        {"team": "Iraq", "p": 0, "gd": -6, "gf": 1, "ga": 7},
    ],
    "J": [
        {"team": "Argentina", "p": 6, "gd": 5, "gf": 5, "ga": 0},
        {"team": "Austria", "p": 3, "gd": 0, "gf": 3, "ga": 3},
        {"team": "Algeria", "p": 3, "gd": -2, "gf": 2, "ga": 4},
        {"team": "Jordan", "p": 0, "gd": -3, "gf": 2, "ga": 5},
    ],
    "K": [
        {"team": "Portugal", "p": 4, "gd": 5, "gf": 6, "ga": 1},
        {"team": "Colombia", "p": 4, "gd": 2, "gf": 3, "ga": 1},
        {"team": "DR Congo", "p": 2, "gd": 0, "gf": 1, "ga": 1},
        {"team": "Uzbekistan", "p": 0, "gd": -7, "gf": 1, "ga": 8},
    ],
    "L": [
        {"team": "England", "p": 4, "gd": 2, "gf": 4, "ga": 2},
        {"team": "Ghana", "p": 4, "gd": 1, "gf": 1, "ga": 0},
        {"team": "Croatia", "p": 3, "gd": -1, "gf": 3, "ga": 4},
        {"team": "Panama", "p": 0, "gd": -2, "gf": 0, "ga": 2},
    ],
}


# ===================================================================
# R3对阵 (同组同时开球)
# ===================================================================

R3_MATCHES = {
    "A": [("Mexico", "Czechia"), ("South Korea", "South Africa")],
    "B": [("Canada", "Switzerland"), ("Bosnia & Herzegovina", "Qatar")],
    "C": [("Scotland", "Brazil"), ("Morocco", "Haiti")],
    "D": [("Turkey", "United States"), ("Australia", "Paraguay")],
    "E": [("Curacao", "Ivory Coast"), ("Ecuador", "Germany")],
    "F": [("Japan", "Sweden"), ("Netherlands", "Tunisia")],
    "G": [("New Zealand", "Egypt"), ("Belgium", "Iran")],
    "H": [("Cape Verde", "Saudi Arabia"), ("Uruguay", "Spain")],
    "I": [("France", "Norway"), ("Senegal", "Iraq")],
    "J": [("Argentina", "Jordan"), ("Austria", "Algeria")],
    "K": [("Colombia", "Portugal"), ("DR Congo", "Uzbekistan")],
    "L": [("Croatia", "Ghana"), ("England", "Panama")],
}


# ===================================================================
# 动机因子计算
# ===================================================================

def classify_team_status(points: int, gd: int, group_size: int = 4) -> str:
    """分类球队R3赛前状态"""
    # 已出线: 6分 (前2锁定)
    if points == 6:
        return "qualified"
    # 已淘汰: 0分 (即使赢也无法进前2, 且第三名希望渺茫)
    if points == 0:
        return "third_or_eliminated"
    # 4分: 不败即出线
    if points == 4:
        return "safe_or_qualify"
    # 3分: 必须争胜
    if points == 3:
        return "must_win"
    # 2分: 不败可争第三名 (两连平)
    if points == 2:
        return "chase_third"
    # 1分: 需奇迹 (赢+其他结果)
    if points == 1:
        return "long_shot"
    return "unknown"


def compute_motivation_factor(team: str, group: str, standings: list,
                              opponent: str, opponent_standings: list) -> Dict:
    """
    计算R3动机因子 (0.3~1.5)

    逻辑:
      qualified (6分): 0.6 (轮休, 保头名但不过度)
      safe_or_qualify (4分): 1.0 (稳守, 不败即出线)
      must_win (3分): 1.3 (破釜沉舟)
      long_shot (1分): 1.1 (理论希望, 拼搏)
      third_or_eliminated (0分): 0.5 (无欲无求)
    """
    team_data = next((s for s in standings if s["team"] == team), None)
    opp_data = next((s for s in standings if s["team"] == opponent), None)
    if not team_data or not opp_data:
        return {"factor": 1.0, "status": "unknown"}

    status = classify_team_status(team_data["p"], team_data["gd"])
    opp_status = classify_team_status(opp_data["p"], opp_data["gd"])

    # 基础动机
    base_factor = {
        "qualified": 0.6,
        "safe_or_qualify": 1.0,
        "must_win": 1.3,
        "chase_third": 1.1,  # 2分: 争第三名, 仍有出线希望
        "long_shot": 1.1,
        "third_or_eliminated": 0.5,
        "unknown": 1.0,
    }[status]

    # 对手状态修正
    # 如果对手已出线(qualified): 我方动机+0.1 (对手轮休, 我方机会更大)
    # 如果对手已淘汰: 我方动机-0.1 (对手也无欲无求)
    opp_adjustment = 0.0
    if opp_status == "qualified":
        opp_adjustment = +0.1
    elif opp_status == "third_or_eliminated":
        opp_adjustment = -0.1

    # 净胜球修正
    # 净胜球差>3: 强势方动机略降 (已占优)
    # 净胜球差<-3: 弱势方动机略升 (背水一战)
    gd_diff = team_data["gd"] - opp_data["gd"]
    if gd_diff > 3:
        gd_adjustment = -0.05
    elif gd_diff < -3:
        gd_adjustment = +0.05
    else:
        gd_adjustment = 0.0

    # 头名争夺修正
    # 如果同组有2支6分队(I/J组), 末轮决头名: 双方动机+0.2
    qualified_count = sum(1 for s in standings if s["p"] == 6)
    if qualified_count == 2 and status == "qualified":
        # I/J组: France-Norway, Argentina vs (Austria/Algeria)
        # 但Argentina 6分, Austria/Algeria 3分, 实际只有1支6分
        # 真正的双6分组: I组 France-Norway
        if group in ["I"]:
            gd_adjustment += 0.2  # 头名之争

    factor = base_factor + opp_adjustment + gd_adjustment
    factor = max(0.3, min(1.5, factor))

    return {
        "factor": round(factor, 2),
        "status": status,
        "base_factor": base_factor,
        "opp_adjustment": opp_adjustment,
        "gd_adjustment": gd_adjustment,
        "team_points": team_data["p"],
        "team_gd": team_data["gd"],
        "opponent": opponent,
        "opponent_status": opp_status,
        "opponent_points": opp_data["p"],
    }


# ===================================================================
# 主流程
# ===================================================================

def compute_all_motivation_factors() -> Dict:
    """计算全部12组24队的R3动机因子"""
    results = {
        "version": "8.0.0",
        "generated_at": datetime.now().isoformat(),
        "description": "R3动机因子概率化计算 — 基于积分/GD/对手状态",
        "scale": "0.3 (无欲无求) ~ 1.5 (破釜沉舟)",
        "groups": {},
    }

    for group, standings in GROUP_STANDINGS.items():
        r3 = R3_MATCHES.get(group, [])
        group_data = {
            "standings": standings,
            "r3_matches": [],
            "teams": {},
        }

        for home, away in r3:
            home_factor = compute_motivation_factor(home, group, standings, away, standings)
            away_factor = compute_motivation_factor(away, group, standings, home, standings)

            group_data["r3_matches"].append({
                "home": home,
                "away": away,
                "home_motivation": home_factor,
                "away_motivation": away_factor,
            })
            group_data["teams"][home] = home_factor
            group_data["teams"][away] = away_factor

        results["groups"][group] = group_data

    return results


def format_report(results: Dict) -> str:
    lines = []
    lines.append("=" * 70)
    lines.append("  R3动机因子概率化计算报告 (v8.0 Phase 3)")
    lines.append("=" * 70)
    lines.append(f"\n{'组':>3} {'球队':<28} {'积分':>4} {'状态':<22} {'动机':>5}")
    lines.append("-" * 70)

    for group, data in results["groups"].items():
        for team, factor in data["teams"].items():
            standings = data["standings"]
            team_data = next(s for s in standings if s["team"] == team)
            lines.append(f"{group:>3} {team:<28} {team_data['p']:>4} {factor['status']:<22} {factor['factor']:>5.2f}")
        lines.append("")

    lines.append("=" * 70)
    return "\n".join(lines)


if __name__ == "__main__":
    results = compute_all_motivation_factors()

    # 保存
    base = Path(__file__).resolve().parent.parent
    refs = base / "references"
    refs.mkdir(parents=True, exist_ok=True)
    out_path = refs / "2026-motivation-factors-r3.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"✅ 动机因子已保存: {out_path}")

    print(format_report(results))

    print(f"\n{'='*70}")
    print(f"  Phase 3 完成 — 12组24队R3动机因子已生成")
    print(f"{'='*70}")
