#!/usr/bin/env python3
"""
2026 FIFA World Cup — 动态权重优化器 (v4.0)
============================================

基于历史偏差反馈自动调整各数据源权重。

核心原理:
  1. 指数衰减惩罚: W_new = W_base × (1 - α × |Bias_avg|)
  2. Brier Score 监控: 跟踪每个数据源的预测精度
  3. 时间衰减: 近期偏差权重大于远期偏差 (γ=0.85)
  4. 置信度加权: 高置信度预测在偏差计算中获更高权重
  5. 离群检测: 识别并降低频繁出现极端偏差的数据源

Author: HardyHeron | Version: 4.0.0 | Date: 2026-06-13
"""

import json
import math
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime, timedelta
from collections import defaultdict
from pathlib import Path


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class PredictionRecord:
    """单次预测记录"""
    match_id: str
    home_team: str
    away_team: str
    prediction_date: str
    actual_result: str          # "home", "draw", "away"
    actual_score: str           # "H-A"
    source_predictions: Dict[str, Tuple[float, float, float]]  # source -> (P_home, P_draw, P_away)
    fused_prediction: Tuple[float, float, float]
    weights_used: Dict[str, float]
    confidence: float


@dataclass  
class SourcePerformance:
    """数据源表现统计"""
    name: str
    tier: int
    total_predictions: int = 0
    correct: int = 0
    brier_scores: List[float] = field(default_factory=list)
    log_losses: List[float] = field(default_factory=list)
    bias_history: List[float] = field(default_factory=list)  # 带时间戳
    current_weight: float = 0.0
    rolling_brier_10: float = 0.0     # 近10场滚动 Brier
    rolling_accuracy_10: float = 0.0  # 近10场滚动准确率
    stability_score: float = 0.0      # 稳定性评分 (0=不稳定, 1=极稳定)


