#!/usr/bin/env python3
"""
2026 FIFA World Cup — 淘汰赛路径策略分析器 (v1.0.0)
====================================================

基于FIFA官方淘汰赛对阵结构，评估各组排名对应的路径质量，
输出半区强度对比、动机风险评估、路径比较。

数据来源:
  - references/2026-knockout-bracket.md (对阵结构)
  - references/2026-teams-elo.json (ELO数据库)
  - references/2026-knockout-path-strategy.md (策略理论)

Author: HardyHeron | Version: 1.0.0 | Date: 2026-06-14
"""

import json
import os
import sys
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional, Any


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class PathInfo:
    """单条淘汰赛路径"""
    group: str
    rank: int                      # 1, 2, 3
    r32_match: int                 # R32场次编号
    r32_opponent_type: str         # "1st"/"2nd"/"3rd"/"Best 3rd"
    r32_opponent_group: str        # 对手来源组别 (如 "C", "Best 3rd")
    r16_label: str                 # "R16-A" ~ "R16-H"
    qf_label: str                  # "QF1" ~ "QF4"
    sf_half: str                   # "SF1" / "SF2"
    is_winner_path: bool = True    # True=小组第1, False=第2

@dataclass
class PathQuality:
    """路径质量评估结果"""
    path: PathInfo
    r32_opponent_elo_estimate: Tuple[float, float]  # (min, max) ELO范围
    r32_difficulty: str            # "Very Easy" / "Easy" / "Medium" / "Hard" / "Very Hard"
    half_difficulty: str           # "Favorable" / "Balanced" / "Tough"
    overall_grade: str             # "A" / "B" / "C" / "D"
    grade_reason: str
    half_strong_teams: List[str] = field(default_factory=list)


# ============================================================================
# 对阵结构编码（来自 FIFA 官方 2026-knockout-bracket.md）
# ============================================================================

# R32对阵定义: group_rank -> (r32_match, opponent_desc, r16, qf, sf_half)
R32_MAPPING = {
    # Group winners (1st)
    "A1": (73, "3rd C/E/F/H/I", "R16-A", "QF1", "SF1"),
    "B1": (83, "Best 3rd", "R16-E", "QF3", "SF1"),
    "C1": (76, "F2", "R16-C", "QF2", "SF2"),
    "D1": (81, "3rd B/E/F/I/J", "R16-F", "QF3", "SF1"),
    "E1": (75, "3rd A/B/C/D/F", "R16-B", "QF1", "SF1"),
    "F1": (77, "C2", "R16-B", "QF1", "SF1"),
    "G1": (80, "3rd A/E/H/I/J", "R16-D", "QF2", "SF2"),
    "H1": (84, "J2", "R16-E", "QF3", "SF1"),
    "I1": (78, "3rd C/D/F/G/H", "R16-C", "QF2", "SF2"),
    "J1": (87, "H2", "R16-G", "QF4", "SF2"),
    "K1": (86, "3rd D/E/I/J/L", "R16-H", "QF4", "SF2"),
    "L1": (82, "3rd E/H/I/J/K", "R16-F", "QF3", "SF1"),
    # Runners-up (2nd)
    "A2": (74, "B2", "R16-A", "QF1", "SF1"),
    "B2": (74, "A2", "R16-A", "QF1", "SF1"),
    "C2": (77, "F1", "R16-B", "QF1", "SF1"),
    "D2": (88, "G2", "R16-G", "QF4", "SF2"),
    "E2": (79, "I2", "R16-D", "QF2", "SF2"),
    "F2": (76, "C1", "R16-C", "QF2", "SF2"),
    "G2": (88, "D2", "R16-G", "QF4", "SF2"),
    "H2": (87, "J1", "R16-G", "QF4", "SF2"),
    "I2": (79, "E2", "R16-D", "QF2", "SF2"),
    "J2": (84, "H1", "R16-E", "QF3", "SF1"),
    "K2": (85, "L2", "R16-H", "QF4", "SF2"),
    "L2": (85, "K2", "R16-H", "QF4", "SF2"),
    # 第三名路径 (8/12 advance; R32对手由FIFA 495种组合表动态分配)
    "A3": (None, "varies", "R16-A", "QF1", "SF1"),
    "B3": (None, "varies", "R16-A", "QF1", "SF1"),
    "C3": (None, "varies", "R16-C", "QF2", "SF2"),
    "D3": (None, "varies", "R16-C/F", "QF2/QF3", "SF1/SF2"),
    "E3": (None, "varies", "R16-B/D", "QF1/QF2", "SF1/SF2"),
    "F3": (None, "varies", "R16-B/C", "QF1/QF2", "SF1/SF2"),
    "G3": (None, "varies", "R16-D", "QF2", "SF2"),
    "H3": (None, "varies", "R16-E", "QF3", "SF1"),
    "I3": (None, "varies", "R16-C/F", "QF2/QF3", "SF1/SF2"),
    "J3": (None, "varies", "R16-F/H", "QF3/QF4", "SF1/SF2"),
    "K3": (None, "varies", "R16-H", "QF4", "SF2"),
    "L3": (None, "varies", "R16-H", "QF4", "SF2"),
}

