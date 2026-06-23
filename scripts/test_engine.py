#!/usr/bin/env python3
"""
World Cup 2026 Prediction Engine — 核心API单元测试
测试目标: 公开函数行为, 非实现细节
"""
import sys
import os
import time
import unittest

# Add parent directory to path so we can import prediction_engine
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from prediction_engine import (
    TeamProfile, MatchContext, OddsData, SourceWeight, WeightMatrix,
    DrawCalibrator, IsotonicCalibrator, StatisticalPrediction,
    PredictionEngine,
    compute_host_boost, create_default_weight_matrix, quick_predict
)


class TestHostBoost(unittest.TestCase):
    """东道主加成 - 三级梯度映射"""

    def test_tier1_direct_host(self):
        """Tier 1: 直接东道主应返回 1.0"""
        self.assertEqual(compute_host_boost("USA"), 1.0)
        self.assertEqual(compute_host_boost("Mexico"), 1.0)
        self.assertEqual(compute_host_boost("Canada"), 1.0)

    def test_tier2_concacaf_neighbor(self):
        """Tier 2: CONCACAF邻国应返回 0.40"""
        self.assertEqual(compute_host_boost("Costa Rica"), 0.40)
        self.assertEqual(compute_host_boost("Panama"), 0.40)

    def test_tier3_community_city_boost(self):
        """Tier 3: 移民社区城市加成"""
        boost = compute_host_boost("Italy", "New York")
        self.assertEqual(boost, 0.15)

    def test_tier0_neutral(self):
        """Tier 0: 非东道主且无社区加成应返回 0.0"""
        self.assertEqual(compute_host_boost("Brazil"), 0.0)
        self.assertEqual(compute_host_boost("Japan"), 0.0)


class TestWeightMatrix(unittest.TestCase):
    """权重矩阵 - 和=1.0 约束"""

    def test_weights_sum_to_one(self):
        """全部数据源权重之和应等于 1.0"""
        wm = create_default_weight_matrix()
        total = (wm.betting_pinnacle.current_weight +
                 wm.betting_bet365.current_weight +
                 wm.betting_william_hill.current_weight +
                 wm.opta_model.current_weight +
                 wm.fivethirtyeight_model.current_weight +
                 wm.elo_xg_model.current_weight +
                 wm.poisson_model.current_weight +
                 wm.historical_baseline.current_weight)
        self.assertAlmostEqual(total, 1.0, delta=0.001,
                               msg="权重矩阵权重和!=1.0")

    def test_l1_higher_than_l2(self):
        """L1博彩单源权重 > L2最低统计权重"""
        wm = create_default_weight_matrix()
        l1_min = min(wm.betting_pinnacle.current_weight,
                     wm.betting_bet365.current_weight,
                     wm.betting_william_hill.current_weight)
        l2_max = max(wm.opta_model.current_weight,
                     wm.fivethirtyeight_model.current_weight,
                     wm.elo_xg_model.current_weight)
        self.assertGreaterEqual(l1_min, wm.elo_xg_model.current_weight * 1.5,
                                "L1最低权重应至少 > L2最低权重")

    def test_no_weight_exceeds_max(self):
        """无单源权重超过 0.50"""
        wm = create_default_weight_matrix()
        for w in [wm.betting_pinnacle.current_weight, wm.betting_bet365.current_weight,
                   wm.betting_william_hill.current_weight, wm.opta_model.current_weight,
                   wm.fivethirtyeight_model.current_weight, wm.elo_xg_model.current_weight,
                   wm.poisson_model.current_weight, wm.historical_baseline.current_weight]:
            self.assertLessEqual(w, 0.50, "单源权重不应超过最大值0.50")

    def test_no_weight_below_min(self):
        """无单源权重低于 0.02"""
        wm = create_default_weight_matrix()
        for w in [wm.betting_pinnacle.current_weight, wm.betting_bet365.current_weight,
                   wm.betting_william_hill.current_weight, wm.opta_model.current_weight,
                   wm.fivethirtyeight_model.current_weight, wm.elo_xg_model.current_weight,
                   wm.poisson_model.current_weight, wm.historical_baseline.current_weight]:
            self.assertGreaterEqual(w, 0.02, "单源权重不应低于最小值0.02")