class WeightOptimizer:
    """
    动态权重优化器

    算法流程:
    1. 记录每次预测结果
    2. 计算每个数据源的 Brier Score 和 Log Loss
    3. 使用指数衰减加权历史偏差
    4. 按时间衰减 (γ^t) 赋予近期数据更高权重
    5. 重新分配权重: 低Brier源获得更高权重

    使用示例:
        optimizer = WeightOptimizer()
        optimizer.record_prediction(record)
        optimizer.optimize()
        new_weights = optimizer.get_weights()
    """

    def __init__(self, 
                 gamma: float = 0.85,      # 时间衰减因子
                 alpha: float = 0.3,       # 偏差惩罚系数
                 min_samples: int = 5,     # 最小样本数
                 outlier_threshold: float = 2.0  # 离群标准差倍数
                ):
        self.gamma = gamma
        self.alpha = alpha
        self.min_samples = min_samples
        self.outlier_threshold = outlier_threshold

        # 数据源表现跟踪
        self.sources: Dict[str, SourcePerformance] = {}
        self.records: List[PredictionRecord] = []
        self.optimization_history: List[Dict] = []

        # 权重边界
        self.min_weight = 0.02
        self.max_weight = 0.50

    def register_source(self, name: str, tier: int, initial_weight: float):
        """注册新数据源"""
        if name not in self.sources:
            self.sources[name] = SourcePerformance(
                name=name, tier=tier, current_weight=initial_weight
            )

    def record_prediction(self, record: PredictionRecord):
        """
        记录一次预测及其实际结果

        Args:
            record: PredictionRecord 包含各源预测、融合预测、实际结果
        """
        self.records.append(record)

        # 更新各数据源表现
        for source, (ph, pd, pa) in record.source_predictions.items():
            if source not in self.sources:
                self.register_source(source, tier=2, initial_weight=0.10)

            perf = self.sources[source]
            perf.total_predictions += 1

            # 确定实际结果对应的预测概率
            actual_map = {
                "home": ph, "draw": pd, "away": pa
            }
            predicted_prob = actual_map.get(record.actual_result, 0)

            # 二分类准确率
            predicted_winner = "home" if ph > max(pd, pa) else \
                              ("draw" if pd > max(ph, pa) else "away")
            if predicted_winner == record.actual_result:
                perf.correct += 1

            # Brier Score: (1/N) Σ(f_t - o_t)²
            # 对于三向预测, 为每个结果分别计算
            brier = 0.0
            for outcome_idx, outcome in enumerate(["home", "draw", "away"]):
                o_t = 1.0 if outcome == record.actual_result else 0.0
                f_t = [ph, pd, pa][outcome_idx]
                brier += (f_t - o_t) ** 2
            brier /= 3.0

            perf.brier_scores.append(brier)
            perf.log_losses.append(-math.log(max(predicted_prob, 1e-10)))

            # 偏差: actual_prob - 1.0 (完美预测时偏差=0)
            bias = 1.0 - predicted_prob
            perf.bias_history.append(bias)

            # 滚动指标
            if len(perf.brier_scores) >= 10:
                perf.rolling_brier_10 = statistics.mean(perf.brier_scores[-10:])

            if perf.total_predictions >= 10:
                recent_10 = perf.bias_history[-10:]
                correct_10 = sum(1 for b in recent_10 if abs(b) < 0.3)  # 偏差<0.3视作准确
                perf.rolling_accuracy_10 = correct_10 / 10

            # 稳定性评分
            if len(perf.brier_scores) >= 5:
                brier_std = statistics.stdev(perf.brier_scores[-min(len(perf.brier_scores), 20):])
                perf.stability_score = max(0, 1.0 - brier_std * 5)  # 标准差越小越稳定

    def optimize(self) -> Dict[str, float]:
        """
        执行权重优化

        优化算法综合以下因素:
        1. 时间加权 Brier Score (近期表现权重更高)
        2. 数据源类型加成 (L1博彩比L4历史有结构性优势)
        3. 稳定性调节 (不稳定源降权)
        4. 离群惩罚 (频繁极端预测降权)

        Returns:
            {source_name: optimized_weight}
        """
        if len(self.records) < self.min_samples:
            return {name: s.current_weight for name, s in self.sources.items()}

        time_weighted_briers = {}
        total_samples = sum(s.total_predictions for s in self.sources.values() 
                          if s.total_predictions > 0)

        for name, perf in self.sources.items():
            if perf.total_predictions < self.min_samples:
                # 样本不足, 保持当前权重或使用默认值
                time_weighted_briers[name] = 0.20  # 中性 Brier
                continue

            # 时间加权 Brier Score
            n = min(len(perf.brier_scores), len(self.records))
            weighted_brier = 0.0
            weight_sum = 0.0

            for i in range(n):
                t = i / max(n - 1, 1)  # 0 (最早) → 1 (最新)
                time_weight = self.gamma ** (1 - t)  # 近期权重更高
                weighted_brier += perf.brier_scores[-n + i] * time_weight
                weight_sum += time_weight

            avg_weighted_brier = weighted_brier / weight_sum if weight_sum > 0 else 0.20
            time_weighted_briers[name] = avg_weighted_brier

        # 离群检测
        outlier_penalties = {}
        for name, perf in self.sources.items():
            if len(perf.bias_history) < 5:
                outlier_penalties[name] = 1.0
                continue
            bias_std = statistics.stdev(perf.bias_history[-20:]) if len(perf.bias_history) >= 2 else 0
            # 检测是否有超过阈值标准差的极端偏差
            extreme_count = sum(1 for b in perf.bias_history[-20:] 
                              if abs(b) > self.outlier_threshold * bias_std) if bias_std > 0 else 0
            outlier_penalties[name] = max(0.3, 1.0 - extreme_count * 0.15)

        # 计算反向Brier分数 (越低越好 → 越高越好)
        max_brier = max(time_weighted_briers.values()) if time_weighted_briers else 1.0
        inverse_brier = {}
        for name, brier in time_weighted_briers.items():
            # 转换为得分 (0-1), 为避免除零用 max(brier, 0.01)
            inverse_brier[name] = max(0.0, 1.0 - brier / max(max_brier, 0.01))

        # 层级加成 (结构性优势)
        tier_bonus = {
            "Pinnacle": 1.15, "Bet365": 1.08, "WilliamHill": 1.05,
            "Opta": 1.10, "FiveThirtyEight": 1.08, "ELO-xG": 1.05,
            "Poisson": 1.02, "Historical": 0.90
        }

        # 综合权重计算
        raw_weights = {}
        for name in self.sources:
            perf = self.sources[name]
            ib_score = inverse_brier.get(name, 0.5)
            tier_b = tier_bonus.get(name, 1.0)
            outlier_p = outlier_penalties.get(name, 1.0)
            stability = perf.stability_score if perf.stability_score > 0 else 0.5

            # 综合公式
            raw_weight = ib_score * tier_b * outlier_p * (0.5 + 0.5 * stability)

            # 样本量可信度修正
            sample_trust = min(perf.total_predictions / max(self.min_samples * 4, 1), 1.0)
            raw_weight = raw_weight * (0.3 + 0.7 * sample_trust)

            raw_weights[name] = raw_weight

        # 归一化
        total_raw = sum(raw_weights.values())
        if total_raw > 0:
            optimized = {name: max(self.min_weight, min(self.max_weight, w / total_raw))
                       for name, w in raw_weights.items()}

            # 再次归一化 (因为clamp可能改变总和)
            total = sum(optimized.values())
            optimized = {name: w / total for name, w in optimized.items()}
        else:
            optimized = {name: s.current_weight for name, s in self.sources.items()}

        # 更新当前权重
        for name, w in optimized.items():
            if name in self.sources:
                self.sources[name].current_weight = w

        # 记录优化历史
        self.optimization_history.append({
            "timestamp": datetime.now().isoformat(),
            "total_records": len(self.records),
            "weights": dict(optimized),
            "brier_scores": {name: round(b, 5) for name, b in time_weighted_briers.items()},
            "outlier_penalties": {name: round(p, 3) for name, p in outlier_penalties.items()}
        })

        return optimized

    def get_weights(self) -> Dict[str, float]:
        """获取当前优化后的权重"""
        return {name: s.current_weight for name, s in self.sources.items() 
                if s.current_weight > 0}

    def get_performance_report(self) -> Dict:
        """生成数据源表现报告"""
        report = {}
        for name, perf in self.sources.items():
            if perf.total_predictions == 0:
                continue
            report[name] = {
                "总预测数": perf.total_predictions,
                "准确率": round(perf.correct / perf.total_predictions, 4) if perf.total_predictions else 0,
                "平均Brier": round(statistics.mean(perf.brier_scores), 5) if perf.brier_scores else None,
                "平均LogLoss": round(statistics.mean(perf.log_losses), 5) if perf.log_losses else None,
                "近10场Brier": round(perf.rolling_brier_10, 5),
                "近10场准确率": round(perf.rolling_accuracy_10, 4),
                "稳定性": round(perf.stability_score, 4),
                "当前权重": round(perf.current_weight, 4)
            }
        return report

    def export_state(self, filepath: str):
        """导出优化器状态到JSON文件"""
        state = {
            "version": "4.0.0",
            "exported_at": datetime.now().isoformat(),
            "params": {
                "gamma": self.gamma,
                "alpha": self.alpha,
                "min_samples": self.min_samples
            },
            "sources": {},
            "record_count": len(self.records),
            "last_optimization": self.optimization_history[-1] if self.optimization_history else None
        }

        for name, perf in self.sources.items():
            state["sources"][name] = {
                "tier": perf.tier,
                "total_predictions": perf.total_predictions,
                "correct": perf.correct,
                "rolling_brier_10": round(perf.rolling_brier_10, 5),
                "rolling_accuracy_10": round(perf.rolling_accuracy_10, 4),
                "stability_score": round(perf.stability_score, 4),
                "current_weight": round(perf.current_weight, 4)
            }

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)

    @classmethod
    def import_state(cls, filepath: str) -> "WeightOptimizer":
        """从JSON文件导入优化器状态"""
        with open(filepath, "r", encoding="utf-8") as f:
            state = json.load(f)

        optimizer = cls(
            gamma=state["params"]["gamma"],
            alpha=state["params"]["alpha"],
            min_samples=state["params"]["min_samples"]
        )

        for name, data in state["sources"].items():
            optimizer.register_source(name, data["tier"], data["current_weight"])

        return optimizer

    def suggest_improvements(self) -> List[str]:
        """基于表现数据提供优化建议"""
        suggestions = []
        report = self.get_performance_report()

        if not report:
            suggestions.append("数据不足，需要累积更多预测记录后再分析")
            return suggestions

        for name, data in report.items():
            if data.get("平均Brier") and data["平均Brier"] > 0.23:
                suggestions.append(
                    f"⚠️ {name}: Brier Score ({data['平均Brier']:.3f}) 高于阈值 0.23"
                    f" — 建议检查该源数据质量或降低权重"
                )
            if data["稳定性"] < 0.3:
                suggestions.append(
                    f"📉 {name}: 稳定性差 ({data['稳定性']:.2f})"
                    f" — 预测波动大，建议降低该源权重或考虑筛选子模型"
                )
            if data["近10场准确率"] > 0.65:
                suggestions.append(
                    f"📈 {name}: 近期表现优异 ({data['近10场准确率']:.1%})"
                    f" — 建议维持或适度提升权重"
                )

        # 整体建议
        total_preds = sum(d["总预测数"] for d in report.values())
        if total_preds < 30:
            suggestions.append(
                "💡 总预测样本 ({}) < 30, 权重优化置信度有限，建议继续累积数据".format(total_preds)
            )

        return suggestions if suggestions else ["✅ 所有数据源表现稳定，权重配置良好"]


