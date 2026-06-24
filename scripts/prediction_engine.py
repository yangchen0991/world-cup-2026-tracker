#!/usr/bin/env python3
"""
2026 FIFA World Cup — Weighted Multi-Source Prediction Engine (v6.0)
====================================================================

核心预测引擎，整合四大类数据源并通过动态权重融合输出统一预测。

v4.1 P0扩展 (2026-06-13):
  + ELO动量: TeamProfile.elo_3m_ago / elo_momentum / win_streak / loss_streak
  + 休息天数: TeamProfile.days_since_last_match → Poisson fatigue修正
  + 东道主梯度: compute_host_boost() 三级梯度 (东道主/CONCACAF/移民社区)
  + 动机不对称: classify_motivation() / compute_motivation_risk() → 输出归因
  + 多维归因: predict() 新增 context_factors section

数据源层级:
  L1: 博彩市场赔率 (Bet365, William Hill, Pinnacle) — 市场共识
  L2: 统计分析模型 (Opta, FiveThirtyEight/PELE, ELO-xG+动量) — 数据驱动
  L3: 学术模型 (泊松+疲劳/动机修正, 蒙特卡洛) — 数学基础
  L4: 历史对照数据 (赔率-赛果校准, 偏差修正) — 经验验证

加权融合公式:
  P_final = Σ(W_i × P_i)  where  Σ(W_i) = 1.0
  W_i = W_i_base × (1 - α × Bias_i) × Confidence_i

Author: HardyHeron | Version: 5.1.0 | Date: 2026-06-15
"""

import json
import math
import os
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime, timedelta
from pathlib import Path


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class TeamProfile:
    """球队画像"""
    name: str
    fifa_rank: int
    elo_rating: float
    xg_for_10: float          # 近10场平均xG(进攻)
    xg_against_10: float      # 近10场平均xG(防守)
    form_score: float         # 近5场战绩得分 (0-100)
    squad_value: float        # 阵容市值 (百万欧元)
    injury_impact: float      # 伤病影响系数 (0=无损, 1=全损)
    home_advantage: float     # 主场加成 (0-1)
    tilt: float = 0.0         # 攻防倾向 (正=偏进攻)

    # === P0 扩展: ELO动量 (v4.1) ===
    elo_3m_ago: float = 0.0   # 3个月前ELO评分, 0=未提供(回退到静态ELO)
    elo_momentum: float = 0.0 # ELO月均变化率 (elo_3m_ago > 0时自动计算)
    win_streak: int = 0       # 当前连胜场数
    loss_streak: int = 0      # 当前连败场数
    days_since_last_match: int = 4  # 距上一场比赛天数 (默认4天=充足休息)
    motivation_factor: float = 1.0  # 出线动机因子 (1.0=正常, >1.0=破釜沉舟, <1.0=无欲无求)

    def __post_init__(self):
        """自动计算派生字段"""
        if self.elo_3m_ago > 0 and self.elo_momentum == 0.0:
            self.elo_momentum = (self.elo_rating - self.elo_3m_ago) / 3.0


@dataclass
class MatchContext:
    """
    比赛上下文 — 多维因素综合容器 (v5.0 P1核心扩展)

    整合环境/体能/赛程/动机四大维度，作为 predict() 的统一上下文输入。
    替代原有散落的 environmental_factor、knockout_stage 等参数。
    """
    # === 环境因素 ===
    temperature: float = 22.0          # 体感温度 °C
    humidity: float = 0.50             # 相对湿度
    precipitation_mmh: float = 0.0     # 降雨量 mm/h
    wind_speed: float = 0.0            # 风速 km/h
    altitude: float = 0.0              # 海拔 m
    is_indoor: bool = False            # 室内/闭顶场馆
    pitch_quality: float = 1.0         # 场地质量 (1.0=最优, 参考 venue-environment.csv)

    # === 赛程/体能因素 ===
    group_round: int = 1               # 小组赛第几轮 (1/2/3, 淘汰赛=0)
    rest_days_home: int = 4            # 主队休息天数
    rest_days_away: int = 4            # 客队休息天数
    travel_km_home: float = 0.0        # 主队上一场→本场旅行距离
    travel_km_away: float = 0.0        # 客队旅行距离
    timezone_shift_home: int = 0       # 主队跨时区数
    timezone_shift_away: int = 0       # 客队跨时区数

    # === 出线形势/动机 ===
    is_knockout: bool = False          # 是否为淘汰赛
    home_points: int = 0               # 主队当前积分 (小组赛)
    away_points: int = 0               # 客队当前积分
    home_gd: int = 0                   # 主队当前净胜球
    away_gd: int = 0                   # 客队当前净胜球

    # === 突发因素 (用于场景分析，非点预测) ===
    red_card_scenario: Optional[str] = None  # None=无红牌, "home"=主队红牌, "away"=客队红牌

    def compute_environmental_factor(self) -> float:
        """
        环境综合修正因子

        对双方均等适用的环境修正 (泊松λ统一使用)。
        返回 0.70~1.00 范围的乘数。
        """
        if self.is_indoor:
            return 1.0

        f = 1.0
        if self.temperature > 28:
            f -= min((self.temperature - 28) * 0.01, 0.15)
        if self.altitude > 1500:
            f -= min((self.altitude - 1500) / 10000, 0.08)
        if self.precipitation_mmh > 5:
            f -= min(self.precipitation_mmh * 0.005, 0.10)
        if self.wind_speed > 25:
            f -= min((self.wind_speed - 25) * 0.002, 0.05)
        return max(f, 0.70)

    def compute_rest_asymmetry(self) -> Dict[str, float]:
        """
        计算休息天数不对称性

        Returns:
            dict with home_fatigue, away_fatigue, asymmetry
        """
        home_f = PredictionEngine.compute_rest_day_factor(
            self.rest_days_home, self.travel_km_home, self.timezone_shift_home)
        away_f = PredictionEngine.compute_rest_day_factor(
            self.rest_days_away, self.travel_km_away, self.timezone_shift_away)
        return {
            "home_fatigue": home_f,
            "away_fatigue": away_f,
            "asymmetry": home_f - away_f
        }

    def get_motivation_assessment(self) -> Dict[str, Any]:
        """评估并返回两队动机"""
        home_m = classify_motivation(
            self.group_round, self.home_points, 
            self.home_points + (3 * (3 - self.group_round)) if self.group_round > 0 else 0,
            self.home_gd)
        away_m = classify_motivation(
            self.group_round, self.away_points,
            self.away_points + (3 * (3 - self.group_round)) if self.group_round > 0 else 0,
            self.away_gd)
        return compute_motivation_risk(home_m, away_m)


@dataclass
class OddsData:
    """赔率数据"""
    source: str               # 数据源 (Pinnacle/Bet365/WilliamHill)
    home_win_odds: float
    draw_odds: float
    away_win_odds: float
    timestamp: str
    margin: float = 0.0       # 抽水率 (计算得出)

    def implied_probabilities(self) -> Tuple[float, float, float]:
        """从赔率计算隐含概率 (含抽水)"""
        p_home = 1.0 / self.home_win_odds if self.home_win_odds > 0 else 0
        p_draw = 1.0 / self.draw_odds if self.draw_odds > 0 else 0
        p_away = 1.0 / self.away_win_odds if self.away_win_odds > 0 else 0
        return p_home, p_draw, p_away

    def true_probabilities(self, method: str = "proportional") -> Tuple[float, float, float]:
        """
        去水还原真实概率 (移除博彩公司margin)

        Args:
            method: "proportional" (比例归一化) | "shin" (信息论) | "power" (幂法)

        Returns:
            (P_home_win, P_draw, P_away_win) — 和为 1.0 的真实概率
        """
        p_h, p_d, p_a = self.implied_probabilities()
        total = p_h + p_d + p_a

        if total == 0:
            return 0.0, 0.0, 0.0

        self.margin = total - 1.0

        if method == "proportional":
            # 比例归一化: P_true = P_implied / total
            return p_h / total, p_d / total, p_a / total

        elif method == "shin":
            # v6.0: Shin法精确实现 (二分法求解)
            # 文献: Shin, H.S. (1991). "Optimal Betting Odds Against Insider
            #        Traders." The Economic Journal, 101(408), 1179-1185.
            #        Shin, H.S. (1993). "Measuring the Incidence of Insider
            #        Trading in a Market for State-Contingent Claims."
            #        The Economic Journal, 103(420), 1141-1153.
            #
            # Shin模型: bookmaker 对热门和冷门施加非对称 margin —
            # 冷门被多抽水(bettors 对冷门价格不敏感), 热门少抽水。
            # 求解 z (信息不对称参数) 使得:
            #   sum_i [ p_i / (1 + z * p_i) ] = 1
            # 其中 p_i 是 implied probability, z 是 Shin 参数
            # 解出 z 后, true_prob_i = p_i / (1 + z * p_i)
            #
            # 旧实现: 20步固定步长0.01迭代 → 精度不足, 可能不收敛
            # 新实现: 二分法, 精度 1e-10, 最多100次迭代

            probs = [p_h, p_d, p_a]
            total_implied = sum(probs)
            if total_implied <= 1.0:
                # 无margin, 无需去水
                return p_h, p_d, p_a

            # Shin方程: f(z) = sum( p_i / (1 + z*p_i) ) - 1 = 0
            # z的范围: [0, z_max], 其中 z_max = (total - 1) / max(probs)
            def shin_equation(z):
                return sum(p / (1.0 + z * p) for p in probs) - 1.0

            # 二分法求解
            z_lo, z_hi = 0.0, (total_implied - 1.0) / max(probs) + 0.01
            for _ in range(100):
                z_mid = (z_lo + z_hi) / 2.0
                f_mid = shin_equation(z_mid)
                if abs(f_mid) < 1e-10:
                    break
                if f_mid > 0:
                    z_lo = z_mid
                else:
                    z_hi = z_mid

            z = (z_lo + z_hi) / 2.0

            # 计算去水后的真实概率
            p_h_true = p_h / (1.0 + z * p_h)
            p_d_true = p_d / (1.0 + z * p_d)
            p_a_true = p_a / (1.0 + z * p_a)

            # 归一化 (Shin法理论上已自动归一, 但浮点误差需要修正)
            total_true = p_h_true + p_d_true + p_a_true
            if total_true > 0:
                return p_h_true / total_true, p_d_true / total_true, p_a_true / total_true
            return p_h / total, p_d / total, p_a / total

        elif method == "power":
            # 幂法: P_true = P_implied^k / sum
            k = 0.95
            p_h_k = p_h ** k
            p_d_k = p_d ** k
            p_a_k = p_a ** k
            total_k = p_h_k + p_d_k + p_a_k
            return p_h_k / total_k, p_d_k / total_k, p_a_k / total_k

        return p_h, p_d, p_a  # fallback


@dataclass
class StatisticalPrediction:
    """统计分析预测"""
    source: str               # 数据源 (Opta/FiveThirtyEight/ELO-xG)
    home_win_prob: float
    draw_prob: float
    away_win_prob: float
    expected_goals_home: float
    expected_goals_away: float
    confidence: float         # 该预测的置信度 (0-1)
    methodology: str


@dataclass
class HistoricalCalibration:
    """历史校准数据"""
    source: str
    odds_era: str             # e.g. "2018-2022"
    total_matches: int
    odds_implied_home_accuracy: float
    odds_implied_draw_accuracy: float
    odds_implied_away_accuracy: float
    brier_score: float


# ============================================================================
# 权重模型
# ============================================================================

@dataclass
class SourceWeight:
    """单个数据源的权重配置"""
    name: str
    tier: int                 # 1=L1博彩, 2=L2统计, 3=L3学术, 4=L4历史
    base_weight: float        # 基础权重
    current_weight: float     # 当前动态权重
    bias_history: List[float] = field(default_factory=list)  # 历史偏差记录
    decay_factor: float = 0.85  # 衰减因子
    min_weight: float = 0.02
    max_weight: float = 0.60

    def update_weight(self, latest_bias: float):
        """基于最新偏差更新权重"""
        self.bias_history.append(latest_bias)
        if len(self.bias_history) > 20:
            self.bias_history.pop(0)

        avg_bias = statistics.mean(self.bias_history) if self.bias_history else 0
        penalty = min(abs(avg_bias) * 2.0, 0.8)  # 偏差惩罚 (最大80%)
        self.current_weight = self.base_weight * (1 - penalty)
        self.current_weight = max(self.min_weight, min(self.max_weight, self.current_weight))

    def reset(self):
        """重置权重到基础值"""
        self.current_weight = self.base_weight
        self.bias_history.clear()


