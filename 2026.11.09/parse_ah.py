# -*- coding: utf-8 -*-
"""汽车之家全量配置表解析：xlsx -> ah_data.json

输入结构：每个 sheet = 一个车系；第1行=版面表头(参数名 + 各版型)，第1列=参数名。
输出结构：{车系: {trims, norm, cfgOk, cfgRows, cfgNonNone, p:{}, c:{}}}
  全部版型值相同时压成单值，减小体积。

口径说明（重要）：
  1. c{} 中只记录"配置表里存在的行"。某配置项不在 c{} 中，表示该车型配置表
     未列该项，按汽车之家规则视为"无此配置"，统计时应计为 none（不是未披露）。
  2. cfgOk=false 表示该车配置区整体缺失（如大汉仅有 158 行且配置全"无"），
     此类车系必须从配置统计中整体排除，否则会把装配率算成 0。
"""
import json
import re
from pathlib import Path

import collections
import openpyxl

SRC = Path(r'c:\Users\chunsheng\Downloads\汽车之家车型数据.xlsx')
OUT = Path(r'c:\Users\chunsheng\Desktop\S59\AI场景\AI1\ah_data.json')
OUT_JS = Path(r'c:\Users\chunsheng\Desktop\S59\AI场景\AI1\webapp\js\data_ah.js')

PARAMS = [
    '厂商指导价(元)', '厂商', '级别', '能源类型', '上市时间',
    'CLTC纯电续航里程(km)', '电池快充时间(小时)', '电池快充电量范围(%)', '电池快充时间(分钟)',
    '最大功率(kW)', '最大扭矩(N·m)', '长*宽*高(mm)', '官方0-100km/h加速(s)',
    '电动机总功率(kW)', '电动机总扭矩(N·m)', '电池能量(kWh)',
    '官方100-0km/h制动(m)', '最高车速(km/h)', '整备质量(kg)', '轴距(mm)', '前轮距(mm)', '后轮距(mm)',
    '接近角(°)', '离去角(°)', '最小转弯半径(m)', '后备厢容积(L)', '风阻系数(Cd)',
    '驱动方式', '四驱形式', '前悬架类型', '后悬架类型', '车体结构', '前制动器类型', '后制动器类型',
    '前轮胎规格', '后轮胎规格', '电池类型', '电池能量(kWh)', '百公里耗电量(kWh/100km)',
    '快充功能', '高压快充', '座位数(个)', '车门数(个)', '车身结构',
]

# 配置区起始行：汽车之家配置表固定从被动安全首行开始，其后全部为配置项
CFG_START = '主/副驾驶座安全气囊'
# 配置项覆盖门槛（出现该行的车系数），过滤孤例/冷门字段
COVER_MIN = 100
META_SKIP = {'是否在售', '选装包', '参数名称'}

PERF_MAP = {
    'motorKw': '电动机总功率(kW)', 'motorNm': '电动机总扭矩(N·m)',
    'engKw': '最大功率(kW)', 'engNm': '最大扭矩(N·m)',
    'accel': '官方0-100km/h加速(s)', 'vmax': '最高车速(km/h)',
    'cltc': 'CLTC纯电续航里程(km)', 'battery': '电池能量(kWh)',
    'chargeH': '电池快充时间(小时)', 'consume': '百公里耗电量(kWh/100km)',
    'len': '长*宽*高(mm)', 'wheelbase': '轴距(mm)', 'trunk': '后备厢容积(L)',
    'weight': '整备质量(kg)', 'radius': '最小转弯半径(m)', 'cd': '风阻系数(Cd)',
}

PARAMS = list(dict.fromkeys(PARAMS))

# 配置完整度阈值：非空配置项少于该值，判定配置区整体缺失
CFG_MIN_NONNONE = 8


def num(s):
    if s is None:
        return None
    m = re.search(r'-?\d+\.?\d*', str(s).replace(',', ''))
    return float(m.group()) if m else None


def compact(vals):
    """全版型值一致时压成单值"""
    uniq = {str(v) for v in vals}
    if len(uniq) == 1:
        return vals[0]
    return vals


def norm_cfg(v):
    """配置值归一：std:xx / opt:xx / none（含未列行）"""
    if v is None:
        return 'none'
    s = str(v).strip()
    if s == '' or s in ('-', '－', '—'):
        return 'none'
    if s == '无':
        return 'none'
    if s in ('●', '标配'):
        return 'std:标配'
    if s in ('○', '选装'):
        return 'opt:选装'
    if s.startswith('○'):
        p = s[1:].strip()
        return 'opt:' + (p if p and p != '●' else '选装')
    if s.startswith('●'):
        p = s[1:].strip()
        return 'std:' + (p if p and p != '●' else '标配')
    return 'std:' + s


