#!/usr/bin/env python3
"""
2026世界杯 — 赛后自动化校准Pipeline (v7.1)
=========================================

每场比赛结束后自动执行:
  1. ELO动态K因子更新 (小组赛K=30, 淘汰赛K=40, 含净胜球因子)
  2. DrawCalibrator贝叶斯更新
  3. Brier/RPS/ECE 评估指标更新
  4. Isotonic校准器refit检查 (累积≥20场时触发)
  5. 输出完整赛后校准报告

使用:
  python scripts/post_match_pipeline.py "France" "Norway" 2 0 --stage group
  python scripts/post_match_pipeline.py "Brazil" "Argentina" 1 1 --stage knockout

Author: HardyHeron | Version: 7.1.0 | Date: 2026-06-23
"""

import json
import math
import os
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# 添加父目录到路径以导入 prediction_engine
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prediction_engine import PredictionState


# ===================================================================
# 评估指标 (内联实现, 减少依赖)
# ===================================================================

def brier_score(ph: float, pd: float, pa: float, result: str) -> float:
    if result == "home":
        return (ph - 1) ** 2 + pd ** 2 + pa ** 2
    elif result == "draw":
        return ph ** 2 + (pd - 1) ** 2 + pa ** 2
    else:
        return ph ** 2 + pd ** 2 + (pa - 1) ** 2


def rps_score(ph: float, pd: float, pa: float, result: str) -> float:
    if result == "home":
        obs_cum = [1.0, 1.0, 1.0]
    elif result == "draw":
        obs_cum = [0.0, 1.0, 1.0]
    else:
        obs_cum = [0.0, 0.0, 1.0]
    pred_cum = [ph, ph + pd, 1.0]
    return sum((pc - oc) ** 2 for pc, oc in zip(pred_cum, obs_cum)) / 2.0


def ece_score(preds: List[Tuple[float, float, float]],
              outcomes: List[str], n_bins: int = 10) -> float:
    """Expected Calibration Error"""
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


# ===================================================================
# Pipeline 核心
# ===================================================================

