# -*- coding: utf-8 -*-
"""验证中心数据源导入：Excel（抱怨点级）-> js/data_voice.js
与主源同一判定词典；规则判不出的碎片由 AI 逐条判定（下表 AI 索引为一次性判定结果）。
用法: python tools/import_voice_xlsx.py <xlsx> [车型名]
"""
import sys, os, re, json, importlib.util, collections, openpyxl

MODEL = sys.argv[2] if len(sys.argv) > 2 else '奕派M8（验证中心数据源）'
XLSX = sys.argv[1] if len(sys.argv) > 1 else r'c:\Users\chunsheng\Downloads\用户抱怨问题导出_2026-11-10(1).xlsx'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'js', 'data_voice.js')

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'import_voice.py')
sys.argv = ['iv', r'c:\Users\chunsheng\Downloads\M8.csv', '奕派M8', 'dongchedi-koubei']
spec = importlib.util.spec_from_file_location('iv', BASE)
iv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(iv)

def dim_only(t):
    best, bn = None, 0
    for k, kws in iv.DIM_KW:
        if k == 'offroad' and iv.MODEL not in iv.OFFROAD_OK:
            continue
        n = sum(iv.BOOST.get(w, iv.GENERIC_W.get(w, 1)) for w in kws if w in t)
        if k in ('power', 'handling') and any(c in t for c in iv.ADAS_CTX):
            continue
        if n > bn:
            bn, best = n, k
    return best

# 规则未判定碎片的逐条判定（索引对应 xlsx 行序，剔除项记 drop）
AI = {0:'cost',1:'interaction',3:'energy',11:'interaction',14:'interaction',15:'styling',
      16:'drop',17:'drop',18:'energy',21:'interaction',24:'interaction',27:'adas',28:'cost',
      29:'adas',35:'handling',40:'drop',41:'cost',42:'drop',45:'handling',47:'adas',52:'drop',
      55:'handling',74:'nvh',84:'interaction',86:'drop',87:'adas',89:'handling',91:'infotainment',
      94:'energy',97:'interaction',98:'drop',100:'adas',101:'adas',105:'seat',108:'drop',
      109:'energy',116:'adas',119:'hmi',121:'perceived',123:'infotainment',129:'handling',
      132:'drop',133:'drop',135:'nvh',144:'cost',146:'interaction',147:'cost',152:'styling',
      153:'perceived',158:'infotainment',160:'cost',161:'cost',163:'hmi',165:'hmi',167:'cost'}

MAP = {'智能座舱': 'infotainment', '空间表现': 'hmi', '智能驾驶': 'adas', '续航/能耗': 'energy',
       '价值感/性价比': 'cost', '内饰设计': 'styling', '外观设计': 'styling',
       '动力/操控': 'handling', 'NVH表现': 'nvh', '舒适性': 'seat', '充电/放电': 'charging'}

def sev_of(t):
    if re.search('失控|失灵|刹不住|事故|失速', t):
        return 'S1'
    if re.search('无法|失效|故障|不工作|报错|异常', t):
        return 'S2'
    return 'S3'

ws = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)['抱怨问题']
rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]
reviews, items, rid_of = [], [], {}
ai_n = drop = 0
for i, r in enumerate(rows):
    t = (r[6] or '').strip()
    d = dim_only(t)
    if not d:
        d = AI.get(i)
        ai_n += 1
    if not d and r[3] in MAP:
        d = MAP[r[3]]
    if d == 'drop':
        drop += 1
        continue
    if not d:
        d = 'other'
    link = (r[9] or '').strip() or ('vc-row-%d' % i)
    if link not in rid_of:
        rid_of[link] = 'vc-%03d' % (len(reviews) + 1)
        reviews.append({'rid': rid_of[link], 'ver': r[2] or '', 'dt': str(r[7] or ''),
                        'score': '', 'price': '', 'city': '', 'url': link, 'n': 0})
    rid = rid_of[link]
    reviews[[x['rid'] for x in reviews].index(rid)]['n'] += len(t)
    l2 = iv.l2_of(d, t)
    # 与主源同一归属：L2 落在 SE4.2（娱乐与互联）分支的条目，L1 一并迁到娱乐与互联
    if l2.startswith('SE4.2'):
        d = 'infotainment'
    items.append({'rid': rid, 'dim': d, 'pol': 'neg', 'sev': sev_of(t), 'sec': '正文',
                  't': t, 'k': t, 'c': 1, 'ai': 1 if i in AI else 0,
                  'l2': l2})

