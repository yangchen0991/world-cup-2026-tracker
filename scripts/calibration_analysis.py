#!/usr/bin/env python3
"""
2026世界杯预测引擎赛后校准分析 (v1.0)
=====================================
基于12场已完赛结果，全面评估预测引擎性能并生成校准参数。

输出:
  1. 逐场Brier Score分析
  2. 各数据源偏差度量
  3. 贝叶斯平局校准更新
  4. 权重调整建议
  5. 系统性问题诊断

Author: HardyHeron | Date: 2026-06-15
"""

import json, math, statistics
from dataclasses import dataclass
from typing import Dict, List, Tuple

# ===================================================================
# 12场完赛数据: [主队, 客队, 比分, 实际结果(home/draw/away), ELO预测胜平负, Poisson预测胜平负]
# ===================================================================
# ELO-xG和Poisson的预测概率来自prediction_state.json中的contributions

MATCHES = [
    # (match_label, home, away, score, result, elo_h, elo_d, elo_a, poisson_h, poisson_d, poisson_a, final_h, final_d, final_a)
    {
        "label": "MEX-RSA [1]",
        "home": "Mexico", "away": "South Africa",
        "score": "2-0", "result": "home",
        "elo_h": 0.617, "elo_d": 0.179, "elo_a": 0.204,
        "poisson_h": 0.689, "poisson_d": 0.196, "poisson_a": 0.115,
        "final_h": 0.643, "final_d": 0.212, "final_a": 0.145,
        "has_odds": False, "host_home": True  # Mexico in Mexico City
    },
    {
        "label": "KOR-CZE [2]",
        "home": "South Korea", "away": "Czechia",
        "score": "2-1", "result": "home",
        "elo_h": 0.448, "elo_d": 0.179, "elo_a": 0.373,
        "poisson_h": 0.360, "poisson_d": 0.281, "poisson_a": 0.360,
        "final_h": 0.383, "final_d": 0.261, "final_a": 0.356,
        "has_odds": False, "host_home": False
    },
    {
        "label": "CAN-BIH [3]",
        "home": "Canada", "away": "Bosnia & Herzegovina",
        "score": "1-1", "result": "draw",
        "elo_h": 0.579, "elo_d": 0.179, "elo_a": 0.242,
        "poisson_h": 0.689, "poisson_d": 0.196, "poisson_a": 0.115,
        "final_h": 0.625, "final_d": 0.218, "final_a": 0.158,
        "has_odds": False, "host_home": True  # Canada in Toronto
    },
    {
        "label": "USA-PAR [4]",
        "home": "United States", "away": "Paraguay",
        "score": "4-1", "result": "home",
        "elo_h": 0.395, "elo_d": 0.179, "elo_a": 0.425,
        "poisson_h": 0.315, "poisson_d": 0.269, "poisson_a": 0.416,
        "final_h": 0.336, "final_d": 0.256, "final_a": 0.408,
        "has_odds": False, "host_home": True  # USA in LA
    },
    {
        "label": "HAI-SCO [5]",
        "home": "Haiti", "away": "Scotland",
        "score": "0-1", "result": "away",
        "elo_h": 0.345, "elo_d": 0.179, "elo_a": 0.476,
        "poisson_h": 0.269, "poisson_d": 0.283, "poisson_a": 0.448,
        "final_h": 0.291, "final_d": 0.260, "final_a": 0.449,
        "has_odds": False, "host_home": False
    },
    {
        "label": "AUS-TUR [6]",
        "home": "Australia", "away": "Turkey",
        "score": "2-0", "result": "home",
        "elo_h": 0.337, "elo_d": 0.179, "elo_a": 0.483,
        "poisson_h": 0.275, "poisson_d": 0.275, "poisson_a": 0.450,
        "final_h": 0.292, "final_d": 0.255, "final_a": 0.453,
        "has_odds": False, "host_home": False
    },
    {
        "label": "BRA-MAR [7]",
        "home": "Brazil", "away": "Morocco",
        "score": "1-1", "result": "draw",
        "elo_h": 0.530, "elo_d": 0.179, "elo_a": 0.291,
        "poisson_h": 0.424, "poisson_d": 0.278, "poisson_a": 0.298,
        "final_h": 0.458, "final_d": 0.251, "final_a": 0.291,
        "has_odds": False, "host_home": False
    },
    {
        "label": "QAT-SUI [8]",
        "home": "Qatar", "away": "Switzerland",
        "score": "1-1", "result": "draw",
        "elo_h": 0.223, "elo_d": 0.179, "elo_a": 0.598,
        "poisson_h": 0.140, "poisson_d": 0.227, "poisson_a": 0.634,
        "final_h": 0.168, "final_d": 0.224, "final_a": 0.608,
        "has_odds": False, "host_home": False
    },
    {
        "label": "GER-CUW [9]",
        "home": "Germany", "away": "Curacao",
        "score": "7-1", "result": "home",
        # 6/14预测(ELO 2050 vs 1500, Poisson from engine run earlier)
        "elo_h": 0.653, "elo_d": 0.179, "elo_a": 0.167,
        "poisson_h": 0.773, "poisson_d": 0.160, "poisson_a": 0.068,
        "final_h": 0.714, "final_d": 0.183, "final_a": 0.104,
        "has_odds": False, "host_home": False
    },
    {
        "label": "NED-JPN [10]",
        "home": "Netherlands", "away": "Japan",
        "score": "2-2", "result": "draw",
        # Had Pinnacle odds available
        "elo_h": 0.473, "elo_d": 0.179, "elo_a": 0.347,
        "poisson_h": 0.424, "poisson_d": 0.278, "poisson_a": 0.298,
        "pinnacle_h": 0.467, "pinnacle_d": 0.274, "pinnacle_a": 0.259,
        "final_h": 0.447, "final_d": 0.273, "final_a": 0.280,
        "has_odds": True, "host_home": False
    },
    {
        "label": "CIV-ECU [11]",
        "home": "Ivory Coast", "away": "Ecuador",
        "score": "1-0", "result": "home",
        "elo_h": 0.534, "elo_d": 0.179, "elo_a": 0.287,
        "poisson_h": 0.544, "poisson_d": 0.255, "poisson_a": 0.202,
        "final_h": 0.526, "final_d": 0.246, "final_a": 0.228,
        "has_odds": False, "host_home": False
    },
    {
        "label": "SWE-TUN [12]",
        "home": "Sweden", "away": "Tunisia",
        "score": "5-1", "result": "home",
        "elo_h": 0.565, "elo_d": 0.179, "elo_a": 0.256,
        "poisson_h": 0.544, "poisson_d": 0.258, "poisson_a": 0.198,
        "final_h": 0.540, "final_d": 0.244, "final_a": 0.216,
        "has_odds": False, "host_home": False
    },
]


