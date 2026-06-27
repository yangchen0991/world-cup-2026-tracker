#!/usr/bin/env python3
"""Batch prediction runner for World Cup 2026 matchdays.

Usage:
  python scripts/batch_predict.py                    # Predict tomorrow's matches
  python scripts/batch_predict.py --date 2026-06-23  # Predict matches on a specific date (local)
  python scripts/batch_predict.py --matchday all      # Predict all remaining matches
  python scripts/batch_predict.py --json-only         # Output JSON only, no stdout noise

Output: JSON to stdout with structure:
{
  "generated_at": "2026-06-22T18:00:00",
  "target_date": "2026-06-23",
  "predictions": [
    {
      "match_number": 45,
      "group": "K",
      "home_team": "Portugal",
      "home_flag": "PT",
      "away_team": "Uzbekistan",
      "away_flag": "UZ",
      "venue": "NRG Stadium (Houston)",
      "beijing_time": "6/24 01:00",
      "prediction": {"home_win": 0.52, "draw": 0.25, "away_win": 0.23},
      "expected_winner": "Portugal",
      "most_likely_score": "1-0",
      "confidence": {"overall": 0.50, "level": "MEDIUM"},
      "monte_carlo_top_scores": [...]
    },
    ...
  ],
  "matches_count": 4,
  "all_completed": true
}
"""

import json
import subprocess
import sys
import os
import re
from datetime import datetime, timedelta

# Match schedule — extracted from 2026-schedule.md
# Format: (match_number, date_local, group, home, away, venue, beijing_time)
SCHEDULE = {
    41: ("6/22", "J", "Argentina", "Austria", "AT&T Stadium (Dallas)", "6/23 01:00"),
    42: ("6/22", "I", "France", "Iraq", "Lincoln Financial Field (Philadelphia)", "6/23 05:00"),
    43: ("6/22", "I", "Norway", "Senegal", "MetLife Stadium (New York)", "6/23 08:00"),
    44: ("6/22", "J", "Jordan", "Algeria", "Levi's Stadium (San Francisco)", "6/23 11:00"),
    45: ("6/23", "K", "Portugal", "Uzbekistan", "NRG Stadium (Houston)", "6/24 01:00"),
    46: ("6/23", "L", "England", "Ghana", "Gillette Stadium (Boston)", "6/24 04:00"),
    47: ("6/23", "L", "Panama", "Croatia", "BMO Field (Toronto)", "6/24 07:00"),
    48: ("6/23", "K", "Colombia", "DR Congo", "Estadio Akron (Guadalajara)", "6/24 10:00"),
    # R3 starts 6/24
    49: ("6/24", "B", "Canada", "Switzerland", "BC Place (Vancouver)", "6/25 03:00"),
    50: ("6/24", "B", "Qatar", "Bosnia & Herzegovina", "Lumen Field (Seattle)", "6/25 03:00"),
    51: ("6/24", "C", "Scotland", "Brazil", "Hard Rock Stadium (Miami)", "6/25 06:00"),
    52: ("6/24", "C", "Morocco", "Haiti", "Mercedes-Benz Stadium (Atlanta)", "6/25 06:00"),
    53: ("6/24", "A", "Mexico", "Czechia", "Estadio Azteca (Mexico City)", "6/25 09:00"),
    54: ("6/24", "A", "South Korea", "South Africa", "Estadio BBVA (Monterrey)", "6/25 09:00"),
    55: ("6/25", "E", "Ecuador", "Germany", "MetLife Stadium (New York)", "6/26 04:00"),
    56: ("6/25", "E", "Curacao", "Cote d'Ivoire", "Lincoln Financial Field (Philadelphia)", "6/26 04:00"),
    57: ("6/25", "F", "Tunisia", "Netherlands", "Arrowhead Stadium (Kansas City)", "6/26 07:00"),
    58: ("6/25", "F", "Japan", "Sweden", "AT&T Stadium (Dallas)", "6/26 07:00"),
    59: ("6/25", "D", "United States", "Turkiye", "SoFi Stadium (Los Angeles)", "6/26 10:00"),
    60: ("6/25", "D", "Paraguay", "Australia", "Levi's Stadium (San Francisco)", "6/26 10:00"),
    # R3 continues 6/26
    61: ("6/26", "I", "Norway", "France", "Gillette Stadium (Boston)", "6/27 03:00"),
    62: ("6/26", "I", "Senegal", "Iraq", "BMO Field (Toronto)", "6/27 03:00"),
    63: ("6/26", "H", "Uruguay", "Spain", "Estadio Akron (Guadalajara)", "6/27 08:00"),
    64: ("6/26", "H", "Cape Verde", "Saudi Arabia", "NRG Stadium (Houston)", "6/27 08:00"),
    65: ("6/26", "G", "New Zealand", "Belgium", "BC Place (Vancouver)", "6/27 11:00"),
    66: ("6/26", "G", "Egypt", "Iran", "Lumen Field (Seattle)", "6/27 11:00"),
    # R3 final day 6/27
    67: ("6/27", "L", "Panama", "England", "MetLife Stadium (New York)", "6/28 05:00"),
    68: ("6/27", "L", "Croatia", "Ghana", "Lincoln Financial Field (Philadelphia)", "6/28 05:00"),
    69: ("6/27", "K", "Colombia", "Portugal", "Hard Rock Stadium (Miami)", "6/28 07:30"),
    70: ("6/27", "K", "DR Congo", "Uzbekistan", "Mercedes-Benz Stadium (Atlanta)", "6/28 07:30"),
    71: ("6/27", "J", "Algeria", "Austria", "Arrowhead Stadium (Kansas City)", "6/28 10:00"),
    72: ("6/27", "J", "Jordan", "Argentina", "AT&T Stadium (Dallas)", "6/28 10:00"),
}