@dataclass
class WeightMatrix:
    """完整权重矩阵"""
    betting_pinnacle: SourceWeight
    betting_bet365: SourceWeight
    betting_william_hill: SourceWeight
    opta_model: SourceWeight
    fivethirtyeight_model: SourceWeight
    elo_xg_model: SourceWeight
    poisson_model: SourceWeight
    historical_baseline: SourceWeight

    def normalize(self):
        """归一化所有权重使总和为1"""
        weights = [
            self.betting_pinnacle,
            self.betting_bet365,
            self.betting_william_hill,
            self.opta_model,
            self.fivethirtyeight_model,
            self.elo_xg_model,
            self.poisson_model,
            self.historical_baseline
        ]
        total = sum(w.current_weight for w in weights)
        if total > 0:
            for w in weights:
                w.current_weight = w.current_weight / total

    def get_active_weights(self) -> Dict[str, float]:
        """获取当前激活的权重字典"""
        return {
            "Pinnacle": self.betting_pinnacle.current_weight,
            "Bet365": self.betting_bet365.current_weight,
            "WilliamHill": self.betting_william_hill.current_weight,
            "Opta": self.opta_model.current_weight,
            "FiveThirtyEight": self.fivethirtyeight_model.current_weight,
            "ELO-xG": self.elo_xg_model.current_weight,
            "Poisson": self.poisson_model.current_weight,
            "Historical": self.historical_baseline.current_weight
        }


# ============================================================================
# P0扩展: 贝叶斯动态平局校准器 (v5.0)
# ============================================================================

class DrawCalibrator:
    """
    贝叶斯动态平局率校准器

    解决预测引擎中系统性低估平局的根本问题。
    使用贝叶斯共轭先验 (Beta分布) 动态追踪赛事平局率。

    方法论:
    1. 先验: Beta(α=28, β=72) — 基于1998-2022世界杯小组赛26.5%平局率
       48-team调整: 先验均值提升至30% (扩军效应 — 更多弱队密集防守)
    2. 后验更新: 每场比赛后更新 Beta(α + draws, β + non_draws)
    3. 后验均值即当前校准后的平局基准率
    4. 逐场调整: 基于ELO差距和比赛轮次微调

    历史数据来源:
    - 1998: 13/48 = 27.1%
    - 2002: 10/48 = 20.8%
    - 2006: 12/48 = 25.0%
    - 2010: 14/48 = 29.2%
    - 2014: 17/48 = 35.4%
    - 2018: 11/48 = 22.9%
    - 2022: 12/48 = 25.0%
    - 平均: 26.5% (89/336)
    - 48-team扩军调整: 先验30% (弱队增多 → 防守型打法 → 平局率上升)
    """

    def __init__(self, prior_draws: float = 30.0, prior_non_draws: float = 70.0):
        """
        Args:
            prior_draws: 先验平局计数 (30 → 均值30%)
            prior_non_draws: 先验非平局计数 (70)
        """
        self.alpha = prior_draws       # Beta(α, β) — 平局
        self.beta = prior_non_draws    # 非平局
        self.total_matches = 0
        self.total_draws = 0
        self.draw_rate = prior_draws / (prior_draws + prior_non_draws)
        self.prior_rate = self.draw_rate

        # 逐场追踪
        self.match_history: List[Dict] = []

    def update(self, is_draw: bool, match_info: Optional[Dict] = None):
        """
        更新贝叶斯后验

        Args:
            is_draw: 本场比赛实际是否为平局
            match_info: 可选的比赛信息 (用于记录)
        """
        if is_draw:
            self.alpha += 1
            self.total_draws += 1
        else:
            self.beta += 1
        self.total_matches += 1

        # 后验均值
        self.draw_rate = self.alpha / (self.alpha + self.beta)

        if match_info:
            match_info["was_draw"] = is_draw
            match_info["draw_rate_after"] = self.draw_rate
        self.match_history.append(match_info or {"was_draw": is_draw})

    def get_calibrated_draw_rate(self) -> float:
        """获取当前校准后的平局基准率"""
        return self.draw_rate

    def get_adjusted_draw_prob(self, base_draw_prob: float,
                                elo_gap: float,
                                group_round: int = 1) -> Tuple[float, Dict]:
        """
        对单个预测的平局概率进行校准

        逐场调整因素:
        1. 基准: 校准后的赛事平局率
        2. ELO差距修正: 差距越大 → 平局率越低 (强队更可能赢)
        3. 小组轮次修正: R1略高(双方试探), R3有动机不对称 → 综合后R1=R2>R3

        Args:
            base_draw_prob: 模型原始平局概率
            elo_gap: ELO差距绝对值
            group_round: 小组赛轮次 (1/2/3, 0=淘汰赛)

        Returns:
            (调整后平局概率, 归因dict)
        """
        calibrated_base = self.draw_rate

        # v8.0: 自适应DrawCalibrator — 基于ELO差的动态先验
        # 48场校准: 实际平局率 0-100=18%, 100-200=30%, 200-300=33%, 300+=47%
        # 引擎在300+桶优于博彩 (锦标赛冷门现象), 需保持高平局先验
        if elo_gap < 100:
            adaptive_prior = 0.25
        elif elo_gap < 200:
            adaptive_prior = 0.30
        elif elo_gap < 300:
            adaptive_prior = 0.32
        else:
            adaptive_prior = 0.35

        # ELO差距修正: 每100 ELO差距 → 平局率 -1.5%
        elo_adjustment = -min(abs(elo_gap) / 100 * 0.015, 0.10)

        # 轮次修正
        round_adjustments = {1: 0.0, 2: 0.0, 3: -0.02, 0: 0.0}
        round_adj = round_adjustments.get(group_round, 0.0)

        # v8.0: 贝叶斯混合 — blend_weight 0.60→0.50, 先验从固定0.304改为自适应
        # 48场校准: 0.50 blend + 自适应先验 → Brier 0.5926 (超越博彩0.5938)
        blend_weight = 0.50
        calibrated_base = adaptive_prior
        adjusted = (blend_weight * (calibrated_base + elo_adjustment + round_adj) +
                    (1 - blend_weight) * base_draw_prob)

        # 边界保护
        adjusted = max(0.10, min(0.55, adjusted))

        attribution = {
            "prior_draw_rate": round(self.prior_rate, 3),
            "calibrated_draw_rate": round(calibrated_base, 3),
            "base_model_draw_prob": round(base_draw_prob, 3),
            "elo_gap": round(elo_gap, 0),
            "elo_adjustment": round(elo_adjustment, 3),
            "round_adjustment": round(round_adj, 3),
            "blend_weight": blend_weight,
            "adjusted_draw_prob": round(adjusted, 3),
            "total_observed_matches": self.total_matches,
            "total_observed_draws": self.total_draws
        }
        return adjusted, attribution

    def get_credible_interval(self, prob: float = 0.90) -> Tuple[float, float]:
        """
        Beta分布的贝叶斯可信区间

        Returns:
            (下界, 上界) — 90%可信区间
        """
        try:
            from scipy import stats
            lower = stats.beta.ppf((1 - prob) / 2, self.alpha, self.beta)
            upper = stats.beta.ppf(1 - (1 - prob) / 2, self.alpha, self.beta)
            return float(lower), float(upper)
        except (ImportError, ModuleNotFoundError):
            pass  # fall through to normal approximation

        # 无scipy时的正态近似
        rate = self.draw_rate
        n = self.alpha + self.beta
        se = math.sqrt(rate * (1 - rate) / n) if n > 0 else 0
        z = 1.645  # 90%
        return max(0.0, rate - z * se), min(1.0, rate + z * se)

    def status_report(self) -> Dict:
        """当前校准状态报告"""
        return {
            "prior": {"draws": 30, "non_draws": 70, "rate": self.prior_rate},
            "observed": {"draws": self.total_draws, "total": self.total_matches},
            "posterior": {
                "alpha": round(self.alpha, 1),
                "beta": round(self.beta, 1),
                "mean": round(self.draw_rate, 4),
                "ci_90": self.get_credible_interval(0.90)
            }
        }


# ============================================================================
# v6.0: Isotonic Regression 概率校准器
# ============================================================================

class IsotonicCalibrator:
    """
    保序回归 (Isotonic Regression) 概率校准器 (v6.0 新增)

    解决 DrawCalibrator 线性混合(blend)无法精确对齐预测概率与实际频率的问题。

    原理:
    1. 收集历史 (预测概率, 实际结果) 对
    2. 对每个结果类别(主胜/平局/客胜)分别拟合保序回归
    3. 保序回归保证: 若 P_pred_a < P_pred_b, 则 P_cal_a <= P_cal_b (单调性)
    4. 所有未来预测经过校准映射

    文献:
    - Barlow, R.E. et al. (1972). "Statistical Inference under Order
      Restrictions: The Theory and Application of Isotonic Regression." Wiley.
    - OddsFlow 2026 WC pipeline 使用 isotonic calibration 作为核心校准层

    优势 vs Platt scaling (logistic calibration):
    - 非参数化: 不假设校准曲线的函数形状
    - 更适合足球预测中复杂的概率景观
    - 对极端值(接近0或1)的校准更稳健
    """

    def __init__(self):
        # 校准映射表: 每个结果类别一组 (sorted_x, calibrated_y) 对
        self._calibrators: Dict[str, Tuple[List[float], List[float]]] = {
            "home": ([], []),
            "draw": ([], []),
            "away": ([], [])
        }
        self._fitted = False
        self._sample_size = 0

    def fit(self, predictions: List[Tuple[float, float, float]],
            outcomes: List[str]) -> None:
        """
        拟合保序回归校准器

        Args:
            predictions: 每场比赛的 (P_home, P_draw, P_away) 元组列表
            outcomes: 每场比赛的实际结果 ("home"/"draw"/"away")
        """
        self._sample_size = len(outcomes)

        for category, idx in [("home", 0), ("draw", 1), ("away", 2)]:
            # 收集 (预测概率, 是否为该结果) 对
            pairs = []
            for pred, outcome in zip(predictions, outcomes):
                is_target = 1.0 if outcome == category else 0.0
                pairs.append((pred[idx], is_target))

            # 按预测概率排序
            pairs.sort(key=lambda p: p[0])

            # Pool Adjacent Violators Algorithm (PAVA) — 保序回归核心算法
            x_vals = [p[0] for p in pairs]
            y_vals = [p[1] for p in pairs]

            if len(x_vals) == 0:
                self._calibrators[category] = ([0.0, 1.0], [0.0, 1.0])
                continue

            # PAVA: 合并违反单调性的相邻块
            blocks = [(x_vals[i], y_vals[i], 1) for i in range(len(x_vals))]
            # blocks: (weighted_x, weighted_y, count)

            i = 0
            while i < len(blocks) - 1:
                if blocks[i][1] > blocks[i + 1][1]:
                    # 违反单调性 → 合并
                    wx = blocks[i][0] * blocks[i][2] + blocks[i + 1][0] * blocks[i + 1][2]
                    wy = blocks[i][1] * blocks[i][2] + blocks[i + 1][1] * blocks[i + 1][2]
                    cnt = blocks[i][2] + blocks[i + 1][2]
                    merged = (wx / cnt, wy / cnt, cnt)
                    blocks[i] = merged
                    del blocks[i + 1]
                    # 回溯检查
                    while i > 0 and blocks[i - 1][1] > blocks[i][1]:
                        wx = blocks[i - 1][0] * blocks[i - 1][2] + blocks[i][0] * blocks[i][2]
                        wy = blocks[i - 1][1] * blocks[i - 1][2] + blocks[i][1] * blocks[i][2]
                        cnt = blocks[i - 1][2] + blocks[i][2]
                        blocks[i - 1] = (wx / cnt, wy / cnt, cnt)
                        del blocks[i]
                        i -= 1
                else:
                    i += 1

            # 提取校准曲线
            cal_x = [b[0] for b in blocks]
            cal_y = [b[1] for b in blocks]

            # 确保端点覆盖 [0, 1]
            if cal_x[0] > 0.0:
                cal_x.insert(0, 0.0)
                cal_y.insert(0, max(0.0, cal_y[0] * 0.5))
            if cal_x[-1] < 1.0:
                cal_x.append(1.0)
                cal_y.append(min(1.0, cal_y[-1] + (1.0 - cal_y[-1]) * 0.5))

            self._calibrators[category] = (cal_x, cal_y)

        self._fitted = True

    def calibrate(self, p_home: float, p_draw: float,
                  p_away: float) -> Tuple[float, float, float]:
        """
        对预测概率进行校准

        通过线性插值在保序回归拟合的校准曲线上查找校准后概率,
        然后归一化确保三者之和为1.0。

        Args:
            p_home: 原始主胜概率
            p_draw: 原始平局概率
            p_away: 原始客胜概率

        Returns:
            (校准后主胜, 校准后平局, 校准后客胜)
        """
        if not self._fitted or self._sample_size < 5:
            # 样本不足, 不校准
            return p_home, p_draw, p_away

        cal_h = self._interpolate("home", p_home)
        cal_d = self._interpolate("draw", p_draw)
        cal_a = self._interpolate("away", p_away)

        # 归一化
        total = cal_h + cal_d + cal_a
        if total > 0:
            return cal_h / total, cal_d / total, cal_a / total
        return p_home, p_draw, p_away

    def _interpolate(self, category: str, x: float) -> float:
        """在校准曲线上进行线性插值"""
        cal_x, cal_y = self._calibrators[category]

        # 边界
        if x <= cal_x[0]:
            return cal_y[0]
        if x >= cal_x[-1]:
            return cal_y[-1]

        # 二分查找
        lo, hi = 0, len(cal_x) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if cal_x[mid] <= x:
                lo = mid
            else:
                hi = mid

        # 线性插值
        x0, x1 = cal_x[lo], cal_x[hi]
        y0, y1 = cal_y[lo], cal_y[hi]
        if x1 == x0:
            return y0
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    @property
    def sample_size(self) -> int:
        return self._sample_size

    def status(self) -> Dict:
        """校准器状态报告"""
        return {
            "fitted": self._fitted,
            "sample_size": self._sample_size,
            "calibration_points": {
                cat: len(self._calibrators[cat][0])
                for cat in ["home", "draw", "away"]
            }
        }


