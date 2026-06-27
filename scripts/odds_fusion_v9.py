#!/usr/bin/env python3
"""
v9.0 博彩数据融合管道 — R3 6场验证 (引擎v9.0 vs 博彩)
=====================================================
验证v9.0三项P0升级在R3 6场比赛中的效果:
  A. 自适应blend_weight (0.60/0.50/0.35/0.20)
  B. 概率拉伸函数 (max_prob>40% → stretch 1.5x)
  C. 博彩数据融合 (w_engine*P_engine + w_odds*P_odds)

对比v8.0引擎 vs v9.0引擎(无博彩) vs v9.0引擎(含博彩) vs 博彩

Author: HardyHeron | Version: 9.0.0 | Date: 2026-06-27
"""

import math
from typing import Dict, Optional, Tuple

# ===================================================================
# R3 6场数据 (OddsPortal收盘赔率)
# ===================================================================

R3_MATCHES = [
    (61, "France", "Norway", 4, 1, 2090, 1945, "neutral", 1.45, 6.10, 8.60),
    (62, "Senegal", "Iraq", 5, 0, 1885, 1590, "neutral", 1.27, 7.60, 14.50),
    (63, "Cape Verde", "Saudi Arabia", 0, 0, 1500, 1640, "neutral", 2.80, 3.57, 3.04),
    (64, "Spain", "Uruguay", 1, 0, 2175, 1885, "neutral", 1.72, 4.06, 6.50),
    (65, "Belgium", "New Zealand", 5, 1, 1855, 1500, "neutral", 1.22, 9.00, 16.00),
    (66, "Egypt", "Iran", 1, 1, 1670, 1760, "neutral", 2.81, 2.78, 3.55),
]


# ===================================================================
# 核心函数 (从full_calibration_48.py复用)
# ===================================================================

def elo_expected(elo_a: float, elo_b: float, scale: float = 430.0) -> float:
    return 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / scale))


def bayesian_shrinkage(elo: float, prior: float = 1800.0, k: float = 2.0) -> float:
    return (elo + k * prior) / (1.0 + k)


def poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def shin_devig(odds_h, odds_d, odds_a):
    ih, idd, ia = 1.0 / odds_h, 1.0 / odds_d, 1.0 / odds_a
    total = ih + idd + ia
    return ih / total, idd / total, ia / total


def brier_score(ph, pd, pa, result):
    if result == "home":
        return (ph - 1) ** 2 + pd ** 2 + pa ** 2
    elif result == "draw":
        return ph ** 2 + (pd - 1) ** 2 + pa ** 2
    else:
        return ph ** 2 + pd ** 2 + (pa - 1) ** 2


def adaptive_draw_prior(elo_gap: float) -> float:
    if elo_gap < 100:
        return 0.25
    elif elo_gap < 200:
        return 0.30
    elif elo_gap < 300:
        return 0.32
    else:
        return 0.35


def adaptive_blend_weight(elo_gap: float) -> float:
    """v9.0 P0-A: 自适应blend_weight"""
    if elo_gap < 100:
        return 0.60
    elif elo_gap < 200:
        return 0.50
    elif elo_gap < 300:
        return 0.35
    else:
        return 0.20


def probability_stretch(probs: Tuple[float, float, float],
                        threshold: float = 0.40,
                        stretch_factor: float = 1.5) -> Tuple[float, float, float]:
    """v9.0 P0-B: 概率拉伸函数"""
    h, d, a = probs
    max_prob = max(h, d, a)
    if max_prob <= threshold:
        return h, d, a
    new_max = threshold + (max_prob - threshold) * stretch_factor
    delta = new_max - max_prob
    if h == max_prob:
        other = d + a
        if other > 0:
            d -= delta * (d / other)
            a -= delta * (a / other)
        h = new_max
    elif d == max_prob:
        other = h + a
        if other > 0:
            h -= delta * (h / other)
            a -= delta * (a / other)
        d = new_max
    else:
        other = h + d
        if other > 0:
            h -= delta * (h / other)
            d -= delta * (d / other)
        a = new_max
    total = h + d + a
    if total > 0:
        return h / total, d / total, a / total
    return probs


def elo_to_probs(home_elo, away_elo, venue="neutral", scale=430.0, shrink_k=2.0):
    h_elo = bayesian_shrinkage(home_elo, 1800, shrink_k)
    a_elo = bayesian_shrinkage(away_elo, 1800, shrink_k)
    boost = 100 if venue == "home" else (40 if venue == "co_host" else 0)
    adjusted_home = h_elo + boost
    exp_home = elo_expected(adjusted_home, a_elo, scale)
    elo_gap = abs(adjusted_home - a_elo)
    draw_prob = max(0.05, 0.30 - 0.0005 * elo_gap - 0.0000003 * elo_gap ** 2)
    remaining = 1.0 - draw_prob
    home_prob = exp_home * remaining
    away_prob = (1.0 - exp_home) * remaining
    total = home_prob + draw_prob + away_prob
    return home_prob / total, draw_prob / total, away_prob / total