AIRBAG_KEYS = ['主/副驾驶座安全气囊', '前/后排侧气囊', '前/后排头部气囊(气帘)', '后排座椅防下滑气囊']


def pick(v, i):
    """按版型索引取值；单值则通用于所有版型"""
    if isinstance(v, list):
        return v[i] if i < len(v) else (v[-1] if v else None)
    return v


def q_num(s):
    """从 std:12喇叭 / std:254 TOPS / std:15.6英寸 提取数值"""
    s = str(s)
    if s in ('na', 'none', 'None', 'std:标配', 'opt:选装'):
        return None
    m = re.search(r'(\d+\.?\d*)', s)
    return float(m.group(1)) if m else None


def q_txt(v):
    """枚举型配置：去掉 std:/opt: 前缀"""
    s = str(v)
    if s in ('na', 'none', 'None', 'std:标配', 'opt:选装'):
        return None
    return s.replace('std:', '').replace('opt:', '')


def q_airbag_one(v):
    """单气囊字段：数 ● 个数；'标配'无 ● 按 1 计"""
    s = str(v)
    if s in ('na', 'none', 'None'):
        return 0
    n = s.count('●')
    if n == 0 and 'std:' in s:
        return 1
    return n


def q_airbag(c, i):
    t = 0
    for k in AIRBAG_KEYS:
        if k in c:
            t += q_airbag_one(pick(c[k], i))
    return t


def norm_body(s):
    u = str(s or '').upper()
    if 'SUV' in u:
        return 'suv'
    if 'MPV' in u:
        return 'mpv'
    if '三厢' in u:
        return 'sedan'
    if '两厢' in u:
        return 'hatch'
    if '旅行' in u:
        return 'wagon'
    if '皮卡' in u or '货车' in u:
        return 'pickup'
    if '跑车' in u:
        return 'coupe'
    return 'other'


def norm_energy(s):
    t = str(s or '')
    if '甲醇' in t:
        return 'other'
    if '纯电' in t:
        return 'ev'
    if '插电' in t or '增程' in t:
        return 'x'
    if '油电' in t or '混动' in t or '轻混' in t:
        return 'hev'
    if '汽油' in t or '柴油' in t:
        return 'ice'
    return 'other'


def norm_level(s):
    t = str(s or '')
    for k in ('微型', '小型', '紧凑型', '中型', '中大型', '大型'):
        if k in t:
            return k
    return 'other'


