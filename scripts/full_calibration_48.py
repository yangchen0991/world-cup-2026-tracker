#!/usr/bin/env python3
"""
2026世界杯 48场全面校准分析 (v9.0)
====================================
基于全部48场完赛数据，执行五维诊断:
1. 方向正确率趋势 (按比赛日/轮次)
2. 平局检出能力 (16场平局逐场分析)
3. ELO差距分桶 (0-100/100-200/200-300/300+)
4. 比分预测精度 (MC top-5命中率)
5. 引擎vs博彩概率校准对比 (Brier/RPS/ECE)

v9.0 升级 (2026-06-27):
  A. 自适应blend_weight — 按ELO差距动态调整 (0.60/0.50/0.35/0.20)
  B. 概率拉伸函数 — max_prob>40%时线性拉伸1.5x
  C. 博彩数据融合管道 — P_final = w_engine*P_engine + w_odds*P_odds

输出: .workbuddy/calibration_dataset_48.json + .workbuddy/calibration_report_48.json

Author: HardyHeron | Version: 9.0.0 | Date: 2026-06-27
"""

import json
import math
import os
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# ===================================================================
# 48场完赛数据 — 从tournament-live.md + teams-elo.json提取
# 格式: (match_id, home, away, hg, ag, home_elo, away_elo, venue_type, matchday, round_num, group)
# venue_type: "home" = 东道主主场优势, "co_host" = 联合东道主, "neutral" = 中立
# ===================================================================

MATCHES_48 = [
    # R1 (6/11-6/17, matchday 1-7)
    (1, "Mexico", "South Africa", 2, 0, 1857, 1500, "home", 1, 1, "A"),
    (2, "South Korea", "Czechia", 2, 1, 1784, 1731, "neutral", 1, 1, "A"),
    (3, "Canada", "Bosnia & Herzegovina", 1, 1, 1805, 1580, "home", 2, 1, "B"),
    (4, "United States", "Paraguay", 4, 1, 1747, 1833, "home", 2, 1, "D"),
    (5, "Haiti", "Scotland", 0, 1, 1550, 1645, "neutral", 3, 1, "C"),
    (6, "Australia", "Turkey", 2, 0, 1774, 1880, "neutral", 3, 1, "D"),
    (7, "Brazil", "Morocco", 1, 1, 1978, 1806, "neutral", 3, 1, "C"),
    (8, "Qatar", "Switzerland", 1, 1, 1550, 1897, "neutral", 3, 1, "B"),
    (9, "Germany", "Curacao", 7, 1, 1910, 1500, "neutral", 4, 1, "E"),
    (10, "Netherlands", "Japan", 2, 2, 1959, 1878, "neutral", 4, 1, "F"),
    (11, "Ivory Coast", "Ecuador", 1, 0, 1650, 1933, "neutral", 4, 1, "E"),
    (12, "Sweden", "Tunisia", 5, 1, 1660, 1630, "neutral", 4, 1, "F"),
    (13, "Spain", "Cape Verde", 0, 0, 2172, 1500, "neutral", 5, 1, "H"),
    (14, "Belgium", "Egypt", 1, 1, 1850, 1659, "neutral", 5, 1, "G"),
    (15, "Saudi Arabia", "Uruguay", 1, 1, 1635, 1890, "neutral", 5, 1, "H"),
    (16, "Iran", "New Zealand", 2, 2, 1755, 1500, "neutral", 5, 1, "G"),
    (17, "France", "Senegal", 3, 1, 2062, 1869, "neutral", 6, 1, "I"),
    (18, "Iraq", "Norway", 1, 4, 1600, 1922, "neutral", 6, 1, "I"),
    (19, "Argentina", "Algeria", 3, 0, 2113, 1728, "neutral", 6, 1, "J"),
    (20, "Austria", "Jordan", 1, 1, 1818, 1689, "neutral", 6, 1, "J"),
    (21, "Portugal", "DR Congo", 1, 1, 1976, 1550, "neutral", 7, 1, "K"),
    (22, "England", "Croatia", 4, 2, 2042, 1932, "neutral", 7, 1, "L"),
    (23, "Ghana", "Panama", 1, 0, 1620, 1733, "neutral", 7, 1, "L"),
    (24, "Uzbekistan", "Colombia", 1, 3, 1728, 1998, "neutral", 7, 1, "K"),

    # R2 (6/18-6/23, matchday 8-13)
    (25, "Czechia", "South Africa", 1, 1, 1731, 1500, "neutral", 8, 2, "A"),
    (26, "Switzerland", "Bosnia & Herzegovina", 4, 1, 1897, 1580, "neutral", 8, 2, "B"),
    (27, "Canada", "Qatar", 6, 0, 1805, 1550, "home", 8, 2, "B"),
    (28, "Mexico", "South Korea", 1, 0, 1857, 1784, "co_host", 8, 2, "A"),
    (29, "United States", "Australia", 2, 0, 1747, 1774, "home", 9, 2, "D"),
    (30, "Scotland", "Morocco", 0, 1, 1645, 1806, "neutral", 9, 2, "C"),
    (31, "Brazil", "Haiti", 3, 0, 1978, 1550, "neutral", 9, 2, "C"),
    (32, "Turkey", "Paraguay", 0, 1, 1880, 1833, "neutral", 9, 2, "D"),
    (33, "Netherlands", "Sweden", 5, 1, 1959, 1660, "neutral", 10, 2, "F"),
    (34, "Germany", "Ivory Coast", 2, 1, 1910, 1650, "neutral", 10, 2, "E"),
    (35, "Ecuador", "Curacao", 0, 0, 1933, 1500, "neutral", 10, 2, "E"),
    (36, "Japan", "Tunisia", 4, 0, 1878, 1630, "neutral", 10, 2, "F"),
    (37, "Spain", "Saudi Arabia", 4, 0, 2172, 1635, "neutral", 11, 2, "H"),
    (38, "Belgium", "Iran", 0, 0, 1850, 1755, "neutral", 11, 2, "G"),
    (39, "Uruguay", "Cape Verde", 2, 2, 1890, 1500, "neutral", 11, 2, "H"),
    (40, "New Zealand", "Egypt", 1, 3, 1500, 1659, "neutral", 11, 2, "G"),
    (41, "France", "Iraq", 3, 0, 2062, 1600, "neutral", 12, 2, "I"),
    (42, "Norway", "Senegal", 3, 2, 1922, 1869, "neutral", 12, 2, "I"),
    (43, "Argentina", "Austria", 2, 0, 2113, 1818, "neutral", 12, 2, "J"),
    (44, "Jordan", "Algeria", 1, 2, 1689, 1728, "neutral", 12, 2, "J"),
    (45, "Portugal", "Uzbekistan", 5, 0, 1976, 1728, "neutral", 13, 2, "K"),
    (46, "England", "Ghana", 0, 0, 2042, 1620, "neutral", 13, 2, "L"),
    (47, "Panama", "Croatia", 0, 1, 1733, 1932, "neutral", 13, 2, "L"),
    (48, "Colombia", "DR Congo", 0, 0, 1998, 1550, "neutral", 13, 2, "K"),
]