def poisson_predict(home_elo, away_elo, venue="neutral"):
    ph, pd, pa = elo_to_probs(home_elo, away_elo, venue)
    lambda_home = 2.5 * (ph ** 0.85)
    lambda_away = 2.5 * (pa ** 0.85)
    max_goals = 8
    score_probs = {}
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = poisson_pmf(i, lambda_home) * poisson_pmf(j, lambda_away)
            score_probs[f"{i}-{j}"] = p
    home_win = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) > int(s.split("-")[1]))
    draw = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) == int(s.split("-")[1]))
    away_win = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) < int(s.split("-")[1]))
    total = home_win + draw + away_win
    if total > 0:
        home_win /= total
        draw /= total
        away_win /= total
    sorted_scores = sorted(score_probs.items(), key=lambda x: x[1], reverse=True)[:5]
    return home_win, draw, away_win, sorted_scores


def dixon_coles_tau_adjust(home_win, draw, away_win, rho=-0.13):
    draw_boost = draw * (0.195 * 0.3 + 0.13 * 0.3)
    draw += draw_boost
    total_field = home_win + away_win
    if total_field > 0:
        home_win -= draw_boost * (home_win / total_field)
        away_win -= draw_boost * (away_win / total_field)
    total = home_win + draw + away_win
    return home_win / total, draw / total, away_win / total


# ===================================================================
# v8.0 引擎 (旧版 — 固定blend_weight=0.50, 无拉伸, 无博彩融合)
# ===================================================================

def fused_predict_v8(h_elo, a_elo, venue="neutral"):
    """v8.0引擎: blend_weight=0.50, 无拉伸, 无博彩融合"""
    elo_gap = abs(h_elo - a_elo)
    elo_h, elo_d, elo_a = elo_to_probs(h_elo, a_elo, venue)
    pois_h, pois_d, pois_a, top_scores = poisson_predict(h_elo, a_elo, venue)
    pois_h, pois_d, pois_a = dixon_coles_tau_adjust(pois_h, pois_d, pois_a)

    fh = 0.45 * elo_h + 0.55 * pois_h
    fd = 0.45 * elo_d + 0.55 * pois_d
    fa = 0.45 * elo_a + 0.55 * pois_a
    total = fh + fd + fa
    fh, fd, fa = fh / total, fd / total, fa / total

    if max(fh, fa) < 0.40 and fd < 0.25:
        deficit = 0.25 - fd
        fd = 0.25
        if fh > fa:
            fh -= deficit * (fh / (fh + fa))
            fa -= deficit * (fa / (fh + fa))
        else:
            fa -= deficit * (fa / (fh + fa))
            fh -= deficit * (fh / (fh + fa))
        total = fh + fd + fa
        fh, fd, fa = fh / total, fd / total, fa / total

    bw = 0.50  # v8.0固定
    bd = adaptive_draw_prior(elo_gap)
    fd = bw * fd + (1 - bw) * bd
    total = fh + fd + fa
    fh, fd, fa = fh / total, fd / total, fa / total

    return fh, fd, fa, elo_gap


# ===================================================================
# v9.0 引擎 (A+B, 无博彩融合)
# ===================================================================

def fused_predict_v9_ab(h_elo, a_elo, venue="neutral"):
    """v9.0引擎(A+B): 自适应blend_weight + 概率拉伸, 无博彩融合"""
    elo_gap = abs(h_elo - a_elo)
    elo_h, elo_d, elo_a = elo_to_probs(h_elo, a_elo, venue)
    pois_h, pois_d, pois_a, top_scores = poisson_predict(h_elo, a_elo, venue)
    pois_h, pois_d, pois_a = dixon_coles_tau_adjust(pois_h, pois_d, pois_a)

    fh = 0.45 * elo_h + 0.55 * pois_h
    fd = 0.45 * elo_d + 0.55 * pois_d
    fa = 0.45 * elo_a + 0.55 * pois_a
    total = fh + fd + fa
    fh, fd, fa = fh / total, fd / total, fa / total

    if max(fh, fa) < 0.40 and fd < 0.25:
        deficit = 0.25 - fd
        fd = 0.25
        if fh > fa:
            fh -= deficit * (fh / (fh + fa))
            fa -= deficit * (fa / (fh + fa))
        else:
            fa -= deficit * (fa / (fh + fa))
            fh -= deficit * (fh / (fh + fa))
        total = fh + fd + fa
        fh, fd, fa = fh / total, fd / total, fa / total

    # v9.0-A: 自适应blend_weight
    bw = adaptive_blend_weight(elo_gap)
    bd = adaptive_draw_prior(elo_gap)
    fd = bw * fd + (1 - bw) * bd
    total = fh + fd + fa
    fh, fd, fa = fh / total, fd / total, fa / total

    # v9.0-B: 概率拉伸
    fh, fd, fa = probability_stretch((fh, fd, fa))

    return fh, fd, fa, elo_gap, bw


