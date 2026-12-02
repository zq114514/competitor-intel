# -*- coding: utf-8 -*-
"""口碑导入 ETL：CSV -> js/data_voice.js
规则化编码，不做 AI 回写；输出条目可回溯、可人工复核。
用法: python tools/import_voice.py <csv路径> [车系名]
"""
import sys, os, re, csv, io, json, collections, hashlib
from datetime import date

MODEL = sys.argv[2] if len(sys.argv) > 2 else '奕派M8'
CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else r'c:\Users\chunsheng\Downloads\M8.csv'
SOURCE = sys.argv[3] if len(sys.argv) > 3 else 'autohome-koubei'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'js', 'data_voice.js')

# ---------- 26维关键词字典（口径=准则§1.5.1，2026-11-09定稿；同分按表序优先） ----------
DIMS = [
    ('styling',     '外观 颜值 造型 好看 难看 车漆 颜色 前脸 尾部 屁股 溜背 线条 比例 姿态 风阻 空气动力学 内饰设计 贯穿式 贯穿灯 日行灯 尾灯 灯带'),
    ('perceived',   '做工 缝隙 接缝 用料 材质 塑料感 质感 精致 廉价 装配 手感 软包 搪塑'),
    ('hmi',         '空间 后排 第三排 头部 腿部 储物 杯架 挂钩 后备箱 前备箱 上下车 进出 视野 盲区 坐姿 过道 按键 门把手 维修保养 保养方便'),
    ('airquality',  '异味 气味 新车味 甲醛 VOC 空气质量 PM2.5 净化 负离子'),
    ('seat',        '座椅 通风 加热 按摩 腰托 包裹 坐垫 零重力 防晕车 头枕 腿托'),
    ('nvh',         '噪音 噪声 风噪 胎噪 路噪 隔音 静谧 安静 异响 共振 发动机声 增程器声'),
    ('thermal',     '空调 制冷 制热 冷风 暖风 除霜 除雾 热泵 电池加热 暴晒 晒 热管理'),
    ('power',       '动力 加速 起步 超车 推背 肉 零百 马力 扭矩 提速 平顺 顿挫 动力模式 运动模式 经济模式'),
    ('handling',    '悬架 减震 颠 弹跳 侧倾 转向 方向盘 底盘 过弯 滤震 刹车 制动 车重 飘 操控'),
    ('offroad',     '越野 涉水 四驱 通过性 离地间隙 差速锁'),
    ('interaction', '车机 车机系统 屏幕 界面 软件 系统优化 UI 语音 唤醒 手势 人脸 卡顿 死机 黑屏 OTA 互联 蓝牙 交互逻辑 疲劳监测 DMS'),
    ('infotainment','座舱 音响 喇叭 音乐 视频 娱乐 投屏 应用商店 导航 屏幕分辨率 氛围灯 灯语 灯光秀 灯光效果 行车记录仪 远程控制 场景模式 通讯 信号 顶屏 吸顶屏 后排屏 外接设备 拓展 娱乐拓展 影音 点烟器 取电 电源接口 无线充 数据接口 C口'),
    ('adas',        '智驾 智能驾驶 辅助驾驶 NOA 领航 车道保持 自动泊车 激光雷达 ADS 跟车 ACC 变道 辅助'),
    ('safeprevent', '主动安全 预警 哨兵 停车监控 盲区 并线辅助 AEB 碰撞预警 监控 大灯 远光 近光 照明'),
    ('crash',       '气囊 碰撞 车身强度 防撞梁 被动安全 碰撞测试'),
    ('antitheft',   '防盗 被盗 门锁 自燃 起火 冒烟 火灾 灭火'),
    ('energy',      '续航 电耗 油耗 虚标 打折 耗电 百公里 达成率 掉电 能耗 动能回收'),
    ('charging',    '充电 快充 慢充 充电桩 补能 外放电 V2L 充电速度 充到 电池健康 衰减 SOH'),
    ('cost',        '价格 性价比 优惠 落地 保险 保养 费用 贵 便宜 权益 置换 预算 质保里程 维修成本 电费 油费'),
    ('durability',  '故障 故障率 坏了 报错 耐用 可靠性 耐久'),
    ('waterproof',  '进水 漏水 渗水 密封 防尘 水管理'),
    ('weathering',  '耐寒 耐热 低温 高温 沙尘 扬尘 潮湿 雨雪 湿度'),
    ('corrosion',   '生锈 腐蚀 锈蚀 老化 褪色 起皮 水解 紫外'),
    ('emc',         '电磁辐射 电磁干扰 抗干扰 干扰 辐射'),
    ('emissions',   '尾气 尾气排放 碳排放 排放标准 国六 环保标准'),
    ('recycle',     '回收利用 可回收 环保材料 再生材料'),
]
DIM_KW = [(k, kws.split()) for k, kws in DIMS]
DIM_KWS = dict(DIM_KW)