# 半区结构: 强队预落位 (Group -> 预期排名1st/2nd, 基于ELO)
# 格式: half -> [ (team_name, elo, path_entry) ]
# 数据来源: 2026-teams-elo.json + 2026-knockout-bracket.md
HALF_STRONG_TEAMS = {
    "SF1": [
        ("Spain", 2172, "H1"),
        ("England", 2042, "L1"),
        ("Netherlands", 1959, "F1"),
        ("Germany", 1910, "E1"),
        ("Mexico", 1857, "A1"),
        ("Croatia", 1932, "L1"),    # L组可能L2
    ],
    "SF2": [
        ("Argentina", 2113, "J1"),
        ("France", 2062, "I1"),
        ("Colombia", 1998, "K2"),
        ("Brazil", 1978, "C1"),
        ("Portugal", 1976, "K1"),
        ("Norway", 1922, "I2"),
        ("Uruguay", 1890, "H2"),
        ("Belgium", 1850, "G1"),
    ],
}

# 各组球队ELO范围 (用于估算R32对手难度)
# 格式: group -> [(team, elo), ...]
GROUP_TEAM_ELOS = {}  # 动态加载


class BracketAnalyzer:
    """
    淘汰赛路径策略分析器

    核心能力:
    1. 评估单条路径质量 (evaluate_position)
    2. 比较两条路径优劣 (compare_positions)
    3. 半区全景对比 (compare_halves)
    4. 第三轮动机风险检测 (detect_motivation_risk)
    """

    def __init__(self, elo_db_path: str = ""):
        """
        Args:
            elo_db_path: ELO数据库JSON路径，空=自动查找
        """
        self.elo_db = {}
        self._load_elo_db(elo_db_path)
        self._build_group_elos()

    def _load_elo_db(self, path: str = ""):
        """加载ELO数据库"""
        if not path:
            candidates = [
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "references", "2026-teams-elo.json"),
                os.path.join("references", "2026-teams-elo.json"),
            ]
            for p in candidates:
                if os.path.exists(p):
                    path = p
                    break
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.elo_db = data.get("teams", {})
        except (FileNotFoundError, json.JSONDecodeError):
            self.elo_db = {}

    def _build_group_elos(self):
        """从ELO数据库构建分组ELO映射"""
        global GROUP_TEAM_ELOS
        GROUP_TEAM_ELOS = {}
        for team, info in self.elo_db.items():
            group = info.get("group", "")
            if group:
                if group not in GROUP_TEAM_ELOS:
                    GROUP_TEAM_ELOS[group] = []
                GROUP_TEAM_ELOS[group].append((team, info["elo"]))

    def get_team_elo(self, team_name: str) -> float:
        """获取球队ELO"""
        return self.elo_db.get(team_name, {}).get("elo", 1700.0)

    def _estimate_opponent_elo(self, opponent_desc: str) -> Tuple[float, float]:
        """
        估算R32对手ELO范围

        Args:
            opponent_desc: 对手描述 (如 "C2", "3rd C/E/F/H/I", "Best 3rd")

        Returns:
            (min_elo, max_elo)
        """
        if opponent_desc == "Best 3rd":
            # Best 3rd来自任意小组，预估范围广泛
            return (1500, 1800)

        if "3rd" in opponent_desc:
            # 3rd place from specific groups
            groups = opponent_desc.replace("3rd ", "").split("/")
            elos = []
            for g in groups:
                g = g.strip()
                if g in GROUP_TEAM_ELOS:
                    team_elos = [e for _, e in GROUP_TEAM_ELOS[g]]
                    if team_elos:
                        # 第三名通常是该组倒数第二弱的
                        sorted_elos = sorted(team_elos)
                        if len(sorted_elos) >= 3:
                            elos.append(sorted_elos[-2])  # 第二弱=第三名
                        else:
                            elos.append(sorted_elos[1] if len(sorted_elos) > 1 else sorted_elos[0])
            if elos:
                return (min(elos), max(elos))
            return (1500, 1750)

        # Specific group position (e.g., "C2", "F1", "J2")
        parts = opponent_desc.strip().split()
        if len(parts) == 1 and len(parts[0]) == 2:
            group = parts[0][0]
            rank = int(parts[0][1])
            if group in GROUP_TEAM_ELOS:
                team_elos = sorted([e for _, e in GROUP_TEAM_ELOS[group]], reverse=True)
                if rank <= len(team_elos):
                    idx = rank - 1
                    elo = team_elos[idx]
                    return (elo - 50, elo + 50)  # 窄范围
            return (1550, 1950)

        return (1500, 1950)

    def _classify_r32_difficulty(self, elo_range: Tuple[float, float],
                                  my_elo: float = 1900) -> str:
        """分类R32对手难度"""
        avg_elo = (elo_range[0] + elo_range[1]) / 2
        gap = my_elo - avg_elo
        if gap > 300:   return "Very Easy"
        if gap > 150:   return "Easy"
        if gap > 0:     return "Medium"
        if gap > -150:  return "Hard"
        return "Very Hard"

    def evaluate_position(self, group: str, rank: int,
                          my_elo: float = 0) -> PathQuality:
        """
        评估某个小组排名对应的路径质量

        Args:
            group: 小组字母 (A-L)
            rank: 排名 (1=第一, 2=第二, 3=第三)
            my_elo: 球队ELO (0=自动从该组最强队取值)

        Returns:
            PathQuality 对象
        """
        key = f"{group}{rank}"
        if key not in R32_MAPPING:
            raise ValueError(f"未知路径: {key}")

        r32_match, opponent_desc, r16, qf, sf_half = R32_MAPPING[key]

        path = PathInfo(
            group=group, rank=rank,
            r32_match=r32_match or 0,
            r32_opponent_type="Best 3rd" if "Best" in opponent_desc else
                             ("3rd" if "3rd" in opponent_desc else
                              ("1st" if rank == 2 else
                               ("varies" if rank == 3 else "2nd"))),
            r32_opponent_group=opponent_desc,
            r16_label=r16, qf_label=qf, sf_half=sf_half,
            is_winner_path=(rank == 1)
        )

        # 估算我的ELO
        if my_elo == 0 and group in GROUP_TEAM_ELOS:
            team_elos = sorted([e for _, e in GROUP_TEAM_ELOS[group]], reverse=True)
            if team_elos:
                my_elo = team_elos[rank - 1] if rank <= len(team_elos) else team_elos[-1]
        if my_elo == 0:
            my_elo = 1850

        # 估算对手ELO
        opp_elo_range = self._estimate_opponent_elo(opponent_desc)
        r32_difficulty = self._classify_r32_difficulty(opp_elo_range, my_elo)

        # 半区难度
        sf_half_teams = HALF_STRONG_TEAMS.get(sf_half, [])
        sf_elo_sum = sum(e for _, e, _ in sf_half_teams)
        sf_avg = sf_elo_sum / len(sf_half_teams) if sf_half_teams else 1900

        if sf_avg > 1950:
            half_difficulty = "Tough"
        elif sf_avg > 1880:
            half_difficulty = "Balanced"
        else:
            half_difficulty = "Favorable"

        # 综合评级
        score = 0
        if r32_difficulty == "Very Easy": score += 0
        elif r32_difficulty == "Easy":    score += 1
        elif r32_difficulty == "Medium":  score += 2
        elif r32_difficulty == "Hard":    score += 3
        else:                             score += 4

        if half_difficulty == "Favorable":    score += 0
        elif half_difficulty == "Balanced":   score += 1
        else:                                 score += 2

        if score <= 1:      grade = "A"
        elif score <= 2:    grade = "B"
        elif score <= 4:    grade = "C"
        else:               grade = "D"

        reasons = []
        if r32_difficulty in ("Very Easy", "Easy"):
            reasons.append(f"R32对手{r32_difficulty}")
        elif r32_difficulty in ("Hard", "Very Hard"):
            reasons.append(f"R32对手{r32_difficulty} ({opponent_desc})")
        if half_difficulty == "Tough":
            reasons.append(f"{sf_half}是死亡半区")
        elif half_difficulty == "Favorable":
            reasons.append(f"{sf_half}半区有利")

        return PathQuality(
            path=path,
            r32_opponent_elo_estimate=opp_elo_range,
            r32_difficulty=r32_difficulty,
            half_difficulty=half_difficulty,
            overall_grade=grade,
            grade_reason="; ".join(reasons) if reasons else "Path balanced",
            half_strong_teams=[f"{t}({e})" for t, e, _ in sf_half_teams]
        )

    def compare_positions(self, group: str, rank_a: int, rank_b: int,
                          my_elo: float = 0) -> Dict[str, Any]:
        """
        比较同一组两个排名的路径优劣

        Returns:
            dict with comparison details
        """
        qa = self.evaluate_position(group, rank_a, my_elo)
        qb = self.evaluate_position(group, rank_b, my_elo)

        better = None
        if qa.overall_grade < qb.overall_grade:
            better = f"{group}{rank_a}"
        elif qb.overall_grade < qa.overall_grade:
            better = f"{group}{rank_b}"
        else:
            better = "equal"

        return {
            f"{group}{rank_a}": {
                "r32_opponent": qa.path.r32_opponent_group,
                "r32_difficulty": qa.r32_difficulty,
                "half": qa.path.sf_half,
                "grade": qa.overall_grade,
                "reason": qa.grade_reason,
            },
            f"{group}{rank_b}": {
                "r32_opponent": qb.path.r32_opponent_group,
                "r32_difficulty": qb.r32_difficulty,
                "half": qb.path.sf_half,
                "grade": qb.overall_grade,
                "reason": qb.grade_reason,
            },
            "better_position": better,
            "grade_gap": abs(ord(qa.overall_grade) - ord(qb.overall_grade)),
        }

    def compare_halves(self) -> Dict[str, Any]:
        """SF1 vs SF2 半区全景对比"""
        result = {}
        for half in ["SF1", "SF2"]:
            teams = HALF_STRONG_TEAMS.get(half, [])
            elos = [e for _, e, _ in teams]
            result[half] = {
                "teams": [f"{t}({e})" for t, e, _ in teams],
                "avg_elo": round(sum(elos) / len(elos), 1) if elos else 0,
                "max_elo": max(elos) if elos else 0,
                "count_above_1900": sum(1 for e in elos if e > 1900),
            }

        sf1_avg = result["SF1"]["avg_elo"]
        sf2_avg = result["SF2"]["avg_elo"]
        sf1_count = result["SF1"]["count_above_1900"]
        sf2_count = result["SF2"]["count_above_1900"]

        # 综合评估: ELO平均值 + 强队密度
        sf2_bonus = (sf2_count - sf1_count) * 15  # 每多一支顶级强队+15分

        if sf2_avg + sf2_bonus - sf1_avg > 30:
            result["verdict"] = f"SF2是死亡半区 (强队{sf2_count}支 vs SF1 {sf1_count}支, ELO等效差{sf2_avg+sf2_bonus-sf1_avg:.0f})"
        elif sf1_avg - sf2_avg - sf2_bonus > 30:
            result["verdict"] = f"SF1是死亡半区"
        else:
            result["verdict"] = f"SF2略强 (强队{sf2_count}支 vs SF1 {sf1_count}支)"

        return result

    def detect_motivation_risk(self, group: str,
                                current_round: int = 1,
                                standings: Optional[Dict] = None) -> Dict[str, Any]:
        """
        检测第三轮动机风险

        Args:
            group: 小组字母
            current_round: 当前轮次 (1/2/3)
            standings: 当前积分榜 {team: points}

        Returns:
            风险评估报告
        """
        risks = []

        if current_round < 3:
            return {
                "group": group,
                "round": current_round,
                "risk_level": "NONE",
                "reason": f"第{current_round}轮不存在控分动机: 积分太少，任何失分危及出线",
                "scenarios": [],
            }

        # 第三轮: 检查路径差异
        q1 = self.evaluate_position(group, 1)
        q2 = self.evaluate_position(group, 2)
        gap = abs(ord(q1.overall_grade) - ord(q2.overall_grade))

        if gap >= 2:
            risks.append(
                f"⚠️ {group}1 vs {group}2 路径差异 {gap} 级: "
                f"{group}1={q1.overall_grade}级({q1.grade_reason}) vs "
                f"{group}2={q2.overall_grade}级({q2.grade_reason})"
            )

        # 检查是否有可能故意掉到第三名
        q3 = self.evaluate_position(group, 3)
        if current_round == 3 and q3.overall_grade <= q2.overall_grade:
            risks.append(
                f"🔍 注意: {group}3路径评级({q3.overall_grade})不差于{group}2({q2.overall_grade})"
                f" — 球队可能满足于第三名出线"
            )

        risk_level = "HIGH" if len(risks) >= 2 else ("MEDIUM" if risks else "LOW")

        return {
            "group": group,
            "round": current_round,
            "risk_level": risk_level,
            "path_gap": gap,
            "scenarios": risks,
            "recommendation": (
                "该组第三轮需注入动机因子修正 (motivation_factor 0.85-1.10)"
                if risks else "正常预测，无需动机修正"
            ),
        }

    def get_all_positions_ranking(self) -> List[Dict]:
        """所有路径按质量排序（仅第1/2名，第3名路径为动态分配不可直接比较）"""
        results = []
        for group in "ABCDEFGHIJKL":
            for rank in [1, 2]:
                key = f"{group}{rank}"
                if key not in R32_MAPPING:
                    continue
                q = self.evaluate_position(group, rank)
                results.append({
                    "position": key,
                    "r32_opponent": q.path.r32_opponent_group,
                    "r32_difficulty": q.r32_difficulty,
                    "half": q.path.sf_half,
                    "grade": q.overall_grade,
                    "grade_score": ord(q.overall_grade) - ord("A"),
                    "reason": q.grade_reason,
                })

        # 按grade排序 (A最好)
        results.sort(key=lambda r: (r["grade_score"], r["r32_difficulty"]))
        return results