p = OUT
# ---- 全量 AI 复核（158 条逐条判定）：仅记录与规则层不同的结论 ----
CORR = {0: ('cost', 'S3'), 1: ('styling', 'S2'), 6: ('interaction', 'S3'), 12: ('hmi', 'S3'),
        15: ('styling', 'S4'), 17: ('handling', 'S3'), 20: ('safeprevent', 'S2'),
        21: ('interaction', 'S3'), 23: ('safeprevent', 'S3'), 31: ('seat', 'S3'),
        39: ('perceived', 'S3'), 45: ('handling', 'S3'), 46: ('adas', 'S1'),
        47: ('safeprevent', 'S2'), 59: ('adas', 'S2'), 71: ('cost', 'S3'),
        76: ('interaction', 'S3'), 78: ('energy', 'S3'), 82: ('hmi', 'S3'),
        93: ('adas', 'S2'), 98: ('seat', 'S2'), 104: ('cost', 'S3'), 108: ('adas', 'S2'),
        123: ('interaction', 'S3'), 136: ('interaction', 'S3'), 145: ('infotainment', 'S2'),
        149: ('seat', 'S2')}
DROP = {58, 70, 72, 77, 133}   # 竞品叙事 / 销售服务 / 转述他人，非本品抱怨
_rev = []
for i, x in enumerate(items):
    if i in DROP:
        continue
    if i in CORR:
        x['dim'], x['sev'] = CORR[i]
        x['l2'] = iv.l2_of(x['dim'], x['t'])
    if x['dim'] == 'styling' and x['sev'] == 'S3':
        x['sev'] = 'S4'
    x['ai'] = 1
    _rev.append(x)
items = _rev

lines = open(p, encoding='utf-8').read().splitlines()
def parse(prefix):
    for l in lines:
        if l.startswith(prefix):
            return l

# 元数据与数组单独解析（MODELS 为 JS 字面量，用 reviews/items 重建结构后整体输出）
def jsdump(o):
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'))

trim = sorted(set(x['ver'] for x in reviews if x['ver']))
meta = {'modelId': MODEL, 'isOwn': True, 'seriesId': '26101', 'launch': '2026-07-23',
        'monthsOnSale': 3.6, 'lifecycle': 'ramp',
        'window': {'from': '2026-08', 'to': '2026-09'},
        'sources': ['validation-center-xlsx'], 'trims': trim,
        'updated': '2026-11-17', 'aiReviewed': '2026-11-17',
        'aiScope': 'full', 'aiCov': '%d/%d' % (len([x for x in items if x['ai']]), len(items))}

# 保留其他车型：按行截取原文件前 187 行（MODELS 之前的头部）+ 重写 MODELS
head = lines[:2]
rline = parse('const VOICE_REVIEWS')
iline = parse('const VOICE_ITEMS')
R = json.loads(rline.split('=', 1)[1].strip().rstrip(';'))
I = json.loads(iline.split('=', 1)[1].strip().rstrip(';'))
mline = []
started = False
for l in lines:
    if l.startswith('const VOICE_MODELS'):
        started = True
        continue
    if started and l.strip() == '};':
        break
    if started:
        mline.append(l)
mtxt = '\n'.join(mline).rstrip().rstrip(',')
R[MODEL] = reviews
I[MODEL] = items

out = '\n'.join(head) + '\nconst VOICE_MODELS = {\n' + mtxt + ',\n' + \
      ' "' + MODEL + '": ' + json.dumps(meta, ensure_ascii=False, indent=1).replace('\n', '\n ') + '\n};\n' + \
      'const VOICE_REVIEWS = ' + jsdump(R) + ';\n' + \
      'const VOICE_ITEMS = ' + jsdump(I) + ';\n' + \
      "if (typeof window !== 'undefined') { window.VOICE_MODELS = VOICE_MODELS; window.VOICE_REVIEWS = VOICE_REVIEWS; window.VOICE_ITEMS = VOICE_ITEMS; }\n"
open(p, 'w', encoding='utf-8').write(out)
print('written reviews %d items %d drop %d ai %d' % (len(reviews), len(items), drop, ai_n))
print('neg', collections.Counter(x['dim'] for x in items).most_common())