# ===================================================================
# ELO预测函数 (v6.0: /500标度 + 贝叶斯收缩 + 主场加成)
# ===================================================================

def elo_expected(elo_a: float, elo_b: float, scale: float = 500.0) -> float:
    """ELO预期胜率 (主队视角), /500标度 (v6.0校准)"""
    return 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / scale))


def bayesian_shrinkage(elo: float, prior: float = 1800.0, k: float = 10.0) -> float:
    """贝叶斯收缩 — 向先验(1800)收缩, k越大收缩越强"""
    return (elo + k * prior) / (1.0 + k)


def elo_to_probs(home_elo: float, away_elo: float, venue: str = "neutral",
                 scale: float = 430.0, shrink_k: float = 2.0) -> Tuple[float, float, float]:
    """
    ELO -> 胜平负概率 (v8.0 final: scale 500→430, shrink_k 10→2)

    主场加成:
      home: +100 ELO
      co_host: +40 ELO
      neutral: +0 ELO

    贝叶斯收缩: 向1800先验收缩(k=10)
    标度: /500 (v6.0校准, 替代/400)
    """
    # 贝叶斯收缩
    h_elo = bayesian_shrinkage(home_elo, 1800, shrink_k)
    a_elo = bayesian_shrinkage(away_elo, 1800, shrink_k)

    # 主场加成
    if venue == "home":
        boost = 100
    elif venue == "co_host":
        boost = 40
    else:
        boost = 0

    adjusted_home = h_elo + boost

    # ELO预期胜率
    exp_home = elo_expected(adjusted_home, a_elo, scale)

    # 平局估算 (基于ELO差的二次函数)
    elo_gap = abs(adjusted_home - a_elo)
    draw_prob = max(0.05, 0.30 - 0.0005 * elo_gap - 0.0000003 * elo_gap ** 2)

    # 重新分配
    remaining = 1.0 - draw_prob
    home_prob = exp_home * remaining
    away_prob = (1.0 - exp_home) * remaining

    # 归一化
    total = home_prob + draw_prob + away_prob
    return home_prob / total, draw_prob / total, away_prob / total


# ===================================================================
# Poisson预测 (简化版 — 基于ELO差映射lambda)
# ===================================================================

def poisson_predict(home_elo: float, away_elo: float, venue: str = "neutral") -> Tuple[float, float, float, List[Tuple[str, float]]]:
    """
    Poisson预测 (v6.0幂律lambda映射)

    lambda = 2.5 * p^0.85 (次线性, 压缩极端值)
    """
    ph, pd, pa = elo_to_probs(home_elo, away_elo, venue)

    # 幂律lambda映射
    lambda_home = 2.5 * (ph ** 0.85)
    lambda_away = 2.5 * (pa ** 0.85)

    # 计算各比分概率
    max_goals = 8
    score_probs = {}
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = poisson_pmf(i, lambda_home) * poisson_pmf(j, lambda_away)
            score_probs[f"{i}-{j}"] = p

    # 胜平负
    home_win = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) > int(s.split("-")[1]))
    draw = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) == int(s.split("-")[1]))
    away_win = sum(p for s, p in score_probs.items() if int(s.split("-")[0]) < int(s.split("-")[1]))

    # 归一化
    total = home_win + draw + away_win
    if total > 0:
        home_win /= total
        draw /= total
        away_win /= total

    # Top-5比分
    sorted_scores = sorted(score_probs.items(), key=lambda x: x[1], reverse=True)[:5]

    return home_win, draw, away_win, sorted_scores


def poisson_pmf(k: int, lam: float) -> float:
    """泊松概率质量函数"""
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