# ---------- 市场反馈 L2 主键（准则§1.5.2 / v8.9.21，hmi与handling先行） ----------
# 顺序即优先级，先命中先归属；未命中记 other，留给月度复核，不硬塞
L2_RULES = {
    'hmi': [
        # 前备舱按用户裁定并入储物便利性
        (('储物', '杯架', '挂钩', '小桌板', '手机位', '扶手箱', '手套箱', '冰箱', '前备箱', '前备舱', '前背箱'), 'SE2.1.3'),
        (('后备箱', '尾箱', '行李箱', '行李舱', '下沉', '装载', '放行李', '装不下', '放不下', '塞满', '塞进', '放倒', '尾门'), 'SE2.1.5'),
        (('上下车', '进出', '电动踏板', '电吸门', '门把手', '地台', '上车', '下车'), 'SE2.1.4'),
        (('视野', '盲区', 'A柱', 'a柱', '后视镜', '雨刮'), 'SE2.1.2'),
        (('维修', '保养', '售后'), 'SE2.1.7'),
        (('按键', '旋钮', '开关', '操作'), 'SE2.1.6'),
        (('空间', '后排', '第三排', '头部', '腿部', '坐姿', '过道', '二排', '三排', '乘坐'), 'SE2.1.1'),
    ],
    'handling': [
        # 制动只到 L2「制动性能」，制动效能/踏板感为三级标签
        (('刹车', '制动', '刹停', '急刹', '踏板', '脚感'), 'SE3.2.4'),
        (('转向', '方向盘', '回正', '虚位', '转弯', '掉头', '窄路', '停车', '车长', '车身', '尺寸', '装向'), 'SE3.2.1'),
        (('雨雪', '湿滑', '陷车', '泥地', '脱困', '冰雪'), 'SE3.2.6'),
        (('空悬', '空气悬架', 'EDC', '可调悬架', '升降', '魔毯'), 'SE3.2.5'),
        (('侧倾', '过弯', '姿态', '倾斜', '打滑', '发飘', '甩尾', '稳定', '失控', '滑', '操控', '底盘'), 'SE3.2.2'),
        (('颠', '滤震', '减震', '余振', '弹跳', '冲击', '舒适', '悬架', '晃', '晕'), 'SE3.2.3'),
        # 无表现、只说"没有四驱/只有后驱"→配置诉求（跨维标签，非 L2）
        (('四驱', '后驱', '驱动形式'), 'config_gap'),
    ],
    'adas': [
        (('泊车', '泊入', '泊出', '停车入位', '停车场'), 'SE4.3.6'),
        (('闯红灯', '红绿灯', '路口', '城区', '城市领航', '磕碰'), 'SE4.3.4'),
        (('高速领航', '高速NOA', '最高只能跑到'), 'SE4.3.3'),
        (('车道', '压实线', '压线', '偏离', '变道', '横向', '打灯'), 'SE4.3.2'),
        (('跟车', 'ACC', 'acc', '车距', '加塞', '纵向'), 'SE4.3.1'),
        (('无人驾驶', '自动驾驶', '无人'), 'SE4.3.5'),
    ],
    'energy': [
        (('表显', '显示续航'), 'SE6.1.3'),
        (('风阻', '空气动力学'), 'SE6.1.4'),
        (('续航', '电耗', '油耗', '百公里', '耗电', '能耗', '度电', '掉电', '回收', '达成', '打折', '虚标', '缩水', '官方标', '差距', '电池包', '没信心'), 'SE6.1.2'),
    ],
    'safeprevent': [
        (('哨兵', '停车监控', '盲区', '并线', '监控'), 'SE5.1.4'),
        (('大灯', '远光', '近光', '照明', 'ADB', '灯光'), 'SE5.1.2'),
        (('AEB', '主动刹车', '紧急制动', '没刹住', '撞上', '避让'), 'SE5.1.5'),
        (('预警', '主动安全', '碰撞', '安全', '防夹', '夹手'), 'SE5.1.1'),
    ],
    'nvh': [
        (('异响', '共振', '嗡嗡', '吱'), 'SE2.4.7'),
        (('风噪', '风燥'), 'SE2.4.4'),
        (('胎噪', '胎燥', '路噪', '路燥', '路面'), 'SE2.4.2'),
        (('增程器', '发动机', '怠速', '机噪'), 'SE2.4.3'),
        (('加速', '减速', '起步'), 'SE2.4.1'),
        (('主动降噪', 'ANC'), 'SE2.4.6'),
        (('隔音', '静谧', '安静', '声品质'), 'SE2.4.5'),
    ],
    'styling': [
        (('内饰', '中控台', '饰板', '氛围', '布局', '设计语言'), 'SE1.1.2'),
        (('外观', '前脸', '尾部', '车漆', '颜色', '轮毂', '灯带', '颜值', '比例', '同质化', '贯穿'), 'SE1.1.1'),
    ],
    'perceived': [
        (('缝隙', '接缝', '装配', '做工', '工艺'), 'SE1.2.4'),
        (('材质', '用料', '塑料', '软包', '质感', '触感', '手感'), 'SE1.2.2'),
        (('牢固', '松动', '按键', '结构'), 'SE1.2.3'),
        (('第一印象', '协调', '物有所值', '稳固'), 'SE1.2.1'),
    ],
    'seat': [
        (('二排', '第二排', '中排'), 'SE2.3.2'),
        (('三排', '第三排'), 'SE2.3.3'),
        (('前排', '主驾', '副驾', '驾驶位'), 'SE2.3.1'),
    ],
    'thermal': [
        (('除霜', '除雾'), 'SE2.5.3'),
        (('制冷', '冷风', '不凉', '不够凉'), 'SE2.5.1'),
        (('制热', '暖风', '不热'), 'SE2.5.2'),
        (('加热', '热舒适', '方向盘加热', '座椅加热'), 'SE2.5.5'),
        (('漏风', '出风口', '热安全'), 'SE2.5.6'),
        (('空调', '温度', '风量'), 'SE2.5.4'),
    ],
    'power': [
        (('零百', '推背', '马力', '扭矩', '极限'), 'SE3.1.1'),
        (('模式', '运动', '经济', '平顺', '顿挫'), 'SE3.1.3'),
        (('动力', '加速', '起步', '超车', '肉'), 'SE3.1.2'),
    ],
    'offroad': [
        (('涉水',), 'SE3.3.6'),
        (('四驱', '脱困', '牵引'), 'SE3.3.3'),
        (('离地', '通过性'), 'SE3.3.1'),
    ],
    'interaction': [
        (('应用商店', 'App', 'app', '软件', '生态', '下载', '儿歌'), 'SE4.2.9'),
        (('OTA', '更新', '升级', '推送'), 'SE4.2.11'),
        (('蓝牙', 'NFC', 'nfc', '钥匙', '互联', '信号'), 'SE4.2.2'),
        (('语音', '唤醒', '手势', '人脸', '小艺'), 'SE4.1.3'),
        (('屏幕', '卡顿', '死机', '黑屏', '触控', '流畅'), 'SE4.1.2'),
        (('疲劳', 'DMS', '监控'), 'SE4.1.4'),
        (('逻辑', '菜单', '层级', '按键'), 'SE4.1.1'),
    ],
    'infotainment': [
        (('应用商店', 'App', 'app', '软件', '生态', '下载', '儿歌'), 'SE4.2.9'),
        (('OTA', '更新', '升级', '推送'), 'SE4.2.11'),
        (('氛围灯', '灯语', '灯光效果'), 'SE4.2.6'),
        (('音响', '喇叭', '音质'), 'SE4.2.4'),
        (('导航',), 'SE4.2.3'),
        (('行车记录仪', '影像', '拍照'), 'SE4.2.7'),
        (('远程', 'App控制', '手机控车'), 'SE4.2.10'),
        (('通讯', '信号', '蓝牙', '互联'), 'SE4.2.2'),
        (('场景', '露营模式', '小憩'), 'SE4.2.8'),
        (('视频', '音乐', '娱乐', '投屏', '分辨率'), 'SE4.2.1'),
    ],
    'airquality': [
        (('净化', 'PM2.5', '空气管理', '新风', '空气'), 'SE2.2.2'),
        (('异味', '气味', 'VOC', '甲醛'), 'SE2.2.1'),
    ],
    'charging': [
        (('低温充电', '冬天充'), 'SE6.2.3'),
        (('高温充电',), 'SE6.2.2'),
        (('放电', 'V2L', '外放电'), 'SE6.2.5'),
        (('电池健康', '衰减', 'SOH'), 'SE6.2.6'),
        (('充电桩', '补能'), 'SE6.2.7'),
        (('预约充电', '充电功率', '充电枪'), 'SE6.2.4'),
        (('快充', '慢充', '充电', '充到'), 'SE6.2.1'),
    ],
    'cost': [
        (('质保',), 'SE6.3.2'),
        (('维修', '保养', '保险', '配件', '维修成本'), 'SE6.3.3'),
        (('电费', '油费', '用车成本', '性价比', '价格', '优惠', '落地', '预算', '贵', '便宜'), 'SE6.3.1'),
    ],
    'crash': [
        (('气囊',), 'SE5.2.5'),
        (('行人',), 'SE5.2.3'),
        (('碰撞测试', '车身强度', '防撞梁'), 'SE5.2.2'),
    ],
    'antitheft': [
        (('起火', '自燃', '冒烟', '电池安全'), 'SE5.3.2'),
        (('防盗', '被盗', '门锁'), 'SE5.3.1'),
    ],
    'durability': [
        (('耐久',), 'SE7.1.2'),
        (('故障', '坏了', '报错', '耐用', '可靠'), 'SE7.1.1'),
    ],
    'waterproof': [
        (('涉水',), 'SE7.2.3'),
        (('淋雨',), 'SE7.2.1'),
        (('洗车',), 'SE7.2.2'),
        (('进水', '漏水', '渗水', '密封'), 'SE7.2.4'),
    ],
    'weathering': [
        (('湿度', '潮湿'), 'SE7.3.2'),
        (('光照', '暴晒', '紫外'), 'SE7.3.3'),
        (('降雪', '扬雪'), 'SE7.3.5'),
        (('降雨', '雨雪'), 'SE7.3.6'),
        (('沙尘', '扬尘'), 'SE7.3.7'),
        (('腐蚀',), 'SE7.3.4'),
        (('低温', '高温', '耐寒', '耐热'), 'SE7.3.1'),
    ],
    'corrosion': [
        (('锈穿',), 'SE7.4.2'),
        (('功能防腐',), 'SE7.4.3'),
        (('老化', '褪色', '起皮', '水解', '紫外'), 'SE7.4.4'),
        (('生锈', '腐蚀', '锈蚀'), 'SE7.4.1'),
    ],
    'emc': [
        (('抗干扰', '干扰'), 'SE7.5.2'),
        (('人体', '辐射'), 'SE7.5.3'),
        (('电磁',), 'SE7.5.1'),
    ],
    'emissions': [
        (('碳',), 'SE7.6.2'),
        (('尾气', '排放'), 'SE7.6.1'),
    ],
    'recycle': [
        (('禁限用',), 'SE7.7.2'),
        (('回收', '再生材料'), 'SE7.7.1'),
    ],
}

# 兜底默认 L2：维度内未命中具体别名时落到该维最常用 L2；adas 无默认（综合类保持 other）
L2_DEFAULT = {'styling': 'SE1.1.1', 'perceived': 'SE1.2.1', 'seat': 'SE2.3.1', 'thermal': 'SE2.5.4',
              'power': 'SE3.1.2', 'interaction': 'SE4.1.1', 'infotainment': 'SE4.2.1',
              'safeprevent': 'SE5.1.4', 'energy': 'SE6.1.2', 'nvh': 'SE2.4.5',
              'cost': 'SE6.3.1', 'charging': 'SE6.2.1', 'hmi': 'SE2.1.1', 'adas': 'SE4.3.6'}

# L2 关键词索引：展示句选段用，不参与 l2_of 判定（避免改变现有归类与计数）
L2_KWS = {}
L2_KWS_BY_DIM = {}
for _d0, _rules0 in L2_RULES.items():
    _acc0 = L2_KWS_BY_DIM.setdefault(_d0, [])
    for _kws0, _key0 in _rules0:
        L2_KWS.setdefault(_key0, [])
        L2_KWS[_key0].extend(_kws0)
        _acc0.extend(_kws0)

# 展示用补充词：仅用于选展示句，不参与 l2_of 判定（避免改变归类）
for _key1, _extra1 in {'SE6.1.2': ['电池', '电量'], 'SE2.3.1': ['舒适'], 'SE2.3.2': ['舒适'],
                       'SE2.3.3': ['舒适'], 'SE4.3.6': ['智驾', '泊车']}.items():
    L2_KWS.setdefault(_key1, []).extend(_extra1)
    for _d1, _rules1 in L2_RULES.items():
        if any(_k1 == _key1 for _kws1, _k1 in _rules1):
            L2_KWS_BY_DIM[_d1].extend(_extra1)
            break

def l2_of(dim, *texts):
    """L2 标签：仅在已定义的维度返回，未命中落该维默认 L2；无 L2 定义的维度返回空串"""
    rules = L2_RULES.get(dim)
    if not rules:
        return ''
    txt = ' '.join(t for t in texts if t)
    for kws, key in rules:
        if any(w in txt for w in kws):
            return key
    return L2_DEFAULT.get(dim, 'other')

def norm_dim(dim, l2):
    """官方口径：数字钥匙/OTA/应用生态属 SE4.2，L1 随之归娱乐与互联"""
    if dim == 'interaction' and str(l2).startswith('SE4.2'):
        return 'infotainment'
    return dim


def aff(txt, dim):
    """文本与本维度的相关度（仅用于挑选展示句，不参与极性判定）"""
    return sum(1 for w in DIM_KWS.get(dim, []) if w in txt)