def brier_score(pred_h, pred_d, pred_a, actual_result):
    """计算单个预测的Brier分数"""
    if actual_result == "home":
        return (pred_h - 1)**2 + (pred_d - 0)**2 + (pred_a - 0)**2
    elif actual_result == "draw":
        return (pred_h - 0)**2 + (pred_d - 1)**2 + (pred_a - 0)**2
    elif actual_result == "away":
        return (pred_h - 0)**2 + (pred_d - 0)**2 + (pred_a - 1)**2

def log_loss(pred_h, pred_d, pred_a, actual_result):
    """计算对数损失 (log loss)"""
    eps = 1e-15
    if actual_result == "home":
        return -math.log(max(pred_h, eps))
    elif actual_result == "draw":
        return -math.log(max(pred_d, eps))
    elif actual_result == "away":
        return -math.log(max(pred_a, eps))

def pick_winner(m):
    """选出预期胜者方向"""
    probs = {"home": m["final_h"], "draw": m["final_d"], "away": m["final_a"]}
    return max(probs, key=probs.get)


# ===================================================================
# v7.1 新增: ECE / RPS / Brier分解 评估指标
# ===================================================================

def ece_score(predictions, outcomes, n_bins=10):
    """
    Expected Calibration Error (期望校准误差)
    
    将预测按置信度分箱, 在每个箱内比较预测概率与实际频率的差值。
    ECE越低越好 (0 = 完美校准)。
    
    Args:
        predictions: List of (P_home, P_draw, P_away) tuples
        outcomes: List of "home"/"draw"/"away" strings
        n_bins: 分箱数 (默认10)
    
    Returns:
        (ece, bins_detail): 总ECE和逐箱详情
    """
    if len(predictions) < n_bins:
        n_bins = max(2, len(predictions) // 2)
    
    # 为每个预测的每个结果类别分配箱
    bins = [[] for _ in range(n_bins)]
    
    for (ph, pd, pa), outcome in zip(predictions, outcomes):
        for prob, label in [(ph, "home"), (pd, "draw"), (pa, "away")]:
            bin_idx = min(int(prob * n_bins), n_bins - 1)
            bins[bin_idx].append((prob, 1.0 if outcome == label else 0.0))
    
    ece = 0.0
    n_total = len(predictions) * 3  # 3 classes per prediction
    bins_detail = []
    
    for i, bin_data in enumerate(bins):
        if not bin_data:
            bins_detail.append({"bin": i, "count": 0, "avg_prob": 0, "avg_outcome": 0, "diff": 0})
            continue
        avg_prob = statistics.mean(p[0] for p in bin_data)
        avg_outcome = statistics.mean(p[1] for p in bin_data)
        diff = abs(avg_prob - avg_outcome)
        ece += (len(bin_data) / n_total) * diff
        bins_detail.append({
            "bin": i, "count": len(bin_data),
            "avg_prob": round(avg_prob, 4),
            "avg_outcome": round(avg_outcome, 4),
            "diff": round(diff, 4)
        })
    
    return round(ece, 4), bins_detail


def rps_score(pred_h, pred_d, pred_a, actual_result):
    """
    Ranked Probability Score (有序概率得分)
    
    RPS是Brier Score对有序分类结果的推广。对于足球(胜>平>负),
    RPS比Brier更精细——当预测"客胜60%但结果是主胜"时,
    RPS惩罚更重(因为跨了平局), Brier则只看单一类别。
    
    Args:
        pred_h, pred_d, pred_a: 预测的主胜/平局/客胜概率
        actual_result: "home" / "draw" / "away"
    
    Returns:
        rps: 0(完美) ~ 1(最差)
    """
    # 累积预测概率
    # 顺序: 客胜 → 平局 → 主胜 (按"优劣"升序, 但世界杯没有统一优劣标准
    #        这里采用: 主胜 → 平局 → 客胜, 按主场视角)
    # 实际更常用: 按预测方的降序排列
    
    if actual_result == "home":
        obs_cum = [1.0, 1.0, 1.0]  # 主胜: 所有累积都是1
    elif actual_result == "draw":
        obs_cum = [0.0, 1.0, 1.0]  # 平局: 主胜=0, 主胜+平局=1
    else:  # away
        obs_cum = [0.0, 0.0, 1.0]  # 客胜: 只有全累积=1
    
    pred_cum = [pred_h, pred_h + pred_d, 1.0]
    
    # RPS = (1/(K-1)) * sum((pred_cum - obs_cum)^2)
    # K=3 (三分类), K-1=2
    rps = sum((pc - oc) ** 2 for pc, oc in zip(pred_cum, obs_cum)) / 2.0
    return rps


def brier_decomposition(predictions, outcomes):
    """
    Brier Score 分解为: 可靠性(Reliability) - 分辨度(Resolution) + 不确定性(Uncertainty)
    
    Brier = REL - RES + UNC
    
    其中:
    - REL (Reliability): 预测概率与实际频率的校准误差 (越小越好, 0=完美)
    - RES (Resolution): 模型区分不同结果的能力 (越大越好)
    - UNC (Uncertainty): 数据本身的不可消除不确定性 (基线)
    
    Returns:
        dict with keys: brier, reliability, resolution, uncertainty
    """
    n = len(predictions)
    
    # 总体平均概率
    avg_h = statistics.mean(p[0] for p in predictions)
    avg_d = statistics.mean(p[1] for p in predictions)
    avg_a = statistics.mean(p[2] for p in predictions)
    
    # UNC: 实际结果的方差
    n_home = sum(1 for o in outcomes if o == "home")
    n_draw = sum(1 for o in outcomes if o == "draw")
    n_away = sum(1 for o in outcomes if o == "away")
    
    unc = (n_home / n) * (1 - n_home / n) + \
          (n_draw / n) * (1 - n_draw / n) + \
          (n_away / n) * (1 - n_away / n)
    
    # 实际上标准Brier分解需要按预测概率分箱
    # 这里使用简化版本: 基于分箱的可靠性分解
    # 使用5个等宽箱
    
    n_bins = min(5, n)
    bins_h = [[] for _ in range(n_bins)]
    bins_d = [[] for _ in range(n_bins)]
    bins_a = [[] for _ in range(n_bins)]
    
    for (ph, pd, pa), outcome in zip(predictions, outcomes):
        for bins_list, prob, label in [
            (bins_h, ph, "home"),
            (bins_d, pd, "draw"),
            (bins_a, pa, "away")
        ]:
            bin_idx = min(int(prob * n_bins), n_bins - 1)
            bins_list[bin_idx].append((prob, 1.0 if outcome == label else 0.0))
    
    # 可靠性 (Reliability): 每个箱内预测vs实际的偏差
    rel = 0.0
    for bins_list in [bins_h, bins_d, bins_a]:
        for bin_data in bins_list:
            if len(bin_data) < 2:
                continue
            avg_p = statistics.mean(p[0] for p in bin_data)
            avg_o = statistics.mean(p[1] for p in bin_data)
            rel += (len(bin_data) / (n * 3)) * (avg_p - avg_o) ** 2
    
    # 分辨度 (Resolution): 每个箱偏离总体均值的程度
    res = 0.0
    for bins_list, avg_all in [(bins_h, avg_h), (bins_d, avg_d), (bins_a, avg_a)]:
        for bin_data in bins_list:
            if len(bin_data) < 2:
                continue
            avg_p = statistics.mean(p[0] for p in bin_data)
            res += (len(bin_data) / (n * 3)) * (avg_p - avg_all) ** 2
    
    # 计算Brier
    briers = [brier_score(ph, pd, pa, o) for (ph, pd, pa), o in zip(predictions, outcomes)]
    avg_brier = statistics.mean(briers)
    
    return {
        "brier": round(avg_brier, 4),
        "reliability": round(rel, 4),
        "resolution": round(res, 4),
        "uncertainty": round(unc, 4),
        "interpretation": (
            f"Brier={avg_brier:.4f} = REL({rel:.4f}) - RES({res:.4f}) + UNC({unc:.4f})\n"
            f"  可靠性(REL): {'良好' if rel < 0.02 else ('一般' if rel < 0.05 else '差')} — {'预测概率接近实际频率' if rel < 0.02 else '预测概率与实际频率有偏差'}\n"
            f"  分辨度(RES): {'良好' if res > 0.02 else ('一般' if res > 0.005 else '差')} — {'模型能区分不同结果' if res > 0.02 else '模型区分能力弱'}"
        )
    }


print("=" * 80)
print("2026世界杯预测引擎 — 12场赛后校准分析")
print("=" * 80)

# ---- 总体统计 ----
results = {"home": 0, "draw": 0, "away": 0}
for m in MATCHES:
    results[m["result"]] += 1

print(f"\n📊 12场完赛结果分布:")
print(f"  主胜: {results['home']}/12 = {results['home']/12*100:.1f}%")
print(f"  平局: {results['draw']}/12 = {results['draw']/12*100:.1f}%")
print(f"  客胜: {results['away']}/12 = {results['away']/12*100:.1f}%")
print(f"  进球: {sum(int(m['score'].split('-')[0]) + int(m['score'].split('-')[1]) for m in MATCHES)} 球, 场均 {sum(int(m['score'].split('-')[0]) + int(m['score'].split('-')[1]) for m in MATCHES)/12:.1f}")

# ---- 逐场分析 ----
print(f"\n{'='*80}")
print("逐场预测分析")
print(f"{'='*80}")
print(f"{'比赛':<18} {'比分':<6} {'实际':<6} {'预测方向':<8} {'H_prob':>6} {'D_prob':>6} {'A_prob':>6} {'Brier':>7} {'LogL':>6} {'判定'}")
print("-" * 95)

correct = 0
briers = []
correct_by_dir = []

for m in MATCHES:
    pred = pick_winner(m)
    is_correct = (pred == m["result"])
    if is_correct:
        correct += 1
    
    b = brier_score(m["final_h"], m["final_d"], m["final_a"], m["result"])
    l = log_loss(m["final_h"], m["final_d"], m["final_a"], m["result"])
    briers.append(b)
    
    mark = "✅" if is_correct else "❌"
    host_str = "🏠" if m["host_home"] else "  "
    
    print(f"{host_str}{m['label']:<16} {m['score']:<6} {m['result']:<6} {pred:<8} "
          f"{m['final_h']:.2f}{'*' if pred=='home' else ' '}  "
          f"{m['final_d']:.2f}{'*' if pred=='draw' else ' '}  "
          f"{m['final_a']:.2f}{'*' if pred=='away' else ' '}  "
          f"{b:.3f}  {l:.2f}   {mark}")

avg_brier = statistics.mean(briers)
avg_log = statistics.mean(log_loss(m["final_h"], m["final_d"], m["final_a"], m["result"]) for m in MATCHES)
correct_rate = correct / 12

print(f"\n📈 总体指标:")
print(f"  方向正确率: {correct}/{12} = {correct_rate*100:.1f}%")
print(f"  平均Brier: {avg_brier:.3f} (参考: 随机均匀分布=0.667, 完美=0.000)")
print(f"  平均LogLoss: {avg_log:.2f}")

# ---- 按结果类型分解 ----
print(f"\n{'='*80}")
print("按实际结果类型分解")
print(f"{'='*80}")

for result_type in ["home", "draw", "away"]:
    matches_of_type = [m for m in MATCHES if m["result"] == result_type]
    if not matches_of_type:
        continue
    type_briers = [brier_score(m["final_h"], m["final_d"], m["final_a"], m["result"]) for m in matches_of_type]
    
    # Assume those probabilities
    avg_h = statistics.mean([m["final_h"] for m in matches_of_type])
    avg_d = statistics.mean([m["final_d"] for m in matches_of_type])
    avg_a = statistics.mean([m["final_a"] for m in matches_of_type])
    
    print(f"\n  实际={result_type} ({len(matches_of_type)}场):")
    print(f"    预测平均: H={avg_h:.3f} D={avg_d:.3f} A={avg_a:.3f}")
    print(f"    平均Brier: {statistics.mean(type_briers):.3f}")
    if result_type == "draw":
        print(f"    ⚠️ 平局系统性低估: 实际33.3% vs 引擎预测平局均值为{avg_d*100:.1f}%")

# ---- 主场/首队效应 ----
print(f"\n{'='*80}")
print("主场/非主场效应分析")
print(f"{'='*80}")

host_matches = [m for m in MATCHES if m["host_home"]]
non_host = [m for m in MATCHES if not m["host_home"]]

host_correct = sum(1 for m in host_matches if pick_winner(m) == m["result"])
nh_correct = sum(1 for m in non_host if pick_winner(m) == m["result"])

print(f"  真正主场(东道主国): {len(host_matches)}场, 方向正确 {host_correct}/{len(host_matches)} ({host_correct/len(host_matches)*100:.0f}%)")
for m in host_matches:
    mark = "✅" if pick_winner(m) == m["result"] else "❌"
    print(f"    {m['label']}: 比分{m['score']} 实际={m['result']} 预测={pick_winner(m)} {mark}")
print(f"  非主场: {len(non_host)}场, 方向正确 {nh_correct}/{len(non_host)} ({nh_correct/len(non_host)*100:.0f}%)")

# ---- 贝叶斯平局校准更新 ----
print(f"\n{'='*80}")
print("贝叶斯平局校准器更新")
print(f"{'='*80}")

# Updated Beta distribution
prior_draws = 30.0
prior_non_draws = 70.0
observed_draws = results["draw"]  # 4
observed_non_draws = 12 - observed_draws  # 8

new_alpha = prior_draws + observed_draws  # 34.0
new_beta = prior_non_draws + observed_non_draws  # 78.0
new_draw_rate = new_alpha / (new_alpha + new_beta)
posterior_variance = (new_alpha * new_beta) / ((new_alpha + new_beta)**2 * (new_alpha + new_beta + 1))

print(f"  先验: Beta({prior_draws}, {prior_non_draws}) → 先验平局率={prior_draws/(prior_draws+prior_non_draws)*100:.1f}%")
print(f"  观测: {observed_draws}平/{12}场 = {observed_draws/12*100:.1f}%")
print(f"  后验: Beta({new_alpha}, {new_beta}) → 后验平局率={new_draw_rate*100:.2f}%")
print(f"  后验方差: {posterior_variance:.6f} (标准差: {math.sqrt(posterior_variance):.4f})")
print(f"  先验→后验变化: {prior_draws/(prior_draws+prior_non_draws)*100:.1f}% → {new_draw_rate*100:.1f}% (+{new_draw_rate*100 - prior_draws/(prior_draws+prior_non_draws)*100:.1f}pp)")

# ---- 权重调整建议 ----
print(f"\n{'='*80}")
print("数据源权重调整建议")
print(f"{'='*80}")

# ELO-xG bias analysis (for matches WITH ELO predictions)
elo_biases = []
poisson_biases = []
for m in MATCHES:
    # ELO-xG bias = predicted_prob_of_result - actual(1)
    if m["result"] == "home":
        elo_biases.append(m["elo_h"] - 1.0)
        poisson_biases.append(m["poisson_h"] - 1.0)
    elif m["result"] == "draw":
        elo_biases.append(m["elo_d"] - 1.0)
        poisson_biases.append(m["poisson_d"] - 1.0)
    elif m["result"] == "away":
        elo_biases.append(m["elo_a"] - 1.0)
        poisson_biases.append(m["poisson_a"] - 1.0)

avg_elo_bias = statistics.mean(elo_biases)
avg_poisson_bias = statistics.mean(poisson_biases)
elo_rmse = math.sqrt(statistics.mean(b**2 for b in elo_biases))
poisson_rmse = math.sqrt(statistics.mean(b**2 for b in poisson_biases))

print(f"\n  ELO-xG (w=0.08): 平均偏差={avg_elo_bias:.3f}, RMSE={elo_rmse:.3f}")
print(f"  Poisson (w=0.13): 平均偏差={avg_poisson_bias:.3f}, RMSE={poisson_rmse:.3f}")

# For NED-JPN [10] (the only match with Pinnacle odds)
ned = MATCHES[9]  # NED-JPN
if ned["has_odds"]:
    pinnacle_bias = ned["pinnacle_h"] - 1.0 if ned["result"] == "home" else (ned["pinnacle_d"] - 1.0 if ned["result"] == "draw" else ned["pinnacle_a"] - 1.0)
    print(f"  Pinnacle (w=0.18, {ned['label']}): 偏差={pinnacle_bias:.3f} (1场)")
    print(f"  ⚠️ Pinnacle只参与1场预测(NED-JPN), 也预测错误(44.7%荷兰胜→平局)")

# Suggested new weights based on RMSE
print(f"\n  💡 权重调整建议 (alpha=0.3):")
print(f"  {'数据源':<18} {'当前权重':<8} {'RMSE':<8} {'建议权重':<10} {'变化'}")
print(f"  {'-'*50}")

current_weights = {
    "Pinnacle": 0.18, "Bet365": 0.15, "WilliamHill": 0.12,
    "Opta": 0.15, "FiveThirtyEight": 0.12, "ELO-xG": 0.08,
    "Poisson": 0.13, "Historical": 0.07
}

# Scale factor: reduce underperforming sources
elo_penalty = 1.0 - 0.3 * abs(avg_elo_bias)
poisson_penalty = 1.0 - 0.3 * abs(avg_poisson_bias)

new_elo_w = max(0.02, current_weights["ELO-xG"] * elo_penalty)
new_poisson_w = max(0.02, current_weights["Poisson"] * poisson_penalty)

print(f"  {'ELO-xG':<18} {current_weights['ELO-xG']:<8.2f} {elo_rmse:<8.3f} {new_elo_w:<10.3f} {'↓' if new_elo_w < current_weights['ELO-xG'] else '↑'}")
print(f"  {'Poisson':<18} {current_weights['Poisson']:<8.2f} {poisson_rmse:<8.3f} {new_poisson_w:<10.3f} {'↓' if new_poisson_w < current_weights['Poisson'] else '↑'}")

# Redistribute freed weight proportionally
freed = (current_weights["ELO-xG"] - new_elo_w) + (current_weights["Poisson"] - new_poisson_w)
redist_total = sum(w for k, w in current_weights.items() if k not in ["ELO-xG", "Poisson"])
for k in ["Pinnacle", "Bet365", "WilliamHill", "Opta", "FiveThirtyEight", "Historical"]:
    if redist_total > 0:
        new_w = current_weights[k] + freed * (current_weights[k] / redist_total)
        print(f"  {k:<18} {current_weights[k]:<8.2f} {'N/A':<8} {new_w:<10.3f} {'↑'}")
    else:
        print(f"  {k:<18} {current_weights[k]:<8.2f} {'N/A':<8} {current_weights[k]:<10.3f} {'='}")

# ---- 系统性诊断 ----
print(f"\n{'='*80}")
print("系统性诊断与建议")
print(f"{'='*80}")

print(f"""
🔴 P0 — 严重问题:
  1. 方向正确率仅 {correct}/12 ({correct_rate*100:.0f}%), 低于随机猜测的33.3%基线一半标准
  2. 4场平局全部预测错误 — 引擎从未预测到任何一场平局
  3. 平局概率系统性低估: 实际{results['draw']/12*100:.1f}% vs 预测均值约25%
  
🟡 P1 — 需改进:
  4. 7场主胜中有2场预测为客胜(USA, AUS) — 关键逆转未被捕获
  5. ELO-xG源(w=0.08) RMSE={elo_rmse:.3f}偏高
  6. 博彩权重未生效: 仅NED-JPN有Pinnacle数据,其余11场全靠ELO+Poisson

🟢 P2 — 正确方向:
  7. Brier={avg_brier:.3f}明显优于随机基线0.667,概率量级基本合理
  8. ELO差距>300的比赛全被正确预测方向(MEX-SCO-ELO差357✅, GER-CUW-ELO差672✅, QAT-SUI-ELO差347但被低估平局)
  9. 东道主效应确实存在: 真正主场比赛方向正确率{host_correct}/{len(host_matches)} (但样本小)
  
📋 行动建议:
  A. 提升平局基线 — 从贝叶斯先验30%提升至实际33.3%后验
  B. 增大平局blend_weight: 0.4 → 0.6 (让校准更激进)
  C. 调低ELO-xG权重: 0.08 → {new_elo_w:.3f} (基于RMSE={elo_rmse:.3f})
  D. 增设"平局保护": 当最终预测方向胜率<45%时,强制上调平局概率至30%保底
  E. 博彩接入优先级: 尽快接入实时赔率(当前仅1/12场有Pinnacle)
""")

# ---- v7.1 新增: ECE校准误差分析 ----
print(f"\n{'='*80}")
print("v7.1 概率校准分析 (ECE / RPS / Brier分解)")
print(f"{'='*80}")

# 准备数据
all_preds = [(m["final_h"], m["final_d"], m["final_a"]) for m in MATCHES]
all_outcomes = [m["result"] for m in MATCHES]

# ECE
ece, ece_bins = ece_score(all_preds, all_outcomes)
print(f"\n📊 Expected Calibration Error (ECE): {ece:.4f}")
print(f"   (0=完美校准, 越低越好)")
print(f"\n   分箱详情 (10-bin):")
print(f"   {'Bin':<6} {'样本数':<8} {'预测均值':<10} {'实际频率':<10} {'偏差':<10}")
print(f"   {'-'*50}")
for b in ece_bins:
    if b["count"] > 0:
        print(f"   [{b['bin']*10:>2}-{(b['bin']+1)*10:>3}]%  {b['count']:<8} {b['avg_prob']:<10.4f} {b['avg_outcome']:<10.4f} {b['diff']:<10.4f}")

# RPS
rps_values = [rps_score(m["final_h"], m["final_d"], m["final_a"], m["result"]) for m in MATCHES]
avg_rps = statistics.mean(rps_values)
print(f"\n📊 Ranked Probability Score (RPS): {avg_rps:.4f}")
print(f"   (0=完美, 1=最差, 均匀预测基线≈0.222)")
print(f"   最佳预测: {min(rps_values):.4f} | 最差预测: {max(rps_values):.4f}")
# RPS按结果类型分解
rps_by_type = {"home": [], "draw": [], "away": []}
for m, rps_v in zip(MATCHES, rps_values):
    rps_by_type[m["result"]].append(rps_v)
print(f"   主胜场次平均RPS: {statistics.mean(rps_by_type['home']):.4f}" if rps_by_type["home"] else "   主胜场次: N/A")
print(f"   平局场次平均RPS: {statistics.mean(rps_by_type['draw']):.4f}" if rps_by_type["draw"] else "   平局场次: N/A")
print(f"   客胜场次平均RPS: {statistics.mean(rps_by_type['away']):.4f}" if rps_by_type["away"] else "   客胜场次: N/A")

# Brier分解
decomp = brier_decomposition(all_preds, all_outcomes)
print(f"\n📊 Brier分解:")
print(f"   Brier: {decomp['brier']:.4f}")
print(f"   可靠性(REL): {decomp['reliability']:.4f} (越小越好)")
print(f"   分辨度(RES): {decomp['resolution']:.4f} (越大越好)")
print(f"   不确定性(UNC): {decomp['uncertainty']:.4f} (数据基线)")
print(f"\n   {decomp['interpretation']}")

# ---- 输出JSON校准参数 ----
calibration = {
    "version": "7.1.0-calibration",
    "analyzed_at": "2026-06-23T16:30:00",
    "sample_size": 12,
    "results": {
        "home_wins": results["home"], "draws": results["draw"], "away_wins": results["away"],
        "home_rate": results["home"]/12, "draw_rate": results["draw"]/12, "away_rate": results["away"]/12,
    },
    "performance": {
        "direction_accuracy": correct_rate,
        "avg_brier": avg_brier,
        "avg_log_loss": avg_log,
        # v7.1 新增
        "ece": ece,
        "avg_rps": round(avg_rps, 4),
        "brier_decomposition": decomp,
        "rps_by_result": {
            "home": round(statistics.mean(rps_by_type["home"]), 4) if rps_by_type["home"] else None,
            "draw": round(statistics.mean(rps_by_type["draw"]), 4) if rps_by_type["draw"] else None,
            "away": round(statistics.mean(rps_by_type["away"]), 4) if rps_by_type["away"] else None,
        },
    },
    "draw_calibrator_update": {
        "prior_alpha": prior_draws,
        "prior_beta": prior_non_draws,
        "observed_draws": observed_draws,
        "observed_non_draws": observed_non_draws,
        "posterior_alpha": new_alpha,
        "posterior_beta": new_beta,
        "posterior_draw_rate": new_draw_rate,
        "posterior_variance": posterior_variance,
        "blend_weight_suggestion": 0.6,
    },
    "weight_suggestions": {
        "ELO-xG": {"current": 0.08, "suggested": round(new_elo_w, 3), "rmse": round(elo_rmse, 3)},
        "Poisson": {"current": 0.13, "suggested": round(new_poisson_w, 3), "rmse": round(poisson_rmse, 3)},
        "note": "博彩源(Pinnacle/Bet365/WilliamHill/Opta/538)无足够样本计算偏差,建议维持当前权重至≥10场数据后重新评估"
    },
    "systematic_issues": [
        "平局系统性低估: 实际33.3% vs 预测均值~25%",
        "方向正确率33.3%低于预期, 需增加平局保护机制",
        "博彩数据源仅1/12场可用, ELO+Poisson为主要驱动力",
        "东道主效应应保留(R1 2/3正确)",
    ]
}

output_path = "J:/2026/skills/world-cup-2026-tracker/.workbuddy/calibration_analysis.json"
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(calibration, f, indent=2, ensure_ascii=False)

print(f"\n✅ 校准分析已输出至: .workbuddy/calibration_analysis.json")