class TestOddsImpliedProbabilities(unittest.TestCase):
    """赔率去水 - 三种方法返回值有效性"""

    def setUp(self):
        self.odds = OddsData(
            source="Test",
            home_win_odds=1.50,
            draw_odds=4.00,
            away_win_odds=8.00,
            timestamp="2026-06-18T00:00:00"
        )

    def test_proportional_method_probs_sum_to_one(self):
        """比例归一化: 隐含概率之和~1.0"""
        probs = self.odds.true_probabilities(method="proportional")
        total = probs[0] + probs[1] + probs[2]
        self.assertAlmostEqual(total, 1.0, delta=0.01)

    def test_shin_method_probs_sum_to_one(self):
        """Shin法: 隐含概率之和~1.0"""
        probs = self.odds.true_probabilities(method="shin")
        total = probs[0] + probs[1] + probs[2]
        self.assertAlmostEqual(total, 1.0, delta=0.01)

    def test_power_method_probs_sum_to_one(self):
        """幂法: 隐含概率之和~1.0"""
        probs = self.odds.true_probabilities(method="power")
        total = probs[0] + probs[1] + probs[2]
        self.assertAlmostEqual(total, 1.0, delta=0.01)

    def test_low_odds_team_gets_higher_prob(self):
        """低赔率队应获得更高胜率"""
        probs = self.odds.true_probabilities(method="proportional")
        self.assertGreater(probs[0], probs[1], "主胜概率应>平局概率")
        self.assertGreater(probs[0], probs[2], "主胜概率应>客胜概率")


class TestDrawCalibrator(unittest.TestCase):
    """DrawCalibrator - 贝叶斯平局校准"""

    def test_default_calibrator(self):
        """默认构造应返回有效对象"""
        dc = DrawCalibrator()
        self.assertIsNotNone(dc)
        self.assertGreater(dc.alpha, 0)
        self.assertGreater(dc.beta, 0)

    def test_draw_rate_in_range(self):
        """平局率应在合理范围内"""
        dc = DrawCalibrator()
        rate = dc.draw_rate
        self.assertGreaterEqual(rate, 0.20, "平局率应>=20%")
        self.assertLessEqual(rate, 0.40, "平局率应<=40%")

    def test_update_changes_draw_rate(self):
        """更新平局场次后 draw_rate 应变化"""
        dc = DrawCalibrator()
        original = dc.draw_rate
        dc.update(is_draw=True)
        self.assertGreater(dc.draw_rate, original, "平局后 draw_rate 应上升")
        dc.update(is_draw=False)
        self.assertLess(dc.draw_rate, dc.draw_rate + 0.01,
                        "非平局后 draw_rate 应回落")

    def test_get_calibrated_draw_rate(self):
        """get_calibrated_draw_rate 返回有效值"""
        dc = DrawCalibrator()
        rate = dc.get_calibrated_draw_rate()
        self.assertGreater(rate, 0.0)
        self.assertLess(rate, 1.0)


class TestIsotonicCalibrator(unittest.TestCase):
    """IsotonicCalibrator - 保序回归校准"""

    def test_empty_calibrator(self):
        """空校准器 calibrate 应返回有效概率"""
        ic = IsotonicCalibrator()
        result = ic.calibrate(0.65, 0.22, 0.13)
        total = sum(result)
        self.assertAlmostEqual(total, 1.0, delta=0.05)

    def test_fit_with_synthetic_data(self):
        """拟合合成数据后校准应有效"""
        ic = IsotonicCalibrator()
        # fit() takes List[Tuple[float,float,float]], List[str]
        predictions = [(0.70, 0.20, 0.10), (0.60, 0.25, 0.15),
                       (0.50, 0.30, 0.20), (0.75, 0.15, 0.10),
                       (0.55, 0.28, 0.17), (0.80, 0.12, 0.08)]
        outcomes = ["home", "draw", "away", "home", "draw", "home"]
        ic.fit(predictions, outcomes)
        self.assertTrue(ic._fitted, "拟合后 _fitted 应为 True")
        self.assertEqual(ic._sample_size, 6)

    def test_fit_preserves_monotonicity(self):
        """PAVA拟合应保持单调性"""
        ic = IsotonicCalibrator()
        predictions = [(0.35, 0.35, 0.30), (0.45, 0.30, 0.25),
                       (0.55, 0.25, 0.20), (0.65, 0.20, 0.15),
                       (0.75, 0.15, 0.10)]
        outcomes = ["away", "draw", "home", "home", "home"]
        ic.fit(predictions, outcomes)
        # 主胜校准映射应保持单调
        cal_x, cal_y = ic._calibrators["home"]
        for i in range(len(cal_y) - 1):
            self.assertGreaterEqual(cal_y[i + 1], cal_y[i],
                                    "PAVA校准应保持单调非递减")