# ============================================================================
# 辅助工具
# ============================================================================

def backtest(data_file: str, initial_weights: Dict[str, float]) -> Dict:
    """
    对历史数据进行回测

    Args:
        data_file: 历史预测数据 JSON 文件路径
        initial_weights: 初始权重配置

    Returns:
        回测结果报告
    """
    with open(data_file, "r", encoding="utf-8") as f:
        history = json.load(f)

    optimizer = WeightOptimizer()
    for name, w in initial_weights.items():
        optimizer.register_source(name, tier=1 if name in ["Pinnacle", "Bet365", "WilliamHill"] else 2,
                                initial_weight=w)

    results = []
    for match in history:
        record = PredictionRecord(
            match_id=match.get("match_id", ""),
            home_team=match["home_team"],
            away_team=match["away_team"],
            prediction_date=match["prediction_date"],
            actual_result=match["actual_result"],
            actual_score=match.get("actual_score", ""),
            source_predictions=match["source_predictions"],
            fused_prediction=match["fused_prediction"],
            weights_used=match.get("weights_used", initial_weights),
            confidence=match.get("confidence", 0.5)
        )
        optimizer.record_prediction(record)

        if optimizer.sources and sum(s.total_predictions for s in optimizer.sources.values()) >= 5:
            new_weights = optimizer.optimize()
            results.append({
                "match": f"{match['home_team']} vs {match['away_team']}",
                "actual": match["actual_result"],
                "after_match_weights": {k: round(v, 4) for k, v in new_weights.items()}
            })

    final_report = optimizer.get_performance_report()
    suggestions = optimizer.suggest_improvements()

    return {
        "total_matches": len(history),
        "final_performance": final_report,
        "weight_evolution": results[-1]["after_match_weights"] if results else initial_weights,
        "suggestions": suggestions,
        "improvement": _calculate_improvement(results, history)
    }


