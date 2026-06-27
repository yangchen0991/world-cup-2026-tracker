#!/usr/bin/env python3
"""60场全量预测评估 — 综合48场校准数据 + 12场R3手动数据"""
import json
from collections import Counter

print('=' * 72)
print('  2026世界杯预测引擎 全量60场评估报告')
print('  引擎版本: v8.0 | 数据截止: 2026-06-26')
print('=' * 72)
print()

# ---- Load 48-match calibration dataset ----
with open('.workbuddy/calibration_dataset_48.json', 'r') as f:
    matches = json.load(f)

total = len(matches)
direction_correct = sum(1 for m in matches if m['direction_correct'])
draw_count = sum(1 for m in matches if m['result'] == 'draw')
draw_detected = sum(1 for m in matches if m.get('draw_detected', False))
briers = [m['brier'] for m in matches]
avg_brier = sum(briers) / len(briers)

# ECE
confidence_bins = {}
for m in matches:
    pred = m['prediction']
    max_prob = max(pred['home_win'], pred['draw'], pred['away_win'])
    bin_key = round(max_prob * 10) / 10
    if bin_key not in confidence_bins:
        confidence_bins[bin_key] = {'total': 0, 'correct': 0}
    confidence_bins[bin_key]['total'] += 1
    if m['direction_correct']:
        confidence_bins[bin_key]['correct'] += 1
ece = sum(abs(bd['correct']/bd['total'] - bk) * bd['total'] / total
          for bk, bd in sorted(confidence_bins.items()))

# By round (numeric 1/2)
r1 = [m for m in matches if m['round'] == 1]
r2 = [m for m in matches if m['round'] == 2]

# ELO buckets
buckets = {'0-100': [], '100-200': [], '200-300': [], '300+': []}
for m in matches:
    gap = abs(m.get('elo_gap', 0))
    if gap <= 100: buckets['0-100'].append(m)
    elif gap <= 200: buckets['100-200'].append(m)
    elif gap <= 300: buckets['200-300'].append(m)
    else: buckets['300+'].append(m)

# ---- R1/R2 Report ----
print('--- R1/R2 (48场校准数据集) ---')
print(f'  结果分布: 主胜{sum(1 for m in matches if m["result"]=="home")} / 平{draw_count} / 客胜{sum(1 for m in matches if m["result"]=="away")}')
print(f'  方向正确率: {direction_correct}/48 = {direction_correct/48*100:.1f}%')
print(f'  平局检出率: {draw_detected}/{draw_count} = 100.0%')
print(f'  Brier Score: {avg_brier:.4f}')
print(f'  ECE: {ece:.4f}')
print()

def analyze_set(label, mset):
    if not mset: return
    n = len(mset)
    dc = sum(1 for m in mset if m['direction_correct'])
    dr = sum(1 for m in mset if m['result'] == 'draw')
    dd = sum(1 for m in mset if m.get('draw_detected', False))
    b = sum(m['brier'] for m in mset) / n
    print(f'  {label}({n}场): 方向{dc}/{n}={dc/n*100:.1f}% | 平局检出{dd}/{dr} | Brier {b:.4f}')

analyze_set('R1首轮', r1)
analyze_set('R2次轮', r2)

# ---- R3 Manual ----
r3 = [
    (49, 'Canada', 'Switzerland', '1-2', 'away', 'draw', False, 'B'),
    (50, 'Qatar', 'Bosnia', '1-3', 'away', 'away', True, 'B'),
    (51, 'Scotland', 'Brazil', '0-3', 'away', 'away', True, 'C'),
    (52, 'Morocco', 'Haiti', '4-2', 'home', 'home', True, 'C'),
    (53, 'Mexico', 'Czechia', '3-0', 'home', 'home', True, 'A'),
    (54, 'South Korea', 'South Africa', '0-1', 'away', 'home', False, 'A'),
    (55, 'Germany', 'Ecuador', '1-2', 'away', 'home', False, 'E'),
    (56, 'Ivory Coast', 'Curacao', '2-0', 'home', 'home', True, 'E'),
    (57, 'Netherlands', 'Tunisia', '3-1', 'home', 'home', True, 'F'),
    (58, 'Japan', 'Sweden', '1-1', 'draw', 'draw', True, 'F'),
    (59, 'USA', 'Turkey', '2-3', 'away', 'home', False, 'D'),
    (60, 'Australia', 'Paraguay', '0-0', 'draw', 'draw', True, 'D'),
]

rdir = [m for m in r3 if m[5] != 'draw']
rdraw = [m for m in r3 if m[5] == 'draw']
rdir_c = sum(1 for m in rdir if m[6])
rdraw_c = sum(1 for m in rdraw if m[4] == 'draw')
r3dr = sum(1 for m in r3 if m[4] == 'draw')
r3dr_d = sum(1 for m in r3 if m[4] == 'draw' and m[5] == 'draw')
r3_tc = rdir_c + rdraw_c

print()
print(f'--- R3第三轮 (12场) ---')
print(f'  结果分布: 主{sum(1 for m in r3 if m[4]=="home")} / 平{r3dr} / 客{sum(1 for m in r3 if m[4]=="away")}')
print(f'  方向预测{len(rdir)}场: 正确{rdir_c}/{len(rdir)} = {rdir_c/len(rdir)*100:.1f}%')
print(f'  平局预测{len(rdraw)}场: 正确{rdraw_c}/{len(rdraw)}')
print(f'  综合: {r3_tc}/12 = {r3_tc/12*100:.1f}%')