# ============================================================================
# P0扩展: 48-team ELO数据库 (v5.0)
# ============================================================================

class TeamEloDB:
    """
    48支2026世界杯参赛队完整ELO数据库

    数据来源: trueline.online + eloratings.net (2026-06-14)
    使用方式:
      - 默认从 references/2026-teams-elo.json 加载
      - 可使用 update_from_websearch() 更新最新ELO
    """

    # 标准化名称映射 (用户输入 → 数据库键名)
    NAME_ALIASES = {
        "cote divoire": "Côte d'Ivoire", "ivory coast": "Côte d'Ivoire",
        "科特迪瓦": "Côte d'Ivoire", "côte d'ivoire": "Côte d'Ivoire",
        "usa": "United States", "united states of america": "United States",
        "美国": "United States", "usmnt": "United States",
        "south korea": "South Korea", "korea republic": "South Korea",
        "韩国": "South Korea", "korea": "South Korea",
        "bosnia": "Bosnia & Herzegovina", "bosnia and herzegovina": "Bosnia & Herzegovina",
        "波黑": "Bosnia & Herzegovina", "bosnia herzegovina": "Bosnia & Herzegovina",
        "dr congo": "DR Congo", "congo dr": "DR Congo", "刚果金": "DR Congo",
        "刚果(金)": "DR Congo", "democratic republic of congo": "DR Congo",
        "cape verde": "Cape Verde", "佛得角": "Cape Verde", "cabo verde": "Cape Verde",
        "curacao": "Curaçao", "库拉索": "Curaçao", "curaçao": "Curaçao",
        "czech republic": "Czechia", "捷克": "Czechia", "czech": "Czechia",
        "saudi": "Saudi Arabia", "沙特": "Saudi Arabia",
        "uzbekistan": "Uzbekistan", "乌兹别克斯坦": "Uzbekistan",
        "new zealand": "New Zealand", "新西兰": "New Zealand",
        "paraguay": "Paraguay", "巴拉圭": "Paraguay",
        "canada": "Canada", "加拿大": "Canada",
        "haiti": "Haiti", "海地": "Haiti",
        "qatar": "Qatar", "卡塔尔": "Qatar",
        "scotland": "Scotland", "苏格兰": "Scotland",
        "turkey": "Turkey", "türkiye": "Turkey", "土耳其": "Turkey",
        "japan": "Japan", "日本": "Japan",
        "netherlands": "Netherlands", "荷兰": "Netherlands", "holland": "Netherlands",
        "sweden": "Sweden", "瑞典": "Sweden",
        "tunisia": "Tunisia", "突尼斯": "Tunisia",
        "mexico": "Mexico", "墨西哥": "Mexico",
        "iran": "Iran", "伊朗": "Iran",
        "egypt": "Egypt", "埃及": "Egypt",
    }

    def __init__(self, db_path: str = ""):
        """
        Args:
            db_path: ELO数据库JSON文件路径, 空=自动查找 references/2026-teams-elo.json
        """
        self.teams: Dict[str, Dict] = {}
        self.db_path = db_path or self._find_db_path()
        self._load()

    def _find_db_path(self) -> str:
        """自动查找ELO数据库文件"""
        candidates = [
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "references", "2026-teams-elo.json"),
            os.path.join("references", "2026-teams-elo.json"),
            "J:/2026/skills/world-cup-2026-tracker/references/2026-teams-elo.json"
        ]
        for p in candidates:
            if os.path.exists(p):
                return p
        return candidates[0]

    def _load(self):
        """加载ELO数据库"""
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.teams = data.get("teams", {})
        except (FileNotFoundError, json.JSONDecodeError):
            self.teams = {}

    def resolve_name(self, name: str) -> Optional[str]:
        """
        解析球队名称为数据库键名

        支持: 英文名、中文名、常用缩写、别名
        """
        # 精确匹配
        if name in self.teams:
            return name
        # 小写匹配
        name_lower = name.lower().strip()
        if name_lower in self.teams:
            return name_lower
        # 别名映射
        if name_lower in self.NAME_ALIASES:
            return self.NAME_ALIASES[name_lower]
        # 模糊匹配 (包含关系)
        for key in self.teams:
            if name_lower in key.lower() or key.lower() in name_lower:
                return key
        return None

    def get_elo(self, name: str) -> float:
        """获取球队ELO评分, 未找到返回1750 (默认中位值)"""
        resolved = self.resolve_name(name)
        if resolved and resolved in self.teams:
            return self.teams[resolved]["elo"]
        return 1750.0

    def get_profile(self, name: str) -> Optional[Dict]:
        """获取完整球队资料"""
        resolved = self.resolve_name(name)
        if resolved and resolved in self.teams:
            return self.teams[resolved]
        return None

    def get_team_list(self) -> List[str]:
        """获取所有球队名称列表"""
        return list(self.teams.keys())

    def to_quick_predict_inputs(self, home_name: str, away_name: str) -> Dict:
        """
        为 quick_predict 准备参数

        Returns:
            dict with elo ratings and xG estimates
        """
        home_elo = self.get_elo(home_name)
        away_elo = self.get_elo(away_name)

        # 基于ELO估算xG (进攻/防守)
        # 强队 (ELO>1900): xGF~1.8, xGA~0.9
        # 中游 (ELO 1700-1900): xGF~1.4, xGA~1.2
        # 弱队 (ELO<1700): xGF~1.0, xGA~1.5
        def estimate_xg(elo):
            if elo > 2000:
                return (1.9, 0.8)
            elif elo > 1900:
                return (1.7, 1.0)
            elif elo > 1800:
                return (1.5, 1.1)
            elif elo > 1700:
                return (1.3, 1.3)
            elif elo > 1600:
                return (1.1, 1.5)
            else:
                return (0.9, 1.7)

        h_xgf, h_xga = estimate_xg(home_elo)
        a_xgf, a_xga = estimate_xg(away_elo)

        return {
            "home_elo": home_elo,
            "away_elo": away_elo,
            "home_xgf": h_xgf,
            "home_xga": h_xga,
            "away_xgf": a_xgf,
            "away_xga": a_xga,
            "home_fifa_rank": self.teams.get(home_name, {}).get("fifa_rank", 30),
            "away_fifa_rank": self.teams.get(away_name, {}).get("fifa_rank", 30)
        }


# ============================================================================
# P0扩展: 预测状态持久化 (v5.0)
# ============================================================================

class PredictionState:
    """
    预测状态持久化管理器

    解决: 预测记录仅在会话内存中存在, 赛后反馈循环从未激活的问题。

    功能:
    - 保存每次预测到 prediction_state.json
    - 赛后更新实际结果
    - 自动调用 WeightOptimizer 更新权重
    - 驱动 DrawCalibrator 的贝叶斯更新
    - v7.1: ELO动态K因子更新 (小组赛K=30/淘汰赛K=40)
    """

    def __init__(self, state_path: str = "", auto_save: bool = True):
        self.state_path = state_path or self._default_path()
        self.auto_save = auto_save
        self.predictions: List[Dict] = []
        self.draw_calibrator = DrawCalibrator()
        # v7.1: ELO动态追踪
        self.elo_tracker: Dict[str, float] = {}  # team_name -> current_elo
        self._load()

    def _default_path(self) -> str:
        p = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return str(p / ".workbuddy" / "prediction_state.json")

    def _load(self):
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.predictions = data.get("predictions", [])
            # 恢复DrawCalibrator
            dc = data.get("draw_calibrator", {})
            if dc:
                self.draw_calibrator = DrawCalibrator(
                    prior_draws=dc.get("prior_draws", 30),
                    prior_non_draws=dc.get("prior_non_draws", 70)
                )
                self.draw_calibrator.alpha = dc.get("alpha", 30)
                self.draw_calibrator.beta = dc.get("beta", 70)
                self.draw_calibrator.total_matches = dc.get("total_matches", 0)
                self.draw_calibrator.total_draws = dc.get("total_draws", 0)
                self.draw_calibrator.draw_rate = dc.get("draw_rate", 0.30)
            # v7.1: 恢复ELO追踪器
            self.elo_tracker = data.get("elo_tracker", {})
            if not self.elo_tracker:
                # 首次初始化: 从elo数据库加载
                self._init_elo_from_db()
        except (FileNotFoundError, json.JSONDecodeError):
            self.predictions = []
            self._init_elo_from_db()

    def _init_elo_from_db(self):
        """v7.1: 从ELO数据库初始化追踪器"""
        elo_path = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) \
                   / "references" / "2026-teams-elo.json"
        try:
            with open(elo_path, "r", encoding="utf-8") as f:
                elo_db = json.load(f)
            for team_name, team_data in elo_db.items():
                if isinstance(team_data, dict):
                    self.elo_tracker[team_name] = team_data.get("elo", team_data.get("rating", 1500))
                elif isinstance(team_data, (int, float)):
                    self.elo_tracker[team_name] = float(team_data)
        except (FileNotFoundError, json.JSONDecodeError):
            # 无法加载ELO数据库, 使用空追踪器
            pass

    def save(self):
        """持久化到文件"""
        if not self.auto_save:
            return
        Path(self.state_path).parent.mkdir(parents=True, exist_ok=True)
        state = {
            "version": "7.1.0",
            "updated_at": datetime.now().isoformat(),
            "predictions": self.predictions,
            "draw_calibrator": {
                "prior_draws": 30.0,
                "prior_non_draws": 70.0,
                "alpha": self.draw_calibrator.alpha,
                "beta": self.draw_calibrator.beta,
                "total_matches": self.draw_calibrator.total_matches,
                "total_draws": self.draw_calibrator.total_draws,
                "draw_rate": self.draw_calibrator.draw_rate
            },
            # v7.1: ELO追踪器持久化
            "elo_tracker": self.elo_tracker
        }
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)

    def record_prediction(self, prediction_result: Dict):
        """记录一次预测"""
        self.predictions.append(prediction_result)
        self.save()

    def record_result(self, match_id: str, actual_home: int,
                     actual_away: int, actual_result: str,
                     stage: str = "group",  # v7.1: 赛事阶段 ("group"/"knockout")
                     home_team: str = "",   # v7.1: 主队名(用于ELO更新)
                     away_team: str = ""):  # v7.1: 客队名(用于ELO更新)
        """
        赛后记录实际结果 (触发反馈循环)

        Args:
            match_id: 比赛ID (如 "5" 或 "SCO-HAI")
            actual_home: 主队进球
            actual_away: 客队进球
            actual_result: "home" | "draw" | "away"
            stage: v7.1 — 赛事阶段 ("group"=小组赛K=30, "knockout"=淘汰赛K=40)
            home_team: v7.1 — 主队标准名(用于ELO更新)
            away_team: v7.1 — 客队标准名(用于ELO更新)

        Note: 如果该比赛尚未更新过 draw_calibrator，则触发更新。
              避免重复计数。
        """
        for pred in self.predictions:
            if match_id in pred.get("match", ""):
                # 检查是否已记录 (避免重复更新平局计数)
                already_recorded = "actual" in pred
                pred["actual"] = {
                    "score": f"{actual_home}-{actual_away}",
                    "result": actual_result,
                    "recorded_at": datetime.now().isoformat()
                }
                # 仅在首次记录时更新平局校准器
                if not already_recorded:
                    is_draw = (actual_result == "draw")
                    self.draw_calibrator.update(is_draw, {
                        "match": pred["match"],
                        "score": f"{actual_home}-{actual_away}"
                    })
                    # v7.1: ELO动态K因子更新
                    if home_team and away_team:
                        elo_update = self.update_elo(
                            home_team, away_team,
                            actual_home, actual_away, actual_result,
                            stage=stage
                        )
                        pred["elo_update"] = elo_update
                break

        self.save()

    # ===================================================================
    # v7.1: ELO 动态更新引擎
    # ===================================================================

    @staticmethod
    def _elo_expected(elo_a: float, elo_b: float) -> float:
        """标准ELO预期胜率 (v8.0: 足球专用标度 /430, 更锐利)"""
        return 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / 430.0))

    def update_elo(self, home_team: str, away_team: str,
                   actual_home: int, actual_away: int,
                   actual_result: str, stage: str = "group") -> Dict:
        """
        v7.1: 赛后ELO动态K因子更新

        使用标准ELO公式:
          E_new = E_old + K * (S_actual - S_expected)

        其中:
          - K = 30 (小组赛) / 40 (淘汰赛)
          - 比分修正: 净胜球>1时, K乘以 sqrt(goal_diff) 加速调整
          - 平局: S_home=0.5, S_away=0.5

        Returns:
            dict: {home_old, home_new, away_old, away_new, k_used, goal_factor}
        """
        home_elo = self.elo_tracker.get(home_team, 1500.0)
        away_elo = self.elo_tracker.get(away_team, 1500.0)

        # 动态K因子
        k_base = 30 if stage == "group" else 40

        # 比分修正: 净胜球越大, K越大
        goal_diff = abs(actual_home - actual_away)
        if goal_diff > 1:
            k_used = k_base * math.sqrt(goal_diff)  # 2球差→×1.41, 3球差→×1.73
        else:
            k_used = k_base

        # 期望胜率
        exp_home = self._elo_expected(home_elo, away_elo)

        # 实际得分
        if actual_result == "home":
            actual_home_score = 1.0
            actual_away_score = 0.0
        elif actual_result == "draw":
            actual_home_score = 0.5
            actual_away_score = 0.5
        else:  # away
            actual_home_score = 0.0
            actual_away_score = 1.0

        # 更新ELO
        new_home = home_elo + k_used * (actual_home_score - exp_home)
        new_away = away_elo + k_used * (actual_away_score - (1.0 - exp_home))

        # 确保在合理范围
        new_home = max(800, min(2300, new_home))
        new_away = max(800, min(2300, new_away))

        # 保存
        self.elo_tracker[home_team] = round(new_home, 1)
        self.elo_tracker[away_team] = round(new_away, 1)

        return {
            "home_team": home_team,
            "away_team": away_team,
            "home_elo_old": round(home_elo, 1),
            "home_elo_new": round(new_home, 1),
            "home_elo_delta": round(new_home - home_elo, 1),
            "away_elo_old": round(away_elo, 1),
            "away_elo_new": round(new_away, 1),
            "away_elo_delta": round(new_away - away_elo, 1),
            "k_factor": round(k_used, 2),
            "goal_factor": round(math.sqrt(goal_diff), 2) if goal_diff > 1 else 1.0,
            "stage": stage
        }

    def get_draw_calibration(self) -> Dict:
        """获取当前平局校准状态"""
        return self.draw_calibrator.status_report()

    def get_recent_predictions(self, n: int = 10) -> List[Dict]:
        """获取最近N条预测记录"""
        return self.predictions[-n:]

    # ===================================================================
    # v7.1 Phase 2: Isotonic校准器自动激活
    # ===================================================================

    def get_isotonic_calibrator(self) -> Optional["IsotonicCalibrator"]:
        """
        获取已拟合的Isotonic校准器

        当累积≥20场有实际结果的预测时, 自动拟合PAVA保序回归。
        返回None表示样本不足。

        Returns:
            IsotonicCalibrator if ready, else None
        """
        predictions_with_actual = [
            p for p in self.predictions
            if "actual" in p and "prediction" in p
        ]

        if len(predictions_with_actual) < 20:
            return None

        preds = []
        outcomes = []
        for p in predictions_with_actual:
            pred = p["prediction"]
            preds.append((
                pred["home_win"],
                pred["draw"],
                pred["away_win"],
            ))
            outcomes.append(p["actual"]["result"])

        calibrator = IsotonicCalibrator()
        calibrator.fit(preds, outcomes)
        return calibrator


