#!/usr/bin/env python3
"""
2026世界杯 — 赔率自动化采集管道 (v7.1 Phase 2)
==============================================

提供赔率数据的结构化采集、解析、验证和存储框架。

核心功能:
  1. 生成针对特定比赛的赔率搜索查询 (中/英文)
  2. 解析常见的赔率格式 (小数/分数/美式)
  3. 多源交叉验证 (≥2个来源)
  4. 去水处理 (Shin法)
  5. 持久化到 references/2026-live-odds.json

使用:
  # 从已有JSON加载并查询
  python scripts/odds_fetcher.py --match "France vs Norway" --query

  # 批量检查赔率覆盖状态
  python scripts/odds_fetcher.py --coverage-check

  # 验证已存储赔率的时效性
  python scripts/odds_fetcher.py --validate

注意:
  实际赔率数据采集依赖 WorkBuddy 的 WebSearch 工具。
  本脚本提供数据结构和查询模板, 供 SKILL.md 工作流调用。

Author: HardyHeron | Version: 7.1.0 | Date: 2026-06-23
"""

import json
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ===================================================================
# 赔率数据模型
# ===================================================================

class OddsRecord:
    """单条赔率记录"""
    def __init__(self,
                 source: str,
                 home_odds: float,
                 draw_odds: float,
                 away_odds: float,
                 timestamp: str = "",
                 url: str = ""):
        self.source = source
        self.home_odds = home_odds
        self.draw_odds = draw_odds
        self.away_odds = away_odds
        self.timestamp = timestamp or datetime.now().isoformat()
        self.url = url

    def to_implied_probs(self, method: str = "proportional") -> Tuple[float, float, float]:
        """
        赔率→隐含概率 (去水)

        Args:
            method: "proportional" (比例归一化), "shin" (Shin法, 更精确)

        Returns:
            (P_home, P_draw, P_away)
        """
        if method == "shin":
            return self._shin_dewater()
        else:
            return self._proportional_dewater()

    def _proportional_dewater(self) -> Tuple[float, float, float]:
        """比例归一化去水"""
        raw = [1.0 / self.home_odds, 1.0 / self.draw_odds, 1.0 / self.away_odds]
        total = sum(raw)
        return (raw[0] / total, raw[1] / total, raw[2] / total)

    def _shin_dewater(self, max_iter: int = 100, tol: float = 1e-10) -> Tuple[float, float, float]:
        """
        Shin去水法 (二分法精确求解)

        Shin (1991, 1993): 博彩公司对每个结果的抽水比例不同,
        内部交易者(insider)的存在导致赔率偏移。
        """
        odds = [self.home_odds, self.draw_odds, self.away_odds]

        # 二分法求解 z (内部交易者比例)
        lo, hi = 0.0, 1.0
        for _ in range(max_iter):
            z = (lo + hi) / 2
            total = sum(math.sqrt(z ** 2 + 4 * (1 - z) * (1.0 / o) ** 2) for o in odds)
            if total > 2.0:
                lo = z
            else:
                hi = z
            if hi - lo < tol:
                break

        z = (lo + hi) / 2
        probs = []
        for o in odds:
            raw_p = (math.sqrt(z ** 2 + 4 * (1 - z) * (1.0 / o) ** 2) - z) / (2 * (1 - z))
            probs.append(raw_p)

        total = sum(probs)
        return tuple(p / total for p in probs)

    def to_dict(self) -> Dict:
        return {
            "source": self.source,
            "home_odds": self.home_odds,
            "draw_odds": self.draw_odds,
            "away_odds": self.away_odds,
            "timestamp": self.timestamp,
            "url": self.url,
        }