# ===================================================================
# v9.0 引擎 (A+B+C, 含博彩融合)
# ===================================================================

def fused_predict_v9_abc(h_elo, a_elo, venue="neutral",
                         oh=None, od=None, oa=None):
    """v9.0引擎(A+B+C): 自适应blend_weight + 概率拉伸 + 博彩融合"""
    fh, fd, fa, elo_gap, bw = fused_predict_v9_ab(h_elo, a_elo, venue)

    odds_info = None
    if oh and od and oa:
        odds_h, odds_d, odds_a = shin_devig(oh, od, oa)

        if elo_gap < 100:
            w_eng, w_odd = 0.80, 0.20
        elif elo_gap < 200:
            w_eng, w_odd = 0.65, 0.35
        elif elo_gap < 300:
            w_eng, w_odd = 0.50, 0.50
        else:
            w_eng, w_odd = 0.65, 0.35

        fused_h = w_eng * fh + w_odd * odds_h
        fused_d = w_eng * fd + w_odd * odds_d
        fused_a = w_eng * fa + w_odd * odds_a
        total = fused_h + fused_d + fused_a
        if total > 0:
            fh, fd, fa = fused_h / total, fused_d / total, fused_a / total

        odds_info = {
            "odds_probs": (round(odds_h, 4), round(odds_d, 4), round(odds_a, 4)),
            "weights": (w_eng, w_odd),
        }

    return fh, fd, fa, elo_gap, bw, odds_info


# ===================================================================
# 主分析
# ===================================================================