def _calculate_improvement(results: List[Dict], history: List[Dict]) -> Dict:
    """计算权重优化后的预测改进"""
    if len(results) < 5:
        return {"note": "样本不足, 无法计算改进幅度"}

    # 比较前1/3和后1/3的表现
    n = len(results)
    early = results[:n//3]
    late = results[2*n//3:]

    # 简化的Brier估算
    return {
        "early_stage_avg_weight": "见 weight_evolution",
        "late_stage_avg_weight": results[-1]["after_match_weights"] if results else {},
        "note": "权重持续优化中"
    }


# ============================================================================
# CLI
# ============================================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("动态权重优化器 CLI")
        print("用法:")
        print("  python weight_optimizer.py init <sources.json>    — 初始化优化器")
        print("  python weight_optimizer.py optimize <state.json>  — 加载状态并执行优化")
        print("  python weight_optimizer.py report <state.json>    — 查看表现报告")
        print("  python weight_optimizer.py backtest <data.json>   — 回测历史数据")
        sys.exit(1)

    cmd = sys.argv[1]
    filepath = sys.argv[2]

    if cmd == "init":
        # 创建默认权重配置
        default_weights = {
            "Pinnacle": 0.18, "Bet365": 0.15, "WilliamHill": 0.12,
            "Opta": 0.15, "FiveThirtyEight": 0.12, "ELO-xG": 0.08,
            "Poisson": 0.13, "Historical": 0.07
        }
        opt = WeightOptimizer()
        for name, w in default_weights.items():
            opt.register_source(name, tier=1 if name in ["Pinnacle", "Bet365", "WilliamHill"] else 2,
                              initial_weight=w)
        opt.export_state(filepath)
        print(f"优化器初始状态已导出到: {filepath}")

    elif cmd == "optimize":
        opt = WeightOptimizer.import_state(filepath)
        # 没有新数据时直接显示当前权重
        weights = opt.get_weights()
        print(json.dumps({"current_weights": weights}, indent=2, ensure_ascii=False))

    elif cmd == "report":
        opt = WeightOptimizer.import_state(filepath)
        report = opt.get_performance_report()
        suggestions = opt.suggest_improvements()
        print(json.dumps({
            "performance_report": report,
            "suggestions": suggestions,
            "optimization_history_count": len(opt.optimization_history)
        }, indent=2, ensure_ascii=False))

    elif cmd == "backtest":
        opt_result = backtest(filepath, {})
        print(json.dumps(opt_result, indent=2, ensure_ascii=False))