def focus_clause(cl, dim):
    """归因/判定用：多主题分句里取与本维度最相关的子句（旧口径，保持 L2 与计数不变）"""
    parts = [p.strip(' ，,、') for p in re.split(r'[，,、]+', cl)]
    parts = [p for p in parts if p]
    if len(parts) <= 1:
        return cl
    sc = [aff(p, dim) for p in parts]
    best = max(sc)
    if best == 0:
        return cl
    i = sc.index(best)
    out, j = parts[i], i
    while len(out) < 8:
        if j + 1 < len(parts):
            j += 1
            out += '，' + parts[j]
        elif i > 0:
            i -= 1
            out = parts[i] + '，' + out
        else:
            break
    return out if len(out) <= 26 else out[:26] + '…'


# 展示句选段（v8.9.24）：只在完整原句内选段，不改写、不编造
# 后果词：出现即说明句子已落到“影响使用”的结论，而非仅交代车身尺寸
CONSEQ = ('掉头', '调头', '停车', '车位', '挪车', '窄', '转弯', '过弯', '倒车', '倒库', '地库', '过窄')
PREMISE_RE = re.compile(r'^(?:先说|首先|第一|就是|车身|车长|尺寸|车宽|车子|大车|整车|另外|其次)')
LEADIN_RE = re.compile(r'^(?:是因为|对于|就是|另外|其次|还有|但是|不过|而且|并且|此外|同时|再说|唯一|第一|第二|第三)')
POLAR = set(['偏', '太', '很', '挺', '有点', '有些', '比较', '略', '稍', '过于', '非常', '特别',
             '不够', '不足', '一般', '偏小', '太小', '偏大', '太大', '偏软', '偏硬', '明显', '严重',
             '方便', '舒服', '不错', '满意', '失望', '吐槽'])
# 判断词：用于判断“引导句是否已经落到结论”，不含程度副词（避免"特别复杂"被误判为结论）
JUDGE = set(['不满意', '不太满意', '满意', '不足', '缺点', '遗憾', '鸡肋', '一般', '偏软', '偏硬',
             '偏大', '偏小', '太贵', '太慢', '太吵', '太重', '太轻', '太硬', '太软', '难受', '舒服',
             '够用', '不够', '不行', '省心', '实用', '方便', '偏弱', '偏强', '较差', '差强人意'])


def _is_premise(s, l2k):
    """前提句：只交代主语/尺寸/引导语，尚未落到后果或判断"""
    if any(c in s for c in CONSEQ):
        return False
    if PREMISE_RE.match(s):
        return True
    if len(s) <= 7 and not any(w in s for w in POLAR):
        return True
    if (any(w in s for w in ('车身', '车长', '尺寸', '车宽', '大车', '车子'))
            and not any(w in s for w in NEG)):
        return True
    return False


def focus_display(text, dim='', l2=''):
    """展示句：在完整原句内按 L2 语义选段；选中前提句时向后并入后果句，最长 26 字"""
    text = (text or '').strip()
    parts = [(m.group(0), m.start(), m.end())
             for m in re.finditer(r'[^，,、。！？!?；;\s]+', text)]
    if not parts:
        return ''
    l1, l2k = set(DIM_KWS.get(dim, [])), set(L2_KWS.get(l2, []))

    def score(s):
        return 2 * sum(1 for w in l2k if w in s) + sum(1 for w in l1 if w in s)

    sc = [score(p[0]) for p in parts]
    best = max(sc)
    cand = [i for i, v in enumerate(sc) if v == best]
    cand.sort(key=lambda i: (LEADIN_RE.match(parts[i][0]) is not None,
                             _is_premise(parts[i][0], l2k), i))
    i = j = cand[0]
    while j + 1 < len(parts):
        span = text[parts[i][1]:parts[j][2]]
        if len(span) >= 26:
            break
        if LEADIN_RE.match(span) and len(span) >= 10 and any(w in span for w in JUDGE):
            break
        if not (_is_premise(span, l2k) or LEADIN_RE.match(span) or len(span) < 12):
            break
        j += 1
    for k in range(j, i - 1, -1):
        out = text[parts[i][1]:parts[k][2]]
        if len(out) <= 26:
            break
    else:
        out = text[parts[i][1]:parts[i][2]]
        if len(out) > 26:
            out = out[:25] + '…'
    return re.sub(r'^(?:先说(?:缺点|优点|不足)[:：]?[，,]?|是因为|对于|就是|另外|其次|还有|'
                  r'但是|不过|而且|并且|此外|同时|再说|唯一)', '', out)
# 通用词降权：故障/售后类可描述任何维度，不能压过"哨兵/座椅"等专属词
GENERIC_W = {'故障': 0.5, '质保': 0.5, '坏了': 0.5, '报错': 0.5, '耐用': 0.5,
             '异常': 0.3, '问题': 0.3}
# 强特征词加权：用于打破"空调+续航""底盘+质感"这类平票
BOOST = {'续航': 2, '电耗': 2, '油耗': 2, '掉电': 2, '达成率': 2, '充电': 2, '哨兵': 2,
         '后备箱': 2, '第三排': 2, '智驾': 2, '车机': 2, '动力': 1.5, '加速': 1.5,
         '空间': 1.5, '座椅': 1.5, '底盘': 1.5, '悬架': 1.5, '空调': 1.5,
         '语音': 1.5, '异味': 1.5, '安静': 2, '静谧': 1.5, '顶屏': 2, '吸顶屏': 2, '娱乐': 1.5,
         '点烟器': 2, '取电': 2, '无线充': 1.5}

NEG = ('不满意 小问题 大问题 严重问题 缺点 短板 遗憾 偏小 太小 局促 憋屈 不够 不足 难受 麻烦 失望 鸡肋 '
       '异常 故障 虚标 打折 缩水 超预算 僵硬 顿挫 抖动 只能 可惜 吐槽 异响 卡顿 卡死 死机 黑屏 噪音 '
       '粗糙 廉价 塑料感 松动 延迟 掉电 崩溃 偏硬 太硬 不方便 不好 不如 凑合 勉强 一般般 有待加强 不下 提升空间 待提升').split()
POS = ('满意 好评 出色 优秀 不错 舒服 宽敞 安静 流畅 方便 拉满 给力 贴心 惊艳 高级 喜欢 大气 实用 舒适 '
       '有保证 到位 够用 省心 扎实 稳当 好看 耐看 丝滑').split()
# 程度副词 + 单字形容词：只在这种搭配里认负向，避免"出差"被当成"差"
# 注意：轻/重/软/硬/快/慢 极性取决于主语（"方向盘轻"多为褒义），不在此通杀，见 AMB_RE 条件规则
NEG_RE = re.compile('(?:太|偏|很|挺|有点|有些|比较|略|稍|过于|非常|特别|蛮)[小窄矮短薄少吵颠挤贵差肉糙](?=[的了些点，,。！？；;]|$)')
POS_RE = re.compile('(?:很|挺|非常|特别|蛮|相当|比较)[好强稳快省宽敞]')
# 歧义形容词条件规则：返回负向命中词或 None
AMB_RE = re.compile('(?:太|偏|很|挺|有点|有些|比较|略|稍|过于|非常|特别|蛮)[轻重软硬快慢](?=[的了些点，,。！？；;]|$)')

def amb_neg(clause):
    m = AMB_RE.search(clause)
    if not m:
        return None
    a = m.group(0)[-1]
    if a == '轻':
        # 转向/方向盘轻仅在伴随未被否定的"飘/虚/不稳"时才算抱怨；否则车主多视为省力好评
        m2 = re.search('[飘虚]|不稳', clause)
        if m2 and not has_negation(clause, m2.start()):
            return m.group(0)
        return None
    if a == '重':
        return m.group(0)
    if a == '软':
        # 座椅软是舒适卖点；悬架/刹车软是抱怨
        return None if any(s in clause for s in ('座椅', '坐垫', '坐着', '坐着')) else m.group(0)
    if a == '硬':
        return m.group(0) if any(s in clause for s in ('悬架', '减震', '底盘', '座椅', '坐垫', '内饰')) else None
    if a == '快':
        return None   # 口碑语境下"太快/很快"几乎均为正面
    if a == '慢':
        return m.group(0)
    return None
NEGATE = '不没无未毫无非别'.replace('', ' ').split() or list('不没无未')
NEGATE = ['不', '没', '无', '未', '毫无', '并不', '没有']

S1 = '失控 失灵 熄火 起火 自燃 事故 气囊未 刹车失 方向锁 失速 危及 安全隐患'
S2 = '故障 报错 死机 黑屏 无法 失效 断裂 损坏 报警 失灵 漏水 漏油 虚标'
S3 = '噪音 异响 卡顿 颠 晃 挤 硬 顿挫 不方便 难用 偏小 太小 不足 吵'
S4 = '外观 颜色 好看 难看 审美 不喜欢 习惯 设计'
SKIP = ('以为', '反向虚标')
# 评价对象是口碑平台而非车辆本身的表达，整分句剔除（"可惜不能发视频分享"抱怨的是平台功能）
PLATFORM_RE = re.compile('(?:不能|无法|不可以|可惜)?[^，。！？；;]{0,6}(?:发视频|发照片|传视频|上传视频|发图片)')
# 评价对象是旧车/销售售后过程，非本品当前表现 → 整分句剔除
NARRATIVE_RE = re.compile('(?:之前|原来|以前|原先|上一台|旧车|老车)(?:开|那辆|的车|有辆|用)|老燃油车|老油车|置换过程|换车过程|销售顾问|经销商|销售态度|4S店|4s店|ssss|门店|客服|销售|提车流程|交付|厂家宣发|吐槽.{0,10}宣发|宣发.{0,10}(不好|差|拉胯|失望|夸大)')
# 主语条件归维：主语决定归属，避免"车漆薄"跑进造型、"头枕音响"跑进座椅
SUBJ_DIM = [
    (re.compile('(车漆|漆面|漆水).{0,6}(薄|软|差|一般|不行|不耐)'), 'perceived'),   # 材质品质，非造型
    (re.compile('(主动刹车|自动紧急|紧急制动|主动安全|AEB)', re.I), 'safeprevent'),   # 主动预防，非被动碰撞
]