def main():
    print("=" * 110)
    print("  v9.0 博彩数据融合管道 — R3 6场验证")
    print("  对比: v8.0引擎 | v9.0(A+B) | v9.0(A+B+C) | 博彩")
    print("=" * 110)

    header = (f"{'#':>3} {'Match':<28} {'Score':>6} {'Res':>5} | {'Gap':>5} | "
              f"{'v8 H':>6} {'D':>6} {'A':>6} {'Brier':>7} | "
              f"{'v9AB H':>7} {'D':>6} {'A':>6} {'Brier':>7} | "
              f"{'v9ABC H':>8} {'D':>6} {'A':>6} {'Brier':>7} | "
              f"{'Odds H':>7} {'D':>6} {'A':>6} {'Brier':>7}")
    print(header)
    print("-" * 110)

    v8_briers = []
    v9ab_briers = []
    v9abc_briers = []
    odds_briers = []

    for (mid, home, away, hg, ag, h_elo, a_elo, venue, oh, od, oa) in R3_MATCHES:
        result = "home" if hg > ag else ("draw" if hg == ag else "away")

        # v8.0
        v8_h, v8_d, v8_a, gap = fused_predict_v8(h_elo, a_elo, venue)
        v8_b = brier_score(v8_h, v8_d, v8_a, result)
        v8_briers.append(v8_b)

        # v9.0 A+B
        v9ab_h, v9ab_d, v9ab_a, _, bw = fused_predict_v9_ab(h_elo, a_elo, venue)
        v9ab_b = brier_score(v9ab_h, v9ab_d, v9ab_a, result)
        v9ab_briers.append(v9ab_b)

        # v9.0 A+B+C
        v9abc_h, v9abc_d, v9abc_a, _, _, _ = fused_predict_v9_abc(h_elo, a_elo, venue, oh, od, oa)
        v9abc_b = brier_score(v9abc_h, v9abc_d, v9abc_a, result)
        v9abc_briers.append(v9abc_b)

        # 博彩
        odds_h_p, odds_d_p, odds_a_p = shin_devig(oh, od, oa)
        odds_b = brier_score(odds_h_p, odds_d_p, odds_a_p, result)
        odds_briers.append(odds_b)

        score = f"{hg}-{ag}"
        match_name = f"{home[:13]} vs {away[:13]}"

        print(f"{mid:>3} {match_name:<28} {score:>6} {result:>5} | {gap:>5.0f} | "
              f"{v8_h:>6.1%} {v8_d:>6.1%} {v8_a:>6.1%} {v8_b:>7.4f} | "
              f"{v9ab_h:>7.1%} {v9ab_d:>6.1%} {v9ab_a:>6.1%} {v9ab_b:>7.4f} | "
              f"{v9abc_h:>8.1%} {v9abc_d:>6.1%} {v9abc_a:>6.1%} {v9abc_b:>7.4f} | "
              f"{odds_h_p:>7.1%} {odds_d_p:>6.1%} {odds_a_p:>6.1%} {odds_b:>7.4f}")

    print("-" * 110)
    n = len(R3_MATCHES)

    print(f"\n  === R3 6场 Brier对比 ===")
    print(f"  v8.0引擎:        {sum(v8_briers) / n:.4f}")
    print(f"  v9.0(A+B):       {sum(v9ab_briers) / n:.4f}  (vs v8.0: {sum(v9ab_briers) / n - sum(v8_briers) / n:+.4f})")
    print(f"  v9.0(A+B+C):     {sum(v9abc_briers) / n:.4f}  (vs v8.0: {sum(v9abc_briers) / n - sum(v8_briers) / n:+.4f})")
    print(f"  博彩:            {sum(odds_briers) / n:.4f}")

    # 逐场胜出统计
    v9ab_wins = sum(1 for a, b in zip(v9ab_briers, v8_briers) if a < b)
    v9abc_wins = sum(1 for a, b in zip(v9abc_briers, v8_briers) if a < b)
    v9abc_vs_odds = sum(1 for a, b in zip(v9abc_briers, odds_briers) if a < b)

    print(f"\n  === 逐场胜出 ===")
    print(f"  v9.0(A+B) vs v8.0:      {v9ab_wins}/{n} 场更优")
    print(f"  v9.0(A+B+C) vs v8.0:    {v9abc_wins}/{n} 场更优")
    print(f"  v9.0(A+B+C) vs 博彩:    {v9abc_vs_odds}/{n} 场更优")

    # 最大概率对比
    print(f"\n  === 最大预测概率对比 ===")
    v8_maxes = [max(fused_predict_v8(h, a, v)[0:3]) for _, _, _, h, a, v in
                [(m[0], m[1], m[2], m[5], m[6], m[7]) for m in R3_MATCHES]]
    v9ab_maxes = []
    v9abc_maxes = []
    for (_, _, _, h, a, v) in [(m[0], m[1], m[2], m[5], m[6], m[7]) for m in R3_MATCHES]:
        p = fused_predict_v9_ab(h, a, v)
        v9ab_maxes.append(max(p[0:3]))
    for (mid, home, away, hg, ag, h, a, v, oh, od, oa) in R3_MATCHES:
        p = fused_predict_v9_abc(h, a, v, oh, od, oa)
        v9abc_maxes.append(max(p[0:3]))
    odds_maxes = [max(shin_devig(m[8], m[9], m[10])) for m in R3_MATCHES]

    print(f"  v8.0引擎:        均值={sum(v8_maxes) / n:.1%} 极值={max(v8_maxes):.1%}")
    print(f"  v9.0(A+B):       均值={sum(v9ab_maxes) / n:.1%} 极值={max(v9ab_maxes):.1%}")
    print(f"  v9.0(A+B+C):     均值={sum(v9abc_maxes) / n:.1%} 极值={max(v9abc_maxes):.1%}")
    print(f"  博彩:            均值={sum(odds_maxes) / n:.1%} 极值={max(odds_maxes):.1%}")

    # 详细分析
    print(f"\n  === 关键场次分析 ===")
    for (mid, home, away, hg, ag, h_elo, a_elo, venue, oh, od, oa) in R3_MATCHES:
        result = "home" if hg > ag else ("draw" if hg == ag else "away")
        v8_h, v8_d, v8_a, gap = fused_predict_v8(h_elo, a_elo, venue)
        v9abc_h, v9abc_d, v9abc_a, _, bw, oinfo = fused_predict_v9_abc(h_elo, a_elo, venue, oh, od, oa)

        v8_max = max(v8_h, v8_d, v8_a)
        v9_max = max(v9abc_h, v9abc_d, v9abc_a)
        if v9_max - v8_max > 0.05:
            print(f"  #{mid} {home} vs {away}: v8max={v8_max:.1%} → v9max={v9_max:.1%} (+{(v9_max - v8_max):.1%}) "
                  f"[bw={bw}, fusion={oinfo['weights'] if oinfo else 'N/A'}]")


if __name__ == "__main__":
    main()
