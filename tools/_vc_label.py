# -*- coding: utf-8 -*-
"""验证中心数据源（懂车帝抱怨点导出）AI 前置标注：i -> dim|sev / drop
标注依据：逐条读抱怨点原文判定 26 维归属与严重度（S1安全失效/S2功能失效/S3体验未达标/S4造型偏好），
售后、销售、交付、竞品对比、宣发等非本品当前表现的条目判 drop。
"""
import os, json, hashlib

MODEL = '奕派M8（验证中心数据源）'
LAB = {
 1:'cost S3', 2:'styling S3', 3:'interaction S3', 4:'energy S3', 5:'adas S3', 6:'adas S3',
 7:'interaction S3', 8:'cost S3', 9:'seat S3', 10:'hmi S3', 11:'adas S3', 12:'interaction S3',
 13:'hmi S3', 14:'hmi S3', 15:'interaction S3', 16:'styling S4', 17:'drop', 18:'drop',
 19:'power S3', 20:'handling S3', 21:'adas S3', 22:'interaction S2', 23:'adas S3', 24:'adas S3',
 25:'interaction S3', 26:'safeprevent S3', 27:'energy S3', 28:'adas S3', 29:'cost S3', 30:'adas S3',
 31:'hmi S3', 32:'hmi S3', 33:'hmi S3', 34:'seat S3', 35:'energy S3', 36:'handling S3',
 37:'nvh S3', 38:'power S3', 39:'interaction S3', 40:'charging S3', 41:'drop', 42:'cost S3',
 43:'drop', 44:'perceived S3', 45:'hmi S3', 46:'handling S3', 47:'hmi S3', 48:'adas S2',
 49:'hmi S3', 50:'handling S3', 51:'adas S1', 52:'adas S2', 53:'drop', 54:'hmi S3',
 55:'seat S3', 56:'handling S3', 57:'nvh S3', 58:'interaction S3', 59:'energy S3', 60:'energy S3',
 61:'hmi S3', 62:'hmi S3', 63:'adas S3', 64:'drop', 65:'adas S2', 66:'handling S3',
 67:'nvh S3', 68:'hmi S3', 69:'infotainment S3', 70:'interaction S3', 71:'styling S3', 72:'hmi S3',
 73:'hmi S3', 74:'hmi S3', 75:'nvh S3', 76:'drop', 77:'cost S3', 78:'nvh S3',
 79:'cost S3', 80:'interaction S3', 81:'hmi S3', 82:'interaction S3', 83:'drop', 84:'energy S3',
 85:'interaction S3', 86:'infotainment S3', 87:'handling S3', 88:'adas S3', 89:'hmi S3', 90:'handling S3',
 91:'hmi S3', 92:'interaction S3', 93:'energy S3', 94:'interaction S3', 95:'energy S3', 96:'cost S3',
 97:'charging S3', 98:'interaction S3', 99:'drop', 100:'seat S3', 101:'adas S2', 102:'adas S3',
 103:'nvh S3', 104:'interaction S2', 105:'hmi S3', 106:'seat S3', 107:'interaction S2', 108:'interaction S3',
 109:'drop', 110:'energy S3', 111:'hmi S3', 112:'thermal S3', 113:'cost S3', 114:'safeprevent S3',
 115:'hmi S3', 116:'energy S3', 117:'adas S2', 118:'hmi S3', 119:'nvh S3', 120:'hmi S3',
 121:'adas S3', 122:'perceived S3', 123:'cost S3', 124:'interaction S3', 125:'hmi S3', 126:'interaction S3',
 127:'styling S4', 128:'hmi S3', 129:'energy S3', 130:'handling S3', 131:'cost S3', 132:'interaction S3',
 133:'drop', 134:'drop', 135:'interaction S3', 136:'nvh S3', 137:'hmi S3', 138:'hmi S3',
 139:'energy S3', 140:'styling S4', 141:'interaction S3', 142:'hmi S3', 143:'hmi S3', 144:'cost S3',
 145:'cost S3', 146:'styling S4', 147:'interaction S3', 148:'drop', 149:'cost S3', 150:'energy S3',
 151:'energy S3', 152:'power S3', 153:'styling S4', 154:'perceived S3', 155:'safeprevent S2', 156:'interaction S2',
 157:'hmi S3', 158:'hmi S3', 159:'interaction S3', 160:'seat S3', 161:'cost S3', 162:'cost S3',
 163:'nvh S3', 164:'hmi S3', 165:'infotainment S3', 166:'hmi S3', 167:'adas S3', 168:'cost S3'
}

base = os.path.dirname(os.path.abspath(__file__))
pool = [json.loads(l) for l in open(os.path.join(base, 'labels', '_vc_pool.jsonl'), encoding='utf-8') if l.strip()]
assert len(pool) == len(LAB), (len(pool), len(LAB))

out = []
for o in pool:
    v = LAB[o['i']]
    t = o['t']
    disp = t if len(t) <= 60 else t[:60] + '…'
    brief = t if len(t) <= 26 else t[:26] + '…'
    fp = hashlib.md5((MODEL + '|' + disp + '|' + brief).encode('utf-8')).hexdigest()[:12]
    if v == 'drop':
        # drop 也要带 fp，否则命中不了、会被规则层兜底重新收进来
        out.append({'fp': fp, 'dim': '', 'pol': 'drop', 'sev': ''})
        continue
    dim, sev = v.split()
    out.append({'fp': fp, 'dim': dim, 'pol': 'neg', 'sev': sev})

path = os.path.join(base, 'labels', 'M8（验证中心数据源）_out_1.jsonl')
with open(path, 'w', encoding='utf-8') as f:
    for o in out:
        o.pop('i', None)
        f.write(json.dumps(o, ensure_ascii=False) + '\n')
print('labels written:', path, len(out))