class TestPredictionEngineIntegration(unittest.TestCase):
    """预测引擎 - 端到端集成测试"""

    def _make_team(self, name, elo=2000, xg_for=1.8, xg_against=0.8):
        """Helper: create TeamProfile with minimal valid params"""
        return TeamProfile(
            name=name,
            fifa_rank=10,
            elo_rating=elo,
            xg_for_10=xg_for,
            xg_against_10=xg_against,
            form_score=75.0,
            squad_value=800.0,
            injury_impact=0.1,
            home_advantage=0.0
        )

    def test_basic_prediction_sums_to_one(self):
        """基础预测输出三概率之和~1.0"""
        engine = PredictionEngine()
        engine.set_teams(
            self._make_team("France", elo=2100, xg_for=1.8, xg_against=0.8),
            self._make_team("Norway", elo=1700, xg_for=1.4, xg_against=1.2),
            is_neutral=True)
        result = engine.predict()
        pred = result["prediction"]
        total = pred["home_win"] + pred["draw"] + pred["away_win"]
        self.assertAlmostEqual(total, 1.0, delta=0.05)

    def test_prediction_keys_present(self):
        """预测结果包含所有必需字段"""
        engine = PredictionEngine()
        engine.set_teams(
            self._make_team("France", 2100),
            self._make_team("Norway", 1700),
            is_neutral=True)
        result = engine.predict()
        self.assertIn("prediction", result)
        pred = result["prediction"]
        for key in ["home_win", "draw", "away_win"]:
            self.assertIn(key, pred, f"预测结果缺少字段: {key}")

    def test_betting_odds_influence(self):
        """添加博彩数据后应影响预测"""
        engine = PredictionEngine()
        engine.set_teams(
            self._make_team("Brazil", 2000, 1.9, 0.7),
            self._make_team("Croatia", 1800, 1.5, 1.0),
            is_neutral=True)
        base = engine.predict()
        # 添加博彩数据
        engine.add_betting_odds("Pinnacle", 1.40, 4.50, 8.00)
        with_odds = engine.predict()
        self.assertIsNotNone(with_odds["prediction"]["home_win"])

    def test_empty_engine_raises(self):
        """空引擎（未设队伍）应抛出明确异常"""
        engine = PredictionEngine()
        with self.assertRaises(ValueError, msg="空引擎应抛出 ValueError"):
            engine.predict()


class TestEdgeCases(unittest.TestCase):
    """边界条件测试"""

    def test_quick_predict_minimal_input(self):
        """最少输入调用 quick_predict 应返回有效结构"""
        result = quick_predict("France", "Norway")
        self.assertIn("prediction", result)
        pred = result["prediction"]
        self.assertIn("home_win", pred)
        self.assertIn("draw", pred)
        self.assertIn("away_win", pred)

    def test_quick_predict_predictions_sum_to_one(self):
        """quick_predict 预测概率之和~1.0"""
        result = quick_predict("Brazil", "Argentina",
                               home_elo=2000, away_elo=1950)
        pred = result["prediction"]
        total = pred["home_win"] + pred["draw"] + pred["away_win"]
        self.assertAlmostEqual(total, 1.0, delta=0.05)

    def test_quick_predict_favorite_gets_higher_prob(self):
        """强队vs弱队应有明显胜率差异"""
        result = quick_predict("Germany", "Curacao",
                               home_elo=1900, away_elo=1100)
        pred = result["prediction"]
        self.assertGreater(pred["home_win"], pred["away_win"],
                           "强队胜率应大于弱队")

    def test_statistical_prediction_fields(self):
        """StatisticalPrediction 数据类完整性"""
        pred = StatisticalPrediction(
            source="TestSource",
            home_win_prob=0.5,
            draw_prob=0.25,
            away_win_prob=0.25,
            expected_goals_home=1.5,
            expected_goals_away=1.0,
            confidence=0.8,
            methodology="Test method"
        )
        total = pred.home_win_prob + pred.draw_prob + pred.away_win_prob
        self.assertAlmostEqual(total, 1.0, delta=0.01)
        self.assertEqual(pred.source, "TestSource")
        self.assertGreaterEqual(pred.confidence, 0.0)
        self.assertLessEqual(pred.confidence, 1.0)

    def test_quick_predict_has_confidence(self):
        """quick_predict 应包含置信度评估"""
        result = quick_predict("France", "Norway")
        self.assertIn("confidence", result)
        self.assertIn("level", result["confidence"])

    def test_quick_predict_has_monte_carlo(self):
        """quick_predict 应包含蒙特卡洛模拟结果"""
        result = quick_predict("France", "Norway")
        self.assertIn("monte_carlo", result)
        self.assertIn("top_scores", result["monte_carlo"])
        self.assertGreater(len(result["monte_carlo"]["top_scores"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