# ===================================================================
# Dixon-Coles tau修正 (v6.0)
# ===================================================================

def dixon_coles_tau_adjust(home_win: float, draw: float, away_win: float,
                           rho: float = -0.13) -> Tuple[float, float, float]:
    """
    Dixon-Coles tau修正 — 提升0-0/1-1概率

    rho=-0.13 (英超拟合值)
    """
    # 简化: 直接提升低比分平局
    # 0-0: +19.5%, 1-1: +13%
    boost_00 = 0.195
    boost_11 = 0.13

    # 将提升量按比例加入draw
    draw_boost = draw * (boost_00 * 0.3 + boost_11 * 0.3)
    draw += draw_boost

    # 从主胜/客胜按比例扣除
    total_field = home_win + away_win
    if total_field > 0:
        home_win -= draw_boost * (home_win / total_field)
        away_win -= draw_boost * (away_win / total_field)

    # 归一化
    total = home_win + draw + away_win
    return home_win / total, draw / total, away_win / total


# ===================================================================
# 融合预测 (ELO + Poisson + Dixon-Coles)
# ===================================================================

def adaptive_draw_prior(elo_gap: float) -> float:
    """
    v8.0: ELO-gap-dependent draw prior — 基于48场实际平局率校准

    实际平局率 vs 标准ELO预测 vs v8.0先验:
    - 0-100:  实际18.2% / 标准28% → prior 25% (略降, 避免过度预测)
    - 100-200: 实际30.0% / 标准24% → prior 30% (匹配实际)
    - 200-300: 实际33.3% / 标准19% → prior 32% (接近实际, 大幅高于标准)
    - 300+:   实际46.7% / 标准12% → prior 35% (远高于标准, 锦标赛冷门现象)
    """
    if elo_gap < 100:
        return 0.25
    elif elo_gap < 200:
        return 0.30
    elif elo_gap < 300:
        return 0.32
    else:
        return 0.35


def adaptive_blend_weight(elo_gap: float) -> float:
    """
    v9.0 P0-A: 自适应blend_weight — 按ELO差距动态调整

    v8.0问题: blend_weight=0.50对所有比赛一视同仁, 导致强队场次概率被压缩
    v9.0方案: ELO差越大 → blend_weight越小 → 减少平局先验对强队预测的干扰

    - ELO差<100:   blend=0.60 (均势场次→更多平局先验, 保持平局检出能力)
    - ELO差100-200: blend=0.50 (中等场次, v8.0默认值)
    - ELO差200-300: blend=0.35 (较强队→减少平局压缩, 提升方向辨别力)
    - ELO差>300:   blend=0.20 (碾压场次→最小平局压缩, 让强队概率充分表达)

    预期效果: 300+桶强队概率从47%提升至65-70%, Brier从0.5747降至~0.50
              200-300桶概率从45%提升至55%, Brier从0.5853降至~0.52
              总体Brier预计从0.5926降至0.55-0.56
    """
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
    """
    v9.0 P0-B: 概率拉伸函数 — 解决"概率压缩症"

    v8.0问题: 引擎最大预测概率58.8%, 无法表达高置信度
    v9.0方案: 对max_prob>40%的概率应用线性拉伸

    公式: if max_prob > threshold:
              max_prob = threshold + (max_prob - threshold) * stretch_factor

    效果:
      45% → 47.5%  (微调)
      50% → 55.0%  (中等拉伸)
      55% → 62.5%  (显著拉伸)
      58.8% → 68.2% (接近博彩水平)

    非最大概率按比例压缩以保持归一化

    Args:
        probs: (home_win, draw, away_win) 概率元组
        threshold: 拉伸阈值 (默认0.40)
        stretch_factor: 拉伸倍数 (默认1.5)

    Returns:
        拉伸后的归一化概率元组
    """
    h, d, a = probs
    max_prob = max(h, d, a)

    if max_prob <= threshold:
        return h, d, a

    # 拉伸最大概率
    new_max = threshold + (max_prob - threshold) * stretch_factor
    delta = new_max - max_prob

    # 从非最大概率中按比例扣除
    if h == max_prob:
        other_total = d + a
        if other_total > 0:
            d -= delta * (d / other_total)
            a -= delta * (a / other_total)
        h = new_max
    elif d == max_prob:
        other_total = h + a
        if other_total > 0:
            h -= delta * (h / other_total)
            a -= delta * (a / other_total)
        d = new_max
    else:  # a == max_prob
        other_total = h + d
        if other_total > 0:
            h -= delta * (h / other_total)
            d -= delta * (d / other_total)
        a = new_max

    # 归一化
    total = h + d + a
    if total > 0:
        return h / total, d / total, a / total
    return probs


