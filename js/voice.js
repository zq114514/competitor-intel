// 市场反馈模块 · 公开渠道口碑结构化呈现
// 只读 VOICE_* 数据，不采集、不写回其他板块
(function () {
  'use strict';

  var ST = { model: '', dim: 'all', l2: 'all', pol: 'neg', sev: 'all', topPol: 'neg', topOpen: '', page: 1, pageSize: 20 };
  // 当前阶段只保留奕派M8两个数据源，其余车型屏蔽（数据仍保留在 data_voice.js 中，仅不展示）
  var MODEL_LIST = ['奕派M8', '奕派M8（验证中心数据源）'];
  // L2 主键中文名：由《特征指标-AI.xlsx》自动生成的 l2_names.js 提供（key=官方属性ID）
  var L2NAMES = window.L2NAMES || {};
  var LIFECYCLE = { intro: '导入期', ramp: '爬坡期', stable: '稳态期' };
  var LIFECYCLE_TIP = {
    intro: '上市不足3个月，样本代表性弱，仅作问题清点',
    ramp: '上市3–6个月，样本仍在累积，占比结论需谨慎',
    stable: '上市超过6个月，样本相对充分'
  };
  var SEV = [
    { k: 'S1', name: 'S1 安全失效', def: '失控、失灵、起火、自燃、事故等危及安全', color: '#e84545' },
    { k: 'S2', name: 'S2 功能失效', def: '报错、死机、黑屏、功能无法使用、部件损坏', color: '#ff6b4a' },
    { k: 'S3', name: 'S3 体验未达标', def: '空间小、噪音、卡顿、续航打折、费用高等未达预期', color: '#e8b830' },
    { k: 'S4', name: 'S4 主观偏好', def: '造型、颜色、审美等个人偏好差异', color: '#8b9ab8' }
  ];
  var SEV_RANK = { S1: 0, S2: 1, S3: 2, S4: 3 };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function models() { return (typeof VOICE_MODELS !== 'undefined' && VOICE_MODELS) || {}; }
  function reviewsOf(m) { return ((typeof VOICE_REVIEWS !== 'undefined' && VOICE_REVIEWS) || {})[m] || []; }
  function itemsOf(m) { return ((typeof VOICE_ITEMS !== 'undefined' && VOICE_ITEMS) || {})[m] || []; }

  function lifecycleOf(meta) {
    var lc = meta.lifecycle;
    if (!lc && meta.launch) {
      var d = (new Date() - new Date(meta.launch)) / 86400000 / 30.44;
      lc = d < 3 ? 'intro' : (d < 6 ? 'ramp' : 'stable');
    }
    return lc || 'unknown';
  }

  // 样本量护栏：n<30 不得输出占比；30-100 低置信；≥100 正常
  function guardLevel(n) {
    if (n < 30) return { level: 0, text: '样本不足，仅列清单不出占比' };
    if (n < 100) return { level: 1, text: '低置信（n<100），占比仅供参考' };
    return { level: 2, text: '样本量满足占比输出条件' };
  }

  function render() {
    var host = document.getElementById('app');
    if (!host) return;
    var all = models();
    var ids = Object.keys(all);
    if (!ST.model || (MODEL_LIST.indexOf(ST.model) < 0 && !all[ST.model])) ST.model = all['奕派M8'] ? '奕派M8' : (ids[0] || MODEL_LIST[0]);
    var has = !!all[ST.model];
    var meta = all[ST.model] || {};
    var revs = has ? reviewsOf(ST.model) : [];
    var items = has ? itemsOf(ST.model) : [];
    var n = revs.length;
    var g = guardLevel(n);

    // 统计：每个维度的负向/正向条目数与最高严重度
    var stat = {};
    DOMAINS.forEach(function (d) { stat[d.key] = { neg: 0, pos: 0, top: null }; });
    items.forEach(function (it) {
      var s = stat[it.dim];
      if (!s) return;
      if (it.pol === 'neg') {
        s.neg++;
        if (!s.top || SEV_RANK[it.sev] < SEV_RANK[s.top]) s.top = it.sev;
      } else if (it.pol === 'pos') s.pos++;
    });

    var tkey = ST.topPol === 'pos' ? 'pos' : 'neg';
    var topDims = DOMAINS.filter(function (d) { return stat[d.key][tkey] > 0; })
      .sort(function (a, b) { return stat[b.key][tkey] - stat[a.key][tkey]; });

    var lc = lifecycleOf(meta);
    // 百分比分母＝当前极性的条目总数（一条口碑可析出多条），不能用口碑数做分母
    var nEnt = DOMAINS.reduce(function (a, d) { return a + (stat[d.key][tkey] || 0); }, 0) || 1;
    var rate = function (c) {
      return g.level === 0 ? '—' : (c / nEnt * 100).toFixed(1) + '%';
    };
    // 横轴上限：按最高提及率向上取整到 10%，保证柱长可比
    var maxRate = (g.level !== 0 && topDims.length) ? stat[topDims[0].key][tkey] / nEnt * 100 : 0;
    var axisMax = Math.max(10, Math.ceil(maxRate / 10) * 10);

    // 26维分布：组行式胶囊，无反馈维度折叠
    var matrix = DOMAIN_GROUPS.map(function (grp) {
      var ds = DOMAINS.filter(function (d) { return d.group === grp.key; });
      var on = ds.filter(function (d) { return stat[d.key].neg > 0 || stat[d.key].pos > 0; })
        .sort(function (a, b) {
          if (stat[b.key].neg !== stat[a.key].neg) return stat[b.key].neg - stat[a.key].neg;
          return stat[b.key].pos - stat[a.key].pos;
        });
      var off = ds.filter(function (d) { return stat[d.key].neg === 0 && stat[d.key].pos === 0; });
      var pills = on.map(function (d) {
        var s = stat[d.key];
        var cls = d.key === ST.dim ? ' on' : '';
        var col = s.neg > 0 ? (SEV.filter(function (x) { return x.k === s.top; })[0] || SEV[2]).color : '#52c878';
        return '<button class="vx-pill' + cls + '" data-d="' + d.key + '" style="--c:' + col + '"' +
          ' title="' + esc(d.name) + '：抱怨 ' + s.neg + ' 条 / 认可 ' + s.pos + ' 条">' +
          esc(d.name) + (s.neg > 0 ? '<b class="n">' + s.neg + '</b>' : '') +
          (s.pos > 0 ? '<b class="p">' + s.pos + '</b>' : '') + '</button>';
      }).join('');
      var offPill = off.length ? '<span class="vx-pill off" title="' +
        esc(off.map(function (d) { return d.name; }).join('、')) + '">' + off.length + ' 维无反馈</span>' : '';
      return '<div class="vx-grp"><div class="vx-grp-h" style="color:' + grp.color + '">' + esc(grp.name) + '</div>' +
        '<div class="vx-grp-b">' + pills + offPill + '</div></div>';
    }).join('');

    // 清单
    var list = items.filter(function (it) {
      if (ST.pol !== 'all' && it.pol !== ST.pol) return false;
      if (ST.dim !== 'all' && it.dim !== ST.dim) return false;
      if (ST.l2 !== 'all' && it.l2 !== ST.l2) return false;
      if (ST.sev !== 'all' && it.sev !== ST.sev) return false;
      return true;
    }).slice().sort(function (a, b) {
      var ra = SEV_RANK[a.sev] == null ? 9 : SEV_RANK[a.sev];
      var rb = SEV_RANK[b.sev] == null ? 9 : SEV_RANK[b.sev];
      if (ra !== rb) return ra - rb;
      return String(b.rid).localeCompare(String(a.rid));
    });
    var revMap = {};
    revs.forEach(function (r) { revMap[r.rid] = r; });

    // 分页：totalPages 边界收敛 + 分页条
    var total = list.length;
    var pageSize = ST.pageSize || 20;
    var totalPages = Math.max(1, Math.ceil(total / pageSize));
    if (ST.page > totalPages) ST.page = totalPages;
    if (ST.page < 1) ST.page = 1;
    var start = (ST.page - 1) * pageSize;
    var pageList = list.slice(start, start + pageSize);

    var rows = pageList.map(function (it) {
      var r = revMap[it.rid] || {};
      var dname = (DOMAINS.filter(function (d) { return d.key === it.dim; })[0] || {}).name || it.dim;
      var l2name = (it.l2 && it.l2 !== 'other' && it.l2 !== 'config_gap' && L2NAMES[it.l2])
        ? (' · ' + L2NAMES[it.l2]) : '';
      var sev = SEV.filter(function (x) { return x.k === it.sev; })[0];
      var polTxt = it.pol === 'neg' ? '抱怨' : '认可';
      return '<div class="vx-item' + (it.pol === 'neg' ? '' : ' pos') + '">' +
        '<div class="vx-item-h">' +
        '<span class="vx-model">' + esc(ST.model) + '</span>' +
        '<span class="vx-dim">' + esc(dname + l2name) + '</span>' +
        (sev ? '<span class="vx-sev" style="--c:' + sev.color + '">' + esc(sev.name) + '</span>' : '') +
        '<span class="vx-pol">' + polTxt + '</span>' +
        '<span class="vx-meta">' + esc(r.ver || '') + ' · ' + esc(r.dt || '') +
        (r.score ? ' · 评分 ' + esc(r.score) : '') + '</span>' +
        (r.url ? '<a class="vx-src" href="' + esc(r.url) + '" target="_blank" rel="noopener">原文</a>' : '') +
        '</div>' +
        '<div class="vx-item-t">' + esc(it.k || it.t) + (it.c > 1 ? '<span class="vx-c">同条口碑另提及 ' + (it.c - 1) + ' 处</span>' : '') +
        (it.t && it.t !== it.k ? '<details class="vx-more"><summary>展开原文</summary><div class="vx-full">' + esc(it.t) + '</div></details>' : '') +
        '</div>' +
        '</div>';
    }).join('') || '<div class="vx-empty">当前筛选无条目</div>';

    // 分页条
    var pager = '';
    if (total > pageSize) {
      var pg = ST.page;
      var pages = [];
      // 页码窗口：当前页 ±2，总不超过 totalPages
      var half = 2;
      var lo = Math.max(1, pg - half);
      var hi = Math.min(totalPages, lo + half * 2);
      lo = Math.max(1, hi - half * 2);
      if (lo > 1) { pages.push(1); if (lo > 2) pages.push('…'); }
      for (var i = lo; i <= hi; i++) pages.push(i);
      if (hi < totalPages) { if (hi < totalPages - 1) pages.push('…'); pages.push(totalPages); }
      var btn = function (label, page, cls) {
        return '<button class="vx-pg ' + (cls || '') + '" data-p="' + page + '">' + esc(label) + '</button>';
      };
      var pgHtml = pages.map(function (p) {
        if (p === '…') return '<span class="vx-pg dots">…</span>';
        return btn(String(p), p, p === pg ? 'on' : '');
      }).join('');
      pager = '<div class="vx-pager">' +
        btn('‹ 上一页', pg - 1, pg <= 1 ? 'disabled' : '') + pgHtml +
        btn('下一页 ›', pg + 1, pg >= totalPages ? 'disabled' : '') +
        '<span class="vx-pg-info">共 ' + total + ' 条 · 第 ' + pg + '/' + totalPages + ' 页</span>' +
        '</div>';
    }

    var dimLabel = ST.dim === 'all' ? '全部维度' : (DOMAINS.filter(function (d) { return d.key === ST.dim; })[0] || {}).name;

    // L2 细分筛选：该维度任一条目带 L2 标签时出现
    var l2Pills = '';
    if (ST.dim !== 'all') {
      var l2c = {};
      items.forEach(function (it) {
        if (it.dim !== ST.dim || !it.l2) return;
        if (ST.pol !== 'all' && it.pol !== ST.pol) return;
        l2c[it.l2] = (l2c[it.l2] || 0) + 1;
      });
      var l2k = Object.keys(l2c).sort(function (a, b) { return l2c[b] - l2c[a]; });
      if (l2k.length) {
        l2Pills = '<div class="vx-filters" style="margin-top:8px"><span class="vx-hint">L2 细分</span>' +
          '<button class="vx-f' + (ST.l2 === 'all' ? ' on' : '') + '" data-l2="all">全部</button>' +
          l2k.map(function (k) {
            return '<button class="vx-f' + (ST.l2 === k ? ' on' : '') + '" data-l2="' + k + '">' +
              esc(L2NAMES[k] || k) + '（' + l2c[k] + '）</button>';
          }).join('') + '</div>';
      }
    }

    host.innerHTML =
      '<div class="vx">' +
      '<div class="vx-head">' +
      '<div class="vx-title">公开市场反馈<span class="vx-sub">车主口碑结构化</span></div>' +
      '<div class="vx-kpis">' +
      '<div class="vx-kpi"><b>' + n + '</b><span>口碑条数</span></div>' +
      '<div class="vx-kpi"><b>' + items.filter(function (x) { return x.pol === 'neg'; }).length + '</b><span>抱怨条目</span></div>' +
      '<div class="vx-kpi"><b>' + DOMAINS.filter(function (d) { return stat[d.key].neg + stat[d.key].pos > 0; }).length + '</b><span>涉及维度</span></div>' +
      '<div class="vx-kpi"><b>' + esc(meta.window ? meta.window.from + '~' + meta.window.to : '—') + '</b><span>数据窗口</span></div>' +
      '</div>' +
      '<label class="vx-pick"><span>车型</span><select id="vxModel">' +
      MODEL_LIST.map(function (m) {
        return '<option value="' + esc(m) + '"' + (m === ST.model ? ' selected' : '') + '>' + esc(m) + (all[m] ? '' : '（未接入）') + '</option>';
      }).join('') +
      '</select></label>' +
      '</div>' +
      '<div class="vx-tags">' +
      (has ? '' : '<span class="vx-tag warn">该车型口碑数据尚未接入，导入后自动呈现</span>') +
      '<span class="vx-tag lc-' + lc + '">' + (LIFECYCLE[lc] || '周期未知') + ' · ' + esc(LIFECYCLE_TIP[lc] || '') + '</span>' +
      '<span class="vx-tag ' + (g.level === 2 ? 'ok' : 'warn') + '">' + esc(g.text) + '</span>' +
      '<span class="vx-tag">来源：汽车之家车主口碑（单渠道）</span>' +
      (meta.launch ? '<span class="vx-tag">上市 ' + esc(meta.launch) + '</span>' : '') +
      (has ? (meta.aiReviewed && meta.aiReviewed === meta.updated
        ? '<span class="vx-tag ' + (meta.aiScope === 'full' || meta.aiScope === 'neg-full' ? 'ok' : 'warn') + '">AI标注：' + (meta.aiScope === 'full' ? '全量' : (meta.aiScope === 'neg-full' ? '抱怨全量' : (meta.aiScope === 'partial' ? '部分覆盖' : '规则层未标注'))) + (meta.aiCov ? ' ' + esc(meta.aiCov) : '') + ' ' + esc(meta.aiReviewed) + '</span>'
        : '<span class="vx-tag warn">待AI复核：数据更新后尚未完成语义标注</span>') : '') +
      '</div>' +

      '<div class="vx-sec"><div class="vx-sec-h">TOP ' + (tkey === 'neg' ? '抱怨' : '认可') + '维度<span class="vx-hint">柱长按提及率（占口碑条数）</span></div>' +
      '<div class="vx-filters">' +
      '<button class="vx-f' + (tkey === 'neg' ? ' on' : '') + '" data-k="topPol" data-v="neg">抱怨</button>' +
      '<button class="vx-f' + (tkey === 'pos' ? ' on' : '') + '" data-k="topPol" data-v="pos">认可</button>' +
      '</div>' +
      '<div class="vx-top">' + topDims.slice(0, 8).map(function (d, i) {
        var s = stat[d.key];
        var p = g.level === 0 ? 0 : s[tkey] / nEnt * 100;
        var w = axisMax ? p / axisMax * 100 : 0;
        // tip：抱怨柱取 top_neg_tip，认可柱取 top_pos_tip
        var dimNegTip = '', dimPosTip = '';
        var summ = (typeof VOICE_SUMMARY !== 'undefined' && VOICE_SUMMARY && VOICE_SUMMARY[ST.model]) || null;
        if (summ) {
          var allD = (summ.all_dims || []).filter(function (x) { return x.dim === d.key; })[0];
          if (allD) { dimNegTip = allD.top_neg_tip || ''; dimPosTip = allD.top_pos_tip || ''; }
        }
        var tipText = (tkey === 'neg' ? dimNegTip : dimPosTip) || '';
        var tipColor = tkey === 'neg' ? '#ff8f8f' : '#7ee0a2';
        var title = d.name + '：' + s[tkey] + ' 条';
        if (tipText) title += '｜主要' + (tkey === 'neg' ? '抱怨' : '认可') + '：' + tipText;
        // L2 展开：该维度存在 L2 标签即可展开，按条数从高到低
        var canL2 = items.some(function (it) { return it.dim === d.key && it.l2; });
        var open = canL2 && ST.topOpen === d.key;
        var caret = canL2 ? ' <i class="vx-top-x" data-x="' + d.key + '" title="展开/收起 L2 分布">' + (open ? '▾' : '▸') + '</i>' : '';
        var l2block = '';
        if (open) {
          var l2c = {};
          items.forEach(function (it) {
            if (it.dim !== d.key || !it.l2 || it.pol !== tkey) return;
            l2c[it.l2] = (l2c[it.l2] || 0) + 1;
          });
          var l2k = Object.keys(l2c).sort(function (a, b) { return l2c[b] - l2c[a]; });
          var den = s[tkey] || 1;
          l2block = '<div class="vx-top-l2' + (tkey === 'pos' ? ' pos' : '') + '">' + l2k.map(function (k) {
            var c2 = l2c[k], pc = c2 / den * 100;
            return '<div class="vx-top-l2r"><span class="vx-top-l2n">' + esc(L2NAMES[k] || k) + '</span>' +
              '<span class="vx-top-l2b"><i style="width:' + pc.toFixed(1) + '%"></i></span>' +
              '<span class="vx-top-l2v">' + c2 + ' 条 · 占本维 ' + pc.toFixed(0) + '%</span></div>';
          }).join('') + '</div>';
        }
        return '<div class="vx-top-row' + (canL2 ? ' has-l2' : '') + '" data-dim="' + d.key + '"' + (canL2 ? ' data-x="' + d.key + '"' : '') + ' title="' + esc(title) + '">' +
          '<span class="vx-top-i">' + (i + 1) + '</span>' +
          '<span class="vx-top-n">' + esc(d.name) + caret + '</span>' +
          '<span class="vx-top-bar"><i style="width:' + w.toFixed(1) + '%"></i></span>' +
          '<span class="vx-top-v">' + s[tkey] + ' 条 · ' + rate(s[tkey]) + (canL2 ? ' <i class="vx-top-go" data-go="' + d.key + '">明细</i>' : '') + '</span>' +
          (tipText ? '<span class="vx-top-tip" style="color:' + tipColor + '">' + esc(tipText) + '</span>' : '') +
          '</div>' + l2block;
      }).join('') + '</div>' +
      '<div class="vx-axis-cap">横轴 0–' + axisMax + '%（分母 ' + nEnt + ' 条' + (tkey === 'pos' ? '认可' : '抱怨') + '条目，分档刻度）</div></div>' +

      '<div class="vx-sec" id="vxDims"><div class="vx-sec-h">维度分布<span class="vx-hint">红色＝抱怨，绿色＝认可</span></div>' +
      '<div class="vx-matrix">' + matrix + '</div>' +
      '<div class="vx-legend">' + SEV.map(function (s) {
        return '<span><i style="background:' + s.color + '"></i>' + esc(s.name) + '</span>';
      }).join('') + '<span class="vx-legend-note">胶囊内红数为抱怨条目数（颜色取该维度最高严重度），绿数为认可条目数</span></div></div>' +

      '<div id="voiceSummarySlot"></div>' +

      '<div class="vx-sec"><div class="vx-sec-h">反馈清单' +
      '<span class="vx-hint">' + esc(dimLabel) + ' · ' + list.length + ' 条</span></div>' +
      '<div class="vx-filters">' +
      '<select class="vx-dim-sel" id="vxDimSel">' +
      '<option value="all"' + (ST.dim === 'all' ? ' selected' : '') + '>全部维度</option>' +
      DOMAINS.map(function (d) {
        var o = stat[d.key] || { neg: 0, pos: 0 };
        // 与当前极性口径一致：抱怨只看抱怨数，认可只看认可数，全部才相加
        var cnt = ST.pol === 'all' ? (o.neg + o.pos) : (o[ST.pol] || 0);
        return '<option value="' + d.key + '"' + (ST.dim === d.key ? ' selected' : '') + '>' + esc(d.name) + '（' + cnt + '）</option>';
      }).join('') +
      '</select>' +
      '<span class="vx-sep"></span>' +
      '<button class="vx-f' + (ST.pol === 'neg' ? ' on' : '') + '" data-k="pol" data-v="neg">抱怨</button>' +
      '<button class="vx-f' + (ST.pol === 'pos' ? ' on' : '') + '" data-k="pol" data-v="pos">认可</button>' +
      '<button class="vx-f' + (ST.pol === 'all' ? ' on' : '') + '" data-k="pol" data-v="all">全部</button>' +
      (ST.pol === 'pos' ? '' : '<span class="vx-sep"></span>' +
        '<button class="vx-f' + (ST.sev === 'all' ? ' on' : '') + '" data-k="sev" data-v="all">全部严重度</button>' +
        SEV.map(function (s) {
        return '<button class="vx-f' + (ST.sev === s.k ? ' on' : '') + '" data-k="sev" data-v="' + s.k + '" title="' + esc(s.def) + '">' + s.k + '</button>';
      }).join('')) +
      '</div>' + l2Pills +
      '<div class="vx-list">' + rows + '</div>' + pager + '</div>' +

      '<details class="vx-note"><summary>口径说明</summary><div>' +
      '<p>编码单元为「一条口碑 × 一个维度 × 一个极性」，同一口碑内重复提及不重复计权。维度归属采用规则词典匹配，可在录入台人工复核。</p>' +
      '<p>严重度按判定树自上而下取首个命中：' + SEV.map(function (s) { return s.name + '（' + s.def + '）'; }).join('；') + '。</p>' +
      '<p>样本量护栏：n<30 只列清单不出占比；30≤n<100 标低置信；n≥100 正常输出。</p>' +
      '<p class="vx-warn">公开口碑存在幸存者偏差与营销内容干扰，认可度高不等于无缺陷，尤其不能替代质量数据；本模块只作市场感知与目标假设，不作质量结论。</p>' +
      '</div></details>' +

      '</div>';

    bind();

    // 反馈清单维度下拉选择器
    var dimSel = document.getElementById('vxDimSel');
    if (dimSel) {
      dimSel.onchange = function () {
        ST.dim = this.value;
        ST.l2 = 'all';
        render();
        if (ST.dim !== 'all') scrollToFirstItem();
      };
    }

    // 研判子版块插入 slot（后端 rule-based 生成，前端只读渲染）——放 bind() 之后、try-catch 包住，避免研判错误阻断 voice 核心渲染
    try {
      var slot = document.getElementById('voiceSummarySlot');
      if (slot && typeof window.renderVoiceSummary === 'function') {
        slot.innerHTML = window.renderVoiceSummary(ST.model) || '';
      }
      if (typeof window.bindVoiceSummaryQA === 'function') {
        window.bindVoiceSummaryQA(function () { return ST.model; });
      }
    } catch (e) {
      console.error('[voice_summary] 渲染异常，已跳过', e);
    }
  }

  function scrollToFirstItem() {
    var t = document.getElementById('vxDims') || document.querySelector('.vx-item') || document.querySelector('.vx-list');
    if (!t) return;
    var top = t.getBoundingClientRect().top + window.pageYOffset - 56;
    window.scrollTo({ top: top, behavior: 'smooth' });
  }

  function bind() {
    document.querySelectorAll('.vx-pill[data-d]').forEach(function (el) {
      el.onclick = function () {
        var d = el.dataset.d;
        ST.dim = ST.dim === d ? 'all' : d;
        ST.l2 = 'all';
        ST.page = 1;
        render();
        if (ST.dim !== 'all') scrollToFirstItem();
      };
    });
    document.querySelectorAll('.vx-top-x').forEach(function (el) {
      el.onclick = function (e) {
        e.stopPropagation();            // 只展开/收起 L2，不触发维度跳转
        ST.topOpen = ST.topOpen === el.dataset.x ? '' : el.dataset.x;
        render();
      };
    });
    document.querySelectorAll('.vx-top-row').forEach(function (el) {
      el.onclick = function () {
        // 有 L2 的维度：整行点击＝展开/收起 L2 分布；明细跳转走右侧「明细」
        if (el.dataset.x) {
          ST.topOpen = ST.topOpen === el.dataset.x ? '' : el.dataset.x;
          render();
          return;
        }
        ST.dim = ST.dim === el.dataset.dim ? 'all' : el.dataset.dim;
        ST.l2 = 'all';
        ST.page = 1;
        render();
        if (ST.dim !== 'all') scrollToFirstItem();
      };
    });
    document.querySelectorAll('.vx-top-go').forEach(function (el) {
      el.onclick = function (e) {
        e.stopPropagation();
        ST.dim = el.dataset.go;
        ST.l2 = 'all';
        ST.page = 1;
        render();
        scrollToFirstItem();
      };
    });
    document.querySelectorAll('.vx-f').forEach(function (el) {
      el.onclick = function () {
        if (!el.dataset.k) return;   // L2 细分按钮走独立绑定
        ST[el.dataset.k] = el.dataset.v;
        if (el.dataset.k === 'pol' && el.dataset.v === 'pos') ST.sev = 'all';
        ST.page = 1;
        render();
      };
    });
    document.querySelectorAll('.vx-f[data-l2]').forEach(function (el) {
      el.onclick = function () {
        ST.l2 = el.dataset.l2;
        ST.page = 1;
        render();
      };
    });
    var sel = document.getElementById('vxModel');
    if (sel) sel.onchange = function () {
      ST.model = this.value;
      ST.dim = 'all';
      ST.l2 = 'all';
      ST.sev = 'all';
      ST.page = 1;
      render();
    };
    // 分页事件委托
    document.addEventListener('click', function (e) {
      var t = e.target;
      if (t && t.classList && t.classList.contains('vx-pg') && t.classList.contains('on') === false && t.classList.contains('disabled') === false) {
        var p = parseInt(t.dataset.p, 10);
        if (!isNaN(p) && p >= 1) {
          ST.page = p;
          render();
          // 滚回清单顶部
          var list = document.querySelector('.vx-list');
          if (list) { var top = list.getBoundingClientRect().top + window.pageYOffset - 56; window.scrollTo({ top: top, behavior: 'smooth' }); }
        }
      }
    });
  }

  window.renderVoice = render;
})();