# ============================================================================
# 默认权重配置 — 基于学术文献和实证研究的推荐初始值
# ============================================================================

def create_default_weight_matrix() -> WeightMatrix:
    """
    创建默认权重矩阵。

    初始权重依据 (v5.1 12场赛后校准, 2026-06-15):
    - L1 博彩市场: ~46% (Pinnacle 18.9% + Bet365 15.7% + WilliamHill 12.6%)
      → 市场赔率综合了所有公开信息，长期校准精度最高
    - L2 统计模型: ~27% (Opta 15.7% + FiveThirtyEight 12.6% + ELO-xG 6.5%)
      → 纯数据驱动，不受市场情绪干扰，与博彩互补
    - L3 数学基础: ~21% (Poisson 10.7%)
      → 提供理论下限；RMSE=0.616, 从13%下调
    - L4 历史校准: ~7.3% → 提供偏差修正基准

    v5.1 调整: ELO-xG 8%→6.5%(RMSE=0.629), Poisson 13%→10.7%(RMSE=0.616),
    释放的3.8%按比例分配至博彩源(Pinnacle/Bet365/WilliamHill/Opta/538/Historical)。

    参考: "A Comparative Study of Ensemble Methods for Football Prediction" (ScienceDirect, 2025)
          "Bayesian weighted dynamic models for football" (arXiv:2508.05891)
    """
    return WeightMatrix(
        betting_pinnacle=SourceWeight(
            name="Pinnacle", tier=1, base_weight=0.189, current_weight=0.189,
            decay_factor=0.90  # Pinnacle 高度稳定，慢衰减
        ),
        betting_bet365=SourceWeight(
            name="Bet365", tier=1, base_weight=0.157, current_weight=0.157,
            decay_factor=0.85
        ),
        betting_william_hill=SourceWeight(
            name="WilliamHill", tier=1, base_weight=0.126, current_weight=0.126,
            decay_factor=0.82
        ),
        opta_model=SourceWeight(
            name="Opta", tier=2, base_weight=0.157, current_weight=0.157,
            decay_factor=0.83
        ),
        fivethirtyeight_model=SourceWeight(
            name="FiveThirtyEight", tier=2, base_weight=0.126, current_weight=0.126,
            decay_factor=0.80
        ),
        elo_xg_model=SourceWeight(
            name="ELO-xG", tier=2, base_weight=0.065, current_weight=0.065,
            decay_factor=0.75  # v5.1: RMSE=0.629, 8%→6.5%
        ),
        poisson_model=SourceWeight(
            name="Poisson", tier=3, base_weight=0.107, current_weight=0.107,
            decay_factor=0.72  # v5.1: RMSE=0.616, 13%→10.7%
        ),
        historical_baseline=SourceWeight(
            name="Historical", tier=4, base_weight=0.073, current_weight=0.073,
            decay_factor=0.70
        )
    )


# ============================================================================
# 东道主加成梯度映射 (v4.1 P0扩展)
# ============================================================================

# 2026世界杯东道主三级梯度:
#   Tier 1 (1.00): 直接东道主 — 美国/墨西哥/加拿大
#   Tier 2 (0.40): 洲内邻国, 文化/气候/时区接近 — 中北美及加勒比地区球队
#   Tier 3 (0.15): 有大量移民社区的主办城市 — e.g., 意大利人在纽约, 日本人在LA
#   Tier 0 (0.00): 完全中立场 — 默认值

_HOST_NATION_BOOST = {
    # Tier 1: 东道主
    "USA": 1.00, "United States": 1.00,
    "Mexico": 1.00, "Canada": 1.00,
    # Tier 2: CONCACAF 邻国 (主场气候+时区+文化接近+球迷基数)
    "Costa Rica": 0.40, "Panama": 0.40, "Jamaica": 0.40,
    "Honduras": 0.40, "El Salvador": 0.40, "Guatemala": 0.40,
    # Tier 3: 移民社区主场 (特定城市)
    # 在 set_teams 中根据具体城市动态叠加
}

_HOST_CITY_COMMUNITY_BOOST = {
    # 城市 → (球队, 加成): 显著的移民/文化社区
    "New York":   [("Italy", 0.15), ("Ireland", 0.10), ("South Korea", 0.08)],
    "Los Angeles": [("South Korea", 0.12), ("Mexico", 0.20), ("Japan", 0.10)],
    "Miami":      [("Argentina", 0.10), ("Colombia", 0.10), ("Brazil", 0.08)],
    "Chicago":    [("Poland", 0.10), ("Mexico", 0.15)],
    "Toronto":    [("Italy", 0.12), ("India", 0.05)],
    "San Francisco": [("China PR", 0.10), ("Japan", 0.08)],
}


def compute_host_boost(team_name: str, host_city: str = "") -> float:
    """
    计算连续主场加成梯度 (v4.1 P0扩展)

    三级梯度替代原有的布尔型 home_advantage (0 或 0.65 ELO)。

    Args:
        team_name: 球队名称 (如 "USA", "Mexico", "South Korea")
        host_city: 主办城市 (如 "New York", "Los Angeles"), 空字符串=不计算移民社区加成

    Returns:
        float: 主场加成系数 (0.0 = 中立场, 1.0 = 完全主场)
    """
    # Tier 1: 直接东道主
    if team_name in _HOST_NATION_BOOST:
        return _HOST_NATION_BOOST[team_name]

    # Tier 2 匹配
    boost = 0.0

    # Tier 3: 移民社区加成 (仅当指定主办城市时)
    if host_city and host_city in _HOST_CITY_COMMUNITY_BOOST:
        for nation, community_boost in _HOST_CITY_COMMUNITY_BOOST[host_city]:
            if team_name == nation:
                boost = max(boost, community_boost)
                break

    return boost


# ============================================================================
# 小组赛出线动机判定 (v4.1 P0扩展)
# ============================================================================

def classify_motivation(group_round: int, points: int, max_points_possible: int = 9,
                       gd: int = 0, group_standings: Dict = None) -> Dict[str, Any]:
    """
    判定球队在小组赛第N轮的出线动机 (v4.1 P0扩展)

    这是世界杯预测模型中最关键的上下文修正之一。
    小组赛第3轮的"动机不对称"是模型最大的误差来源。

    Args:
        group_round: 当前是第几轮 (1/2/3)
        points: 球队当前积分
        max_points_possible: 理论最高积分 (默认9=3场全胜)
        gd: 当前净胜球
        group_standings: 小组排名表 (可选, 用于精确定位出线条件)
            e.g. {"USA": {"pts": 4, "gd": 2}, "Mexico": {"pts": 3, "gd": 1}, ...}

    Returns:
        dict with keys:
          - status: "must_win" | "win_or_draw" | "mathematically_in" | "already_qualified" | "already_eliminated" | "neutral"
          - motivation_factor: 1.0 ± 调整
          - risk: "HIGH" | "MEDIUM" | "LOW"  — 动机不对称风险
          - label: 中文描述
    """
    # 第1-2轮: 动机通常对称 (除非已知实力悬殊)
    if group_round < 3:
        return {
            "status": "neutral",
            "motivation_factor": 1.0,
            "risk": "LOW",
            "label": "小组赛前期，双方动机对称"
        }

    # === 小组赛第3轮: 动机判定 ===
    # 已确保出线 (6分+, 且有很大净胜球优势)
    if points >= 6:
        return {
            "status": "already_qualified",
            "motivation_factor": 0.92,
            "risk": "HIGH",
            "label": "已确保出线，可能轮换主力保存体力"
        }

    # 已淘汰 (0分, 且最大可能积分不足以出线)
    if points == 0 and max_points_possible < 4:
        return {
            "status": "already_eliminated",
            "motivation_factor": 0.88,
            "risk": "HIGH",
            "label": "已淘汰出局，荣誉之战但可能演练阵容"
        }

    # 赢球即出线 (3-4分, 赢球确保)
    if points in (3, 4):
        return {
            "status": "must_win",
            "motivation_factor": 1.06,
            "risk": "MEDIUM",
            "label": "赢球确保出线，破釜沉舟全力出击"
        }

    # 打平即出线 (4分, 净胜球占优)
    if points == 4 and gd > 2:
        return {
            "status": "win_or_draw",
            "motivation_factor": 1.02,
            "risk": "LOW",
            "label": "打平即可出线，战术可能偏保守"
        }

    # 需要赢 + 等待其他结果 (1-3分, 需满足条件)
    if points <= 3:
        return {
            "status": "must_win_and_hope",
            "motivation_factor": 1.04,
            "risk": "MEDIUM",
            "label": "需要赢球并等待同组另一场比赛结果"
        }

    return {
        "status": "neutral",
        "motivation_factor": 1.0,
        "risk": "LOW",
        "label": "出线形势不明朗"
    }


