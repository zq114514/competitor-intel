# -*- coding: utf-8 -*-
"""
竞品技术情报站 本地服务：静态站点 + /ai 大模型中转代理
用法：python serve.py   （替代 python -m http.server 8765）
- 静态文件服务 webapp/ 于 http://localhost:8765
- POST /ai  {agentId, content, sessionId} → 转发火山方舟 chat/completions（SSE流式）
  密钥只存于本机 ai_config.json，绝不进前端代码与git仓库
"""
import json, os, sys, re, glob, io, urllib.request, urllib.error
import requests
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.abspath(__file__))

# pythonw.exe 无控制台时 sys.stdout/stderr 为 None，任何 print 都会抛异常导致进程退出
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8', errors='replace')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w', encoding='utf-8', errors='replace')

ROOT = os.path.join(BASE, 'webapp')
CONF_PATH = os.path.join(BASE, 'ai_config.json')
ARK_URL = 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'
PORT = 8765

# 图片上传：Content-Type → 扩展名
UPLOAD_EXT = {'image/jpeg': 'jpg', 'image/jpg': 'jpg', 'image/png': 'png',
              'image/webp': 'webp', 'image/gif': 'gif'}
UPLOAD_MAX = 20 * 1024 * 1024

# 车辆图片标准化采集：汽车之家产品库图片页（用户指定入口）
# https://www.autohome.com.cn/cars/imglist-x-x-{sid}-{specId}-{typeId}-x-x-x-x-{page}.html
AH_BASE = 'https://www.autohome.com.cn'
AH_HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'),
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Referer': AH_BASE + '/',
}
AH_NEXT_RE = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)
IMG_W, IMG_H = 1440, 1080


def ah_preview_960(url):
    """原图 → 960×720 预览图（预采集落盘用，体积约为原图1/10）"""
    m = AH_THUMB_RE.match(url)
    if not m:
        return url
    return 'https://g.autoimg.cn/@img/%s/%s/960x720_0_q95_c42_%s?format=webp' % m.groups()


def file_bg(path):
    """本地图片的边缘近白占比"""
    try:
        from PIL import Image
        im = Image.open(path).convert('L').resize((80, 60))
        px = im.load()
        border = ([px[x, 0] for x in range(80)] + [px[x, 59] for x in range(80)] +
                  [px[0, y] for y in range(60)] + [px[79, y] for y in range(60)])
        return round(sum(1 for v in border if v >= 235) / len(border), 3)
    except Exception:
        return 0.0


def ah_metrics(url):
    """只计算白底率。角度不做自动判断：汽车之家无角度元数据，图像启发式实测不可靠。
    返回 (bg, score, hint, ok)，ok 恒为 False，仅保留字段兼容。"""
    try:
        from PIL import Image
        r = requests.get(ah_thumb(url), headers=AH_HEADERS, timeout=15)
        im = Image.open(io.BytesIO(r.content)).convert('L').resize((80, 60))
        px = im.load()
        border = ([px[x, 0] for x in range(80)] + [px[x, 59] for x in range(80)] +
                  [px[0, y] for y in range(60)] + [px[79, y] for y in range(60)])
        bg = round(sum(1 for v in border if v >= 235) / len(border), 3)
        return bg, round(bg * 100, 1), ('白底' if bg >= 0.55 else '非白底'), False
    except Exception:
        return 0.0, 0.0, '读取失败', False, False


def ah_img_page(sid, spec_id='', page=1):
    return '%s/cars/imglist-x-x-%s-%s-x-x-x-x-x-%d.html' % (
        AH_BASE, sid, spec_id or 'x', page)


AH_PIC = 'https://car.autohome.com.cn'
AH_THUMB_RE = re.compile(r'^https?://([\w.\-]+)/(.+)/([^/]+)$')
AH_WEBP_RE = re.compile(r'data-webp="(//[^"]+?\.jpg)"')
AH_SIZE_TOKEN = re.compile(r'/\d+x\d+_0_q\d+_c\d+_')


def ah_thumb(orig):
    """原图 → CDN 缩略图（预览用，避免加载 3840px 原图卡住弹窗）"""
    m = AH_THUMB_RE.match(orig)
    if not m:
        return orig
    return 'https://g.autoimg.cn/@img/%s/%s/480x360_0_q95_c42_%s?format=webp' % m.groups()