def run_pipeline(
    home_team: str,
    away_team: str,
    actual_home: int,
    actual_away: int,
    stage: str = "group",
    match_id: Optional[str] = None,
    predicted_probs: Optional[Tuple[float, float, float]] = None,
    state_path: Optional[str] = None,
):
    """
    执行赛后自动化校准Pipeline

    Args:
        home_team: 主队标准名
        away_team: 客队标准名
        actual_home: 主队进球
        actual_away: 客队进球
        stage: "group" (K=30) 或 "knockout" (K=40)
        match_id: 比赛ID, 不提供则自动生成
        predicted_probs: 赛前预测的 (P_home, P_draw, P_away), 用于计算Brier
        state_path: prediction_state.json 路径, 默认自动查找

    Returns:
        dict: 完整赛后校准报告
    """
    # 确定结果
    if actual_home > actual_away:
        actual_result = "home"
    elif actual_home < actual_away:
        actual_result = "away"
    else:
        actual_result = "draw"

    match_id = match_id or f"{home_team[:3]}-{away_team[:3]}".upper()

    # 加载状态
    if state_path is None:
        state_path = str(
            Path(__file__).resolve().parent.parent
            / ".workbuddy" / "prediction_state.json"
        )
    state = PredictionState(state_path)

    # 确保两队ELO已追踪
    for team in [home_team, away_team]:
        if team not in state.elo_tracker:
            print(f"⚠️ {team} 不在ELO追踪器中, 使用默认值1500")
            state.elo_tracker[team] = 1500.0

    # === Step 1: ELO 动态更新 ===
    elo_result = state.update_elo(
        home_team, away_team,
        actual_home, actual_away, actual_result,
        stage=stage
    )

    # === Step 2: DrawCalibrator 贝叶斯更新 ===
    is_draw = (actual_result == "draw")
    dc_before = {
        "draw_rate": round(state.draw_calibrator.draw_rate, 4),
        "total_matches": state.draw_calibrator.total_matches,
        "total_draws": state.draw_calibrator.total_draws,
    }
    state.draw_calibrator.update(is_draw, {
        "match": f"{home_team} vs {away_team}",
        "score": f"{actual_home}-{actual_away}"
    })
    dc_after = {
        "draw_rate": round(state.draw_calibrator.draw_rate, 4),
        "total_matches": state.draw_calibrator.total_matches,
        "total_draws": state.draw_calibrator.total_draws,
    }

    # === Step 3: 记录预测 (如果有赛前预测) ===
    brier_val = None
    rps_val = None
    if predicted_probs is not None:
        ph, pd, pa = predicted_probs
        brier_val = round(brier_score(ph, pd, pa, actual_result), 4)
        rps_val = round(rps_score(ph, pd, pa, actual_result), 4)
        state.predictions.append({
            "match": f"{home_team} vs {away_team}",
            "match_id": match_id,
            "prediction": {"home_win": ph, "draw": pd, "away_win": pa},
            "actual": {
                "score": f"{actual_home}-{actual_away}",
                "result": actual_result,
                "recorded_at": datetime.now().isoformat()
            },
            "elo_update": elo_result,
            "metrics": {"brier": brier_val, "rps": rps_val},
        })

    # === Step 4: Isotonic 校准器 refit 检查 ===
    predictions_with_actual = [
        p for p in state.predictions if "actual" in p and "prediction" in p
    ]
    isotonic_status = "not_enough_samples"
    ece_val = None
    if len(predictions_with_actual) >= 20:
        # 收集所有 (pred_probs, actual_result) 对
        all_preds = []
        all_outcomes = []
        for p in predictions_with_actual:
            pred = p["prediction"]
            all_preds.append((pred["home_win"], pred["draw"], pred["away_win"]))
            all_outcomes.append(p["actual"]["result"])
        ece_val = round(ece_score(all_preds, all_outcomes), 4)
        isotonic_status = f"ready_for_refit (n={len(predictions_with_actual)}, ECE={ece_val})"
    else:
        isotonic_status = f"insufficient_samples ({len(predictions_with_actual)}/20)"

    # === Step 5: 持久化 ===
    state.save()

    # === Step 6: 输出报告 ===
    report = {
        "pipeline": "post_match_calibration v7.1",
        "timestamp": datetime.now().isoformat(),
        "match": {
            "id": match_id,
            "home_team": home_team,
            "away_team": away_team,
            "score": f"{actual_home}-{actual_away}",
            "result": actual_result,
            "stage": stage,
        },
        "elo_update": elo_result,
        "draw_calibrator": {
            "before": dc_before,
            "after": dc_after,
            "delta": round(dc_after["draw_rate"] - dc_before["draw_rate"], 4),
        },
        "metrics": {
            "brier": brier_val,
            "rps": rps_val,
            "ece_global": ece_val,
        },
        "calibration_status": {
            "total_predictions": len(state.predictions),
            "predictions_with_actual": len(predictions_with_actual),
            "isotonic_status": isotonic_status,
            "draw_rate_current": dc_after["draw_rate"],
            "draw_rate_prior": 0.30,
        },
        "recommendations": _generate_recommendations(
            actual_result, is_draw, dc_after, elo_result
        ),
    }
    return report


def _generate_recommendations(
    actual_result: str,
    is_draw: bool,
    dc_after: Dict,
    elo_result: Dict,
) -> List[str]:
    """基于数据自动生成校准建议"""
    recs = []

    # ELO变化
    home_delta = elo_result["home_elo_delta"]
    away_delta = elo_result["away_elo_delta"]
    if abs(home_delta) > 15:
        recs.append(
            f"⚡ 大ELO变动: {elo_result['home_team']} {home_delta:+}分 — "
            f"确认比分 {elo_result.get('score', 'N/A')} 是否准确"
        )

    # 冷门检测
    if home_delta > 10 and actual_result == "home":
        pass  # 预期的强队胜
    elif away_delta > 10 and actual_result == "away":
        pass
    elif home_delta < -5 and actual_result == "home":
        recs.append(
            f"🔍 疑似冷门: {elo_result['home_team']} 胜但ELO下降 — "
            f"可能是大ELO差(弱队胜强队)导致的预期分数调整"
        )

    # 平局率
    current_draw_rate = dc_after["draw_rate"]
    if is_draw and current_draw_rate < 0.30:
        recs.append(
            f"📊 平局率仍然偏低({current_draw_rate*100:.1f}%) — "
            f"建议维持blend_weight≥0.5以继续纠正平局低估"
        )

    # 样本充足性
    if dc_after["total_matches"] < 15:
        recs.append(
            f"⚠️ 校准样本仅{dc_after['total_matches']}场 — "
            f"Isotonic校准器需要≥20场, 当前权重优化效果有限"
        )

    if not recs:
        recs.append("✅ 本场比赛无异常, 所有指标在正常范围")

    return recs