FLAG_MAP = {
    "Argentina": "AR", "Austria": "AT", "France": "FR", "Iraq": "IQ",
    "Norway": "NO", "Senegal": "SN", "Jordan": "JO", "Algeria": "DZ",
    "Portugal": "PT", "Uzbekistan": "UZ", "England": "GB", "Ghana": "GH",
    "Panama": "PA", "Croatia": "HR", "Colombia": "CO", "DR Congo": "CD",
    "Canada": "CA", "Switzerland": "CH", "Qatar": "QA", "Bosnia & Herzegovina": "BA",
    "Scotland": "GB-SCT", "Brazil": "BR", "Morocco": "MA", "Haiti": "HT",
    "Mexico": "MX", "Czechia": "CZ", "South Korea": "KR", "South Africa": "ZA",
    "Ecuador": "EC", "Germany": "DE", "Curacao": "CW", "Cote d'Ivoire": "CI",
    "Tunisia": "TN", "Netherlands": "NL", "Japan": "JP", "Sweden": "SE",
    "United States": "US", "Turkiye": "TR", "Paraguay": "PY", "Australia": "AU",
    "France": "FR", "Senegal": "SN", "Iraq": "IQ", "Uruguay": "UY", "Spain": "ES",
    "Cape Verde": "CV", "Saudi Arabia": "SA", "New Zealand": "NZ", "Belgium": "BE",
    "Egypt": "EG", "Iran": "IR",
}


def get_target_date(args_date, args_matchday):
    """Determine which date's matches to predict.
    
    Returns date in "M/D" format (no leading zeros) to match schedule format.
    Uses manual formatting for cross-platform compatibility (%-m/%-d is Unix-only).
    """
    if args_date:
        return args_date
    now = datetime.now()
    if now.hour >= 20:
        target = now + timedelta(days=1)  # Predict tomorrow
    else:
        target = now
    return f"{target.month}/{target.day}"  # Cross-platform: no leading zeros


def run_prediction(home_team, away_team):
    """Run prediction_engine.py for a single match and parse the JSON output."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    engine_path = os.path.join(script_dir, "prediction_engine.py")
    
    try:
        result = subprocess.run(
            [sys.executable, engine_path, home_team, away_team],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=os.path.dirname(script_dir),
        )
        stdout = result.stdout
        
        # Extract JSON from output
        json_start = stdout.find("{")
        if json_start >= 0:
            data = json.loads(stdout[json_start:])
            return {
                "home_win": data["prediction"]["home_win"],
                "draw": data["prediction"]["draw"],
                "away_win": data["prediction"]["away_win"],
                "expected_winner": data["prediction"]["expected_winner"],
                "most_likely_score": data["prediction"]["most_likely_score"],
                "confidence": data["confidence"],
                "monte_carlo_top_scores": data.get("monte_carlo", {}).get("top_scores", []),
            }
        else:
            return {"error": "No JSON found in output", "raw": stdout[:500]}
    except subprocess.TimeoutExpired:
        return {"error": "Prediction timed out"}
    except Exception as e:
        return {"error": str(e)}


def find_matches(target_date):
    """Find all matches for a given local date string (e.g., '6/23')."""
    matches = []
    for match_num, (date_local, group, home, away, venue, bj_time) in SCHEDULE.items():
        if date_local == target_date:
            matches.append({
                "match_number": match_num,
                "group": group,
                "home_team": home,
                "home_flag": FLAG_MAP.get(home, "??"),
                "away_team": away,
                "away_flag": FLAG_MAP.get(away, "??"),
                "venue": venue,
                "beijing_time": bj_time,
            })
    return sorted(matches, key=lambda m: m["match_number"])


def main():
    json_only = "--json-only" in sys.argv
    date_arg = None
    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--date" and i + 1 < len(sys.argv) - 1:
            date_arg = sys.argv[i + 2]
    
    target_date = get_target_date(date_arg, None)
    
    matches = find_matches(target_date)
    
    if not matches:
        output = {
            "generated_at": datetime.now().isoformat(),
            "target_date": target_date,
            "predictions": [],
            "matches_count": 0,
            "message": f"No matches found for {target_date}",
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))
        return
    
    if not json_only:
        print(f"=== 正在为 {target_date} ({len(matches)}场比赛) 生成预测 ===", file=sys.stderr)
        print("", file=sys.stderr)
    
    predictions = []
    all_completed = True
    
    for i, match in enumerate(matches):
        if not json_only:
            print(f"[{i+1}/{len(matches)}] {match['home_team']} vs {match['away_team']}...", file=sys.stderr, end=" ")
        
        pred = run_prediction(match["home_team"], match["away_team"])
        
        if "error" in pred:
            all_completed = False
            if not json_only:
                print(f"❌ {pred['error']}", file=sys.stderr)
        else:
            if not json_only:
                h = pred["home_win"]
                d = pred["draw"]
                a = pred["away_win"]
                print(f"✅ H={h:.1%} D={d:.1%} A={a:.1%} → {pred['expected_winner']}", file=sys.stderr)
        
        match["prediction"] = pred
        predictions.append(match)
    
    output = {
        "generated_at": datetime.now().isoformat(),
        "target_date": target_date,
        "predictions": predictions,
        "matches_count": len(predictions),
        "all_completed": all_completed,
    }
    
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