def ah_albums(sid):
    """车系外观下的款型相册 [(albumid, name)]"""
    html = requests.get('%s/pic/series/%s-1.html' % (AH_PIC, sid),
                        headers=AH_HEADERS, timeout=25).content.decode('gbk', 'replace')
    pat = r'href="/pic/series-s(\d+)/' + re.escape(sid) + r'-1\.html[^>]*>\s*([^<]{1,40})'
    out = []
    for aid, name in re.findall(pat, html):
        item = (aid, name.strip())
        if item not in out:
            out.append(item)
    return out


def ah_album_images(sid, album_id):
    """款型相册内的原图 URL 列表"""
    html = requests.get('%s/pic/series-s%s/%s-1.html' % (AH_PIC, album_id, sid),
                        headers=AH_HEADERS, timeout=25).content.decode('gbk', 'replace')
    out = []
    for t in AH_WEBP_RE.findall(html):
        u = AH_SIZE_TOKEN.sub('/', 'https:' + t)
        if u not in out:
            out.append(u)
    return out


def ah_bg_of(url):
    """边缘像素近白占比"""
    try:
        from PIL import Image
        r = requests.get(url, headers=AH_HEADERS, timeout=15)
        im = Image.open(io.BytesIO(r.content)).convert('L').resize((80, 60))
        px = im.load()
        border = ([px[x, 0] for x in range(80)] + [px[x, 59] for x in range(80)] +
                  [px[0, y] for y in range(60)] + [px[79, y] for y in range(60)])
        return round(sum(1 for v in border if v >= 235) / len(border), 3)
    except Exception:
        return 0.0


def ah_imglist_groups(sid):
    """imglist 页的分组原图 {组名: [原图URL]}"""
    t = requests.get(ah_img_page(sid), headers=AH_HEADERS, timeout=25).text
    m = AH_NEXT_RE.search(t)
    if not m:
        return {}
    pp = json.loads(m.group(1))['props']['pageProps']
    picinfo = (pp.get('SeriesPicList') or {}).get('picinfo') or {}
    out = {}
    for g in (picinfo.get('callist') or []):
        urls = []
        for x in (g.get('list') or []):
            u = (x.get('picpath') or '').strip()
            if u.startswith('http'):
                urls.append(u)
        if urls:
            out[g.get('name')] = urls
    return out


def ah_pick_source(sid, kw=''):
    """选源优先级：imglist「外观」组白底棚拍图 → 款型相册白底图。
    注意：不使用「官图」组（厂商宣传图，带特效背景，非白底标准图）。"""
    groups = ah_imglist_groups(sid)
    urls = groups.get('外观') or []
    if urls and max((ah_bg_of(u) for u in urls[:3]), default=0) >= 0.55:
        return '外观', urls
    if kw:
        album, albums, imgs = ah_pick_album(sid, kw)
        if imgs:
            return (album[1] if album else '款型相册'), imgs
    album, albums, imgs = ah_pick_album(sid)
    if imgs:
        return (album[1] if album else '款型相册'), imgs
    return '外观', urls


def ah_pick_pose(sid, limit=10):
    """姿态模式：只取「左前45°」标准姿态。
    依据汽车之家相册约定——每个外观相册的第1张为左前45°标准角度，
    故取 外观组首张 + 各款型相册首张，得到不同背景/配色但同姿态的候选。"""
    urls = []
    g = ah_imglist_groups(sid)
    head = g.get('外观') or []
    if head:
        urls.append(head[0])
    for aid, name in ah_albums(sid):
        if len(urls) >= limit:
            break
        imgs = ah_album_images(sid, aid)
        if imgs:
            urls.append(imgs[0])
    seen, uniq = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return '左前45°（外观首张+款型首张）', uniq[:limit]


def ah_pick_album(sid, kw=''):
    """选定款型相册：kw 命中优先，否则按前几张白底率挑最规范的相册"""
    albums = ah_albums(sid)
    if not albums:
        return None, [], []
    if kw:
        hit = [a for a in albums if kw in a[1]]
        if hit:
            return hit[0], albums, ah_album_images(sid, hit[0][0])
    best, best_score, best_imgs = albums[0], -1, []
    for aid, name in albums[:6]:
        imgs = ah_album_images(sid, aid)
        if not imgs:
            continue
        score = max((ah_bg_of(u) for u in imgs[:3]), default=0)
        if score > best_score:
            best, best_score, best_imgs = (aid, name), score, imgs
        if score >= 0.55:
            break
    return best, albums, best_imgs



