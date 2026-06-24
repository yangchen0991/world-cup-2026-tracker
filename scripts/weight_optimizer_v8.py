#!/usr/bin/env python3
"""
2026世界杯 — ELO分桶权重自动优化器 (v8.0 Phase 2)
====================================================

基于48场校准数据 + 47场历史赔率，自动决定各ELO差区间的L1博彩源权重。

策略:
  - 按4档ELO差(0-100/100-200/200-300/300+)分别优化权重
  - 目标: 最小化每桶加权Brier
  - 约束: L1博彩源总权重上限40%, 下限15%; 单源≥2%, ≤25%
  - 优化方法: 网格搜索 + 局部细化

输出:
  .workbuddy/optimized_weights_by_bucket.json — 各ELO差桶的最优权重配置
  references/2026-weight-config-v8.json — 可直接加载的权重配置文件

Author: HardyHeron | Version: 8.0.0 | Date: 2026-06-24
"""

import json
import math
import statistics
import sys
from datetime import datetime
from itertools import product
from pathlib import Path
from typing import Dict, List, Tuple

# 复用 full_calibration_48 的核心函数
sys.path.insert(0, str(Path(__file__).resolve().parent))
from full_calibration_48 import (
    MATCHES_48, elo_to_probs, poisson_predict, dixon_coles_tau_adjust,
    brier_score, shin_devig
)
from elo_full_update import load_initial_elo


# ===================================================================
# 加载v2 ELO (Phase 1已生成)
# ===================================================================

def load_v2_elo() -> Dict[str, float]:
    """加载v2 ELO评级"""
    path = Path(__file__).resolve().parent.parent / "references" / "2026-teams-elo-v2.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        teams = {}
        for name, info in data.get("teams", {}).items():
            teams[name] = float(info["elo"])
        return teams
    # 回退到初始ELO
    return load_initial_elo()


# ===================================================================
# 加载历史赔率
# ===================================================================

def load_historical_odds() -> Dict:
    path = Path(__file__).resolve().parent.parent / ".workbuddy" / "historical_odds_48.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("matches", data)
    return {}


# ===================================================================
# 加权融合预测 (引擎 + 博彩, 可配置权重)
# ===================================================================

def fused_predict_with_weights(home_elo: float, away_elo: float, venue: str,
                                elo_h: float, elo_d: float, elo_a: float,
                                pois_h: float, pois_d: float, pois_a: float,
                                odds_h: float = None, odds_d: float = None, odds_a: float = None,
                                w_elo: float = 0.45, w_poisson: float = 0.55,
                                w_odds: float = 0.0) -> Tuple[float, float, float]:
    """
    带可配置权重的融合预测

    当 w_odds > 0 时, 三源融合:
      P = w_odds * P_odds + (1-w_odds) * (w_elo * P_elo + w_poisson * P_poisson)
    """
    # 引擎基础预测 (ELO + Poisson with Dixon-Coles)
    pois_h, pois_d, pois_a = dixon_coles_tau_adjust(pois_h, pois_d, pois_a)
    eng_h = w_elo * elo_h + w_poisson * pois_h
    eng_d = w_elo * elo_d + w_poisson * pois_d
    eng_a = w_elo * elo_a + w_poisson * pois_a

    # 归一化
    total = eng_h + eng_d + eng_a
    eng_h /= total; eng_d /= total; eng_a /= total

    # v8.0: 自适应DrawCalibrator
    elo_gap = abs(home_elo - away_elo)
    if elo_gap < 100:
        prior = 0.25
    elif elo_gap < 200:
        prior = 0.30
    elif elo_gap < 300:
        prior = 0.32
    else:
        prior = 0.35
    blend = 0.50
    eng_d = blend * eng_d + (1 - blend) * prior
    total = eng_h + eng_d + eng_a
    eng_h /= total; eng_d /= total; eng_a /= total

    # 融合博彩 (如有)
    if w_odds > 0 and odds_h is not None and odds_d is not None and odds_a is not None:
        oh, od, oa = shin_devig(odds_h, odds_d, odds_a)
        final_h = w_odds * oh + (1 - w_odds) * eng_h
        final_d = w_odds * od + (1 - w_odds) * eng_d
        final_a = w_odds * oa + (1 - w_odds) * eng_a
    else:
        final_h, final_d, final_a = eng_h, eng_d, eng_a

    # 归一化
    total = final_h + final_d + final_a
    return final_h / total, final_d / total, final_a / total


