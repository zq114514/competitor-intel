# -*- coding: utf-8 -*-
"""验证中心（懂车帝）抱怨点 -> 生成待 AI 标注清单 + 供 import_voice 使用的 CSV"""
import sys, os, re, csv, json, hashlib
import openpyxl

XLSX = r'c:\Users\chunsheng\Downloads\用户抱怨问题导出_2026-11-10(1).xlsx'
OUTDIR = r'c:\Users\chunsheng\Desktop\S59\AI场景\AI1\webapp\tools\labels'
MODEL = '奕派M8（验证中心数据源）'

wb = openpyxl.load_workbook(XLSX, data_only=True)
ws = wb['抱怨问题']
hdr = [c.value for c in ws[1]]
rows = []
seen = set()
for r in ws.iter_rows(min_row=2, values_only=True):
    d = dict(zip(hdr, r))
    txt = (d.get('抱怨点') or '').strip()
    if not txt:
        continue
    cfg = (d.get('车型配置') or '').strip()
    key = (txt, cfg)
    if key in seen:
        continue
    seen.add(key)
    rows.append({
        'id': d.get('抱怨点ID') or '',
        'cfg': cfg,
        'd1': (d.get('一级维度') or '').strip(),
        'd2': (d.get('二级标签') or '').strip(),
        'part': (d.get('关联部件') or '').strip(),
        'txt': txt,
        'dt': str(d.get('评论时间') or '')[:10],
        'src': (d.get('评论来源') or '').strip(),
        'url': d.get('原评论链接') or ''
    })

print('rows after dedupe:', len(rows))
# 待标注清单（含他部门原始维度，供交叉核对，不直接采纳）
with open(os.path.join(OUTDIR, '_vc_pool.jsonl'), 'w', encoding='utf-8') as f:
    for i, o in enumerate(rows, 1):
        f.write(json.dumps({'i': i, 'id': o['id'], 'd1': o['d1'], 'd2': o['d2'], 't': o['txt']}, ensure_ascii=False) + '\n')

# CSV（每行一条原子抱怨点，import_voice 通过 monkeypatch 分句器保持不切分）
CsvPath = os.path.join(os.path.dirname(OUTDIR), '_vc_input.csv')
with open(CsvPath, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['车款', '发布时间', '综合评分', '裸车价(万)', '购车城市', '原网址', '口碑正文'])
    for o in rows:
        w.writerow([o['cfg'], o['dt'], '', '', '', o['url'], '【%s】%s' % (o['d2'] or o['d1'], o['txt'])])
print('csv:', CsvPath)
print('pool:', os.path.join(OUTDIR, '_vc_pool.jsonl'))
