# -*- coding: utf-8 -*-
"""AI 前置标注 · 候选导出工具

用法：
    python tools/export_labels.py <csv路径> <车系名> [每批条数]

作用：
    按"规则层会输出的候选分句"导出待标注批次到 tools/labels/{车系}_in_{n}.jsonl，
    已标注（{车系}_out*.jsonl 中已有指纹）的条目自动跳过，可反复运行直至缺口清零。
    导出文件只含文本（fp/t/k/sec），不给现判定，避免标注者被旧结论锚定。
"""
import sys, os, csv, io, json, hashlib

CSV_PATH, MODEL = sys.argv[1], sys.argv[2]
BATCH = int(sys.argv[3]) if len(sys.argv) > 3 else 140
sys.argv = ['export_labels', CSV_PATH, MODEL]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import import_voice as V   # noqa: E402

SHORT = MODEL.replace('奕派', '')
LAB = os.path.join(HERE, 'labels')
os.makedirs(LAB, exist_ok=True)

labels = V.load_labels()
raw = open(CSV_PATH, 'rb').read()
enc = 'utf-8-sig' if raw[:3] == b'\xef\xbb\xbf' else 'utf-8'
rows = list(csv.DictReader(io.StringIO(raw.decode(enc, 'replace'))))

seen, todo = set(), []
for r in rows:
    for sec, cl, sent in V.split_sections(r.get('口碑正文') or ''):
        if any(w in sent for w in V.BRANDS) or V.NARRATIVE_RE.search(sent) or V.PLATFORM_RE.search(sent):
            continue
        if any(w in cl for w in V.GENERIC):
            continue
        disp = sent if len(sent) <= 60 else sent[:60] + '…'
        brief = cl if len(cl) <= 26 else cl[:26] + '…'
        fp = hashlib.md5((MODEL + '|' + disp + '|' + brief).encode('utf-8')).hexdigest()[:12]
        if fp in labels or fp in seen:
            continue
        if not V.classify(cl, sec):
            continue
        seen.add(fp)
        todo.append({'fp': fp, 't': disp, 'k': brief, 'sec': sec})

n = len(todo)
start = 1
while os.path.exists(os.path.join(LAB, '%s_in_%d.jsonl' % (SHORT, start))):
    start += 1
if not todo:
    print('%s 无待标注候选（规则候选已全部覆盖）' % MODEL)
    sys.exit(0)
for i in range((n + BATCH - 1) // BATCH):
    part = todo[i * BATCH:(i + 1) * BATCH]
    fn = os.path.join(LAB, '%s_in_%d.jsonl' % (SHORT, start + i))
    with open(fn, 'w', encoding='utf-8') as f:
        for x in part:
            f.write(json.dumps(x, ensure_ascii=False) + '\n')
    print('batch %d  %s  %d 条' % (start + i, os.path.basename(fn), len(part)))
print('%s 待标注 %d 条，已标注 %d 条' % (MODEL, n, len(labels)))