def main():
    wb = openpyxl.load_workbook(SRC, read_only=True)
    data = {}
    cover = {}
    incomplete = []
    stats = {'series': 0, 'trims': 0, 'body': {}, 'energy': {}, 'level': {}}

    for sn in wb.sheetnames:
        ws = wb[sn]
        rows = [r for r in ws.iter_rows(values_only=True) if r and r[0]]
        if len(rows) < 3:
            continue
        ncol = len(rows[0])
        trims, p, c = [], {}, {}
        in_cfg = False

        for r in rows:
            key = str(r[0]).strip()
            if key == CFG_START:
                in_cfg = True
            if key in META_SKIP:
                continue
            if key == '车型名称':
                for i in range(1, ncol):
                    nm = r[i] if i < len(r) else None
                    trims.append({'name': str(nm).strip() if nm else None, 'price': None})
            elif key == '厂商指导价(元)':
                for i in range(1, ncol):
                    if i - 1 < len(trims):
                        trims[i - 1]['price'] = num(r[i] if i < len(r) else None)
            elif in_cfg:
                vals = [r[i] if i < len(r) else None for i in range(1, ncol)]
                c[key] = compact([norm_cfg(v) for v in vals])
                cover[key] = cover.get(key, 0) + 1
            elif key in PARAMS:
                vals = [r[i] if i < len(r) else None for i in range(1, ncol)]
                p[key] = compact(vals)

        if not trims:
            continue

        # 配置完整度判定
        cfg_non_none = 0
        for k, v in c.items():
            vs = v if isinstance(v, list) else [v]
            if any(str(x).startswith(('std', 'opt')) for x in vs):
                cfg_non_none += 1
        cfg_ok = cfg_non_none >= CFG_MIN_NONNONE
        if not cfg_ok:
            incomplete.append((sn, len(rows), len(c), cfg_non_none))

        # 数量型配置归一（按版型）
        ntrim = len(trims)
        q = {
            'airbag': compact([q_airbag(c, i) for i in range(ntrim)]),
            'speaker': compact([q_num(pick(c.get('扬声器数量'), i)) for i in range(ntrim)]),
            'camera': compact([q_num(pick(c.get('摄像头数量'), i)) for i in range(ntrim)]),
            'radarMm': compact([q_num(pick(c.get('毫米波雷达数量'), i)) for i in range(ntrim)]),
            'lidar': compact([q_num(pick(c.get('激光雷达数量'), i)) for i in range(ntrim)]),
            'tops': compact([q_num(pick(c.get('芯片总算力'), i)) for i in range(ntrim)]),
            'screenInch': compact([q_num(pick(c.get('中控屏幕尺寸'), i)) for i in range(ntrim)]),
            'lidarBrand': compact([q_txt(pick(c.get('激光雷达品牌'), i)) for i in range(ntrim)]),
            'cockpitChip': compact([q_txt(pick(c.get('车机智能芯片'), i)) for i in range(ntrim)]),
        }

        if '甲醇' in str(p.get('能源类型') or ''):
            continue  # 甲醇车剔除，不参与任何统计

        perf = {}
        for pk, src in PERF_MAP.items():
            raw = p.get(src)
            if isinstance(raw, list):
                raw = next((x for x in raw if str(x).strip() not in ('', 'None', '-', '—')), None)
            if raw is None:
                continue
            txt = str(raw).replace(',', '')
            mt = re.search(r'\d{4,5}', txt) if pk == 'len' else re.search(r'-?\d+\.?\d*', txt)
            if mt:
                perf[pk] = float(mt.group())

        perf_t = {}
        for pk, src in (('suspF', '前悬架类型'), ('suspR', '后悬架类型'), ('drive', '驱动方式')):
            tv = compact([p.get(src)]) if p.get(src) else None
            if isinstance(tv, list):
                tv = next((x for x in tv if str(x).strip() not in ('', 'None', '-', '—')), None)
            if tv:
                perf_t[pk] = re.sub(r'^[●○\s]+', '', str(tv).strip())

        prices = [t['price'] for t in trims if t['price']]
        body = norm_body(p.get('车身结构'))
        energy = norm_energy(p.get('能源类型'))
        level = norm_level(p.get('级别'))

        stats['series'] += 1
        stats['trims'] += len(trims)
        stats['body'][body] = stats['body'].get(body, 0) + 1
        stats['energy'][energy] = stats['energy'].get(energy, 0) + 1
        stats['level'][level] = stats['level'].get(level, 0) + 1

        data[sn] = {
            'trims': trims,
            'norm': {
                'level': level,
                'body': body,
                'energy': energy,
                'priceMin': min(prices) if prices else None,
                'priceMax': max(prices) if prices else None,
            },
            'cfgOk': cfg_ok,
            'cfgRows': len(c),
            'cfgNonNone': cfg_non_none,
            'perf': perf,
            'perfT': perf_t,
            'q': q,
            'c': c,
        }

    # 覆盖度过滤：剔除孤例字段，保证统计口径稳定
    keep = {k for k, v in cover.items() if v >= COVER_MIN}
    for d in data.values():
        d['c'] = {k: v for k, v in d['c'].items() if k in keep}
    fields = sorted(keep, key=lambda k: -cover[k])

    # 值字典压缩：c 由原文改为「字段值索引」，体积下降约 70%
    vc = {k: collections.Counter() for k in fields}
    for d in data.values():
        for k, v in d['c'].items():
            for x in (v if isinstance(v, list) else [v]):
                vc[k][str(x)] += 1
    DICT = {k: [x for x, _ in vc[k].most_common()] for k in fields}
    IDX = {k: {x: i + 1 for i, x in enumerate(DICT[k])} for k in fields}
    for d in data.values():
        codes = []
        for k in fields:
            v = d['c'].get(k)
            if v is None:
                codes.append(0)
            elif isinstance(v, list):
                codes.append([IDX[k][str(x)] for x in v])
            else:
                codes.append(IDX[k][str(v)])
        d['c'] = codes

    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    OUT_JS.write_text(
        'window.AH_FIELDS=' + json.dumps(fields, ensure_ascii=False) + ';\n'
        'window.AH_DICT=' + json.dumps(DICT, ensure_ascii=False, separators=(',', ':')) + ';\n'
        'window.AH_DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n',
        encoding='utf-8')

    print(f"车系 {stats['series']}  版型 {stats['trims']}  配置项 {len(fields)}  "
          f"输出 {OUT.name} {OUT.stat().st_size/1048576:.2f} MB")
    print(f"配置区缺失车系 {len(incomplete)} 个（统计时排除）")
    print(f"车身分布 {stats['body']}")
    print(f"能源分布 {stats['energy']}")
    print(f"级别分布 {stats['level']}")
    print('--- 配置项覆盖车系数（升序，前10）---')
    for k, v in sorted(cover.items(), key=lambda x: x[1])[:10]:
        print(f'  {k}\t{v}')
    print('--- 覆盖度>=%d 的字段（%d 项）---' % (COVER_MIN, len(fields)))
    for k in fields:
        print(f'{k}\t{cover[k]}')


if __name__ == '__main__':
    main()