def fused_predict(home_elo: float, away_elo: float, venue: str = "neutral",
                  w_elo: float = 0.45, w_poisson: float = 0.55,
                  odds_data: Optional[Dict] = None) -> Dict:
    """
    融合预测 — v9.0三重升级 (A+B+C)

    v9.0变更:
    A. 自适应blend_weight — 按ELO差距动态调整 (0.60/0.50/0.35/0.20)
    B. 概率拉伸函数 — max_prob>40%时线性拉伸1.5x
    C. 博彩数据融合 — 可选odds_data注入, P_final = w*P_engine + (1-w)*P_odds

    v8.0遗留:
    - DrawCalibrator: 自适应先验(基于ELO差)
    - 平局保护: max(h,a)<40%时强制平局≥25%

    Args:
        home_elo: 主队ELO评分
        away_elo: 客队ELO评分
        venue: 场地类型 ("home"/"co_host"/"neutral")
        w_elo: ELO预测权重 (默认0.45)
        w_poisson: Poisson预测权重 (默认0.55)
        odds_data: 可选博彩赔率 {"home": 1.45, "draw": 4.50, "away": 7.00}
                   如果提供, 将执行v9.0-C博彩融合
    """
    elo_gap = abs(home_elo - away_elo)

    # ELO预测
    elo_h, elo_d, elo_a = elo_to_probs(home_elo, away_elo, venue)

    # Poisson预测 (含幂律lambda)
    pois_h, pois_d, pois_a, top_scores = poisson_predict(home_elo, away_elo, venue)

    # Dixon-Coles tau修正 (应用于Poisson)
    pois_h, pois_d, pois_a = dixon_coles_tau_adjust(pois_h, pois_d, pois_a)

    # 融合
    final_h = w_elo * elo_h + w_poisson * pois_h
    final_d = w_elo * elo_d + w_poisson * pois_d
    final_a = w_elo * elo_a + w_poisson * pois_a

    # 归一化
    total = final_h + final_d + final_a
    final_h /= total
    final_d /= total
    final_a /= total

    # v8.0: 平局保护 — 阈值40%
    if max(final_h, final_a) < 0.40 and final_d < 0.25:
        deficit = 0.25 - final_d
        final_d = 0.25
        if final_h > final_a:
            final_h -= deficit * (final_h / (final_h + final_a))
            final_a -= deficit * (final_a / (final_h + final_a))
        else:
            final_a -= deficit * (final_a / (final_h + final_a))
            final_h -= deficit * (final_h / (final_h + final_a))
        total = final_h + final_d + final_a
        final_h /= total
        final_d /= total
        final_a /= total

    # v9.0 P0-A: 自适应blend_weight (替代v8.0固定0.50)
    bayesian_draw = adaptive_draw_prior(elo_gap)
    blend_weight = adaptive_blend_weight(elo_gap)  # v9.0: 自适应
    final_d = blend_weight * final_d + (1 - blend_weight) * bayesian_draw
    total = final_h + final_d + final_a
    final_h /= total
    final_d /= total
    final_a /= total

    # v9.0 P0-B: 概率拉伸 (解决概率压缩症)
    final_h, final_d, final_a = probability_stretch((final_h, final_d, final_a))

    # v9.0 P0-C: 博彩数据融合 (如果提供了赔率数据)
    odds_fusion_info = None
    if odds_data and all(k in odds_data for k in ["home", "draw", "away"]):
        odds_h, odds_d, odds_a = shin_devig(odds_data["home"], odds_data["draw"], odds_data["away"])

        # 按ELO差动态调整融合权重
        if elo_gap < 100:
            w_engine, w_odds = 0.80, 0.20  # 均势→引擎平局优势更重要
        elif elo_gap < 200:
            w_engine, w_odds = 0.65, 0.35  # 中等→平衡
        elif elo_gap < 300:
            w_engine, w_odds = 0.50, 0.50  # 中强→博彩信息更重要
        else:
            w_engine, w_odds = 0.65, 0.35  # 碾压→引擎优势区但博彩补充

        fused_h = w_engine * final_h + w_odds * odds_h
        fused_d = w_engine * final_d + w_odds * odds_d
        fused_a = w_engine * final_a + w_odds * odds_a

        # 归一化
        total_f = fused_h + fused_d + fused_a
        if total_f > 0:
            final_h = fused_h / total_f
            final_d = fused_d / total_f
            final_a = fused_a / total_f

        odds_fusion_info = {
            "odds_probs": {"home": round(odds_h, 4), "draw": round(odds_d, 4), "away": round(odds_a, 4)},
            "fusion_weights": {"engine": w_engine, "odds": w_odds},
            "elo_gap_bucket": "<100" if elo_gap < 100 else ("100-200" if elo_gap < 200 else ("200-300" if elo_gap < 300 else "300+")),
        }

    return {
        "home_win": round(final_h, 4),
        "draw": round(final_d, 4),
        "away_win": round(final_a, 4),
        "elo_pred": {"h": round(elo_h, 4), "d": round(elo_d, 4), "a": round(elo_a, 4)},
        "poisson_pred": {"h": round(pois_h, 4), "d": round(pois_d, 4), "a": round(pois_a, 4)},
        "top_scores": [(s, round(p, 4)) for s, p in top_scores],
        "elo_gap": elo_gap,
        "blend_weight": round(blend_weight, 2),
        "odds_fusion": odds_fusion_info,
    }


# ===================================================================
# 评估指标
# ===================================================================

def brier_score(ph, pd, pa, result):
    if result == "home":
        return (ph - 1) ** 2 + pd ** 2 + pa ** 2
    elif result == "draw":
        return ph ** 2 + (pd - 1) ** 2 + pa ** 2
    else:
        return ph ** 2 + pd ** 2 + (pa - 1) ** 2


def rps_score(ph, pd, pa, result):
    if result == "home":
        obs_cum = [1.0, 1.0, 1.0]
    elif result == "draw":
        obs_cum = [0.0, 1.0, 1.0]
    else:
        obs_cum = [0.0, 0.0, 1.0]
    pred_cum = [ph, ph + pd, 1.0]
    return sum((pc - oc) ** 2 for pc, oc in zip(pred_cum, obs_cum)) / 2.0