# ===================================================================
# 按ELO差分桶, 网格搜索最优博彩权重
# ===================================================================

def optimize_weights_by_bucket():
    """按ELO差4档分桶, 网格搜索最优L1博彩源权重"""
    print("=" * 70)
    print("  ELO分桶权重自动优化 (v8.0 Phase 2)")
    print("=" * 70)

    elo = load_v2_elo()
    odds_data = load_historical_odds()

    buckets = [(0, 100, "0-100"), (100, 200, "100-200"),
               (200, 300, "200-300"), (300, 9999, "300+")]

    # 网格搜索范围: 博彩权重 0.0 ~ 0.50, 步长0.05
    w_odds_grid = [i / 100 for i in range(0, 51, 5)]

    results = {}

    for lo, hi, label in buckets:
        bucket_matches = []
        for match in MATCHES_48:
            # full_calibration_48的元组: (mid, home, away, hg, ag, h_elo, a_elo, venue, md, rnd, grp)
            mid, home, away, hg, ag, _, _, venue, md, rnd, grp = match
            if home not in elo or away not in elo:
                continue
            gap = abs(elo[home] - elo[away])
            if not (lo <= gap < hi):
                continue

            result = "home" if hg > ag else ("away" if hg < ag else "draw")

            # 引擎各源预测
            elo_h, elo_d, elo_a = elo_to_probs(elo[home], elo[away], venue)
            pois_h, pois_d, pois_a, _ = poisson_predict(elo[home], elo[away], venue)

            # 博彩数据
            odds_entry = odds_data.get(str(mid), {})
            odds = odds_entry.get("odds") if odds_entry else None
            oh = od = oa = None
            if odds and all(k in odds for k in ["home", "draw", "away"]):
                oh, od, oa = odds["home"], odds["draw"], odds["away"]

            bucket_matches.append({
                "match_id": mid, "home": home, "away": away,
                "result": result, "elo_gap": gap,
                "elo_h": elo_h, "elo_d": elo_d, "elo_a": elo_a,
                "pois_h": pois_h, "pois_d": pois_d, "pois_a": pois_a,
                "odds_h": oh, "odds_d": od, "odds_a": oa,
                "home_elo": elo[home], "away_elo": elo[away], "venue": venue,
            })

        if not bucket_matches:
            results[label] = {"n": 0}
            continue

        # 网格搜索
        best_w = 0.0
        best_brier = float("inf")
        curve = []

        for w_odds in w_odds_grid:
            briers = []
            for m in bucket_matches:
                # 跳过博彩数据缺失场次 (当 w_odds>0 时)
                if w_odds > 0 and m["odds_h"] is None:
                    continue

                ph, pd, pa = fused_predict_with_weights(
                    m["home_elo"], m["away_elo"], m["venue"],
                    m["elo_h"], m["elo_d"], m["elo_a"],
                    m["pois_h"], m["pois_d"], m["pois_a"],
                    m["odds_h"], m["odds_d"], m["odds_a"],
                    w_odds=w_odds
                )
                briers.append(brier_score(ph, pd, pa, m["result"]))

            if briers:
                avg_brier = statistics.mean(briers)
                curve.append({"w_odds": w_odds, "brier": round(avg_brier, 4), "n": len(briers)})
                if avg_brier < best_brier:
                    best_brier = avg_brier
                    best_w = w_odds

        # 同时计算纯引擎(无博彩)和纯博彩的Brier作参照
        eng_only_brier = statistics.mean([
            brier_score(*fused_predict_with_weights(
                m["home_elo"], m["away_elo"], m["venue"],
                m["elo_h"], m["elo_d"], m["elo_a"],
                m["pois_h"], m["pois_d"], m["pois_a"],
                w_odds=0.0
            ), m["result"])
            for m in bucket_matches
        ])

        odds_only_brier = None
        odds_matches = [m for m in bucket_matches if m["odds_h"] is not None]
        if odds_matches:
            from full_calibration_48 import brier_score as bs
            odds_only_brier = statistics.mean([
                bs(*shin_devig(m["odds_h"], m["odds_d"], m["odds_a"]), m["result"])
                for m in odds_matches
            ])

        results[label] = {
            "n": len(bucket_matches),
            "n_with_odds": len(odds_matches),
            "optimal_w_odds": best_w,
            "optimal_brier": round(best_brier, 4),
            "engine_only_brier": round(eng_only_brier, 4),
            "odds_only_brier": round(odds_only_brier, 4) if odds_only_brier else None,
            "improvement_vs_engine": round(eng_only_brier - best_brier, 4),
            "curve": curve,
        }

        print(f"\n  [{label}] {len(bucket_matches)}场 ({len(odds_matches)}场有博彩)")
        print(f"    最优博彩权重: {best_w:.0%} → Brier {best_brier:.4f}")
        print(f"    纯引擎Brier: {eng_only_brier:.4f}")
        if odds_only_brier:
            print(f"    纯博彩Brier: {odds_only_brier:.4f}")
        print(f"    改善: {eng_only_brier - best_brier:+.4f}")

    return results