# ============================================================================
# CLI
# ============================================================================

def _format_path_report(q: PathQuality, label: str) -> List[str]:
    """格式化路径质量报告"""
    lines = []
    lines.append(f"  {label}:")
    lines.append(f"    R32对手: {q.path.r32_opponent_group} "
                 f"(ELO ~{q.r32_opponent_elo_estimate[0]:.0f}-{q.r32_opponent_elo_estimate[1]:.0f})")
    lines.append(f"    R32难度: {q.r32_difficulty}")
    lines.append(f"    路径: {q.path.r32_match} → {q.path.r16_label} → {q.path.qf_label} → {q.path.sf_half}")
    lines.append(f"    半区难度: {q.half_difficulty}")
    lines.append(f"    综合评级: {q.overall_grade}级 ({q.grade_reason})")
    lines.append(f"    半区强队: {', '.join(q.half_strong_teams[:6])}")
    return lines


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("淘汰赛路径策略分析器 v1.0.0")
        print("用法:")
        print("  python path_analyzer.py eval <Group> <Rank>      — 评估单条路径")
        print("  python path_analyzer.py compare <Group> <R1> <R2> — 比较两个排名")
        print("  python path_analyzer.py halves                    — 半区全景对比")
        print("  python path_analyzer.py rank                      — 全部36条路径排序")
        print("  python path_analyzer.py risk <Group> [Round]      — 动机风险检测")
        print("示例:")
        print("  python path_analyzer.py eval F 1")
        print("  python path_analyzer.py compare F 1 2")
        print("  python path_analyzer.py risk F 3")
        sys.exit(1)

    cmd = sys.argv[1]
    analyzer = BracketAnalyzer()

    if cmd == "eval":
        group, rank = sys.argv[2], int(sys.argv[3])
        q = analyzer.evaluate_position(group, rank)
        result = {
            "position": f"{group}{rank}",
            "r32_opponent": q.path.r32_opponent_group,
            "r32_elo_range": list(q.r32_opponent_elo_estimate),
            "r32_difficulty": q.r32_difficulty,
            "path": f"M{q.path.r32_match} → {q.path.r16_label} → {q.path.qf_label} → {q.path.sf_half}",
            "half_difficulty": q.half_difficulty,
            "overall_grade": q.overall_grade,
            "grade_reason": q.grade_reason,
            "half_strong_teams": q.half_strong_teams,
        }
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif cmd == "compare":
        group, r1, r2 = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
        result = analyzer.compare_positions(group, r1, r2)
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif cmd == "halves":
        result = analyzer.compare_halves()
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif cmd == "rank":
        rankings = analyzer.get_all_positions_ranking()
        for i, r in enumerate(rankings):
            print(f"{i+1:2d}. {r['position']}: {r['grade']}级 | "
                  f"R32={r['r32_difficulty']:10s} | {r['half']} | {r['reason']}")

    elif cmd == "risk":
        group = sys.argv[2]
        round_num = int(sys.argv[3]) if len(sys.argv) > 3 else 3
        result = analyzer.detect_motivation_risk(group, round_num)
        print(json.dumps(result, indent=2, ensure_ascii=False))