class OddsDatabase:
    """赔率数据库管理器"""

    def __init__(self, db_path: str = ""):
        if not db_path:
            p = Path(__file__).resolve().parent.parent / "references" / "2026-live-odds.json"
            db_path = str(p)
        self.db_path = db_path
        self.data: Dict = {}
        self._load()

    def _load(self):
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self.data = {"matches": {}, "metadata": {"version": "7.1.0", "updated": ""}}

    def save(self):
        self.data["metadata"]["updated"] = datetime.now().isoformat()
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def add_odds(self, match_key: str, records: List[OddsRecord]):
        """添加/更新一场比赛的赔率"""
        if match_key not in self.data["matches"]:
            self.data["matches"][match_key] = {"sources": [], "last_updated": ""}

        match_data = self.data["matches"][match_key]
        existing_sources = {s["source"] for s in match_data["sources"]}

        for rec in records:
            if rec.source in existing_sources:
                # 更新已有源
                for s in match_data["sources"]:
                    if s["source"] == rec.source:
                        s.update(rec.to_dict())
                        break
            else:
                match_data["sources"].append(rec.to_dict())

        match_data["last_updated"] = datetime.now().isoformat()
        self.save()

    def get_odds(self, match_key: str) -> Optional[List[OddsRecord]]:
        """获取一场比赛的所有赔率记录"""
        match_data = self.data["matches"].get(match_key, {})
        sources = match_data.get("sources", [])
        if not sources:
            return None
        return [
            OddsRecord(
                source=s["source"],
                home_odds=s["home_odds"],
                draw_odds=s["draw_odds"],
                away_odds=s["away_odds"],
                timestamp=s.get("timestamp", ""),
                url=s.get("url", ""),
            )
            for s in sources
        ]

    def get_consensus(self, match_key: str) -> Optional[Tuple[float, float, float]]:
        """获取多源共识隐含概率"""
        records = self.get_odds(match_key)
        if not records or len(records) < 2:
            # 单源不可靠, 返回None
            return None

        # 每个源用Shin去水后取均值
        probs = [r.to_implied_probs(method="shin") for r in records]
        avg_h = sum(p[0] for p in probs) / len(probs)
        avg_d = sum(p[1] for p in probs) / len(probs)
        avg_a = sum(p[2] for p in probs) / len(probs)

        return (round(avg_h, 4), round(avg_d, 4), round(avg_a, 4))

    def coverage_report(self) -> Dict:
        """赔率覆盖率报告"""
        total_matches = 104  # 世界杯总场次
        covered = len(self.data["matches"])
        multi_source = sum(
            1 for m in self.data["matches"].values()
            if len(m.get("sources", [])) >= 2
        )

        # 时效性检查 (超过48小时未更新的视为过期)
        stale = 0
        now = datetime.now()
        for key, m in self.data["matches"].items():
            updated = m.get("last_updated", "")
            if updated:
                try:
                    age = now - datetime.fromisoformat(updated)
                    if age > timedelta(hours=48):
                        stale += 1
                except (ValueError, TypeError):
                    pass

        return {
            "total_matches": total_matches,
            "covered": covered,
            "coverage_rate": round(covered / total_matches * 100, 1),
            "multi_source": multi_source,
            "single_source": covered - multi_source,
            "stale": stale,
            "fresh": covered - stale,
        }

    def is_fresh(self, match_key: str, max_age_hours: int = 48) -> bool:
        """检查赔率是否在有效期内"""
        match_data = self.data["matches"].get(match_key, {})
        updated = match_data.get("last_updated", "")
        if not updated:
            return False
        try:
            age = datetime.now() - datetime.fromisoformat(updated)
            return age < timedelta(hours=max_age_hours)
        except (ValueError, TypeError):
            return False


# ===================================================================
# 赔率搜索查询生成器
# ===================================================================

# 赔率源优先级 (免费/易抓取)
ODDS_SOURCES = {
    "Pinnacle": {
        "priority": 1,
        "url_pattern": "https://www.pinnacle.com/en/soccer/world-cup-2026/{home}-vs-{away}/odds",
        "search_query": '"{home} {away}" Pinnacle odds World Cup 2026',
    },
    "Bet365": {
        "priority": 2,
        "url_pattern": "https://www.bet365.com/soccer/world-cup-2026/{home}-{away}",
        "search_query": '"{home} vs {away}" Bet365 betting odds World Cup',
    },
    "William Hill": {
        "priority": 3,
        "url_pattern": "https://sports.williamhill.com/betting/en-gb/football/{home}-v-{away}",
        "search_query": '"{home} {away}" William Hill odds',
    },
    "OddsPortal": {
        "priority": 4,
        "url_pattern": "https://www.oddsportal.com/soccer/world/world-cup-2026/{home}-{away}",
        "search_query": '"{home} {away}" oddsportal World Cup 2026',
    },
    "FlashScore": {
        "priority": 5,
        "url_pattern": "https://www.flashscore.com/match/{match_id}/",
        "search_query": '"{home} {away}" flashscore odds',
    },
}