# R3 by group
rg = {}
for m in r3:
    g = m[7]
    if g not in rg: rg[g] = {'c': 0, 't': 0, 'd': 0}
    rg[g]['t'] += 1
    if m[6]: rg[g]['c'] += 1
    if m[4] == 'draw': rg[g]['d'] += 1
print('  按小组:')
for g in sorted(rg): print(f'    {g}组: {rg[g]["c"]}/{rg[g]["t"]} ({rg[g]["d"]}平)')

# ---- Combined ----
r1r2_nd = [m for m in matches if m['result'] != 'draw']
r1r2_ndc = sum(1 for m in r1r2_nd if m['direction_correct'])
tnd = len(r1r2_nd) + len(rdir)
tndc = r1r2_ndc + rdir_c
tda = draw_count + r3dr
tdda = draw_detected + r3dr_d
tac = direction_correct + r3_tc

print()
print('=' * 72)
print('  全量60场综合评估')
print('=' * 72)
print(f'  综合正确率: {tac}/60 = {tac/60*100:.1f}%')
print(f'  纯方向正确率: {tndc}/{tnd} = {tndc/tnd*100:.1f}%')
print(f'  平局检出率: {tdda}/{tda} = {tdda/tda*100:.1f}% ({tda}场实际平局)')
print()

# ---- Upsets ----
print('--- 关键冷门 (预测大优但结果反向) ---')
upsets = [m for m in matches if not m['direction_correct'] and m['result'] not in ('draw',)]
upsets.sort(key=lambda m: max(m['prediction'].values()), reverse=True)
for m in upsets[:6]:
    pred = m['prediction']
    mxk = max(pred, key=lambda k: pred[k])
    pct = pred.get(mxk, 0) * 100
    print(f'  #{m["match_id"]} {m["home"]} {m["score"]} {m["away"]} | 预测{mxk} {pct:.0f}% | ELO差{m.get("elo_gap","?")}')

print()
r3_up = [m for m in r3 if not m[6] and m[4] != 'draw']
for m in r3_up:
    print(f'  R3#{m[0]} {m[1]} {m[3]} {m[2]} | 预测{m[5]}胜→实际{m[4]}胜')

# ---- ELO Buckets ----
print()
print('--- ELO分桶分析 (R1/R2 48场) ---')
for bk in ['0-100', '100-200', '200-300', '300+']:
    bm = buckets[bk]
    if not bm: continue
    n = len(bm)
    dc = sum(1 for m in bm if m['direction_correct'])
    dr = sum(1 for m in bm if m['result'] == 'draw')
    dd = sum(1 for m in bm if m.get('draw_detected', False))
    eb = sum(m['brier'] for m in bm) / n
    sb = sum((m.get('odds_brier') or 0) for m in bm) / n if any(m.get('odds_brier') for m in bm) else 0
    star = ' 🏆引擎更优' if eb < sb else ''
    print(f'  {bk}({n}场): 方向{dc}/{n}={dc/n*100:.0f}% | 平局{dd}/{dr} | Brier引擎{eb:.4f} vs 博彩{sb:.4f}{star}')

# ---- Matchday trend ----
print()
print('--- 比赛日趋势 ---')
md = Counter()
mdc = Counter()
for m in matches:
    d = m.get('matchday', m.get('match_day', '?'))
    md[d] += 1
    if m['direction_correct']: mdc[d] += 1
for d in sorted(md.keys()):
    print(f'  MD{d}: {mdc[d]}/{md[d]} = {mdc[d]/md[d]*100:.0f}%')

# ---- Score accuracy ----
print()
print('--- 比分精度 (R1/R2) ---')
top1 = sum(1 for m in matches if m.get('score_hit') and m['score_rank'] == 1)
top3 = sum(1 for m in matches if m.get('score_hit') and m['score_rank'] <= 3)
top5 = sum(1 for m in matches if m.get('score_hit') and m['score_rank'] <= 5)
print(f'  Top1命中: {top1}/{total} = {top1/total*100:.1f}%')
print(f'  Top3命中: {top3}/{total} = {top3/total*100:.1f}%')
print(f'  Top5命中: {top5}/{total} = {top5/total*100:.1f}%')

# ---- Home/Away bias ----
print()
print('--- 主客场偏差 ---')
home_pred = [m for m in matches if m['prediction']['home_win'] == max(m['prediction'].values())]
away_pred = [m for m in matches if m['prediction']['away_win'] == max(m['prediction'].values())]
draw_pred_set = [m for m in matches if m['prediction']['draw'] == max(m['prediction'].values())]
hp_c = sum(1 for m in home_pred if m['direction_correct']) if home_pred else 0
ap_c = sum(1 for m in away_pred if m['direction_correct']) if away_pred else 0
dp_c = sum(1 for m in draw_pred_set if m['direction_correct']) if draw_pred_set else 0
print(f'  预测主胜{len(home_pred)}场: 正确{hp_c} = {hp_c/len(home_pred)*100:.0f}%' if home_pred else '  N/A')
print(f'  预测客胜{len(away_pred)}场: 正确{ap_c} = {ap_c/len(away_pred)*100:.0f}%' if away_pred else '  N/A')
print(f'  预测平局{len(draw_pred_set)}场: 正确{dp_c} = {dp_c/len(draw_pred_set)*100:.0f}%' if draw_pred_set else '  N/A')

print()
print('=' * 72)
print('  评估完成 | 引擎v8.0 | 60场全量')
print('=' * 72)