# ===================================================================
# 报告格式化
# ===================================================================

def format_report(report: Dict) -> str:
    """格式化输出赛后校准报告"""
    m = report["match"]
    e = report["elo_update"]
    d = report["draw_calibrator"]
    met = report["metrics"]
    cal = report["calibration_status"]

    lines = []
    lines.append("=" * 70)
    lines.append(f"  赛后自动化校准报告 — {m['home_team']} vs {m['away_team']}")
    lines.append("=" * 70)
    lines.append("")
    lines.append(f"📋 比赛信息")
    lines.append(f"   比分: {m['score']} ({m['result']})")
    lines.append(f"   阶段: {m['stage']} (K={e['k_factor']})")
    lines.append("")
    lines.append(f"📊 ELO 动态更新")
    lines.append(f"   {e['home_team']:<20} {e['home_elo_old']:>6.1f} → {e['home_elo_new']:>6.1f} ({e['home_elo_delta']:>+5.1f})")
    lines.append(f"   {e['away_team']:<20} {e['away_elo_old']:>6.1f} → {e['away_elo_new']:>6.1f} ({e['away_elo_delta']:>+5.1f})")
    if e.get("goal_factor", 1.0) > 1.0:
        lines.append(f"   净胜球因子: ×{e['goal_factor']:.2f}")
    lines.append("")
    lines.append(f"🎯 平局校准器")
    lines.append(f"   赛前: {d['before']['draw_rate']*100:.1f}% ({d['before']['total_draws']}/{d['before']['total_matches']})")
    lines.append(f"   赛后: {d['after']['draw_rate']*100:.1f}% ({d['after']['total_draws']}/{d['after']['total_matches']})")
    lines.append(f"   变化: {d['delta']*100:+.1f}pp")
    lines.append("")
    lines.append(f"📈 评估指标")
    lines.append(f"   Brier:  {met['brier']}" if met['brier'] is not None else "   Brier:  N/A (无赛前预测)")
    lines.append(f"   RPS:    {met['rps']}" if met['rps'] is not None else "   RPS:    N/A (无赛前预测)")
    lines.append(f"   ECE全局:{met['ece_global']}" if met['ece_global'] is not None else "   ECE全局: N/A (样本<20)")
    lines.append("")
    lines.append(f"🔧 校准状态")
    lines.append(f"   总预测记录: {cal['total_predictions']}")
    lines.append(f"   有实际结果: {cal['predictions_with_actual']}")
    lines.append(f"   平局率: {cal['draw_rate_current']*100:.1f}% (先验: {cal['draw_rate_prior']*100:.0f}%)")
    lines.append(f"   Isotonic: {cal['isotonic_status']}")
    lines.append("")
    lines.append(f"💡 建议")
    for i, rec in enumerate(report["recommendations"], 1):
        lines.append(f"   {i}. {rec}")
    lines.append("")
    lines.append("=" * 70)

    return "\n".join(lines)


# ===================================================================
# CLI入口
# ===================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="2026世界杯赛后自动化校准Pipeline (v7.1)"
    )
    parser.add_argument("home_team", help="主队标准名")
    parser.add_argument("away_team", help="客队标准名")
    parser.add_argument("home_goals", type=int, help="主队进球")
    parser.add_argument("away_goals", type=int, help="客队进球")
    parser.add_argument("--stage", choices=["group", "knockout"], default="group",
                       help="赛事阶段 (group=K30, knockout=K40)")
    parser.add_argument("--match-id", help="比赛ID (不提供则自动生成)")
    parser.add_argument("--pred-h", type=float, help="赛前预测主胜概率")
    parser.add_argument("--pred-d", type=float, help="赛前预测平局概率")
    parser.add_argument("--pred-a", type=float, help="赛前预测客胜概率")
    parser.add_argument("--json", action="store_true", help="输出JSON格式")
    parser.add_argument("--state-path", help="prediction_state.json路径")

    args = parser.parse_args()

    # 组装赛前预测
    predicted = None
    if args.pred_h is not None and args.pred_d is not None and args.pred_a is not None:
        predicted = (args.pred_h, args.pred_d, args.pred_a)

    report = run_pipeline(
        home_team=args.home_team,
        away_team=args.away_team,
        actual_home=args.home_goals,
        actual_away=args.away_goals,
        stage=args.stage,
        match_id=args.match_id,
        predicted_probs=predicted,
        state_path=args.state_path,
    )

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_report(report))