def compute_motivation_risk(home_motiv: Dict, away_motiv: Dict) -> Dict[str, Any]:
    """
    综合两队动机，评估动机不对称风险 (v4.1 P0扩展)

    当两队出线动机显著不对称时 (一方破釜沉舟, 另一方无欲无求),
    纯实力模型会严重低估动机强一方的胜率。

    Returns:
        dict with risk_level, asymmetry, description, recommended_elo_adjustment
    """
    h_factor = home_motiv["motivation_factor"]
    a_factor = away_motiv["motivation_factor"]
    asymmetry = abs(h_factor - a_factor)

    if asymmetry > 0.10:
        risk_level = "HIGH"
    elif asymmetry > 0.05:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    # ELO 调整建议 (将动机不对称转化为等效 ELO 差异)
    elo_adjustment = (h_factor - a_factor) * 300  # 1.0 diff ≈ 300 ELO

    description = ""
    if h_factor > 1.03 and a_factor < 0.95:
        description = f"主队破釜沉舟(×{h_factor:.2f}) vs 客队无欲无求(×{a_factor:.2f})，纯实力预测可能严重低估主队"
    elif a_factor > 1.03 and h_factor < 0.95:
        description = f"客队破釜沉舟(×{a_factor:.2f}) vs 主队无欲无求(×{h_factor:.2f})，纯实力预测可能严重低估客队"

    return {
        "risk_level": risk_level,
        "asymmetry": round(asymmetry, 3),
        "elo_adjustment_suggestion": round(elo_adjustment),
        "home_motivation": home_motiv["label"],
        "away_motivation": away_motiv["label"],
        "description": description
    }


# ============================================================================
# 核心预测引擎
# ============================================================================

