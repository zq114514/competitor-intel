// 舆情研判子版块 · 只读 VOICE_SUMMARY（后端 import_voice.py 规则化生成）
// AI 问答复用板块级接口 window.LarkAI（serve.py /ai 代理），界面复用 style.css 的 ai-ask 样式
(function () {
  'use strict';

  var SEV_COLOR = { S1: '#ff8f8f', S2: '#ff9a5c', S3: '#ffce7a', S4: '#8b9ab8' };
  var QA_HIST = []; // {q,a} 多轮追问上下文

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function nameOf(dim) {
    for (var i = 0; i < (typeof DOMAINS !== 'undefined' && DOMAINS ? DOMAINS.length : 0); i++) {
      if (DOMAINS[i].key === dim) return DOMAINS[i].name;
    }
    return dim;
  }

  function levelLabel(l) {
    return { urgent: '紧急处置', painpoint: '体验短板', bright: '口碑亮点', low: '观察' }[l] || l;
  }

  function renderGrp(key, title, arr) {
    if (!arr || !arr.length) return '';
    var rows = arr.map(function (d) {
      var sevTxt = [];
      if (d.s1) sevTxt.push('S1·' + d.s1);
      if (d.s2) sevTxt.push('S2·' + d.s2);
      if (d.s3) sevTxt.push('S3·' + d.s3);
      return '<div class="vs-row">' +
        '<span class="nm">' + esc(nameOf(d.dim)) + '</span>' +
        '<span class="sug">' + esc(d.suggestion) + '</span>' +
        '<span class="meta"><b>' + d.score + '</b>分 · 抱怨' + d.neg + '/认可' + d.pos +
        (sevTxt.length ? ' · ' + sevTxt.join(' ') : '') + '</span>' +
        '</div>';
    }).join('');
    return '<div class="vs-grp ' + key + '">' +
      '<div class="vs-grp-h">' + esc(title) + '<span class="vs-grp-n">' + arr.length + ' 维</span></div>' + rows + '</div>';
  }

  function renderTable(all) {
    var rows = all.slice(0, 12).map(function (d) {
      var top = d.top_sev ? '<span style="color:' + (SEV_COLOR[d.top_sev] || '#8b9ab8') + '">' + d.top_sev + '</span>' : '—';
      return '<tr><td class="lvl ' + (d.level === 'painpoint' ? 'pain' : d.level) + '">' + esc(levelLabel(d.level)) + '</td>' +
        '<td>' + esc(nameOf(d.dim)) + '</td><td>' + d.score + '</td>' +
        '<td>' + d.neg + ' / ' + d.pos + '</td><td>' + (d.pol_ratio * 100).toFixed(0) + '%</td><td>' + top + '</td></tr>';
    }).join('');
    return '<details class="vs-more"><summary>全部维度排序（前 12）与口径说明</summary>' +
      '<table class="vs-table"><thead><tr><th>档位</th><th>维度</th><th>加权分</th><th>抱怨/认可</th><th>认可占比</th><th>最高严重度</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table>' +
      '<div class="vs-note">' + esc('口径：加权分＝Σ(严重度权重 S1=4/S2=3/S3=2/S4=1)×生命周期护栏÷口碑数×100；认可占比＝认可÷(认可+抱怨)。') +
      (s_note || '') + '</div></details>';
  }

  // ===== AI 问答：复用板块级 ai-ask 样式 + LarkAI 流式接口 =====
  function buildQaPrompt(model, q) {
    var s = (typeof VOICE_SUMMARY !== 'undefined' && VOICE_SUMMARY[model]) || {};
    var hist = QA_HIST.length ? '【上轮问答】问：' + QA_HIST[QA_HIST.length - 1].q + '\n答（节选）：' + QA_HIST[QA_HIST.length - 1].a.slice(0, 600) + '\n\n' : '';
    return '你是汽车市场舆情分析师，服务对象是整车性能集成工程师与其领导。以下为本站规则化生成的【' + model + ' 公开口碑研判 JSON】，仅依据这份数据回答，不得编造 JSON 之外的数字与案例；需下钻具体口碑原文时，引导用户到上方"反馈清单"筛选对应维度。\n\n' +
      '【研判 JSON】\n' + JSON.stringify(s, null, 1).slice(0, 5000) + '\n\n' +
      hist + '【用户问题】' + q + '\n\n' +
      '请结构化回答（400字内）：①一句话结论；②分点依据（引用 JSON 中的维度/条数/严重度）；③行动建议。';
  }

  function mountQA(modelGetter) {
    var bar = document.getElementById('vsQaBar');
    if (!bar) return;
    if (!(window.LarkAI && window.LarkAI.enabled())) { bar.style.display = 'none'; return; }
    var input = bar.querySelector('[data-askinput]');
    var btn = bar.querySelector('[data-askbtn]');
    var resp = bar.querySelector('.ai-ask-resp');
    var submit = async function () {
      var q = input.value.trim();
      if (!q) return;
      input.value = ''; input.disabled = true; btn.disabled = true;
      var card = document.createElement('div');
      card.className = 'ai-ask-card';
      card.innerHTML = '<div class="ai-ask-q">问：' + esc(q) + '</div><div class="ai-ask-a"></div>';
      resp.prepend(card);
      var body = card.querySelector('.ai-ask-a');
      var stopT = window.aiLoading ? window.aiLoading(body, '正在生成研判解读…') : function () {};
      var acc = '', first = true;
      try {
        await window.LarkAI.chat(buildQaPrompt(modelGetter(), q), null, function (d) {
          if (first) { first = false; stopT(); }
          acc += d;
          body.innerHTML = esc(acc) + '<span class="ai-ask-cursor">▌</span>';
        });
        stopT();
        body.innerHTML = esc(acc);
        QA_HIST.push({ q: q, a: acc });
        if (QA_HIST.length > 5) QA_HIST.shift();
      } catch (e) {
        stopT();
        body.classList.add('ai-err');
        body.textContent = '调用失败：' + e.message;
      }
      input.disabled = false; btn.disabled = false; input.focus();
    };
    btn.addEventListener('click', submit);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') submit(); });
    bar.querySelectorAll('[data-q]').forEach(function (b) {
      b.addEventListener('click', function () { input.value = b.dataset.q; submit(); });
    });
  }

  var s_note = '';
  function renderSummary(model) {
    var all = (typeof VOICE_SUMMARY !== 'undefined' && VOICE_SUMMARY) || {};
    var s = all[model];
    if (!s) return '';
    s_note = (s.note || '') ? ' ' + s.note : '';
    var kpis =
      '<div class="vs-kpi danger"><b>' + s.s1_total + '</b>S1</div>' +
      '<div class="vs-kpi danger"><b>' + s.s2_total + '</b>S2</div>' +
      '<div class="vs-kpi"><b>' + s.s3_total + '</b>S3</div>' +
      '<div class="vs-kpi"><b>' + s.sample_size + '</b>条口碑</div>' +
      '<div class="vs-kpi" title="' + (s.pos_total ? '认可÷(认可+抱怨)' : '该数据源仅导出抱怨项，无认可样本，无法计算认可占比') + '"><b>' +
        (s.pos_total ? (s.polarity_ratio * 100).toFixed(0) + '%' : '—') + '</b>认可占比</div>' +
      '<div class="vs-kpi">' + esc(s.lifecycle_label) + '</div>';
    var qaBar =
      '<div class="ai-ask" id="vsQaBar">' +
      '<div class="ai-ask-row">' +
      '<span class="ai-ask-ico">🤖</span>' +
      '<input class="ai-ask-input" placeholder="问AI · 研判解读 / 短板归因 / 汇报话术…" data-askinput>' +
      '<button class="ai-ask-btn" data-askbtn>提问</button>' +
      '</div>' +
      '<div class="ai-ask-tip">基于本车研判 JSON（规则化生成）由豆包大模型解读 · 结果供参考，不作质量结论</div>' +
      '<div class="ai-ask-resp"></div>' +
      '</div>';
    return '<details class="vs">' +
      '<summary><div class="vs-head">' +
      '<span class="vs-title">舆情研判</span>' +
      '<span class="vs-sub">规则化生成 · ' + esc(s.generated_at) + '</span>' +
      '<span class="vs-arrow">▶</span>' +
      '</div>' +
      '<div class="vs-line">' + esc(s.exec_summary) + '</div>' +
      '<div class="vs-kpis">' + kpis + '</div></summary>' +
      '<div class="vs-body">' +
      renderGrp('urgent', '紧急处置（含 S1/S2）', s.urgent_dims) +
      renderGrp('pain', '体验短板（高频 S3）', s.pain_dims) +
      renderGrp('bright', '口碑亮点', s.bright_dims) +
      renderTable(s.all_dims || []) +
      qaBar +
      '</div></details>';
  }

  window.renderVoiceSummary = renderSummary;
  window.bindVoiceSummaryQA = mountQA;
})();