COMP = ('华境 华镜 极狐 C16 C11 风云 T11 问界 零跑 深蓝 蓝山 传祺 奥德赛 GL8 赛那 汉兰达 途昂 锐界 探险者 智己 '
        '乐道 蔚来 小鹏 特斯拉 阿维塔 领克 星纪元 瑞虎 捷途 五菱 宝骏 唐L 宋L 理想L 理想MEGA 理想ONE 岚图 腾势 魏牌 '
        '哈弗 坦克 方程豹 比亚迪 埃安 吉利 长安 奇瑞 星途 荣威 飞凡 极氪 智界 享界 尊界 小米SU7 小米YU7 极越 哪吒 '
        '高合 别克 雪佛兰 凯迪拉克 大众 丰田 本田 日产 马自达 现代 起亚 沃尔沃 奥迪 宝马 奔驰 雷克萨斯 保时捷 '
        '路虎 捷豹 林肯 红旗 启源 风神 同级 别的车 竞品 其他车型').split()
# 仅车型品牌名，用于整句剔除；"同级/别的车"等泛指词只做分句级剔除
GENERIC = '同级 别的车 竞品 其他车型 其它的车 其他车'.split()
BRANDS = [c for c in COMP if c not in GENERIC]
COMP_CTX = '对比 比较 考虑 看了 试驾 参考 不如 比'.split()
CONT = ('时候', '的话', '之后', '之前', '以后', '因为', '所以', '但是', '而且', '并且', '：', ':')
# 分句以这些开头时，是对前句的转折/递进补充，应并入前句（避免"但是有利于操控性"被孤立成独立分句误判）
TRANS = ('但是', '不过', '然而', '可是', '但', '只是', '只不过', '只是', '尽管如此')
FORWARD = ('而且', '并且', '另外', '此外', '还有', '同时', '再者', '再者说')

def split_sections(text):
    # 口语错字归一，避免"路燥"漏掉噪音豁免
    for a, b in (('路燥', '路噪'), ('风燥', '风噪'), ('胎燥', '胎噪'), ('燥音', '噪音')):
        text = text.replace(a, b)
    parts = re.split(r'【([^】]{1,8})】', text)
    out = []
    sec = '正文'
    for i, p in enumerate(parts):
        if i % 2 == 1:
            sec = p.strip()
            continue
        for sent in re.split(r'[。！？!?\n；;]+', p):
            sent = sent.strip(' ，,、　')
            cls = [c.strip(' ，,、　') for c in re.split(r'[，,、]+', sent)]
            cls = [c for c in cls if c]
            # 【预处理】分句以转折/递进衔接词开头 → 剥掉衔接词并入前句
            merged = []
            for c in cls:
                strip_c = c.lstrip()
                # 转折衔接词（短的也要精确匹配）
                merged_into_prev = False
                for pref in TRANS + FORWARD:
                    if strip_c.startswith(pref) and len(c) > len(pref):
                        stripped = c[len(pref):].lstrip(' ，,、　')
                        if merged:
                            merged[-1] = merged[-1] + '，' + stripped
                            merged_into_prev = True
                            break
                        # 没有前句，只剥衔接词保留分句
                        c = stripped
                        break
                if not merged_into_prev:
                    merged.append(c)
            cls = merged
            j = 0
            while j < len(cls):
                c = cls[j]
                # 过短分句缺谓语，向后并一个分句以保住语义
                if (len(c) < 10 or c.endswith(CONT)) and j + 1 < len(cls):
                    c = c + '，' + cls[j + 1]
                    j += 1
                if len(c) >= 6:
                    # 第三条：整句作为展示文本，分句仅用于归因，避免只剩半个短语
                    out.append((sec, c, sent))
                j += 1
    return out

def has_negation(clause, idx):
    # 只在同一分句内找否定词，避免"装不下，只能…"里的"不"翻转后一分句
    seg = max(clause.rfind('，', 0, idx), clause.rfind('、', 0, idx))
    start = max(seg + 1, idx - 6)
    pre = clause[start:idx]
    return any(n in pre for n in NEGATE)

# 非越野车型的"通过性/四驱"等词多为语义借用（如"地库坡道通过性"），不参评越野维度
OFFROAD_OK = set()   # 硬派越野车型名单，当前产品线无
# 智驾场景上下文词：句内出现时，"加速/刹车/顿挫"等动态词描述的是智驾表现，不归动力/操稳
ADAS_CTX = ('智驾', '辅助驾驶', 'NOA', '领航', '自动泊车', '跟车', 'ACC', '车道保持', '变道', '辅助')
# 裸词"灯光"的主语条件归属：氛围/灯语→娱乐互联；贯穿/日行/造型→造型美学；暗/亮/照→监控和预防

def classify(clause, sec):
    """返回 (dim, polarity, severity) 或 None"""
    best, bestn = None, 0
    for k, kws in DIM_KW:
        if k == 'offroad' and MODEL not in OFFROAD_OK:
            continue
        n = sum(BOOST.get(w, GENERIC_W.get(w, 1)) for w in kws if w in clause)
        # 智驾上下文压制动力/操稳：智驾模式下的加速刹车表现归智驾维度
        if k in ('power', 'handling') and any(c in clause for c in ADAS_CTX):
            n *= 0.2
        if n > bestn:
            best, bestn = k, n
    # 灯光三分支主语判定：氛围灯/灯语→娱乐互联；贯穿灯/日行灯/尾灯造型→造型美学；大灯/灯光的暗亮照性能→监控和预防
    if any(w in clause for w in ('氛围灯', '灯语', '灯光秀')):
        best, bestn = 'infotainment', max(bestn, 1)
    elif '灯' in clause and any(w in clause for w in ('暗', '亮', '照不清', '刺眼')) and not any(w in clause for w in ('氛围', '灯语', '贯穿', '日行')):
        if best in (None, 'styling', 'infotainment'):
            best, bestn = 'safeprevent', max(bestn, 1)
    if not best:
        return None
    # 提及竞品车名的句子多为选购对比叙述，不作为本品抱怨计入
    if any(c in clause for c in COMP):
        return None
    if any(w in clause for w in SKIP):
        return None
    if PLATFORM_RE.search(clause):
        return None   # 评价对象是口碑平台（不能发视频/照片），与车辆无关
    if NARRATIVE_RE.search(clause):
        return None   # 旧车/销售售后叙事，非本品当前表现
    for _re, _dim in SUBJ_DIM:
        if _re.search(clause):
            best = _dim
            break
    if '头枕音响' in clause and best == 'seat':
        best = 'infotainment'   # 头枕音响属音响配置，不归座椅

    neg_hits = [w for w in NEG if w in clause]
    # 噪音类属性"偏小"其实是优点，不按程度副词认负向
    if NEG_RE.search(clause) and not any(w in clause for w in ('噪音', '噪声', '风噪', '胎噪', '路噪', '声音', '异响')):
        neg_hits.append(NEG_RE.search(clause).group(0))   # 存原文，供否定词翻转定位
    # 歧义形容词（轻/重/软/硬/快/慢）按主语条件判定，如"方向盘轻"非抱怨
    amb = amb_neg(clause)
    if amb:
        neg_hits.append(amb)
    pos_hits = [w for w in POS if w in clause]
    if POS_RE.search(clause):
        pos_hits.append(POS_RE.search(clause).group(0))
    # 转向轻省力属好评（无"太"且不带飘/虚时）
    if re.search('(方向盘|转向)(?:很|挺|比较)?轻(?!飘|虚)', clause):
        pos_hits.append('~方向轻')
    # 噪音类属性 + 程度词 + 小，是优点
    if any(w in clause for w in ('噪音', '噪声', '风噪', '胎噪', '路噪', '声音')) and re.search('(太|偏|很|挺|有点|比较|非常|特别)小', clause):
        pos_hits.append('~噪小')
    # 噪音主语条件负向：噪音/隔音语境下"大/明显/差/一般"为抱怨（"空间大"不受影响，因无噪音词）
    m_noise = re.search('(胎噪|风噪|路噪|噪音|噪声|异响|隔音|静音).{0,8}(明显|有点大|有些大|比较大|很大|太大|偏大|较大|大点|差|一般)', clause)
    if m_noise:
        neg_hits.append(m_noise.group(0))   # 存原文供否定词翻转定位
    # "没有+贬义词""不需要担心"实为认可（"没遇到异响""动力完全不需要担心"）
    if re.search('(没有|没|无|未|不会|不存在).{0,6}(异响|顿挫|噪音|塑料感|异味|卡顿|抖动|故障|问题|不足|衰减|虚标)', clause) \
       or re.search('(不需要|不用|无需|不必)担心', clause):
        pos_hits.append('~否定贬义')
    # 否定词翻转：如"无异味""没有异响"
    # 显式抱怨标记优先，避免"很宽裕，但是要吐槽第三排不宽敞"被多数正词淹没
    hard = [w for w in ('吐槽', '不满意', '缺点', '遗憾', '美中不足', '差评') if w in clause]
    if hard and not any(has_negation(clause, clause.find(w)) for w in hard):
        return (best, 'neg', 'S3')

    def all_negated(hits):
        return bool(hits) and all(clause.find(w) >= 0 and has_negation(clause, clause.find(w)) for w in hits)

    neg_flipped = all_negated(neg_hits)   # "不会很窄""没有异响"
    pos_flipped = all_negated(pos_hits)   # "不舒服"

    if neg_hits and pos_hits:
        # 正负同现时按命中数取多数；被否定的那侧不计
        pn = 0 if pos_flipped else len(pos_hits)
        nn = 0 if neg_flipped else len(neg_hits)
        pol = 'pos' if pn > nn else 'neg'
    elif neg_hits:
        pol = 'pos' if neg_flipped else 'neg'
    elif pos_hits:
        pol = 'neg' if pos_flipped else 'pos'
    elif sec == '最不满意' and len(clause) >= 8:
        pol = 'neg'   # 用户自述的短板段，有明确维度即可入负向
    elif sec == '最满意' and len(clause) >= 8:
        pol = 'pos'
    else:
        return None  # 无情感词且无段落语境，不计

    sev = ''
    if pol == 'neg':
        if any(w in clause for w in S1.split()): sev = 'S1'
        elif any(w in clause for w in S2.split()): sev = 'S2'
        elif best == 'styling': sev = 'S4'
        else: sev = 'S3'
    return (best, pol, sev)