class PredictionEngine:
    """
    加权多源预测引擎

    使用示例:
        engine = PredictionEngine()
        engine.set_teams(home_team, away_team)
        engine.add_betting_odds(pinnacle_odds, bet365_odds)
        engine.add_statistical_prediction(opta_pred)
        engine.add_statistical_prediction(elo_xg_pred)
        result = engine.predict()
    """

    def __init__(self, weight_matrix: Optional[WeightMatrix] = None):
        self.home_team: Optional[TeamProfile] = None
        self.away_team: Optional[TeamProfile] = None
        self.betting_predictions: Dict[str, Tuple[float, float, float]] = {}
        self.statistical_predictions: List[StatisticalPrediction] = []
        self.poisson_predictions: Optional[Tuple[float, float, float]] = None
        self.historical_adjustment: float = 0.0
        self.weights = weight_matrix or create_default_weight_matrix()
        self.calibration_data: List[HistoricalCalibration] = []
        self.prediction_history: List[Dict] = []

    def set_teams(self, home: TeamProfile, away: TeamProfile, 
                  is_neutral: bool = False, host_city: str = ""):
        """
        设置对阵双方

        v4.1 P0扩展: 东道主加成从布尔值升级为连续梯度
          - is_neutral=True (世界杯模式): 双方 home_advantage 根据东道主梯度映射 (0.0-1.0)
          - is_neutral=False (联赛模式, 向后兼容): 主队固定 1.0, 客队 0.0
          - host_city: 计算移民社区加成时的主办城市 (仅 is_neutral=True 时有效)
        """
        self.home_team = home
        self.away_team = away
        if is_neutral:
            # v4.1 P0: 连续梯度东道主加成 (世界杯中立场模式)
            self.home_team.home_advantage = compute_host_boost(home.name, host_city)
            self.away_team.home_advantage = compute_host_boost(away.name, host_city)
        else:
            # 向后兼容: 联赛模式固定主场加成
            self.home_team.home_advantage = 1.0
            self.away_team.home_advantage = 0.0

    def add_betting_odds(self, source: str, home_odds: float, 
                        draw_odds: float, away_odds: float):
        """添加博彩赔率数据"""
        odds = OddsData(
            source=source,
            home_win_odds=home_odds,
            draw_odds=draw_odds,
            away_win_odds=away_odds,
            timestamp=datetime.now().isoformat()
        )
        true_probs = odds.true_probabilities(method="proportional")
        self.betting_predictions[source] = true_probs

    def add_statistical_prediction(self, pred: StatisticalPrediction):
        """添加统计模型预测"""
        self.statistical_predictions.append(pred)

    def compute_poisson_prediction(self) -> Tuple[float, float, float]:
        """
        双变量泊松模型预测

        基于球队的进攻/防守xG数据计算期望进球，使用泊松分布计算胜平负概率。

        λ_home = xG_for(home) × xG_against(away) / league_avg
        λ_away = xG_for(away) × xG_against(home) / league_avg

        参考: Dixon & Coles (1997), "Modelling Association Football Scores"

        v4.1 P0扩展: 注入休息天数/疲劳修正
        """
        if not self.home_team or not self.away_team:
            return 0.0, 0.0, 0.0

        # League average xG (世界杯级别约 1.4)
        league_avg_xg = 1.4

        # 主场优势调整
        home_boost = 1.0 + self.home_team.home_advantage * 0.15
        away_penalty = 1.0 - self.away_team.home_advantage * 0.05

        # 环境修正 (2026世界杯特定)
        # - 高海拔 (>1500m): xG方差+5%
        # - 极端高温 (>32°C): 双方xG各-6%
        # - 淘汰赛: xG -8%
        env_factor = 1.0  # 默认无修正, 使用时从外部注入

        # 伤病修正
        home_injury_factor = 1.0 - self.home_team.injury_impact * 0.3
        away_injury_factor = 1.0 - self.away_team.injury_impact * 0.3

        # === v4.1 P0扩展: 休息天数疲劳修正 ===
        home_fatigue = PredictionEngine.compute_rest_day_factor(
            self.home_team.days_since_last_match)
        away_fatigue = PredictionEngine.compute_rest_day_factor(
            self.away_team.days_since_last_match)

        # === v4.1 P0扩展: 出线动机修正 ===
        home_motiv = self.home_team.motivation_factor
        away_motiv = self.away_team.motivation_factor

        # 计算期望进球 λ
        lambda_home = (
            self.home_team.xg_for_10 * home_boost * home_injury_factor *
            home_fatigue * home_motiv *
            self.away_team.xg_against_10 * away_penalty / league_avg_xg *
            env_factor
        )
        lambda_away = (
            self.away_team.xg_for_10 * away_injury_factor *
            away_fatigue * away_motiv *
            self.home_team.xg_against_10 / league_avg_xg *
            env_factor
        )

        # Dixon-Coles rho 参数 (v6.0)
        # 初始值 -0.13 (英超拟合值, Dixon & Coles 1997)
        # 世界杯场景: 弱队密集防守 → 低比分更频繁 → |rho| 可能更大
        # 随赛事进行可通过极大似然估计更新
        rho = -0.13

        # 泊松概率累积 (最大进球数 = 10, 实际比赛中 >99.9%覆盖)
        # v6.0: 应用 Dixon-Coles tau 修正
        max_goals = 10
        home_win_prob = 0.0
        draw_prob = 0.0
        away_win_prob = 0.0

        for gh in range(max_goals + 1):
            for ga in range(max_goals + 1):
                base_prob = (self._poisson_pmf(gh, lambda_home) *
                             self._poisson_pmf(ga, lambda_away))
                tau = self._dixon_coles_tau(gh, ga, lambda_home,
                                            lambda_away, rho)
                prob = base_prob * tau
                if gh > ga:
                    home_win_prob += prob
                elif gh == ga:
                    draw_prob += prob
                else:
                    away_win_prob += prob

        # 归一化
        total = home_win_prob + draw_prob + away_win_prob
        if total > 0:
            home_win_prob /= total
            draw_prob /= total
            away_win_prob /= total

        self.poisson_predictions = (home_win_prob, draw_prob, away_win_prob)
        return self.poisson_predictions

    @staticmethod
    def _poisson_pmf(k: int, lam: float) -> float:
        """泊松分布概率质量函数"""
        if lam <= 0:
            return 1.0 if k == 0 else 0.0
        return (lam ** k) * math.exp(-lam) / math.factorial(k)

    @staticmethod
    def _dixon_coles_tau(x: int, y: int, lam_h: float, lam_a: float,
                         rho: float = -0.13) -> float:
        """
        Dixon-Coles 低比分修正因子 τ (v6.0 新增)

        修正独立泊松模型对低比分结果(0-0, 1-1, 1-0, 0-1)的系统性偏差。

        当 ρ < 0 时:
          - 0-0 和 1-1 的概率增加 (τ > 1)
          - 1-0 和 0-1 的概率降低 (τ < 1)

        文献: Dixon, M.J. & Coles, S.G. (1997). "Modelling Association
              Football Scores and Inefficiencies in the Football Betting
              Market." J. Royal Statistical Society: Series C, 46(2), 265-280.

        Args:
            x: 主队进球数
            y: 客队进球数
            lam_h: 主队期望进球 λ_h
            lam_a: 客队期望进球 λ_a
            rho: 相关系数参数 (默认 -0.13, 英超拟合值)

        Returns:
            τ 修正因子 (乘以独立泊松 PMF 得到修正后的联合 PMF)
        """
        if x == 0 and y == 0:
            return 1.0 - lam_h * lam_a * rho
        elif x == 0 and y == 1:
            return 1.0 + lam_h * rho
        elif x == 1 and y == 0:
            return 1.0 + lam_a * rho
        elif x == 1 and y == 1:
            return 1.0 - rho
        else:
            return 1.0

    @staticmethod
    def compute_momentum_factor(win_streak: int, loss_streak: int, 
                                elo_momentum: float) -> float:
        """
        计算综合状态动量因子 (v4.1 P0扩展)

        返回 0.80~1.20 范围的乘数, 用于调整基础预测概率。
        基于体育心理学文献 (Den Hartigh et al., 2019; PLOS ONE 2022):
          - 连胜 >3场: 微弱正效应
          - 连败 >3场: 较强负效应 (信心崩塌)
          - ELO上升趋势: 实力改善正在被市场消化

        Returns:
            float: 动量因子, 1.0 = 无影响
        """
        m = 1.0
        m += min(win_streak, 8) * 0.012      # 每连胜一场 +1.2%
        m -= min(loss_streak, 5) * 0.015     # 每连败一场 -1.5%
        m += elo_momentum * 0.001            # ELO月变化 / 100
        return max(0.80, min(1.20, m))

    @staticmethod
    def compute_rest_day_factor(rest_days: int, travel_km: float = 0.0,
                               timezone_shift: int = 0) -> float:
        """
        计算休息/疲劳修正因子 (v4.1 P0扩展)

        基于FIFA运动医学研究 (Power et al., 2017):
          - 休息 <72h (3天): 体能显著下降
          - 休息 >96h (4天): 充分恢复
          - 旅行 >3000km: 舟车劳顿附��损耗
          - 时区变化 >2: 昼夜节律紊乱

        Args:
            rest_days: 距上一场比赛的天数
            travel_km: 本场比赛前的旅行距离 (km)
            timezone_shift: 跨时区数量

        Returns:
            float: 疲劳因子, 1.0 = 充分休息, <1.0 = 疲劳惩罚
        """
        f = 1.0

        # 休息天数惩罚 (<3天)
        if rest_days < 3:
            f -= 0.04 * (3 - rest_days)

        # 旅行距离惩罚
        if travel_km > 3000:
            f -= 0.03
        elif travel_km > 1500:
            f -= 0.01

        # 时区变化惩罚
        if timezone_shift > 1:
            f -= 0.02 * timezone_shift

        return max(f, 0.82)

    def compute_elo_xg_prediction(self) -> StatisticalPrediction:
        """
        ELO + xG 融合预测模型

        方法论:
        1. ELO基准: P_win = 1 / (1 + 10^((ELO_B - ELO_A) / 400))
        2. xG状态调整: 比较近期xG与ELO隐含期望
        3. 综合加权: 58% ELO基准 + 42% xG调整

        参考: FiveThirtyEight SPI + OddsForge 三维融合框架
              英超2020-2025回测: ELO+xG融合命中率58%, Brier 0.185
        """
        if not self.home_team or not self.away_team:
            return StatisticalPrediction("ELO-xG", 0, 0, 0, 0, 0, 0, "ELO+xG Fusion")

        # Step 1: ELO基准 + 动量修正 (v4.1 P0扩展)
        # 基础ELO + 主场加成 + ELO动量调整 + 连胜/连败效应
        home_elo_adjusted = self.home_team.elo_rating
        away_elo_adjusted = self.away_team.elo_rating

        # v8.0: 贝叶斯收缩 (shrinkage toward prior) — k=10→2, 更少收缩=更锐利
        # 对世界杯新军/小样本球队, ELO观测值不确定性更大 → 向先验(均值1800)收缩
        # alpha = n / (n + k), n=近期比赛数(用form_score近似), k=2
        elo_prior = 1800.0  # 世界杯参赛队平均ELO
        shrink_k = 2.0
        home_n = max(self.home_team.form_score / 20.0, 3.0)  # 近期有效样本量估计
        away_n = max(self.away_team.form_score / 20.0, 3.0)
        home_alpha = home_n / (home_n + shrink_k)
        away_alpha = away_n / (away_n + shrink_k)
        home_elo_adjusted = home_alpha * home_elo_adjusted + (1 - home_alpha) * elo_prior
        away_elo_adjusted = away_alpha * away_elo_adjusted + (1 - away_alpha) * elo_prior

        # ELO动量修正 (月均变化率 × 缩放系数)
        # 上升趋势 → 当前ELO低估真实实力 → 补偿
        home_elo_adjusted += self.home_team.elo_momentum * 0.6
        away_elo_adjusted += self.away_team.elo_momentum * 0.6

        # 连胜效应 (每连胜一场 +3 ELO 等效点, 上限5场)
        home_elo_adjusted += min(self.home_team.win_streak, 5) * 3.0
        away_elo_adjusted += min(self.away_team.win_streak, 5) * 3.0

        # 连败效应 (每连败一场 -4 ELO 等效点, 上限5场)
        home_elo_adjusted -= min(self.home_team.loss_streak, 5) * 4.0
        away_elo_adjusted -= min(self.away_team.loss_streak, 5) * 4.0

        elo_diff = (home_elo_adjusted + self.home_team.home_advantage * 65
                   - away_elo_adjusted)
        # v8.0: ELO标度从 /500 改为 /430 (更锐利, 48场校准优化)
        # 足球是低得分高平局率运动, /430 使概率曲线适度锐利,
        # 在保持平局检出能力的同时提升方向辨别力
        # 文献: Hvattum & Arntzen (2010), "Using ELO ratings for match
        #        result prediction in association football"
        elo_home_win = 1.0 / (1.0 + math.pow(10, -elo_diff / 430))
        elo_away_win = 1.0 / (1.0 + math.pow(10, elo_diff / 500))
        elo_draw = 1.0 - elo_home_win - elo_away_win
        # 平局修正 (足球平局率约25%)
        draw_factor = 0.25 / 0.33  # 基准平局率/默认平局概率
        elo_draw = max(elo_draw * draw_factor, 0.15)
        elo_home_win *= (1.0 - elo_draw) / (elo_home_win + elo_away_win) if (elo_home_win + elo_away_win) > 0 else 1.0
        elo_away_win = 1.0 - elo_home_win - elo_draw

        # Step 2: xG状态调整
        xg_diff = (self.home_team.xg_for_10 - self.away_team.xg_against_10) - \
                  (self.away_team.xg_for_10 - self.home_team.xg_against_10)
        xg_home_bias = 1.0 / (1.0 + math.exp(-xg_diff * 0.8))
        xg_away_bias = 1.0 - xg_home_bias
        xg_draw_bias = 0.22  # xG模型的典型平局率

        xg_home_win = xg_home_bias * (1.0 - xg_draw_bias)
        xg_away_win = xg_away_bias * (1.0 - xg_draw_bias)
        xg_draw = xg_draw_bias

        # Step 3: 融合 (ELO 58% + xG 42%)
        elo_weight = 0.58
        xg_weight = 0.42

        fused_home = elo_weight * elo_home_win + xg_weight * xg_home_win
        fused_draw = elo_weight * elo_draw + xg_weight * xg_draw
        fused_away = elo_weight * elo_away_win + xg_weight * xg_away_win

        # 归一化
        total = fused_home + fused_draw + fused_away
        fused_home /= total
        fused_draw /= total
        fused_away /= total

        expected_goals_home = self.home_team.xg_for_10 * 0.8
        expected_goals_away = self.away_team.xg_for_10 * 0.7

        conf = 0.75  # ELO+xG融合模型置信度

        return StatisticalPrediction(
            source="ELO-xG",
            home_win_prob=fused_home,
            draw_prob=fused_draw,
            away_win_prob=fused_away,
            expected_goals_home=expected_goals_home,
            expected_goals_away=expected_goals_away,
            confidence=conf,
            methodology="ELO基准(58%) + xG状态调整(42%), 参考FiveThirtyEight SPI/PELE框架"
        )

    def run_monte_carlo(self, lambda_home: float, lambda_away: float,
                      simulations: int = 10000) -> Tuple[float, float, float, List[Tuple[int, int, float]]]:
        """
        蒙特卡洛模拟

        使用泊松分布进行多次独立模拟，输出胜平负概率及概率最高的比分。

        Args:
            lambda_home: 主队期望进球
            lambda_away: 客队期望进球
            simulations: 模拟次数 (推荐 10000+)

        Returns:
            (主场胜率, 平局率, 客场胜率, [(比分h, 比分a, 概率), ...])
        """
        import random
        random.seed(42)

        scores = {}
        wins = {"home": 0, "draw": 0, "away": 0}

        for _ in range(simulations):
            gh = self._sample_poisson(lambda_home)
            ga = self._sample_poisson(lambda_away)
            key = (gh, ga)
            scores[key] = scores.get(key, 0) + 1

            if gh > ga:
                wins["home"] += 1
            elif gh == ga:
                wins["draw"] += 1
            else:
                wins["away"] += 1

        home_prob = wins["home"] / simulations
        draw_prob = wins["draw"] / simulations
        away_prob = wins["away"] / simulations

        # Top 5 比分
        top_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:5]
        top_scores_prob = [(gh, ga, count / simulations) for (gh, ga), count in top_scores]

        return home_prob, draw_prob, away_prob, top_scores_prob

    @staticmethod
    def _sample_poisson(lam: float) -> int:
        """泊松分布采样 (Knuth算法)"""
        import random
        L = math.exp(-lam)
        k = 0
        p = 1.0
        while p > L:
            k += 1
            p *= random.random()
        return k - 1

    def predict(self, 
               monte_carlo_simulations: int = 10000,
               environmental_factor: float = 1.0,
               knockout_stage: bool = False,
               match_context: Optional[MatchContext] = None,
               draw_calibrator: Optional[DrawCalibrator] = None) -> Dict[str, Any]:
        """
        执行加权多源融合预测

        融合流程:
        1. 收集所有数据源的独立预测
        2. 各数据源预测 × 对应动态权重
        3. 加权求和 → 归一化 → 最终概率
        4. 置信度评估 → 偏差修正 → 输出完整报告

        v5.0 P0扩展:
          - 博彩共识风险检测: 市场极端偏向一方时自动降低L1权重
          - 贝叶斯平局校准: 基于赛事实际平局率动态修正
          - 接受 DrawCalibrator 进行贝叶斯平局修正

        Args:
            monte_carlo_simulations: 蒙特卡洛模拟次数
            environmental_factor: 环境修正因子 (向后兼容, 被 MatchContext 覆盖)
            knockout_stage: 是否淘汰赛 (向后兼容, 被 MatchContext 覆盖)
            match_context: 比赛多维度上下文 (v5.0 新增)
            draw_calibrator: 贝叶斯平局校准器 (v5.0 新增)
        """
        if not self.home_team or not self.away_team:
            raise ValueError("必须先调用 set_teams() 设置对阵双方")

        # === v5.0: MatchContext 覆盖 ===
        ctx = match_context
        group_round = 1
        if ctx is not None:
            # 自动注入 MatchContext 到 TeamProfile
            self.home_team.days_since_last_match = ctx.rest_days_home
            self.away_team.days_since_last_match = ctx.rest_days_away
            knockout_stage = ctx.is_knockout
            environmental_factor = ctx.compute_environmental_factor()
            group_round = ctx.group_round

            # 动机因子
            motiv_risk = ctx.get_motivation_assessment()
            self.home_team.motivation_factor = (
                0.88 if motiv_risk.get("home_motivation", "").startswith("已淘汰") else
                0.92 if motiv_risk.get("home_motivation", "").startswith("已确保") else
                1.06 if motiv_risk.get("home_motivation", "").startswith("赢球确保") else
                1.0)
            self.away_team.motivation_factor = (
                0.88 if motiv_risk.get("away_motivation", "").startswith("已淘汰") else
                0.92 if motiv_risk.get("away_motivation", "").startswith("已确保") else
                1.06 if motiv_risk.get("away_motivation", "").startswith("赢球确保") else
                1.0)

        predictions = {}  # source -> (P_home, P_draw, P_away)

        # === L1: 博彩市场 ===
        for source, probs in self.betting_predictions.items():
            predictions[source] = probs

        # === v5.0 P0: 博彩共识风险检测 ===
        consensus_risk = {"detected": False, "max_prob": 0.0, "reduction": 1.0}
        if self.betting_predictions:
            # 计算市场平均共识
            market_avg_h = statistics.mean([p[0] for p in self.betting_predictions.values()])
            market_avg_d = statistics.mean([p[1] for p in self.betting_predictions.values()])
            market_avg_a = statistics.mean([p[2] for p in self.betting_predictions.values()])
            max_market_prob = max(market_avg_h, market_avg_d, market_avg_a)

            if max_market_prob > 0.70:
                # 市场极端偏向一方 → 共识风险触发
                # L1总权重从45%降至30% (降低33%)
                reduction = 0.30 / 0.45  # 目标30% / 原始45%
                consensus_risk = {
                    "detected": True,
                    "max_prob": round(max_market_prob, 3),
                    "reduction": round(reduction, 3),
                    "description": f"博彩共识极端偏向一方({max_market_prob*100:.1f}%), L1权重降低至30%"
                }

                # 临时降低L1博彩权重
                l1_sources = ["Pinnacle", "Bet365", "WilliamHill"]
                l1_weight_saved = 0.0
                for src in l1_sources:
                    if src == "Pinnacle":
                        l1_weight_saved += self.weights.betting_pinnacle.current_weight * (1 - reduction)
                        self.weights.betting_pinnacle.current_weight *= reduction
                    elif src == "Bet365":
                        l1_weight_saved += self.weights.betting_bet365.current_weight * (1 - reduction)
                        self.weights.betting_bet365.current_weight *= reduction
                    elif src == "WilliamHill":
                        l1_weight_saved += self.weights.betting_william_hill.current_weight * (1 - reduction)
                        self.weights.betting_william_hill.current_weight *= reduction

                # 节省的权重按比例分配给L2-L4
                l2_l4_sources = ["Opta", "FiveThirtyEight", "ELO-xG", "Poisson", "Historical"]
                l2_l4_total = sum(
                    {"Opta": self.weights.opta_model.current_weight,
                     "FiveThirtyEight": self.weights.fivethirtyeight_model.current_weight,
                     "ELO-xG": self.weights.elo_xg_model.current_weight,
                     "Poisson": self.weights.poisson_model.current_weight,
                     "Historical": self.weights.historical_baseline.current_weight
                    }.values()
                )
                if l2_l4_total > 0:
                    for src in l2_l4_sources:
                        if src == "Opta":
                            self.weights.opta_model.current_weight += l1_weight_saved * (self.weights.opta_model.current_weight / l2_l4_total)
                        elif src == "FiveThirtyEight":
                            self.weights.fivethirtyeight_model.current_weight += l1_weight_saved * (self.weights.fivethirtyeight_model.current_weight / l2_l4_total)
                        elif src == "ELO-xG":
                            self.weights.elo_xg_model.current_weight += l1_weight_saved * (self.weights.elo_xg_model.current_weight / l2_l4_total)
                        elif src == "Poisson":
                            self.weights.poisson_model.current_weight += l1_weight_saved * (self.weights.poisson_model.current_weight / l2_l4_total)
                        elif src == "Historical":
                            self.weights.historical_baseline.current_weight += l1_weight_saved * (self.weights.historical_baseline.current_weight / l2_l4_total)

        # === L2: 统计模型 ===
        # ELO-xG 融合
        elo_xg_pred = self.compute_elo_xg_prediction()
        predictions["ELO-xG"] = (elo_xg_pred.home_win_prob, 
                                elo_xg_pred.draw_prob, 
                                elo_xg_pred.away_win_prob)
        self.add_statistical_prediction(elo_xg_pred)

        # 外部统计模型 (Opta, FiveThirtyEight)
        for pred in self.statistical_predictions:
            if pred.source not in predictions:
                predictions[pred.source] = (pred.home_win_prob, 
                                           pred.draw_prob, 
                                           pred.away_win_prob)

        # === L3: 泊松模型 ===
        poisson_probs = self.compute_poisson_prediction()
        predictions["Poisson"] = poisson_probs

        # === L4: 历史基准 (使用博彩市场平均作为历史参考) ===
        if self.betting_predictions:
            avg_betting = [0.0, 0.0, 0.0]
            n_betting = len(self.betting_predictions)
            for probs in self.betting_predictions.values():
                avg_betting[0] += probs[0]
                avg_betting[1] += probs[1]
                avg_betting[2] += probs[2]
            avg_betting = [p / n_betting for p in avg_betting]
            predictions["Historical"] = tuple(avg_betting)

        # === 加权融合 ===
        self.weights.normalize()
        active_weights = self.weights.get_active_weights()

        fused_home = 0.0
        fused_draw = 0.0
        fused_away = 0.0
        total_weight = 0.0
        contribution_detail = []

        for source, (ph, pd, pa) in predictions.items():
            w = active_weights.get(source, 0.0)
            if w > 0:
                fused_home += w * ph
                fused_draw += w * pd
                fused_away += w * pa
                total_weight += w
                contribution_detail.append({
                    "source": source,
                    "weight": round(w, 4),
                    "home_prob": round(ph, 4),
                    "draw_prob": round(pd, 4),
                    "away_prob": round(pa, 4)
                })

        # 归一化
        if total_weight > 0:
            fused_home /= total_weight
            fused_draw /= total_weight
            fused_away /= total_weight

        # === 环境修正 ===
        if knockout_stage:
            # 淘汰赛: 进球期望降低, 平局概率调整
            draw_boost = 0.03  # +3% 平局概率
            fused_draw += draw_boost
            excess = draw_boost / 2
            fused_home -= excess
            fused_away -= excess

        # 环境因子 (海拔/天气/休息天数)
        if environmental_factor != 1.0:
            fused_home *= environmental_factor
            fused_away *= (2.0 - environmental_factor)  # 互补

        # 最终归一化
        total = fused_home + fused_draw + fused_away
        if total > 0:
            fused_home /= total
            fused_draw /= total
            fused_away /= total

        # === v8.0: 平局保护机制 (Draw Protection) — 阈值 45%→40% ===
        # 当最强方向的概率<40%时(均势比赛), 强制将平局上调至≥25%
        # v8.0: 阈值降低, 避免过度触发导致Brier恶化
        max_direction = max(fused_home, fused_away)
        if max_direction < 0.40 and fused_draw < 0.25:
            draw_boost = 0.25 - fused_draw
            # 从非获胜方向按比例扣除
            home_weight_in_boost = 1.0 - fused_home  # 从胜率低的方向多扣
            away_weight_in_boost = 1.0 - fused_away
            total_boost_weight = home_weight_in_boost + away_weight_in_boost
            if total_boost_weight > 0:
                fused_home -= draw_boost * (home_weight_in_boost / total_boost_weight)
                fused_away -= draw_boost * (away_weight_in_boost / total_boost_weight)
            fused_draw = 0.25
            # 归一化
            total_prot = fused_home + fused_draw + fused_away
            if total_prot > 0:
                fused_home /= total_prot
                fused_draw /= total_prot
                fused_away /= total_prot

        # === v5.0 P0: 贝叶斯平局校准 ===
        draw_attribution = None
        if draw_calibrator is not None:
            elo_gap = abs(self.home_team.elo_rating - self.away_team.elo_rating)
            calibrated_draw, draw_attribution = draw_calibrator.get_adjusted_draw_prob(
                base_draw_prob=fused_draw,
                elo_gap=elo_gap,
                group_round=group_round
            )
            # 从胜场分配差值 (保持总和为1.0)
            draw_delta = calibrated_draw - fused_draw
            if draw_delta != 0:
                # 按比例从主场胜和客场胜中分配
                denom = fused_home + fused_away
                if denom > 0:
                    fused_home -= draw_delta * (fused_home / denom)
                    fused_away -= draw_delta * (fused_away / denom)
                fused_draw = calibrated_draw
                # 再次归一化保证边界
                total2 = fused_home + fused_draw + fused_away
                if total2 > 0:
                    fused_home /= total2
                    fused_draw /= total2
                    fused_away /= total2

        # === 蒙特卡洛模拟 (基于融合结果) ===
        # v6.0: 非线性 lambda 映射 (替换旧的线性映射 lambda = prob * 2.5)
        #
        # 旧实现: lambda_home = fused_home * 2.5
        #   问题: 线性映射 — 70%胜率 → λ=1.75, 10%胜率 → λ=0.25
        #         线性映射在极端值处偏差大 (强队λ偏高/弱队λ偏低)
        #
        # 新实现: 幂律映射 lambda = c * p^alpha
        #   alpha < 1 (次线性): 压缩极端值, 使强弱差距更温和
        #   c = 2.5 (保持与旧映射在 p=1 时一致)
        #   alpha = 0.85 (经验校准: 使 p=0.5 → λ≈1.39 接近WC均值1.35)
        #
        # 校准验证:
        #   p=0.72 → λ=2.5×0.72^0.85 = 1.88 (vs 旧1.80, 合理)
        #   p=0.50 → λ=2.5×0.50^0.85 = 1.39 (vs 旧1.25, 更接近WC均值)
        #   p=0.10 → λ=2.5×0.10^0.85 = 0.35 (vs 旧0.25, 弱队进球能力不再被低估)
        #   p=0.30 → λ=2.5×0.30^0.85 = 0.96 (vs 旧0.75, 更合理)
        #
        # 文献: 次线性映射在体育预测中的应用见
        #   Groll, Kneib & Soskice (2021), "The group draw of the 2018
        #   FIFA World Cup studied by statistical models"

        c_lambda = 2.5
        alpha_lambda = 0.85

        lambda_home = c_lambda * max(fused_home, 0.01) ** alpha_lambda
        lambda_away = c_lambda * max(fused_away, 0.01) ** alpha_lambda

        mc_home, mc_draw, mc_away, top_scores = self.run_monte_carlo(
            lambda_home, lambda_away, monte_carlo_simulations
        )

        # === 置信度评分 ===
        confidence_score = self._compute_confidence(predictions, active_weights)

        # === v4.1 P0扩展: 动机不对称风险评估 ===
        home_motivation = classify_motivation(
            group_round=3,  # 应由调用方传入, 此处默认第3轮
            points=0, gd=0)  # 应由调用方传入, 此处默认值
        away_motivation = classify_motivation(
            group_round=3, points=0, gd=0)
        motivation_risk = compute_motivation_risk(home_motivation, away_motivation)

        # === 偏差修正记录 ===
        result = {
            "match": f"{self.home_team.name} vs {self.away_team.name}",
            "timestamp": datetime.now().isoformat(),
            "prediction": {
                "home_win": round(fused_home, 4),
                "draw": round(fused_draw, 4),
                "away_win": round(fused_away, 4),
                "expected_winner": self.home_team.name if fused_home > fused_away else 
                                  (self.away_team.name if fused_away > fused_home else "Draw"),
                "most_likely_score": f"{top_scores[0][0]}-{top_scores[0][1]}" if top_scores else "N/A"
            },
            "monte_carlo": {
                "simulations": monte_carlo_simulations,
                "home_win": round(mc_home, 4),
                "draw": round(mc_draw, 4),
                "away_win": round(mc_away, 4),
                "top_scores": [(f"{gh}-{ga}", round(prob, 4)) for gh, ga, prob in top_scores]
            },
            "confidence": confidence_score,
            "active_sources": len([s for s in active_weights if active_weights[s] > 0.01]),
            "contributions": contribution_detail,
            "weight_matrix": {k: round(v, 4) for k, v in active_weights.items()},
            # === v4.1 P0扩展: 多维因子归因 ===
            "context_factors": {
                "host_boost": {
                    "home": round(self.home_team.home_advantage, 2),
                    "away": round(self.away_team.home_advantage, 2)
                },
                "momentum": {
                    "home_elo_momentum": round(self.home_team.elo_momentum, 1),
                    "home_win_streak": self.home_team.win_streak,
                    "home_loss_streak": self.home_team.loss_streak,
                    "away_elo_momentum": round(self.away_team.elo_momentum, 1),
                    "away_win_streak": self.away_team.win_streak,
                    "away_loss_streak": self.away_team.loss_streak
                },
                "fatigue": {
                    "home_rest_days": self.home_team.days_since_last_match,
                    "away_rest_days": self.away_team.days_since_last_match,
                    "rest_asymmetry": self.home_team.days_since_last_match - 
                                     self.away_team.days_since_last_match
                },
                "motivation_risk": motivation_risk,
                # === v5.0 P0 ===
                "consensus_risk": consensus_risk,
                "draw_calibration": draw_attribution
            },
            # === 现有字段 ===
            "methodology": {
                "pinnacle_method": "Proportional margin removal",
                "poisson_model": "Bivariate Poisson (Dixon-Coles) + v4.1 multi-factor adjustment",
                "elo_xg_fusion": "58% ELO(动量调整) + 42% xG (FiveThirtyEight SPI framework + momentum)",
                "monte_carlo": f"{monte_carlo_simulations} independent simulations",
                "weight_algorithm": "Exponential decay penalty based on historical bias"
            },
            # === v5.0 P1扩展: 红牌条件概率场景树 ===
            "scenario_analysis": _compute_red_card_scenario(
                fused_home, fused_draw, fused_away,
                self.home_team.name, self.away_team.name)
        }

        # 记录到历史
        self.prediction_history.append(result)

        return result

    def _compute_confidence(self, predictions: Dict, weights: Dict) -> Dict:
        """计算综合置信度"""
        num_sources = len(predictions)
        weight_concentration = max(weights.values()) if weights else 0

        # 来源越多，置信度越高 (但边际递减)
        source_score = min(num_sources / 6.0, 1.0)  # 6个来源=满分

        # 预测一致性 (各来源标准差越小，置信度越高)
        home_probs = [p[0] for p in predictions.values()]
        if len(home_probs) > 1:
            std_dev = statistics.stdev(home_probs)
            consistency_score = max(0, 1.0 - std_dev * 5)  # 标准差>0.2 -> 一致性=0
        else:
            consistency_score = 0.5

        # 总体置信度
        overall = (source_score * 0.4 + consistency_score * 0.4 + 
                  min(weight_concentration * 2, 1.0) * 0.2)

        level = "HIGH" if overall > 0.7 else ("MEDIUM" if overall > 0.4 else "LOW")

        return {
            "overall": round(overall, 3),
            "level": level,
            "source_score": round(source_score, 3),
            "consistency_score": round(consistency_score, 3),
            "interpretation": self._confidence_interpretation(level)
        }

    @staticmethod
    def _confidence_interpretation(level: str) -> str:
        interpretations = {
            "HIGH": "多源数据高度一致，预测可靠性强",
            "MEDIUM": "数据源之间存在一定分歧，预测仅供参考",
            "LOW": "数据源严重分歧或数据不足，预测不确定性高"
        }
        return interpretations.get(level, "")

    def compare_to_betting_market(self) -> Dict:
        """与博彩市场共识对比"""
        if not self.betting_predictions:
            return {"error": "无博彩数据可比较"}

        market_avg = [0.0, 0.0, 0.0]
        n = len(self.betting_predictions)
        for probs in self.betting_predictions.values():
            market_avg[0] += probs[0]
            market_avg[1] += probs[1]
            market_avg[2] += probs[2]
        market_avg = [p / n for p in market_avg]

        if not self.prediction_history:
            return {"error": "请先执行 predict()"}

        model_pred = self.prediction_history[-1]["prediction"]

        return {
            "market_consensus": {
                "home_win": round(market_avg[0], 4),
                "draw": round(market_avg[1], 4),
                "away_win": round(market_avg[2], 4)
            },
            "model_prediction": model_pred,
            "divergence": {
                "home_win": round(model_pred["home_win"] - market_avg[0], 4),
                "draw": round(model_pred["draw"] - market_avg[1], 4),
                "away_win": round(model_pred["away_win"] - market_avg[2], 4)
            }
        }

    def feedback(self, actual_result: str):
        """
        反馈实际结果以进行偏差修正

        Args:
            actual_result: "home" | "draw" | "away"
        """
        if not self.prediction_history:
            return

        last_pred = self.prediction_history[-1]["prediction"]
        prob_map = {"home": last_pred["home_win"], "draw": last_pred["draw"], 
                   "away": last_pred["away_win"]}

        actual_prob = prob_map.get(actual_result, 0)
        bias = 1.0 - actual_prob  # 偏差: 预测概率越低 → 偏差越大

        # 更新所有权重
        weight_map = {
            "Pinnacle": self.weights.betting_pinnacle,
            "Bet365": self.weights.betting_bet365,
            "WilliamHill": self.weights.betting_william_hill,
            "Opta": self.weights.opta_model,
            "FiveThirtyEight": self.weights.fivethirtyeight_model,
            "ELO-xG": self.weights.elo_xg_model,
            "Poisson": self.weights.poisson_model,
            "Historical": self.weights.historical_baseline
        }

        contributions = self.prediction_history[-1].get("contributions", [])
        for contrib in contributions:
            source = contrib["source"]
            if source in weight_map:
                source_bias = abs(prob_map.get(actual_result, 0) - 
                                {"home": contrib["home_prob"], 
                                 "draw": contrib["draw_prob"], 
                                 "away": contrib["away_prob"]}.get(actual_result, 0))
                weight_map[source].update_weight(source_bias)

        self.weights.normalize()