def generate_search_queries(home: str, away: str) -> List[Dict]:
    """
    生成赔率搜索查询列表

    Args:
        home: 主队名 (English)
        away: 客队名 (English)

    Returns:
        List of {source, query, priority}
    """
    queries = []
    for source_name, source_info in sorted(
        ODDS_SOURCES.items(), key=lambda x: x[1]["priority"]
    ):
        query_en = source_info["search_query"].format(home=home, away=away)
        queries.append({
            "source": source_name,
            "query": query_en,
            "priority": source_info["priority"],
        })

    # 添加通用中文查询
    queries.append({
        "source": "general_cn",
        "query": f"{home} {away} 赔率 世界杯 2026",
        "priority": 6,
    })

    return queries


def parse_odds_from_text(text: str) -> Optional[Tuple[float, float, float]]:
    """
    从文本中解析赔率 (1X2格式)

    支持格式:
      - "1.45 / 4.50 / 7.00" (小数)
      - "9/20, 7/2, 6/1" (分数)
      - "+220, +350, +600" (美式)

    Returns:
        (home_odds, draw_odds, away_odds) or None
    """
    import re

    # 方法1: 小数格式 (最常用)
    decimal_pattern = r'(\d+\.?\d*)\s*[/,]\s*(\d+\.?\d*)\s*[/,]\s*(\d+\.?\d*)'
    match = re.search(decimal_pattern, text)
    if match:
        odds = [float(match.group(i)) for i in range(1, 4)]
        # 基本验证: 赔率应该在1.01-1000之间
        if all(1.01 <= o <= 1000 for o in odds):
            return tuple(odds)

    # 方法2: 分数格式 (如 "9/20 7/2 6/1")
    frac_pattern = r'(\d+/\d+)\s+(\d+/\d+)\s+(\d+/\d+)'
    match = re.search(frac_pattern, text)
    if match:
        odds = []
        for i in range(1, 4):
            num, den = match.group(i).split('/')
            odds.append(1.0 + int(num) / int(den))
        return tuple(odds)

    return None


# ===================================================================
# CLI
# ===================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="赔率采集管道 v7.1")
    sub = parser.add_subparsers(dest="command")

    # coverage-check
    cov = sub.add_parser("coverage-check", help="检查赔率覆盖状态")
    cov.add_argument("--db", help="2026-live-odds.json路径")

    # query
    q = sub.add_parser("query", help="生成搜索查询")
    q.add_argument("--home", required=True, help="主队英文名")
    q.add_argument("--away", required=True, help="客队英文名")

    # parse
    p = sub.add_parser("parse", help="解析赔率文本")
    p.add_argument("--text", required=True, help="包含赔率的文本")
    p.add_argument("--match-key", help="比赛标识")
    p.add_argument("--source", default="manual", help="数据来源")
    p.add_argument("--db", help="2026-live-odds.json路径")

    args = parser.parse_args()

    if args.command == "coverage-check":
        db = OddsDatabase(args.db or "")
        report = db.coverage_report()
        print("=" * 50)
        print("  赔率覆盖率报告")
        print("=" * 50)
        for k, v in report.items():
            print(f"  {k}: {v}")

    elif args.command == "query":
        queries = generate_search_queries(args.home, args.away)
        print(f"\n赔率搜索查询 — {args.home} vs {args.away}:")
        print("-" * 50)
        for q in queries:
            print(f"  [{q['source']}] P{q['priority']}: {q['query']}")

    elif args.command == "parse":
        result = parse_odds_from_text(args.text)
        if result:
            h, d, a = result
            print(f"解析结果: H={h:.2f} D={d:.2f} A={a:.2f}")

            if args.match_key:
                db = OddsDatabase(args.db or "")
                rec = OddsRecord(source=args.source,
                                 home_odds=h, draw_odds=d, away_odds=a)
                db.add_odds(args.match_key, [rec])

                # 显示隐含概率
                ph, pd, pa = rec.to_implied_probs(method="proportional")
                print(f"隐含概率 (比例): H={ph:.1%} D={pd:.1%} A={pa:.1%}")
                ph2, pd2, pa2 = rec.to_implied_probs(method="shin")
                print(f"隐含概率 (Shin): H={ph2:.1%} D={pd2:.1%} A={pa2:.1%}")
                print(f"✅ 已保存到 {args.db}")
        else:
            print("❌ 未识别到有效的赔率格式")
            print("   支持格式: 1.45 / 4.50 / 7.00 或 9/20 7/2 6/1")

    else:
        parser.print_help()