def load_cfg():
    with open(CONF_PATH, encoding='utf-8') as f:
        return json.load(f)


class Server(ThreadingHTTPServer):
    # Windows默认SO_REUSEADDR允许多进程绑同一端口（请求被随机分发到僵尸实例），关闭之
    allow_reuse_address = False
    daemon_threads = True


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        # 月份数据文件与图片经管理页上传后会变：禁用浏览器缓存，刷新即见最新
        p = self.path.split('?')[0]
        if p.startswith('/js/data') or p.startswith('/img/'):
            self.send_header('Cache-Control', 'no-cache, must-revalidate')
        super().end_headers()

    def log_message(self, fmt, *args):  # 静默静态资源日志
        if self.path == '/ai' or self.path.startswith('/ai?'):
            sys.stderr.write('[ai] %s\n' % (fmt % args))

    def do_POST(self):
        route = self.path.split('?')[0]
        if route == '/upload':
            self.handle_upload()
            return
        if route == '/img-apply':
            try:
                self.handle_img_apply()
            except Exception as e:
                self._json_err(500, '图片落盘失败: %s' % e)
            return
        if route == '/build-shadow':
            self.handle_build_shadow()
            return
        if route != '/ai':
            self.send_error(404)
            return
        try:
            self._handle_ai()
        except Exception as e:
            import traceback
            sys.stderr.write('[ai] FATAL: %s\n%s\n' % (e, traceback.format_exc()))
            try: self._json_err(500, 'AI处理异常: %s' % e)
            except: self.send_error(500)
            return

    def do_GET(self):
        route = self.path.split('?')[0]
        if route == '/img-preview-index':
            try:
                self.handle_img_index()
            except Exception as e:
                self._json_err(500, '读取预采集索引失败: %s' % e)
            return
        if route == '/img-candidates':
            try:
                self.handle_img_candidates()
            except Exception as e:
                self._json_err(500, '取候选失败: %s' % e)
            return
        if route == '/img-prefetch':
            try:
                self.handle_img_prefetch()
            except Exception as e:
                self._json_err(500, '预采集失败: %s' % e)
            return
        if route == '/month-cars':
            try:
                self.handle_month_cars()
            except Exception as e:
                self._json_err(500, '月份车型解析失败: %s' % e)
            return
        return super().do_GET()

    def handle_month_cars(self):
        """GET /month-cars?file=js/data-202610.js → [{cid,sid,name}]（服务端解析，避免前端eval失败）"""
        q = parse_qs(urlparse(self.path).query)
        fn = (q.get('file') or [''])[0].strip()
        if not re.fullmatch(r'js/data[\w\-]*\.js', fn):
            self._json_err(400, '文件名非法'); return
        p = os.path.join(ROOT, fn)
        if not os.path.exists(p):
            self._json_err(404, '月份文件不存在'); return
        src = open(p, encoding='utf-8').read()
        body = src.split('var CARS = [', 1)[-1] if 'var CARS = [' in src else src
        out = []
        for b in body.split("\n    id: '")[1:]:
            cid = b.split("'", 1)[0]
            head = b[:8000]
            m = re.search(r'seriesid=(\d+)', head) or re.search(r'series/(\d+)', head)
            nm = re.search(r"name:\s*'([^']+)'", head)
            im = re.search(r"img:\s*'([^']*)'", head)
            out.append({'cid': cid, 'sid': m.group(1) if m else '',
                        'name': nm.group(1) if nm else cid,
                        'img': im.group(1) if im else ''})
        self._json_ok({'ok': True, 'file': fn, 'cars': out})

    def _handle_ai(self):
        """POST /ai —— 转发豆包方舟API，SSE流式"""
        try:
            n = int(self.headers.get('Content-Length') or 0)
            body = json.loads(self.rfile.read(n) or b'{}')
        except Exception as e:
            sys.stderr.write('[dbg] JSON_PARSE_ERR: %s\n' % e)
            self._json_err(400, '请求体不是合法JSON')
            return
        content = (body.get('content') or '').strip()
        if not content:
            self._json_err(400, 'content为空')
            return
        if len(content) > 30000:
            content = content[:30000]
        try:
            cfg = load_cfg()
        except Exception as e:
            self._json_err(500, 'ai_config.json读取失败: %s' % e)
            return
        # agentId仅作为"用户自定义模型端点名"使用；若为'default'或空，则用cfg.model
        raw_agent = (body.get('agentId') or '').strip()
        model = raw_agent if (raw_agent and raw_agent != 'default') else cfg.get('model')
        payload = json.dumps({
            'model': model,
            'messages': [
                {'role': 'system', 'content': cfg.get('system', '你是汽车整车性能集成专家，回答严谨、基于给定数据，不编造。')},
                {'role': 'user', 'content': content},
            ],
            'stream': True,
        }).encode('utf-8')
        req = urllib.request.Request(ARK_URL, data=payload, headers={
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + cfg['api_key'],
        })
        try:
            up = urllib.request.urlopen(req, timeout=180)
        except urllib.error.HTTPError as e:
            detail = e.read()[:600].decode('utf-8', 'replace')
            self._json_err(e.code, '方舟API错误: %s' % detail)
            return
        except Exception as e:
            self._json_err(502, '方舟连接失败: %s' % e)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('X-Accel-Buffering', 'no')
        self.end_headers()
        try:
            while True:
                line = up.readline()
                if not line: break
                line = line.strip()
                if not line.startswith(b'data:'): continue
                data = line[5:].strip()
                if data == b'[DONE]': continue
                try:
                    j = json.loads(data)
                    delta = (j.get('choices') or [{}])[0].get('delta', {}).get('content')
                except Exception:
                    delta = None
                if delta:
                    out = 'data: %s\n\n' % json.dumps({'delta': delta}, ensure_ascii=False)
                    self.wfile.write(out.encode('utf-8'))
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            up.close()

    def handle_build_shadow(self):
        """POST /build-shadow  body=前端按当前口径导出的单车LACU结构（含各版型），
        用openpyxl生成 webapp/shadow/lacu/{month}_{id}.xlsx（WPS可直接打开）：
        说明页 + 每版型一页（L/A/C/U界限表 + 竞品明细表，本车金色行，来源可点）。"""
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if n <= 0 or n > 20 * 1024 * 1024:
                self._json_err(400, '体积非法'); return
            payload = json.loads(self.rfile.read(n) or b'{}')
        except Exception:
            self._json_err(400, '请求体不是合法JSON'); return
        month = re.sub(r'[^0-9-]', '', str(payload.get('month') or ''))
        cid = re.sub(r'[^A-Za-z0-9_\-]', '', str(payload.get('id') or ''))
        if not re.match(r'^\d{4}-\d{2}$', month) or not cid:
            self._json_err(400, 'month/id非法'); return
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
        except Exception as e:
            self._json_err(500, 'openpyxl不可用: %s' % e); return

        NAVY = 'FF16233F'; GOLD = 'FFE8B95C'; GREY = 'FFE9EDF5'; RED = 'FFF04B4C'
        thin = Side(style='thin', color='FFB8C2D6')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        hdr_font = Font(color='FFFFFFFF', bold=True, size=10)
        hdr_fill = PatternFill('solid', fgColor=NAVY)
        gold_fill = PatternFill('solid', fgColor='33E8B95C')
        self_fill = PatternFill('solid', fgColor=GOLD)
        center = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left = Alignment(horizontal='left', vertical='center', wrap_text=True)

        wb = Workbook()
        ws0 = wb.active
        ws0.title = '说明'
        info = [
            ['LACU 竞品数据库 · 单车竞品工作簿'],
            ['车型', payload.get('name', cid)],
            ['数据基准月', payload.get('monthLabel', month)],
            ['生成时间', payload.get('builtAt', '')],
            ['圈选口径', '同级×同车身×指导价带（±max(5万,本车价15%)），竞品指导价区间与价格带相交即入圈；同级有价竞品不足4款时并入相邻级别车型（明细以"邻"标注，档级仅供参考）；续航/补能按同能源组排名'],
            ['档位定义', 'L前10%领先/A前30%/C中位/U后30%；n<4不出档，n=4-6仅L/C/U'],
            ['操稳稳定口径', '四因子加权：最小转弯半径50%（组内百分位，越小越优）+前悬结构档20%+后悬结构档20%+可调悬架折分10%（无0/软硬1/软硬+高低2），缺项按有值项权重重归一；结构档：前悬双叉臂/双横臂/多连杆=3、麦弗逊/连杆支柱=2，后悬多连杆/双叉臂=3、双横臂/连杆支柱/拖臂=2、纵臂扭转梁=1，整体桥硬派越野（带低速四驱）记3、城市车记1；结构分级不含调校水平；空悬/魔毯/电磁/后轮转向等配置平铺不计分'],
            ['数据来源', '懂车帝/汽车之家配置表、车企官网及上市通稿；明细含逐车链接可核对，无官方数据不推算'],
        ]
        for r in info:
            ws0.append(r)
        ws0['A1'].font = Font(bold=True, size=14)
        ws0.merge_cells('A1:B1')
        for row in ws0.iter_rows(min_row=2, max_row=ws0.max_row, max_col=2):
            row[0].font = Font(bold=True)
            row[0].fill = PatternFill('solid', fgColor=GREY)
            for c in row:
                c.alignment = left; c.border = border
        ws0.column_dimensions['A'].width = 14
        ws0.column_dimensions['B'].width = 110
        for i in range(5, 10):
            ws0.row_dimensions[i].height = 42
        ws0.row_dimensions[7].height = 120

        AX_HDR = ['维度', '本车值', '名次', 'n', '档位', 'L界限(前10%)', 'A界限(前30%)', 'C中位', 'U界限(后30%)']
        MEM_HDR = ['名次', '车型', '指导价(万)', '零百(s)', '纯电续航(km)', '综合续航(km)', '等效快充20-80%(min)', '轴距(mm)',
                   '转弯半径(m)', '前/后悬(结构档)', '可调悬架', '驱动方式', '参评维度', '来源']

        used_titles = set()
        def safe_title(s, idx):
            t = re.sub(r'[\\/?*\[\]:]', '', str(s))[:28] or '口径'
            if t in used_titles:
                suf = '#' + str(idx)
                t = t[:28 - len(suf)] + suf
            used_titles.add(t)
            return t

        for ti, tab in enumerate(payload.get('tabs', [])):
            ws = wb.create_sheet(safe_title(tab.get('label'), ti))
            ws.append([payload.get('name', cid) + '  ·  ' + str(tab.get('label')) + '  ·  ' + re.sub(r'<[^>]+>', '', str(tab.get('band', '')))])
            ws.merge_cells('A1:N1')
            ws['A1'].font = Font(bold=True, size=11, color='FFB8860B')
            ws['A1'].alignment = left
            ws.append(AX_HDR)
            for c in ws[2]:
                c.font = hdr_font; c.fill = hdr_fill; c.alignment = center; c.border = border
            for ax in tab.get('axes', []):
                ws.append([ax.get('name'), ax.get('selfV'), ax.get('selfRank'), ax.get('n'),
                           ax.get('selfBand'), ax.get('L'), ax.get('A'), ax.get('C'), ax.get('U')])
                rr = ws.max_row
                for ci, c in enumerate(ws[rr], start=1):
                    c.alignment = center; c.border = border
                    if ci == 5 and ax.get('selfBand'):
                        v = ax.get('selfBand')
                        c.fill = PatternFill('solid', fgColor={'L': 'FF2E8B57', 'A': 'FF4A90D9', 'C': 'FF8A94A6', 'U': 'FFE05B52'}.get(v, GREY))
                        c.font = Font(color='FFFFFFFF', bold=True)
            end_ax = ws.max_row
            ws.append([])
            ws.append(MEM_HDR)
            hr = ws.max_row
            for c in ws[hr]:
                c.font = hdr_font; c.fill = hdr_fill; c.alignment = center; c.border = border
            for m in tab.get('members', []):
                ws.append([m.get('rank'), m.get('name'), m.get('price'), m.get('accel'),
                           m.get('rangeKm'), m.get('totalRangeKm'), m.get('eqMin'), m.get('wheelbase'),
                           m.get('turn'), m.get('susp'), m.get('suspAdj'), m.get('drive'),
                           m.get('axes'), m.get('src')])
                rr = ws.max_row
                is_self = bool(m.get('self'))
                for ci, c in enumerate(ws[rr], start=1):
                    c.alignment = center if ci not in (2, 10, 11, 12, 13, 14) else left
                    c.border = border
                    if is_self:
                        c.fill = self_fill; c.font = Font(bold=True)
                if m.get('url'):
                    cell = ws.cell(row=rr, column=14)
                    cell.hyperlink = m['url']
                    cell.font = Font(color='FF1A5FB4', underline='single', bold=is_self)
            widths = [6, 30, 10, 8, 12, 13, 16, 10, 9, 16, 11, 15, 22, 20]
            for i, w in enumerate(widths, start=1):
                ws.column_dimensions[get_column_letter(i)].width = w
            ws.freeze_panes = 'A3'

        outdir = os.path.join(ROOT, 'shadow', 'lacu')
        os.makedirs(outdir, exist_ok=True)
        fpath = os.path.join(outdir, '%s_%s.xlsx' % (month, cid))
        wb.save(fpath)
        b = json.dumps({'ok': True, 'path': 'shadow/lacu/%s_%s.xlsx' % (month, cid)},
                       ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def handle_upload(self):
        """POST /upload?cid=车型ID&file=js/data.js ；body=图片原始二进制。
        自动按 {cid}.{ext} 存入 webapp/img/，删除同cid旧扩展名文件，并改写数据文件img字段。"""
        q = parse_qs(urlparse(self.path).query)
        cid = (q.get('cid') or [''])[0].strip()
        rel = (q.get('file') or ['js/data.js'])[0].strip()
        if not re.fullmatch(r'[a-zA-Z0-9_\-]+', cid):
            self._json_err(400, 'cid非法'); return
        base = os.path.basename(rel.replace('\\', '/'))  # 防目录穿越，只取文件名
        if not re.fullmatch(r'data[\w\-]*\.js', base):
            self._json_err(400, 'file参数非法（仅允许js/data*.js）'); return
        data_path = os.path.join(ROOT, 'js', base)
        if not os.path.exists(data_path):
            self._json_err(404, '数据文件不存在: %s' % base); return
        ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        ext = UPLOAD_EXT.get(ctype)
        if not ext:
            self._json_err(400, '仅支持 JPG/PNG/WebP/GIF（当前Content-Type: %s）' % ctype); return
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0 or n > UPLOAD_MAX:
            self._json_err(400, '文件为空或超过20MB'); return
        blob = self.rfile.read(n)
        if len(blob) != n:
            self._json_err(400, '上传数据不完整'); return
        new_field, err = self._commit_image(cid, base, blob, ext)
        if err:
            self._json_err(500, err); return
        self._json_ok({'ok': True, 'path': new_field, 'file': 'js/' + base})

    def _commit_image(self, cid, base, blob, ext):
        """落盘 img/{cid}.{ext} + 清理旧扩展名 + 改写数据文件 img 字段。
        返回 (new_field, None) 或 (None, 错误说明)。"""
        img_dir = os.path.join(ROOT, 'img')
        os.makedirs(img_dir, exist_ok=True)
        fname = '%s.%s' % (cid, ext)
        tmp_path = os.path.join(img_dir, fname + '.part')
        with open(tmp_path, 'wb') as f:
            f.write(blob)
        for old in glob.glob(os.path.join(img_dir, cid + '.*')):
            ob = os.path.basename(old)
            if ob != fname and not ob.endswith('.part') and not ob.endswith('.json'):
                try:
                    os.remove(old)
                except OSError:
                    pass
        os.replace(tmp_path, os.path.join(img_dir, fname))
        data_path = os.path.join(ROOT, 'js', base)
        with open(data_path, encoding='utf-8') as f:
            src = f.read()
        pat = re.compile(r"(id:\s*'" + re.escape(cid) + r"'[\s\S]*?img:\s*')[^']*(')")
        new_field = 'img/' + fname
        new_src, cnt = pat.subn(lambda m: m.group(1) + new_field + m.group(2), src, count=1)
        if cnt == 0:
            return None, "数据文件 %s 中未找到车型 %s（图片已保存，img字段需手工补）" % (base, cid)
        with open(data_path, 'w', encoding='utf-8', newline='') as f:
            f.write(new_src)
        return new_field, None

    def handle_img_index(self):
        """GET /img-preview-index
        返回所有已完成预采集的车型候选（含本地预览路径），用于页面直接展示，免二次取图。"""
        base = os.path.join(ROOT, 'img', '_preview')
        out = {}
        for d in glob.glob(os.path.join(base, '*')):
            if not os.path.isdir(d):
                continue
            meta_path = os.path.join(d, 'meta.json')
            if not os.path.exists(meta_path):
                continue
            cid = os.path.basename(d)
            try:
                with open(meta_path, encoding='utf-8') as f:
                    meta = json.load(f)
            except Exception:
                continue
            cs = meta.get('candidates') or []
            if not cs:
                continue
            if not all(os.path.exists(os.path.join(d, c['local'].split('/')[-1])) for c in cs):
                continue
            out[cid] = {'album': meta.get('album', ''), 'count': len(cs),
                        'white': sum(1 for c in cs if c.get('bg', 0) >= 0.55),
                        'candidates': cs}
        self._json_ok({'ok': True, 'index': out})

    def handle_img_prefetch(self):
        """GET /img-prefetch?cid=&sid=&kw=&limit=
        按标准选源取候选，并把 960×720 预览图下载到 img/_preview/{cid}/，
        用户点选后由 /img-apply 写入并清理该目录。"""
        q = parse_qs(urlparse(self.path).query)
        cid = (q.get('cid') or [''])[0].strip()
        sid = (q.get('sid') or [''])[0].strip()
        kw = (q.get('kw') or [''])[0].strip()
        key = ((q.get('key') or [''])[0] or cid).strip() or cid
        if not re.fullmatch(r'[a-zA-Z0-9_\-]+', key):
            key = cid
        try:
            limit = max(1, min(int((q.get('limit') or ['10'])[0]), 20))
        except ValueError:
            limit = 10
        if not re.fullmatch(r'\d+', sid) or not re.fullmatch(r'[a-zA-Z0-9_\-]+', cid):
            self._json_err(400, '参数非法'); return
        refresh = (q.get('refresh') or [''])[0] == '1'
        mode = (q.get('mode') or [''])[0].strip()
        d = os.path.join(ROOT, 'img', '_preview', key)
        meta_path = os.path.join(d, 'meta.json')
        if (not refresh) and os.path.exists(meta_path):
            try:
                with open(meta_path, encoding='utf-8') as f:
                    meta = json.load(f)
                if meta.get('sid') == sid and meta.get('v') == 2 and \
                        meta.get('candidates') and \
                        all(os.path.exists(os.path.join(d, c['local'].split('/')[-1]))
                            for c in meta['candidates']):
                    self._json_ok(meta)
                    return
            except Exception:
                pass
        source, urls = ah_pick_source(sid, kw)
        if not urls:
            self._json_err(404, '该车系暂无可用图源'); return
        os.makedirs(d, exist_ok=True)
        cands = []
        for i, u in enumerate(urls[:limit]):
            name = '%02d.webp' % i
            p = os.path.join(d, name)
            if (not os.path.exists(p)) or os.path.getsize(p) < 3000:
                try:
                    r = requests.get(ah_thumb(u), headers=AH_HEADERS, timeout=20)
                    r.raise_for_status()
                    with open(p, 'wb') as f:
                        f.write(r.content)
                except Exception:
                    continue
            bg = file_bg(p)
            cands.append({'orig': u, 'local': '/img/_preview/%s/%s' % (key, name),
                          'bg': bg, 'hint': '白底' if bg >= 0.55 else '非白底'})
        meta = {'ok': True, 'sid': sid, 'cid': cid, 'album': source, 'local': True,
                'v': 2,
                'hasMore': len(urls) > limit, 'albums': [a[1] for a in ah_albums(sid)],
                'candidates': cands}
        try:
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        self._json_ok(meta)

    def handle_img_candidates(self):
        """GET /img-candidates?sid=&kw=&cid=&limit=
        从车系外观的款型相册取图（白底图在款型相册内，不在车系默认页）。"""
        q = parse_qs(urlparse(self.path).query)
        sid = (q.get('sid') or [''])[0].strip()
        kw = (q.get('kw') or [''])[0].strip()
        cid = (q.get('cid') or [''])[0].strip()
        try:
            limit = max(1, min(int((q.get('limit') or ['10'])[0]), 20))
        except ValueError:
            limit = 10
        try:
            page = max(1, int((q.get('page') or ['1'])[0]))
        except ValueError:
            page = 1
        if not re.fullmatch(r'\d+', sid):
            self._json_err(400, 'sid非法'); return
        source, urls = ah_pick_source(sid, kw)
        albums = ah_albums(sid)
        if not urls:
            self._json_err(404, '该车系暂无可用图源，请确认 seriesid=%s' % sid); return
        start = (page - 1) * limit
        cands = []
        for u in urls[start:start + limit]:
            bg, score, hint, ok = ah_metrics(u)
            cands.append({'orig': u, 'thumb': ah_thumb(u), 'bg': bg,
                          'score': score, 'hint': hint, 'ok': ok})
        # 保持图源原始顺序，不做自动排序：角度需人工判断，避免误推荐
        if re.fullmatch(r'[a-zA-Z0-9_\-]+', cid):
            rec = {'sid': sid, 'album': source, 'candidates': [c['orig'] for c in cands]}
            with open(os.path.join(ROOT, 'img', cid + '.candidates.json'), 'w', encoding='utf-8') as f:
                json.dump(rec, f, ensure_ascii=False, indent=2)
        self._json_ok({'ok': True, 'sid': sid, 'album': source, 'page': page,
                       'hasMore': len(urls) > start + limit,
                       'albums': [a[1] for a in albums],
                       'groups': [{'name': a[1], 'total': 0} for a in albums],
                       'candidates': cands})

    def handle_img_apply(self):
        """POST /img-apply?cid=&file=&url=&sid=&album=&idx=
        下载选定原图 → 统一裁切 1440×1080 → 落盘并改写数据文件。"""
        q = parse_qs(urlparse(self.path).query)
        cid = (q.get('cid') or [''])[0].strip()
        rel = (q.get('file') or ['js/data.js'])[0].strip()
        url = (q.get('url') or [''])[0].strip()
        sid = (q.get('sid') or [''])[0].strip()
        album = (q.get('album') or [''])[0].strip()
        idx = (q.get('idx') or [''])[0].strip()
        base = os.path.basename(rel.replace('\\', '/'))
        if not re.fullmatch(r'[a-zA-Z0-9_\-]+', cid):
            self._json_err(400, 'cid非法'); return
        if not re.fullmatch(r'data[\w\-]*\.js', base):
            self._json_err(400, 'file参数非法'); return
        if not re.match(r'^https://[\w.\-]+\.(autoimg\.cn|autohome\.com\.cn)/', url):
            self._json_err(400, '只允许汽车之家图库地址'); return
        blob, err = self._download_normalize(url)
        if err:
            self._json_err(400, err); return
        new_field, err = self._commit_image(cid, base, blob, 'jpg')
        if err:
            self._json_err(500, err); return
        rec = {'sid': sid, 'album': album, 'idx': idx, 'chosen': url,
               'file': 'js/' + base, 'size': '%dx%d' % (IMG_W, IMG_H)}
        with open(os.path.join(ROOT, 'img', cid + '.chosen.json'), 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=2)
        # 写入成功后保留预采集目录，便于再次点开时秒开、可随时换图（约160KB/车，不清理）
        self._json_ok({'ok': True, 'path': new_field, 'file': 'js/' + base,
                       'size': '%dx%d' % (IMG_W, IMG_H)})

    def _download_normalize(self, url):
        """取原图 → RGB → 等比铺满后居中裁切 1440×1080 → JPEG 字节"""
        import requests
        from PIL import Image
        r = requests.get(url, headers=AH_HEADERS, timeout=30)
        r.raise_for_status()
        data = r.content
        if data[:2] != b'\xff\xd8':
            return None, '原图不是JPEG（FFD8校验失败，%dB）' % len(data)
        if len(data) < 30000:
            return None, '原图仅%dB，疑似占位图' % len(data)
        im = Image.open(io.BytesIO(data)).convert('RGB')
        if im.width < 800 or im.height < 600:
            return None, '原图尺寸仅%dx%d，低于可用阈值' % (im.width, im.height)
        scale = max(IMG_W / im.width, IMG_H / im.height)
        nw, nh = int(round(im.width * scale)), int(round(im.height * scale))
        im = im.resize((nw, nh), Image.LANCZOS)
        left, top = (nw - IMG_W) // 2, (nh - IMG_H) // 2
        im = im.crop((left, top, left + IMG_W, top + IMG_H))
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=92, optimize=True)
        return buf.getvalue(), None

    def _json_ok(self, obj):
        b = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _json_err(self, code, msg):
        b = json.dumps({'error': msg}, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)


if __name__ == '__main__':
    if not os.path.exists(CONF_PATH):
        print('缺少 ai_config.json（含api_key/model），请先创建')
        sys.exit(1)
    cfg = load_cfg()
    try:
        srv = Server(('127.0.0.1', PORT), Handler)
    except OSError:
        print('端口 %d 已被占用——服务可能已在运行，请勿重复启动。' % PORT)
        sys.exit(0)
    print('竞品情报站 + AI代理 已启动: http://localhost:%d  (模型: %s)' % (PORT, cfg.get('model')))
    srv.serve_forever()