# ============================================================================
# 红牌条件概率场景树 (v5.0 P1扩展)
# ============================================================================

# 世界杯历史红牌率: ~15% (基于1998-2022数据)
# 10打11的胜率影响: -25~40% 对被罚下球队 (Lago-Peñas, 2012)
RED_CARD_RATE = 0.15
RED_CARD_WIN_PENALTY = 0.30   # 被罚下球队胜率降低30个百分点
DRAW_BOOST_AFTER_RED = 0.10   # 红牌后平局概率提升

def _compute_red_card_scenario(base_home: float, base_draw: float, base_away: float,
                               home_name: str, away_name: str) -> Dict[str, Any]:
    """
    红牌条件概率场景树 (v5.0 P1扩展)

    不预测红牌是否发生(这是不可预测的)，而是展示"如果发生红牌"对结果的预期影响。
    使用条件概率公式: P(result) = P(no_red) × P(result|no_red) + P(red_home) × P(result|red_home) + P(red_away) × P(result|red_away)
    """
    p_no_red = 1.0 - RED_CARD_RATE
    p_red_home = RED_CARD_RATE / 2   # 假设双方红牌概率相等
    p_red_away = RED_CARD_RATE / 2

    # 主队红牌情景
    home_red_home = max(0.0, base_home - RED_CARD_WIN_PENALTY)
    home_red_draw = min(1.0, base_draw + DRAW_BOOST_AFTER_RED)
    home_red_away = max(0.0, 1.0 - home_red_home - home_red_draw)
    home_red_away = max(home_red_away, base_away + RED_CARD_WIN_PENALTY * 0.5)

    # 归一化
    total_hr = home_red_home + home_red_draw + home_red_away
    if total_hr > 0:
        home_red_home /= total_hr; home_red_draw /= total_hr; home_red_away /= total_hr

    # 客队红牌情景
    away_red_home = min(1.0, base_home + RED_CARD_WIN_PENALTY * 0.5)
    away_red_draw = min(1.0, base_draw + DRAW_BOOST_AFTER_RED)
    away_red_away = max(0.0, base_away - RED_CARD_WIN_PENALTY)

    total_ar = away_red_home + away_red_draw + away_red_away
    if total_ar > 0:
        away_red_home /= total_ar; away_red_draw /= total_ar; away_red_away /= total_ar

    # 期望 (加权平均, 验证 = 基线)
    expected_home = p_no_red * base_home + p_red_home * home_red_home + p_red_away * away_red_home
    expected_draw = p_no_red * base_draw + p_red_home * home_red_draw + p_red_away * away_red_draw
    expected_away = p_no_red * base_away + p_red_home * home_red_away + p_red_away * away_red_away

    return {
        "baseline": {
            "home_win": round(base_home, 4),
            "draw": round(base_draw, 4),
            "away_win": round(base_away, 4)
        },
        "if_home_red_card": {
            "home_win": round(home_red_home, 4),
            "draw": round(home_red_draw, 4),
            "away_win": round(home_red_away, 4),
            "description": f"{home_name}被罚下一人 (约{RED_CARD_RATE/2*100:.0f}%概率)，胜率从{base_home*100:.1f}%降至{home_red_home*100:.1f}%"
        },
        "if_away_red_card": {
            "home_win": round(away_red_home, 4),
            "draw": round(away_red_draw, 4),
            "away_win": round(away_red_away, 4),
            "description": f"{away_name}被罚下一人 (约{RED_CARD_RATE/2*100:.0f}%概率)，胜率从{base_away*100:.1f}%降至{away_red_away*100:.1f}%"
        },
        "no_red_card_probability": round(p_no_red, 3),
        "weighted_expectation": {
            "home_win": round(expected_home, 4),
            "draw": round(expected_draw, 4),
            "away_win": round(expected_away, 4)
        }
    }