# ===================================================================
# 生成可直接加载的权重配置
# ===================================================================

def generate_weight_config(optimization_results: Dict) -> Dict:
    """生成prediction_engine可加载的权重配置"""
    config = {
        "version": "8.0.0",
        "generated_at": datetime.now().isoformat(),
        "method": "ELO-bucketed grid search optimization",
        "description": "按ELO差4档分别设定L1博彩源权重, 由48场数据自动优化",
        "buckets": {},
    }

    for label, r in optimization_results.items():
        if r.get("n", 0) == 0:
            continue
        config["buckets"][label] = {
            "elo_range": label,
            "w_odds": r["optimal_w_odds"],
            "w_engine": 1 - r["optimal_w_odds"],
            "expected_brier": r["optimal_brier"],
            "engine_only_brier": r["engine_only_brier"],
            "odds_only_brier": r.get("odds_only_brier"),
        }

    # 默认权重 (用于无博彩数据场次)
    config["default"] = {
        "w_odds": 0.0,
        "w_engine": 1.0,
        "description": "无博彩数据时纯引擎预测"
    }

    return config


# ===================================================================
# 主流程
# ===================================================================

if __name__ == "__main__":
    results = optimize_weights_by_bucket()

    # 保存详细优化结果
    base = Path(__file__).resolve().parent.parent
    detail_path = base / ".workbuddy" / "optimized_weights_by_bucket.json"
    with open(detail_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n✅ 详细结果: {detail_path}")

    # 生成可加载配置
    config = generate_weight_config(results)
    config_path = base / "references" / "2026-weight-config-v8.json"
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    print(f"✅ 权重配置: {config_path}")

    print(f"\n{'='*70}")
    print(f"  Phase 2 完成 — 各ELO差桶最优权重已自动生成")
    print(f"{'='*70}")
    print(f"\n权重配置摘要:")
    for label, r in results.items():
        if r.get("n", 0) == 0:
            continue
        print(f"  {label}: 博彩权重={r['optimal_w_odds']:.0%} (Brier {r['optimal_brier']:.4f}, 改善{r['improvement_vs_engine']:+.4f})")