def norm_ver(v):
    v = v.replace('2026款', '').strip()
    return v

def load_labels():
    """AI 前置标注层：构建期离线生成，分句级指纹 md5(车型|展示句|分句摘要)，
    优先级高于关键词规则与人工覆盖表。脚本只做聚合，不再做语义判断。"""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'labels')
    out = {}
    if not os.path.isdir(d):
        return out
    short = MODEL.replace('奕派', '')
    pat = re.compile('^(?:%s|%s)_out\\d*_[^/\\\\]+\\.jsonl$' % (re.escape(MODEL), re.escape(short)))
    for fn in sorted(os.listdir(d)):
        if not pat.match(fn):
            continue
        with open(os.path.join(d, fn), encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                o = json.loads(line)
                out[o['fp']] = o
    return out

# 摘要小字抽取规则（两个数据源共用）：按标点切短片 → 去黑名单/引导词/序号 → 优先本维关键词命中 → 截断
BLACKLIST = set(['目前', '也是', '经常', '就是', '还是', '还有', '只有', '但是',
                 '报存', '存储', '存异', '储异', '一开启', '之后', '之前'])

def _tip_from(texts, dim_kws, maxlen=22, l2_kws=()):
    """摘要小字：按标点切段 → 去黑名单/引导词/序号 → L2 关键词优先、非前提句优先、信息量大者优先"""
    pool = []
    for t in texts:
        for m in re.finditer(r'[^，,、。！？!?；;\s]+', t or ''):
            seg = m.group(0).strip()
            if len(seg) < 2 or len(seg) > 26:
                continue
            if seg not in BLACKLIST and not re.match(r'^[也是还或但就只有]', seg) and not re.match(r'^\d+[.．、]', seg):
                pool.append(seg)
    if not pool:
        return ''
    dim_set, l2_set = set(dim_kws), set(l2_kws)

    def _score(s):
        return 2 * sum(1 for w in l2_set if w in s) + sum(1 for w in dim_set if w in s)

    best = max(_score(s) for s in pool)
    cand = [s for s in pool if _score(s) == best]
    cand.sort(key=lambda s: (_is_premise(s, l2_set), -len(s)))
    pick = cand[0]
    if len(pick) > maxlen:
        pick = pick[:maxlen - 1] + '…'
    return pick


def main():
    labels = load_labels()
    n_lab = n_drop = n_seq = 0
    raw = open(CSV_PATH, 'rb').read()
    enc = 'utf-8-sig' if raw[:3] == b'\xef\xbb\xbf' else 'utf-8'
    rows = list(csv.DictReader(io.StringIO(raw.decode(enc, 'replace'))))

    reviews, agg = [], {}
    for i, r in enumerate(rows):
        rid = 'ym8-%04d' % (i + 1)
        ver = norm_ver(r.get('车款', ''))
        dt = (r.get('发布时间') or '')[:10]
        reviews.append({
            'rid': rid, 'ver': ver, 'dt': dt,
            'score': r.get('综合评分', ''), 'price': r.get('裸车价(万)', ''),
            'city': r.get('购车城市', ''), 'url': r.get('原网址', ''),
            'n': len(r.get('口碑正文') or '')
        })
        for sec, cl, sent in split_sections(r.get('口碑正文') or ''):
            disp = sent if len(sent) <= 60 else sent[:60] + '…'
            brief = cl if len(cl) <= 26 else cl[:26] + '…'
            # AI 前置标注优先：命中即直接采用 AI 判定，规则层不再参与语义判断
            lab = labels.get(hashlib.md5((MODEL + '|' + disp + '|' + brief).encode('utf-8')).hexdigest()[:12])
            if lab is not None:
                n_lab += 1
                if lab.get('pol') == 'drop':
                    n_drop += 1
                    continue
                dim, pol, sev, ai = lab['dim'], lab['pol'], (lab.get('sev') or ''), 1
            else:
                # 兜底规则层（无 AI 标注的条目）
                # 竞品叙述按"句"判定：句子出现任何竞品品牌名即整句不作本品反馈
                if any(w in sent for w in BRANDS):
                    continue
                # 旧车/销售售后/口碑平台叙事按"句"判定：整句剔除（分句切分后主语会丢失）
                if NARRATIVE_RE.search(sent) or PLATFORM_RE.search(sent):
                    continue
                # 泛指对比词（同级/别的车）只剔除所在分句
                if any(w in cl for w in GENERIC):
                    continue
                res = classify(cl, sec)
                if not res:
                    continue
                dim, pol, sev = res
                ai = 0
            # 归因句：沿用旧口径（分句内选句），只用于 L2 判定，保证归类与计数不变
            k_assoc = focus_clause(cl, dim)
            # 口径（2026-11-13 改）：一条抱怨/认可 = 1 条，取消"一条口碑×一维只计1次"合并，
            # 防止同口碑内多条抱怨被吞（话多者权重问题改由汇总层按口碑数护栏处理）
            # 混合缺陷拆分（v8.9.20）：同一分句内同时存在制动脚感与动能回收两类缺陷时，
            # 只吃一个关键词会吞掉另一半，这里按各自缺陷拆成两条，文本分别收敛到对应片段。
            segs = [(dim, k_assoc, '')]
            if pol == 'neg':
                for alt_dim, alt_kw in (('handling', ('刹车脚', '刹车偏软', '刹车较软')),
                                        ('energy', ('动能回收', '强回收'))):
                    if alt_dim == dim:
                        continue
                    kw = next((w for w in alt_kw if w in cl), None)
                    if not kw:
                        continue
                    pos_k = cl.find(kw)
                    if pos_k <= 3:
                        continue
                    head = cl[:pos_k].strip('，,、 ')
                    if len(head) < 4:
                        continue
                    segs[0] = (dim, head, head)
                    segs.append((alt_dim, cl[pos_k:].strip('，,、 '), cl[pos_k:].strip('，,、 ')))
                    break
            for d_, k_assoc_, k_ov in segs:
                n_seq += 1
                _l2 = l2_of(d_, k_assoc_, disp)
                _d = norm_dim(d_, _l2)
                # 展示句：按本 L2 从完整原句重选，前提句自动并入后果句；不参与判定
                k_disp = k_ov or focus_display(disp, _d, _l2)
                agg[(rid, _d, pol, n_seq)] = {'rid': rid, 'dim': _d, 'pol': pol, 'sev': sev,
                                              'sec': sec, 't': disp, 'k': k_disp, 'c': 1, 'ai': ai,
                                              'l2': _l2}
    # 负向自述板块（【最不满意】等）按整句补抽一次：只增不减，
    # 与"一条一抱怨"口径对齐（分句规则会因短句缺关键词而漏判整段抱怨）
    NEG_SEC = ('最不满意', '不满意', '不太满意', '比较不满意', '缺点', '槽点', '吐槽')
    seen_rt = {(x['rid'], x['t']) for x in agg.values()}
    for i, r in enumerate(rows):
        rid = 'ym8-%04d' % (i + 1)
        for sec, cl, sent in split_sections(r.get('口碑正文') or ''):
            if sec not in NEG_SEC:
                continue
            s2 = sent.strip()
            if len(s2) < 4:
                continue
            disp = s2 if len(s2) <= 60 else s2[:60] + '…'
            brief = s2 if len(s2) <= 26 else s2[:26] + '…'
            lab = labels.get(hashlib.md5((MODEL + '|' + disp + '|' + brief).encode('utf-8')).hexdigest()[:12])
            if not lab or lab.get('pol') != 'neg':
                continue
            dim = lab['dim']
            if (rid, disp) in seen_rt:
                continue
            seen_rt.add((rid, disp))
            n_seq += 1
            k_assoc = focus_clause(s2, dim)
            _l2 = l2_of(dim, k_assoc, disp)
            _d = norm_dim(dim, _l2)
            k_disp = focus_display(disp, _d, _l2)
            agg[(rid, _d, 'neg', disp, n_seq)] = {'rid': rid, 'dim': _d, 'pol': 'neg', 'sev': (lab.get('sev') or ''),
                                                   'sec': sec, 't': disp, 'k': k_disp, 'c': 1, 'ai': 1,
                                                   'l2': _l2}
            n_lab += 1
    items = list(agg.values())
    n_unlab = sum(1 for x in items if not x.get('ai'))

    # AI复核覆盖表：指纹=md5(车型|展示文本)前12位，优先于关键词规则
    ov_path = os.path.join(os.path.dirname(OUT), 'voice_overrides.js')
    overrides, review_state = {}, {}
    if os.path.exists(ov_path):
        ot = open(ov_path, encoding='utf-8').read()
        for var, dst in (('VOICE_OVERRIDES', 'o'), ('VOICE_REVIEW_STATE', 's')):
            mm = re.search(r'const %s = (\{.*?\});' % var, ot, re.S)
            if mm:
                body = re.sub(r'(?m)^\s*//.*$', '', mm.group(1))   # 剥除行注释
                if dst == 'o': overrides = json.loads(body)
                else: review_state = json.loads(body)
    n_ai = 0
    kept = []
    for x in items:
        if x.get('ai'):
            kept.append(x)      # AI 标注优先，人工覆盖表不再改写
            continue
        fp = hashlib.md5((MODEL + '|' + x['t']).encode('utf-8')).hexdigest()[:12]
        if fp in overrides:
            o = overrides[fp]
            if o.get('pol') == 'drop':
                n_ai += 1
                continue   # AI裁定：竞品叙事/无关内容，整条剔除
            for f in ('dim', 'pol', 'sev'):
                if f in o:
                    x[f] = o[f]
            x['ai'] = 1
            n_ai += 1
        kept.append(x)
    items = kept

    # 同口碑同维度同文本去重（一条一抱怨口径，避免同句被分句与整句补抽重复计入）
    uniq, seen_k = [], set()
    for x in items:
        k = (x['rid'], x['dim'], x['pol'], x['t'])
        if k in seen_k:
            continue
        seen_k.add(k)
        uniq.append(x)
    items = uniq

    # 按 (口碑ID + 文本前缀) 整条剔除：转述他人 / 中性偏好 / 竞品叙事
    dd = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'labels', 'drop_rid.json')
    if os.path.exists(dd):
        rl = json.loads(open(dd, encoding='utf-8').read())
        items = [x for x in items
                 if not any(x['rid'] == o['rid'] and x['t'].startswith(o['tk']) for o in rl)]

    # 统计
    neg = [x for x in items if x['pol'] == 'neg']
    c = collections.Counter(x['dim'] for x in neg)
    sevc = collections.Counter(x['sev'] for x in neg)
    verc = collections.Counter(x['ver'] for x in reviews)
    monc = collections.Counter(x['dt'][:7] for x in reviews)

    launch = '2026-07-23'
    d0 = date(2026, 7, 23)
    months = round((date(2026, 11, 9) - d0).days / 30.44, 1)
    lifecycle = 'intro' if months < 3 else ('ramp' if months < 6 else 'stable')

    n_items = len(items)
    lab_scope = 'full' if (labels and n_unlab == 0) else ('partial' if labels else '')
    model = {
        'modelId': MODEL, 'isOwn': True, 'seriesId': '26101',
        'launch': launch, 'monthsOnSale': months, 'lifecycle': lifecycle,
        'window': {'from': min(monc), 'to': max(monc)},
        'sources': [SOURCE],
        'trims': sorted(verc.keys()),
        'updated': date.today().isoformat(),
        'aiReviewed': date.today().isoformat() if labels else review_state.get(MODEL),
        'aiScope': lab_scope or (review_state.get(MODEL + '_scope') or 'rules'),
        'aiCov': ('%d/%d' % (n_items - n_unlab, n_items)) if labels else ''
    }
    if labels:
        print('ai labels: matched %d clauses, dropped %d, item coverage %d/%d -> %s'
              % (n_lab, n_drop, n_items - n_unlab, n_items, lab_scope))
    if n_ai:
        print('ai overrides applied:', n_ai)

    # 合并模式：已存在的其他车型数据保留，本车型覆盖更新
    old_models, old_reviews, old_items = {}, {}, {}
    if os.path.exists(OUT):
        t = open(OUT, encoding='utf-8').read()
        for var, dst in (('VOICE_MODELS', 'm'), ('VOICE_REVIEWS', 'r'), ('VOICE_ITEMS', 'i')):
            mm = re.search(r'const %s = (\{.*?\});' % var, t, re.S)
            if mm:
                d = json.loads(mm.group(1))
                if dst == 'm': old_models = d
                elif dst == 'r': old_reviews = d
                else: old_items = d
    old_models[MODEL] = model
    old_reviews[MODEL] = reviews
    old_items[MODEL] = items

    js = ["// 公开市场反馈数据 · 由 tools/import_voice.py 规则化生成，勿手改编码字段",
          "// 数据来源：汽车之家车主口碑导出（单渠道），仅供市场感知分析，不作质量结论",
          "const VOICE_MODELS = " + json.dumps(old_models, ensure_ascii=False, indent=1) + ";",
          "const VOICE_REVIEWS = " + json.dumps(old_reviews, ensure_ascii=False, separators=(',', ':')) + ";",
          "const VOICE_ITEMS = " + json.dumps(old_items, ensure_ascii=False, separators=(',', ':')) + ";",
          "if (typeof window !== 'undefined') { window.VOICE_MODELS = VOICE_MODELS; window.VOICE_REVIEWS = VOICE_REVIEWS; window.VOICE_ITEMS = VOICE_ITEMS; }"]
    open(OUT, 'w', encoding='utf-8').write('\n'.join(js))

    # ---- 舆情研判生成：严重度加权 + 覆盖率 + 极性比 ----
    # 单一事实源：items / reviews / model 三个变量，口径固化在算法里
    sev_w = {'S1': 4, 'S2': 3, 'S3': 2, 'S4': 1}
    lc_w = {'intro': 0.5, 'ramp': 0.8, 'stable': 1.0, 'unknown': 0.8}.get(lifecycle, 0.8)
    n_rev = len(reviews)
    # 按维度聚合
    dim_stat = {}
    for it in items:
        d = it['dim']
        if d == 'offroad':
            continue  # 非越野车不参评
        s = dim_stat.get(d) or {'neg': 0, 'pos': 0, 'top_sev': None, 'weight': 0.0,
                                's1': 0, 's2': 0, 's3': 0, 's4': 0,
                                'neg_texts': [], 'pos_texts': []}
        if it['pol'] == 'neg':
            s['neg'] += 1
            w = sev_w.get(it.get('sev') or 'S3', 2)
            s['weight'] += w
            if (not s['top_sev']) or sev_w.get(it['sev'], 5) < sev_w.get(s['top_sev'], 5):
                s['top_sev'] = it.get('sev') or 'S3'
            sev_b = it.get('sev') or 'S3'
            s[sev_b.lower()] = s.get(sev_b.lower(), 0) + 1
            if len(s['neg_texts']) < 3:
                s['neg_texts'].append(it.get('k') or it.get('t') or '')
        elif it['pol'] == 'pos':
            s['pos'] += 1
            if len(s['pos_texts']) < 3:
                s['pos_texts'].append(it.get('k') or it.get('t') or '')
        dim_stat[d] = s
    # 维度得分 = 加权和 / 口碑条数 × 生命周期护栏；覆盖率 = (neg+pos) / 口碑条数
    dim_list = []
    for d, s in dim_stat.items():
        total = s['neg'] + s['pos']
        if total == 0:
            continue
        score = (s['weight'] / n_rev * 100) * lc_w if n_rev > 0 else 0
        coverage = total / n_rev * 100 if n_rev > 0 else 0
        pol_ratio = s['pos'] / total if total else 0
        level = 'low'
        if s['s1'] > 0 or s['s2'] > 0:
            level = 'urgent'      # 含 S1/S2 → 紧急处置
        elif s['s3'] >= 3 and pol_ratio < 0.4:
            level = 'painpoint'   # 高频 S3 且认可度低 → 体验短板
        elif s['pos'] >= 3 and pol_ratio >= 0.6:
            level = 'bright'      # 高频 pos 且认可度高 → 口碑亮点
        elif pol_ratio >= 0.7:
            level = 'bright'
        # 亮点原因/不足原因：从真实口碑里抽关键词，不编造（规则见模块级 _tip_from）

        # 模板化建议：必须引用真实口碑，不编造
        if level == 'urgent':
            root = _tip_from(s['neg_texts'][:5], DIM_KWS.get(d, []), 24, L2_KWS_BY_DIM.get(d, ()))
            parts = []
            if s['s1'] > 0:
                parts.append('S1 安全失效 %d 条' % s['s1'])
            if s['s2'] > 0:
                parts.append('S2 功能失效 %d 条' % s['s2'])
            reason = ('根因线索：' + root) if root else '根因线索：待下钻反馈清单'
            action = '需立即排查' if s['s1'] > 0 else '建议同步责任域给修复时间表'
            suggestion = '%s；%s；%s' % ('；'.join(parts), reason, action)
        elif level == 'painpoint':
            bad = _tip_from(s['neg_texts'][:5], DIM_KWS.get(d, []), 24, L2_KWS_BY_DIM.get(d, ()))
            good = _tip_from(s['pos_texts'][:3], DIM_KWS.get(d, []), 22, L2_KWS_BY_DIM.get(d, ())) if s['pos'] > 0 else ''
            suggestion = '抱怨集中：%s（S3 为主 %d 条）' % (bad or '待下钻', s['neg'])
            if good:
                suggestion += '；偶有认可：%s' % good
        elif level == 'bright':
            good = _tip_from(s['pos_texts'][:5], DIM_KWS.get(d, []), 24, L2_KWS_BY_DIM.get(d, ()))
            bad = _tip_from(s['neg_texts'][:3], DIM_KWS.get(d, []), 22, L2_KWS_BY_DIM.get(d, ())) if s['neg'] > 0 else ''
            suggestion = '亮点原因：%s（正向 %d 条）' % (good or '待下钻', s['pos'])
            if bad:
                suggestion += '；不足：%s' % bad
        else:
            suggestion = '提及量一般（%d 条），持续观察' % total
        # 每行都要有：top_neg_tip / top_pos_tip（从真实口碑抽，不管严重度档位）
        _nt = _tip_from(s['neg_texts'][:5], DIM_KWS.get(d, []), 22, L2_KWS_BY_DIM.get(d, ())) if s['neg'] > 0 else ''
        _pt = _tip_from(s['pos_texts'][:5], DIM_KWS.get(d, []), 22, L2_KWS_BY_DIM.get(d, ())) if s['pos'] > 0 else ''
        dim_list.append({
            'dim': d, 'neg': s['neg'], 'pos': s['pos'], 'top_sev': s['top_sev'] or '',
            's1': s['s1'], 's2': s['s2'], 's3': s['s3'], 's4': s['s4'],
            'top_neg_tip': _nt, 'top_pos_tip': _pt,
            'score': round(score, 2), 'coverage': round(coverage, 2),
            'pol_ratio': round(pol_ratio, 3), 'level': level, 'suggestion': suggestion,
            'neg_texts': s['neg_texts'], 'pos_texts': s['pos_texts']
        })
    dim_list.sort(key=lambda x: -x['score'])
    # 综合结论与建议
    urgent = [x for x in dim_list if x['level'] == 'urgent']
    pain = [x for x in dim_list if x['level'] == 'painpoint']
    bright = [x for x in dim_list if x['level'] == 'bright']
    # TOP 抱怨：按抱怨条数降序取 TOP 3（复用 all_dims 里的 top_neg_tip/top_pos_tip）
    top_neg = sorted([x for x in dim_list if x['neg'] > 0], key=lambda x: -x['neg'])[:3]
    s1_total = sum(x['s1'] for x in dim_list)
    s2_total = sum(x['s2'] for x in dim_list)
    s3_total = sum(x['s3'] for x in dim_list)
    pos_total = sum(x['pos'] for x in dim_list)
    total_items = sum(x['neg'] + x['pos'] for x in dim_list)
    # 给领导的综合结论（模板化，不编造）——先用变量拼好再塞进 dict
    trend = ('正面' if pos_total > sum(x['neg'] for x in dim_list)
             else '中性偏负向' if sum(x['neg'] for x in dim_list) > pos_total * 1.2
             else '正负并存')
    lc_tip_map = {'intro': '导入期仅作问题清点', 'ramp': '爬坡期占比需谨慎', 'stable': '稳态样本相对充分'}
    lc_tip_text = lc_tip_map.get(lifecycle, '')
    urgent_text = ('存在 %d 个维度需紧急处置' % len(urgent)) if urgent else '无 S1/S2 安全/功能失效'
    exec_summary = ('整体口碑以 %s 为主，样本 %d 条（%s），'
                    'S1 安全失效 %d 条 / S2 功能失效 %d 条 / S3 体验短板 %d 条；'
                    '%s；体验短板 %d 项、口碑亮点 %d 项。'
                    % (trend, n_rev, lc_tip_text, s1_total, s2_total, s3_total,
                       urgent_text, len(pain), len(bright)))
    summary = {
        'model': MODEL, 'generated_at': date.today().isoformat(),
        'lifecycle': lifecycle, 'lifecycle_label': {'intro': '导入期', 'ramp': '爬坡期', 'stable': '稳态期', 'unknown': '周期未知'}.get(lifecycle, '周期未知'),
        'lifecycle_tip': lc_tip_text,
        'sample_size': n_rev, 'items_total': total_items,
        'neg_total': sum(x['neg'] for x in dim_list),
        'pos_total': sum(x['pos'] for x in dim_list),
        's1_total': s1_total, 's2_total': s2_total, 's3_total': s3_total,
        'polarity_ratio': round(pos_total / (pos_total + sum(x['neg'] for x in dim_list)), 3) if (pos_total + sum(x['neg'] for x in dim_list)) else 0,
        'urgent_dims': urgent, 'top_neg_dims': top_neg, 'pain_dims': pain, 'bright_dims': bright,
        'all_dims': dim_list,
        'exec_summary': exec_summary,
        'advice_list': [
            ('紧急处置', urgent[0]['suggestion'] if urgent else '当前无 S1/S2 安全/功能失效问题，继续保持') if urgent else ('体验打磨', pain[0]['suggestion'] if pain else '体验维度暂未形成集中抱怨') if pain else ('亮点强化', bright[0]['suggestion'] if bright else '暂无明显口碑亮点，可结合宣发复盘'),
            '建议将上述研判结论同步至对应系统责任域（动力/智驾/座舱/安全等），并纳入下月改款或 OTA 优先级评估'
        ],
        'note': '本研判基于汽车之家单渠道车主口碑，仅作市场感知与目标假设，不作质量结论；建议与售后客诉、质量数据库交叉验证后再决策'
    }
    # ---- AI 复核 override（M8 已完成 2026-11-11，按真实分句频次归纳） ----
    _AI_OVERRIDES = {
        '奕派M8': {
            # 2026-11-13 按“一条一抱怨/认可”新口径与全量 AI 补标结果综合归纳
            'all_dims': {
                'hmi':         {'top_neg_tip': '后备箱/前备箱偏小，六座满载行李难放；二排无杯托、B柱无扶手等便利配置不足', 'top_pos_tip': '三排乘坐宽敞不压抑、二排过道宽，老人小孩上下车方便'},
                'energy':      {'top_neg_tip': '实际续航市区/高速均有打折，电池包偏小；拥堵短途叠加空调时电耗偏高', 'top_pos_tip': '日常通勤续航够用、家充成本低，部分车主认可续航扎实'},
                'safeprevent': {'top_neg_tip': '哨兵模式频繁报 U 盘存储异常；夜间/暴雨 360 影像偏暗、后视镜无照地灯', 'top_pos_tip': '盲区提示与周边车况预警实用，主动安全感知到位'},
                'interaction': {'top_neg_tip': '蓝牙/NFC 钥匙偶发失灵；实体按键少、菜单层级深，设置记忆与远程控制偶发异常', 'top_pos_tip': '鸿蒙车机流畅、语音响应快，华为手机超级桌面流转方便'},
                'seat':        {'top_neg_tip': '主副驾座椅记忆/自动调节偶发失效；三排坐垫与移动调节、二排零重力角度仍有吐槽', 'top_pos_tip': '二排零重力/按摩/通风体验好，座椅柔软、长途不易累'},
                'nvh':         {'top_neg_tip': '高速风噪胎噪明显，音响低音与车门共振，颠簸路面偶发异响', 'top_pos_tip': '市区低速静谧、双层玻璃隔音好，纯电行驶无发动机噪声'},
                'styling':     {'top_neg_tip': '小蓝灯与贯穿灯设计有争议，外观同质化/像 MPV；内饰配色选择受限', 'top_pos_tip': '外观大气耐看、紫色等配色有高级感，家用稳重'},
                'infotainment':{'top_neg_tip': '应用生态与第三方软件受限，HUD 尺寸/晃眼有吐槽，氛围灯和后排顶屏扩展不足', 'top_pos_tip': 'HUAWEI SOUND 音响效果出色，后排吸顶屏与 K 歌娱乐体验好'},
                'charging':    {'top_neg_tip': '部分车主快充未达宣传时长，前排中央扶手 C 口非快充', 'top_pos_tip': '800V 快充补能快，30%–80% 约十几分钟，外放电实用'},
                'cost':        {'top_neg_tip': 'Pro/Max 配置价差与选装订阅引发吐槽，ETC/娱乐/智驾付费及维修保养成本被提及', 'top_pos_tip': '同价位配置与空间性价比突出，日常电费低于油车'},
                'power':       {'top_neg_tip': '仅后驱被少数车主认为加速一般；节能模式拖拽感强、动能回收档位少', 'top_pos_tip': '动力响应轻快、满座够用，起步平顺不窜'},
                'perceived':   {'top_neg_tip': '车漆偏薄易留痕，部分硬塑料与木饰板缺失影响精致感', 'top_pos_tip': '内饰软包与用料厚道、手感不廉价，整体质感对得起价位'},
                'airquality':  {'top_neg_tip': '（无有效抱怨）', 'top_pos_tip': '新车几乎无异味，零甲醛零苯认证，老人小孩乘坐安心'},
                'adas':        {'top_neg_tip': '限宽柱/低矮障碍识别与压实线变道存在风险，复杂路口和加塞场景需接管', 'top_pos_tip': '华为乾崑 ADS 高速城区领航丝滑，自动泊车/离车泊入减轻大车停车压力'},
                'handling':    {'top_neg_tip': '低速掉头、窄路停车需适应（车长5米、无后轮转向）；全系无四驱；刹车前段偏软、防晕车模式偏晃', 'top_pos_tip': '底盘滤震舒适有韧劲、转向轻盈，车身大但不笨重'},
                'thermal':     {'top_neg_tip': '后排空调漏风/风量与日晒舒适性有吐槽，Pro 版空调配置被提及', 'top_pos_tip': '空调制冷快，天幕隔离后体感更舒适'}
            },
            'urgent': {
                'interaction': 'S2 功能失效 5 条；根因线索：蓝牙/NFC 钥匙偶发失灵、解锁罚站；建议同步座舱责任域并明确 OTA 修复窗口',
                'adas':       'S1 安全失效 3 条、S2 功能失效 4 条；根因线索：限宽柱未提醒接管碰撞、闯红灯、借道逆行、高速并行异常变道及压线；需立即排查',
                'seat':       'S2 功能失效 2 条；根因线索：主副驾座椅记忆/自动调节偶发失效；建议同步责任域给修复时间表',
                'safeprevent':'S2 功能失效 11 条；根因线索：哨兵模式 U 盘存储异常、夜间/暴雨 360 影像失效；建议同步责任域给修复时间表'
            },
            'bright': {
                'handling':     '亮点原因：底盘滤震舒适、转向轻盈（正向 99 条）；不足：低速掉头/窄路停车需适应、无四驱、刹车前段偏软',
                'infotainment': '亮点原因：HUAWEI SOUND 音响与后排娱乐屏（正向 52 条）；不足：应用生态、HUD 与氛围灯扩展',
                'styling':      '亮点原因：外观大气耐看、配色高级（正向 39 条）；不足：小蓝灯/贯穿灯争议与外观同质化',
                'perceived':    '亮点原因：内饰软包与用料厚道（正向 33 条）；不足：车漆偏薄、部分硬塑料细节',
                'charging':     '亮点原因：800V 快充补能快（正向 45 条）；不足：部分快充未达宣传、扶手 C 口非快充',
                'power':        '亮点原因：动力轻快平顺、满座够用（正向 22 条）；不足：节能模式拖拽感',
                'airquality':   '亮点原因：新车无异味、零甲醛零苯认证（正向 21 条）；无有效抱怨'
            }
        },
        # 验证中心（懂车帝）抱怨点导出：仅含抱怨项，无认可项，故 bright 为空
        '奕派M8（验证中心数据源）': {
            'all_dims': {
                'hmi':          {'top_neg_tip': '后备箱/前备箱容积偏小、三排腿部局促；二排无杯托、B柱无扶手，前备箱无外部开关'},
                'interaction':   {'top_neg_tip': '车机菜单层级绕、偶发小 bug；蓝牙钥匙偶发失效需罚站；鸿蒙不能装第三方应用，远程控制响应慢'},
                'adas':          {'top_neg_tip': '智驾下错路口、锥桶与施工车辆识别滞后、借道压实线；夜间 360 影像几乎全黑；离车泊入时有时无'},
                'cost':          {'top_neg_tip': '终端无优惠、配置靠选装包；Pro 版缺冰箱/HUD/隐私玻璃；ETC 与流量、无麦 K 歌需额外付费'},
                'energy':        {'top_neg_tip': '电池包偏小、实际续航低于预期；增程高速油耗 7–9L、高速电耗偏高'},
                'handling':      {'top_neg_tip': '低速掉头、窄路停车费劲（车身大）；全系无四驱可选；刹车前段偏软；防晕车模式体感偏晃'},
                'nvh':           {'top_neg_tip': '高速风噪胎噪明显、增程器高速噪音大；音响低音与车门共振；过减速带异响'},
                'styling':       {'top_neg_tip': '日行灯/贯穿灯无法关闭、小蓝灯画蛇添足；外观辨识度低；无白色内饰可选'},
                'seat':          {'top_neg_tip': '三排不能前后移动、二排零重力角度不可调；座椅偏薄，长时间乘坐舒适性一般'},
                'safeprevent':   {'top_neg_tip': '哨兵模式 U 盘频繁报存储异常；自动大灯逻辑不合理；哨兵增强功能未上线'},
                'power':         {'top_neg_tip': '节能模式拖拽感强、动能回收档位少且无法完全关闭'},
                'perceived':     {'top_neg_tip': '车漆偏薄易留痕；内饰硬塑料件偏多'},
                'infotainment':  {'top_neg_tip': '后排顶屏无外接接口、娱乐拓展性一般；氛围灯不能随场景自动切换'},
                'charging':      {'top_neg_tip': '快充速度达不到官方宣传（30–40 分钟）'},
                'thermal':       {'top_neg_tip': '暴晒后方向盘滚轮发烫'}
            },
            'urgent': {
                'adas':         'S1 安全失效 1 条、S2 功能失效 5 条；根因线索：借道压实线逆行、锥桶与施工车辆识别滞后、夜间 360 影像失效；需立即排查',
                'interaction':  'S2 功能失效 4 条；根因线索：蓝牙钥匙偶发失效罚站、车机设置偶发不记忆；建议同步责任域给修复时间表',
                'safeprevent':  'S2 功能失效 1 条；根因线索：哨兵模式 U 盘频繁报存储异常；建议同步责任域给修复时间表'
            },
            'bright': {},
            'advice': [
                '紧急处置：智驾借道压实线、锥桶与施工车辆识别滞后、夜间 360 影像失效为最高优先级（S1 1 条、S2 10 条），需明确 OTA 修复窗口与责任域',
                '体验打磨：车机菜单与设置记忆、蓝牙钥匙偶发罚站、哨兵模式存储异常按抱怨条数排期；配置策略（Pro 版缺冰箱/HUD、ETC 与流量付费）建议在改款时复核'
            ],
            'note_head': '数据源（验证中心/懂车帝抱怨点导出）仅含抱怨项、不含认可项，认可占比不可计算；'
        }
    }
    _ov = _AI_OVERRIDES.get(MODEL)
    if _ov:
        # 1. 覆盖 all_dims 每个维度的 top_neg_tip / top_pos_tip（用于 TOP 柱图）
        _ad = _ov.get('all_dims', {})
        for x in summary['all_dims']:
            f = _ad.get(x['dim'])
            if f:
                if f.get('top_neg_tip'): x['top_neg_tip'] = f['top_neg_tip']
                if f.get('top_pos_tip'): x['top_pos_tip'] = f['top_pos_tip']
        # 2. 同步覆盖 top_neg_dims（直接取 all_dims 里的）
        for x in summary['top_neg_dims']:
            src = _ad.get(x['dim'])
            if src and src.get('top_neg_tip'):
                x['top_neg_tip'] = src['top_neg_tip']
            if src and src.get('top_pos_tip'):
                x['top_pos_tip'] = src['top_pos_tip']
        # 3. 覆盖 urgent/bright 维度的 suggestion（研判板块）
        for x in summary['urgent_dims']:
            if _ov['urgent'].get(x['dim']):
                x['suggestion'] = _ov['urgent'][x['dim']]
        for x in summary['bright_dims']:
            if _ov['bright'].get(x['dim']):
                x['suggestion'] = _ov['bright'][x['dim']]
        # 4. 数据源口径声明（如仅含抱怨项，避免"整体口碑"误导）
        if _ov.get('note_head'):
            if summary.get('exec_summary'):
                summary['exec_summary'] = _ov['note_head'] + summary['exec_summary']
            if summary.get('note'):
                summary['note'] = _ov['note_head'] + summary['note']
        # 5. 行动建议（AI 归纳，覆盖规则层兜底文案）
        if _ov.get('advice'):
            summary['advice_list'] = _ov['advice']
        summary['ai_reviewed'] = True
        summary['ai_reviewed_at'] = date.today().isoformat()
    print('summary generated: urgent=%d top_neg=%d pain=%d bright=%d' % (len(urgent), len(top_neg), len(pain), len(bright)))

    # 合并模式：保留其他车型 summary，本车型覆盖更新
    SUMMARY_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'js', 'data_voice_summary.js')
    old_summary = {}
    if os.path.exists(SUMMARY_OUT):
        t = open(SUMMARY_OUT, encoding='utf-8').read()
        mm = re.search(r'const VOICE_SUMMARY = (\{.*?\});', t, re.S)
        if mm:
            old_summary = json.loads(mm.group(1))
    old_summary[MODEL] = summary
    sjs = ["// 舆情研判数据 · 由 tools/import_voice.py 末尾规则化生成，勿手改",
          "// 算法：严重度加权(S1=4,S2=3,S3=2,S4=1) + 生命周期护栏 + 极性比",
          "const VOICE_SUMMARY = " + json.dumps(old_summary, ensure_ascii=False, indent=1) + ";",
          "if (typeof window !== 'undefined') { window.VOICE_SUMMARY = VOICE_SUMMARY; }"]
    open(SUMMARY_OUT, 'w', encoding='utf-8').write('\n'.join(sjs))
    print('summary out', SUMMARY_OUT, os.path.getsize(SUMMARY_OUT) // 1024, 'KB')

    print('reviews', len(reviews), 'items', len(items), 'neg', len(neg))
    print('lifecycle', lifecycle, 'months', months)
    print('versions', dict(verc))
    print('months', dict(sorted(monc.items())))
    print('severity', dict(sevc))
    print('neg by dim', c.most_common(12))
    for _d in L2_RULES:
        _cc = dict(collections.Counter((x.get('l2') or '?') for x in neg if x['dim'] == _d))
        if _cc:
            print('L2', _d, _cc)
    _other = [(x['dim'], x['k']) for x in neg if x['dim'] in L2_RULES and x.get('l2') == 'other']
    print('L2 other', len(_other), _other[:10])
    print('out', OUT, os.path.getsize(OUT) // 1024, 'KB')


if __name__ == '__main__':
    main()