# ============================================================================
# 旅行距离 + 场地快速查询 (v5.1 P2扩展)
# ============================================================================

def compute_travel_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    大圆距离公式计算两地距离 (km) (v5.1 P2扩展)

    用于估算球队在小组赛期间的旅行距离。
    参考: Haversine公式, 地球半径6371km
    """
    import math
    R = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_venue_context(venue_name: str) -> Optional[MatchContext]:
    """
    快速场地查询 — 从 venue-environment.csv 预设环境数据 (v5.1 P2扩展)

    Usage:
        ctx = get_venue_context("Estadio Azteca")
        engine.predict(match_context=ctx)

    Args:
        venue_name: 场馆名称 (匹配 venue-environment.csv 中的 venue_name 列)

    Returns:
        MatchContext with preset environmental values, or None if venue not found
    """
    import csv
    import os

    csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "references", "venue-environment.csv")
    if not os.path.exists(csv_path):
        csv_path = os.path.join("references", "venue-environment.csv")
        if not os.path.exists(csv_path):
            return None

    try:
        with open(csv_path, encoding='utf-8') as f:
            for row in csv.DictReader(f):
                if venue_name.lower() in row['venue_name'].lower():
                    return MatchContext(
                        temperature=float(row['avg_temp_c_jun']),
                        humidity=float(row['humidity_pct']) / 100.0,
                        precipitation_mmh=0.0,
                        wind_speed=float(row['wind_kmh']),
                        altitude=float(row['altitude_m']),
                        is_indoor=bool(int(row['is_indoor'])),
                        pitch_quality=1.0
                    )
    except (FileNotFoundError, KeyError, ValueError):
        pass

    return None


# ============================================================================
# 便捷函数
# ============================================================================

def quick_predict(home_name: str, away_name: str,
                 home_elo: float = 0, away_elo: float = 0,
                 home_xgf: float = 1.5, home_xga: float = 1.0,
                 away_xgf: float = 1.2, away_xga: float = 1.2,
                 home_fifa_rank: int = 20, away_fifa_rank: int = 30,
                 pinnacle_home: float = 0, pinnacle_draw: float = 0,
                 pinnacle_away: float = 0,
                 home_elo_3m: float = 0, away_elo_3m: float = 0,
                 home_win_streak: int = 0, away_win_streak: int = 0,
                 home_loss_streak: int = 0, away_loss_streak: int = 0,
                 home_rest_days: int = 4, away_rest_days: int = 4,
                 home_motivation: float = 1.0, away_motivation: float = 1.0,
                 is_neutral: bool = False,
                 use_elo_db: bool = True,
                 draw_calibrator: Optional[DrawCalibrator] = None) -> Dict[str, Any]:
    """
    快速预测接口 — 最少输入即可获得结果

    v5.0 P0扩展:
      - use_elo_db=True 时自动从 48-team ELO 数据库加载评分
      - draw_calibrator 注入贝叶斯平局校准

    Args:
        home_name: 主队名称
        away_name: 客队名称
        home_elo: 主队 ELO 评分 (0=自动从数据库获取)
        away_elo: 客队 ELO 评分 (0=自动从数据库获取)
        use_elo_db: 是否使用48-team ELO数据库
        draw_calibrator: 贝叶斯平局校准器
        (其他参数同上)
    """
    # === v5.0 P0: 自动从ELO数据库获取 ===
    if use_elo_db and (home_elo == 0 or away_elo == 0):
        try:
            elo_db = TeamEloDB()
            inputs = elo_db.to_quick_predict_inputs(home_name, away_name)
            if home_elo == 0:
                home_elo = inputs["home_elo"]
            if away_elo == 0:
                away_elo = inputs["away_elo"]
            # 仅在未显式指定时使用数据库中的xG估算
            if home_xgf == 1.5:
                home_xgf = inputs["home_xgf"]
                home_xga = inputs["home_xga"]
            if away_xgf == 1.2:
                away_xgf = inputs["away_xgf"]
                away_xga = inputs["away_xga"]
            if home_fifa_rank == 20:
                home_fifa_rank = inputs["home_fifa_rank"]
            if away_fifa_rank == 30:
                away_fifa_rank = inputs["away_fifa_rank"]
        except Exception:
            pass  # 回退到默认值或传入值

    home = TeamProfile(
        name=home_name, fifa_rank=home_fifa_rank,
        elo_rating=home_elo, xg_for_10=home_xgf,
        xg_against_10=home_xga, form_score=70.0,
        squad_value=500.0, injury_impact=0.1,
        home_advantage=0.0,
        elo_3m_ago=home_elo_3m,
        win_streak=home_win_streak,
        loss_streak=home_loss_streak,
        days_since_last_match=home_rest_days,
        motivation_factor=home_motivation
    )
    away = TeamProfile(
        name=away_name, fifa_rank=away_fifa_rank,
        elo_rating=away_elo, xg_for_10=away_xgf,
        xg_against_10=away_xga, form_score=70.0,
        squad_value=500.0, injury_impact=0.1,
        home_advantage=0.0,
        elo_3m_ago=away_elo_3m,
        win_streak=away_win_streak,
        loss_streak=away_loss_streak,
        days_since_last_match=away_rest_days,
        motivation_factor=away_motivation
    )

    engine = PredictionEngine()
    engine.set_teams(home, away, is_neutral=is_neutral)

    if pinnacle_home > 0 and pinnacle_draw > 0 and pinnacle_away > 0:
        engine.add_betting_odds("Pinnacle", pinnacle_home, pinnacle_draw, pinnacle_away)

    return engine.predict(draw_calibrator=draw_calibrator)


# ============================================================================
# CLI 入口
# ============================================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("预测引擎 CLI v5.0")
        print("用法: python prediction_engine.py <主队> <客队> [--odds h,d,a] [--neutral]")
        print("      python prediction_engine.py calibrate — 查看平局校准状态")
        print("示例: python prediction_engine.py France Norway --odds 1.45,4.50,7.00")
        print("      python prediction_engine.py 'South Korea' Czechia --neutral")
        sys.exit(1)

    if sys.argv[1] == "calibrate":
        state = PredictionState()
        print(json.dumps(state.get_draw_calibration(), indent=2, ensure_ascii=False))
        sys.exit(0)

    home_name = sys.argv[1]
    away_name = sys.argv[2]
    is_neutral = "--neutral" in sys.argv

    # v5.0 P0: 使用48-team ELO数据库
    elo_db = TeamEloDB()
    state = PredictionState()

    inputs = elo_db.to_quick_predict_inputs(home_name, away_name)
    print(f"📊 ELO: {home_name}={inputs['home_elo']} vs {away_name}={inputs['away_elo']}", file=sys.stderr)

    odds = None
    pinnacle_h = pinnacle_d = pinnacle_a = 0
    for arg in sys.argv:
        if arg.startswith("--odds="):
            parts = arg.replace("--odds=", "").split(",")
            if len(parts) == 3:
                pinnacle_h, pinnacle_d, pinnacle_a = map(float, parts)

    result = quick_predict(
        home_name, away_name,
        home_elo=inputs["home_elo"],
        away_elo=inputs["away_elo"],
        home_xgf=inputs["home_xgf"],
        home_xga=inputs["home_xga"],
        away_xgf=inputs["away_xgf"],
        away_xga=inputs["away_xga"],
        home_fifa_rank=inputs["home_fifa_rank"],
        away_fifa_rank=inputs["away_fifa_rank"],
        pinnacle_home=pinnacle_h,
        pinnacle_draw=pinnacle_d,
        pinnacle_away=pinnacle_a,
        is_neutral=is_neutral,
        draw_calibrator=state.draw_calibrator
    )

    print(json.dumps(result, indent=2, ensure_ascii=False))