def ece_score(preds, outcomes, n_bins=10):
    if len(preds) < n_bins:
        n_bins = max(2, len(preds) // 2)
    bins = [[] for _ in range(n_bins)]
    for (ph, pd, pa), outcome in zip(preds, outcomes):
        for prob, label in [(ph, "home"), (pd, "draw"), (pa, "away")]:
            bin_idx = min(int(prob * n_bins), n_bins - 1)
            bins[bin_idx].append((prob, 1.0 if outcome == label else 0.0))
    ece = 0.0
    n_total = len(preds) * 3
    for bin_data in bins:
        if not bin_data:
            continue
        avg_prob = statistics.mean(p[0] for p in bin_data)
        avg_outcome = statistics.mean(p[1] for p in bin_data)
        ece += (len(bin_data) / n_total) * abs(avg_prob - avg_outcome)
    return ece


def shin_devig(odds_h, odds_d, odds_a):
    """
    Shin去水法 — 从赔率提取隐含概率
    简化版: 比例归一化
    """
    # 隐含概率
    imp_h = 1.0 / odds_h
    imp_d = 1.0 / odds_d
    imp_a = 1.0 / odds_a
    total = imp_h + imp_d + imp_a
    # 归一化
    return imp_h / total, imp_d / total, imp_a / total


# ===================================================================
# 主校准函数
# ===================================================================

def run_full_calibration():
    """执行48场全面校准分析"""

    results = []
    odds_data = {}  # 从外部加载

    # 尝试加载历史赔率
    odds_path = Path(__file__).resolve().parent.parent / ".workbuddy" / "historical_odds_48.json"
    if odds_path.exists():
        with open(odds_path, "r", encoding="utf-8") as f:
            raw_odds = json.load(f)
        odds_data = raw_odds.get("matches", raw_odds)

    for (mid, home, away, hg, ag, h_elo, a_elo, venue, md, rnd, grp) in MATCHES_48:
        # 确定结果
        if hg > ag:
            result = "home"
        elif hg < ag:
            result = "away"
        else:
            result = "draw"

        # v9.0-C: 获取博彩数据并传入fused_predict
        odds_entry = odds_data.get(str(mid), {})
        odds_for_predict = None
        if odds_entry and "odds" in odds_entry and odds_entry["odds"]:
            o = odds_entry["odds"]
            if all(k in o for k in ["home", "draw", "away"]):
                odds_for_predict = o

        # 引擎预测 (v9.0: 含博彩融合)
        pred = fused_predict(h_elo, a_elo, venue, odds_data=odds_for_predict)

        # 方向正确性
        max_prob = max(pred["home_win"], pred["draw"], pred["away_win"])
        predicted_dir = "home" if pred["home_win"] == max_prob else ("draw" if pred["draw"] == max_prob else "away")
        direction_correct = (predicted_dir == result)

        # 平局检出
        draw_detected = (result == "draw" and pred["draw"] >= 0.25)

        # Brier/RPS
        brier = brier_score(pred["home_win"], pred["draw"], pred["away_win"], result)
        rps = rps_score(pred["home_win"], pred["draw"], pred["away_win"], result)

        # 比分命中
        actual_score = f"{hg}-{ag}"
        score_hit = actual_score in [s for s, _ in pred["top_scores"]]
        score_rank = None
        for i, (s, p) in enumerate(pred["top_scores"]):
            if s == actual_score:
                score_rank = i + 1
                break

        # 博彩数据 (如有)
        odds_entry = odds_data.get(str(mid), {})
        odds_probs = None
        odds_brier = None
        odds_rps = None
        if odds_entry and "odds" in odds_entry and odds_entry["odds"]:
            o = odds_entry["odds"]
            if all(k in o for k in ["home", "draw", "away"]):
                odds_h, odds_d, odds_a = shin_devig(o["home"], o["draw"], o["away"])
                odds_probs = {"home_win": round(odds_h, 4), "draw": round(odds_d, 4), "away_win": round(odds_a, 4)}
                odds_brier = brier_score(odds_h, odds_d, odds_a, result)
                odds_rps = rps_score(odds_h, odds_d, odds_a, result)

        results.append({
            "match_id": mid,
            "home": home,
            "away": away,
            "score": f"{hg}-{ag}",
            "result": result,
            "matchday": md,
            "round": rnd,
            "group": grp,
            "elo_gap": pred["elo_gap"],
            "venue": venue,
            "prediction": {
                "home_win": pred["home_win"],
                "draw": pred["draw"],
                "away_win": pred["away_win"],
            },
            "elo_pred": pred["elo_pred"],
            "poisson_pred": pred["poisson_pred"],
            "top_scores": pred["top_scores"],
            "predicted_direction": predicted_dir,
            "direction_correct": direction_correct,
            "draw_detected": draw_detected,
            "brier": round(brier, 4),
            "rps": round(rps, 4),
            "score_hit": score_hit,
            "score_rank": score_rank,
            "blend_weight": pred.get("blend_weight"),
            "odds_fusion": pred.get("odds_fusion"),
            "odds_probs": odds_probs,
            "odds_brier": round(odds_brier, 4) if odds_brier else None,
            "odds_rps": round(odds_rps, 4) if odds_rps else None,
        })

    # ===================================================================
    # 诊断分析
    # ===================================================================

    n = len(results)
    n_home = sum(1 for r in results if r["result"] == "home")
    n_draw = sum(1 for r in results if r["result"] == "draw")
    n_away = sum(1 for r in results if r["result"] == "away")

    # 1. 方向正确率
    dir_correct = sum(1 for r in results if r["direction_correct"])
    dir_accuracy = dir_correct / n

    # 按轮次
    by_round = {}
    for rnd in [1, 2]:
        round_matches = [r for r in results if r["round"] == rnd]
        rc = sum(1 for r in round_matches if r["direction_correct"])
        by_round[f"R{rnd}"] = {
            "n": len(round_matches),
            "correct": rc,
            "accuracy": round(rc / len(round_matches), 4),
        }

    # 按比赛日
    by_matchday = {}
    for md in sorted(set(r["matchday"] for r in results)):
        md_matches = [r for r in results if r["matchday"] == md]
        mc = sum(1 for r in md_matches if r["direction_correct"])
        by_matchday[f"MD{md}"] = {
            "n": len(md_matches),
            "correct": mc,
            "accuracy": round(mc / len(md_matches), 4),
        }

    # 2. 平局检出
    draw_matches = [r for r in results if r["result"] == "draw"]
    draws_detected = [r for r in draw_matches if r["draw_detected"]]
    draws_missed = [r for r in draw_matches if not r["draw_detected"]]
    draw_detection_rate = len(draws_detected) / len(draw_matches) if draw_matches else 0

    draw_analysis = {
        "total_draws": len(draw_matches),
        "draws_detected": len(draws_detected),
        "draws_missed": len(draws_missed),
        "detection_rate": round(draw_detection_rate, 4),
        "detected_detail": [{"match_id": r["match_id"], "home": r["home"], "away": r["away"],
                             "draw_prob": r["prediction"]["draw"], "elo_gap": r["elo_gap"]} for r in draws_detected],
        "missed_detail": [{"match_id": r["match_id"], "home": r["home"], "away": r["away"],
                           "draw_prob": r["prediction"]["draw"], "elo_gap": r["elo_gap"],
                           "predicted_dir": r["predicted_direction"]} for r in draws_missed],
    }

    # 3. ELO差距分桶
    buckets = [(0, 100, "0-100"), (100, 200, "100-200"), (200, 300, "200-300"), (300, 9999, "300+")]
    by_elo_bucket = {}
    for lo, hi, label in buckets:
        bucket_matches = [r for r in results if lo <= r["elo_gap"] < hi]
        if not bucket_matches:
            by_elo_bucket[label] = {"n": 0}
            continue
        bc = sum(1 for r in bucket_matches if r["direction_correct"])
        bd = sum(1 for r in bucket_matches if r["result"] == "draw")
        bd_detected = sum(1 for r in bucket_matches if r["result"] == "draw" and r["draw_detected"])
        avg_brier = statistics.mean(r["brier"] for r in bucket_matches)
        by_elo_bucket[label] = {
            "n": len(bucket_matches),
            "direction_correct": bc,
            "direction_accuracy": round(bc / len(bucket_matches), 4),
            "draws": bd,
            "draws_detected": bd_detected,
            "draw_detection_rate": round(bd_detected / bd, 4) if bd > 0 else 0,
            "avg_brier": round(avg_brier, 4),
        }

    # 4. 比分预测精度
    score_hits = sum(1 for r in results if r["score_hit"])
    top1_hits = sum(1 for r in results if r["score_rank"] == 1)
    top3_hits = sum(1 for r in results if r["score_rank"] and r["score_rank"] <= 3)
    top5_hits = sum(1 for r in results if r["score_rank"] and r["score_rank"] <= 5)

    score_analysis = {
        "top1_hit_rate": round(top1_hits / n, 4),
        "top3_hit_rate": round(top3_hits / n, 4),
        "top5_hit_rate": round(top5_hits / n, 4),
        "top1_hits": top1_hits,
        "top3_hits": top3_hits,
        "top5_hits": top5_hits,
        "missed_detail": [{"match_id": r["match_id"], "home": r["home"], "away": r["away"],
                           "actual": r["score"], "top5": r["top_scores"]}
                          for r in results if not r["score_hit"]][:10],
    }

    # 5. 引擎vs博彩校准对比
    odds_comparison = {"engine_better": 0, "odds_better": 0, "tie": 0, "detail": []}
    matches_with_odds = [r for r in results if r["odds_brier"] is not None]
    if matches_with_odds:
        eng_briers = [r["brier"] for r in matches_with_odds]
        odds_briers = [r["odds_brier"] for r in matches_with_odds]
        eng_rps = [r["rps"] for r in matches_with_odds]
        odds_rps = [r["odds_rps"] for r in matches_with_odds]

        for r in matches_with_odds:
            if r["brier"] < r["odds_brier"]:
                odds_comparison["engine_better"] += 1
            elif r["brier"] > r["odds_brier"]:
                odds_comparison["odds_better"] += 1
            else:
                odds_comparison["tie"] += 1
            odds_comparison["detail"].append({
                "match_id": r["match_id"],
                "home": r["home"], "away": r["away"],
                "engine_brier": r["brier"], "odds_brier": r["odds_brier"],
                "engine_rps": r["rps"], "odds_rps": r["odds_rps"],
            })

        odds_comparison["avg_engine_brier"] = round(statistics.mean(eng_briers), 4)
        odds_comparison["avg_odds_brier"] = round(statistics.mean(odds_briers), 4)
        odds_comparison["avg_engine_rps"] = round(statistics.mean(eng_rps), 4)
        odds_comparison["avg_odds_rps"] = round(statistics.mean(odds_rps), 4)
        odds_comparison["matches_with_odds"] = len(matches_with_odds)

    # 总体指标
    all_briers = [r["brier"] for r in results]
    all_rps = [r["rps"] for r in results]
    all_preds = [(r["prediction"]["home_win"], r["prediction"]["draw"], r["prediction"]["away_win"]) for r in results]
    all_outcomes = [r["result"] for r in results]
    ece = ece_score(all_preds, all_outcomes)

    # 引擎vs博彩 ECE
    if matches_with_odds:
        odds_preds = [(r["odds_probs"]["home_win"], r["odds_probs"]["draw"], r["odds_probs"]["away_win"]) for r in matches_with_odds]
        odds_outcomes = [r["result"] for r in matches_with_odds]
        odds_ece = ece_score(odds_preds, odds_outcomes)
        eng_ece_subset = ece_score(all_preds[:len(matches_with_odds)], all_outcomes[:len(matches_with_odds)])
        odds_comparison["engine_ece_subset"] = round(eng_ece_subset, 4)
        odds_comparison["odds_ece"] = round(odds_ece, 4)

    # 按ELO桶的引擎vs博彩对比
    if matches_with_odds:
        for lo, hi, label in buckets:
            bucket_odds = [r for r in matches_with_odds if lo <= r["elo_gap"] < hi]
            if bucket_odds:
                eb = statistics.mean(r["brier"] for r in bucket_odds)
                ob = statistics.mean(r["odds_brier"] for r in bucket_odds)
                odds_comparison.setdefault("by_elo_bucket", {})[label] = {
                    "n": len(bucket_odds),
                    "engine_brier": round(eb, 4),
                    "odds_brier": round(ob, 4),
                    "winner": "engine" if eb < ob else "odds",
                }

    report = {
        "generated_at": datetime.now().isoformat(),
        "sample_size": n,
        "results_distribution": {
            "home": n_home, "draw": n_draw, "away": n_away,
            "home_rate": round(n_home / n, 4),
            "draw_rate": round(n_draw / n, 4),
            "away_rate": round(n_away / n, 4),
        },
        "overall_metrics": {
            "direction_accuracy": round(dir_accuracy, 4),
            "direction_correct": dir_correct,
            "avg_brier": round(statistics.mean(all_briers), 4),
            "avg_rps": round(statistics.mean(all_rps), 4),
            "ece": round(ece, 4),
            "draw_detection_rate": round(draw_detection_rate, 4),
            "draws_detected": len(draws_detected),
            "total_draws": len(draw_matches),
        },
        "dimension_1_direction_trend": {
            "by_round": by_round,
            "by_matchday": by_matchday,
        },
        "dimension_2_draw_detection": draw_analysis,
        "dimension_3_elo_buckets": by_elo_bucket,
        "dimension_4_score_accuracy": score_analysis,
        "dimension_5_engine_vs_odds": odds_comparison,
    }

    return results, report


# ===================================================================
# 格式化报告
# ===================================================================

def format_report(results, report):
    lines = []
    lines.append("=" * 70)
    lines.append("  2026世界杯 48场全面校准分析报告 (v9.0)")
    lines.append("=" * 70)
    lines.append("")

    m = report["overall_metrics"]
    dist = report["results_distribution"]
    lines.append(f"  样本: {report['sample_size']}场 | 主胜{dist['home']}({dist['home_rate']*100:.1f}%) "
                 f"平局{dist['draw']}({dist['draw_rate']*100:.1f}%) 客胜{dist['away']}({dist['away_rate']*100:.1f}%)")
    lines.append(f"  方向正确率: {m['direction_correct']}/{report['sample_size']} = {m['direction_accuracy']*100:.1f}%")
    lines.append(f"  Brier: {m['avg_brier']:.4f} | RPS: {m['avg_rps']:.4f} | ECE: {m['ece']:.4f}")
    lines.append(f"  平局检出: {m['draws_detected']}/{m['total_draws']} = {m['draw_detection_rate']*100:.1f}%")
    lines.append("")

    # 维度1: 方向正确率趋势
    lines.append("-" * 70)
    lines.append("  维度1: 方向正确率趋势")
    lines.append("-" * 70)
    for rnd, d in report["dimension_1_direction_trend"]["by_round"].items():
        lines.append(f"  {rnd}: {d['correct']}/{d['n']} = {d['accuracy']*100:.1f}%")
    lines.append("  按比赛日:")
    for md, d in report["dimension_1_direction_trend"]["by_matchday"].items():
        lines.append(f"    {md}: {d['correct']}/{d['n']} = {d['accuracy']*100:.1f}%")
    lines.append("")

    # 维度2: 平局检出
    lines.append("-" * 70)
    lines.append("  维度2: 平局检出能力")
    lines.append("-" * 70)
    dd = report["dimension_2_draw_detection"]
    lines.append(f"  总平局: {dd['total_draws']} | 检出: {dd['draws_detected']} | 漏检: {dd['draws_missed']}")
    lines.append(f"  检出率: {dd['detection_rate']*100:.1f}%")
    lines.append("  检出场次:")
    for d in dd["detected_detail"]:
        lines.append(f"    #{d['match_id']} {d['home']} vs {d['away']} | 平局概率={d['draw_prob']:.1%} | ELO差={d['elo_gap']:.0f}")
    lines.append("  漏检场次:")
    for d in dd["missed_detail"]:
        lines.append(f"    #{d['match_id']} {d['home']} vs {d['away']} | 平局概率={d['draw_prob']:.1%} | ELO差={d['elo_gap']:.0f} | 预测方向={d['predicted_dir']}")
    lines.append("")

    # 维度3: ELO差距分桶
    lines.append("-" * 70)
    lines.append("  维度3: ELO差距分桶分析")
    lines.append("-" * 70)
    lines.append(f"  {'桶':>10} {'场次':>4} {'方向正确':>8} {'正确率':>8} {'平局':>4} {'检出':>4} {'检出率':>8} {'Brier':>8}")
    for label, d in report["dimension_3_elo_buckets"].items():
        if d["n"] == 0:
            continue
        lines.append(f"  {label:>10} {d['n']:>4} {d['direction_correct']:>8} {d['direction_accuracy']*100:>7.1f}% "
                     f"{d['draws']:>4} {d['draws_detected']:>4} {d['draw_detection_rate']*100:>7.1f}% {d['avg_brier']:>8.4f}")
    lines.append("")

    # 维度4: 比分预测精度
    lines.append("-" * 70)
    lines.append("  维度4: 比分预测精度")
    lines.append("-" * 70)
    sa = report["dimension_4_score_accuracy"]
    lines.append(f"  Top-1命中: {sa['top1_hits']}/{report['sample_size']} = {sa['top1_hit_rate']*100:.1f}%")
    lines.append(f"  Top-3命中: {sa['top3_hits']}/{report['sample_size']} = {sa['top3_hit_rate']*100:.1f}%")
    lines.append(f"  Top-5命中: {sa['top5_hits']}/{report['sample_size']} = {sa['top5_hit_rate']*100:.1f}%")
    lines.append("")

    # 维度5: 引擎vs博彩
    lines.append("-" * 70)
    lines.append("  维度5: 引擎 vs 博彩校准对比")
    lines.append("-" * 70)
    ov = report["dimension_5_engine_vs_odds"]
    if ov.get("matches_with_odds", 0) > 0:
        lines.append(f"  有博彩数据场次: {ov['matches_with_odds']}")
        lines.append(f"  引擎更优: {ov['engine_better']} | 博彩更优: {ov['odds_better']} | 持平: {ov['tie']}")
        lines.append(f"  引擎 Brier: {ov['avg_engine_brier']:.4f} | 博彩 Brier: {ov['avg_odds_brier']:.4f}")
        lines.append(f"  引擎 RPS: {ov['avg_engine_rps']:.4f} | 博彩 RPS: {ov['avg_odds_rps']:.4f}")
        if "engine_ece_subset" in ov:
            lines.append(f"  引擎 ECE: {ov['engine_ece_subset']:.4f} | 博彩 ECE: {ov['odds_ece']:.4f}")
        if "by_elo_bucket" in ov:
            lines.append("  按ELO桶对比:")
            for label, d in ov["by_elo_bucket"].items():
                lines.append(f"    {label}: 引擎Brier={d['engine_brier']:.4f} vs 博彩Brier={d['odds_brier']:.4f} -> {d['winner']}")
    else:
        lines.append("  (无博彩数据, 跳过此维度)")
    lines.append("")

    # 诊断结论
    lines.append("-" * 70)
    lines.append("  诊断结论与优化建议")
    lines.append("-" * 70)

    # 自动诊断
    issues = []
    if m["direction_accuracy"] < 0.55:
        issues.append(f"方向正确率{m['direction_accuracy']*100:.1f}%偏低(目标>55%)")
    if m["draw_detection_rate"] < 0.60:
        issues.append(f"平局检出率{m['draw_detection_rate']*100:.1f}%不足(目标>60%)")
    if m["avg_brier"] > 0.58:
        issues.append(f"Brier {m['avg_brier']:.4f}偏高(目标<0.58)")

    # 检查ELO桶
    for label, d in report["dimension_3_elo_buckets"].items():
        if d["n"] == 0:
            continue
        if d["direction_accuracy"] < 0.50:
            issues.append(f"ELO差{label}桶方向正确率{d['direction_accuracy']*100:.1f}%偏低")
        if d["draws"] > 0 and d["draw_detection_rate"] < 0.50:
            issues.append(f"ELO差{label}桶平局检出率{d['draw_detection_rate']*100:.1f}%偏低")

    if issues:
        for i, issue in enumerate(issues, 1):
            lines.append(f"  {i}. {issue}")
    else:
        lines.append("  所有指标在可接受范围内, 无需大幅调整")

    lines.append("")
    lines.append("=" * 70)
    return "\n".join(lines)


# ===================================================================
# CLI
# ===================================================================

if __name__ == "__main__":
    results, report = run_full_calibration()

    # 保存数据集
    base = Path(__file__).resolve().parent.parent / ".workbuddy"
    base.mkdir(parents=True, exist_ok=True)

    dataset_path = base / "calibration_dataset_48.json"
    with open(dataset_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"数据集已保存: {dataset_path}")

    report_path = base / "calibration_report_48.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"报告已保存: {report_path}")

    # 打印格式化报告
    print()
    print(format_report(results, report))
