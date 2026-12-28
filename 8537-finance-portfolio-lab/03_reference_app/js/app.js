/* 恒远财富实验室 · 状态与交互层（数据经 data.js 注入，无 fetch、无外部依赖） */
(function () {
  'use strict';
  const D = window.FINANCE_DATA;
  const M = window.PortfolioMetrics;
  const C = window.PortfolioCharts;
  const P = D.params;
  const $ = id => document.getElementById(id);

  const defaultRaw = () => ({
    principal: String(P.principal_default),
    years: String(P.years_default),
    monthly_contrib: String(P.monthly_contrib_default),
    inflation_pct: P.inflation_default_pct.toFixed(1)
  });

  const state = {
    raw: defaultRaw(),
    inputs: { principal: P.principal_default, years: P.years_default, monthly_contrib: P.monthly_contrib_default, inflation_pct: P.inflation_default_pct },
    level: 'R3',
    fee_low: false,
    visible: { nominal: true, real: true, invested: true },
    quizAnswers: Array(8).fill(null),
    quizResult: null,
    plans: { A: null, B: null, C: null },
    lastValid: true
  };

  let currentSnap = null;
  let chartGeom = null;

  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function makeSnapshot() {
    const inputs = Object.assign({}, state.inputs);
    const alloc = M.allocationFor(state.level, D.presets);
    const fee_pct = state.fee_low ? P.fee_low_pct : P.fee_high_pct;
    const gross = alloc.gross_return_pct;
    const series = M.buildSeries({ principal: inputs.principal, monthly_contrib: inputs.monthly_contrib, years: inputs.years, gross_return_pct: gross, fee_pct, inflation_pct: inputs.inflation_pct });
    const fee_low = M.feeComparison({ principal: inputs.principal, monthly_contrib: inputs.monthly_contrib, years: inputs.years, gross_return_pct: gross, fee_low_pct: P.fee_low_pct, fee_high_pct: P.fee_high_pct });
    return {
      level: alloc.level, name: alloc.name, inputs, alloc, gross_return_pct: gross, fee_pct, net_return_pct: gross - fee_pct,
      final: series[series.length - 1], series, fee_low, fee_high: { fv: fee_low.fv_high },
      fee_low_pct: P.fee_low_pct, fee_high_pct: P.fee_high_pct,
      inflation_pct: inputs.inflation_pct
    };
  }

  function syncPairs(activeId) {
    const map = [['principal', 'principal-num', 'principal-range'], ['years', 'years-num', 'years-range'], ['monthly_contrib', 'contrib-num', 'contrib-range'], ['inflation_pct', 'inflation-num', 'inflation-range']];
    for (const [k, nId, rId] of map) {
      for (const id of [nId, rId]) {
        const el = $(id);
        if (id !== activeId && el.value !== String(state.raw[k])) el.value = state.raw[k];
      }
    }
  }

  function renderErrorField(field, err) {
    const map = { principal: ['principal-num', 'fg-principal'], years: ['years-num', 'fg-years'], monthly_contrib: ['contrib-num', 'fg-monthly_contrib'], inflation_pct: ['inflation-num', 'fg-inflation_pct'] };
    const [nId, gId] = map[field];
    $(nId).classList.toggle('is-invalid', !!err);
    $(nId).setAttribute('aria-invalid', err ? 'true' : 'false');
    $('err-' + field).textContent = err || '';
    $(gId).classList.toggle('has-error', !!err);
  }

  function render() {
    const v = M.validateInputs(state.raw, P);
    state.lastValid = v.ok;
    for (const f of ['principal', 'years', 'monthly_contrib', 'inflation_pct']) renderErrorField(f, v.errors[f]);
    const sumEl = $('validation-summary');
    if (!v.ok) {
      sumEl.hidden = false;
      sumEl.textContent = '输入校验未通过：' + Object.values(v.errors).join('；') + '（曲线与指标已保留最近一次有效结果，未产生 NaN）';
    } else { sumEl.hidden = true; sumEl.textContent = ''; }
    const nb = $('notice-bar');
    if (v.notices.length) { nb.hidden = false; nb.textContent = v.notices.join('；'); } else { nb.hidden = true; nb.textContent = ''; }
    syncPairs(state.activeInputId || '');
    if (v.ok) state.inputs = v.values;

    currentSnap = makeSnapshot();
    const s = currentSnap;
    $('kpi-level').textContent = `${s.level} · ${s.name}`;
    $('kpi-fv').textContent = '¥' + M.fmtMoney(s.final.nominal, 2);
    $('kpi-fv').dataset.value = s.final.nominal.toFixed(2);
    $('kpi-real').textContent = '¥' + M.fmtMoney(s.final.real, 2);
    $('kpi-real').dataset.value = s.final.real.toFixed(2);
    $('kpi-invested').textContent = '¥' + M.fmtMoney(s.final.invested, 2);
    $('kpi-invested').dataset.value = s.final.invested.toFixed(2);
    $('kpi-net').textContent = s.net_return_pct.toFixed(2) + '%';
    $('kpi-net').dataset.value = s.net_return_pct.toFixed(2);
    $('kpi-sub').textContent = `毛收益假设 ${s.gross_return_pct.toFixed(2)}% − 管理费 ${s.fee_pct.toFixed(2)}%`;
    $('kpi-infl-note').textContent = `按 ${s.inputs.inflation_pct.toFixed(2)}% 通胀折现（今日购买力）`;

    document.querySelectorAll('.risk-btn').forEach(b => b.setAttribute('aria-pressed', b.dataset.level === state.level ? 'true' : 'false'));
    $('fee-low-switch').checked = state.fee_low;

    C.renderDonut($('alloc-donut'), s.alloc, M);
    document.querySelectorAll('.alloc-item').forEach(li => {
      const k = li.dataset.asset;
      li.querySelector('.alloc-pct').textContent = s.alloc[k] + '%';
      li.querySelector('.alloc-amt').textContent = '¥' + M.fmtMoney(s.inputs.principal * s.alloc[k] / 100, 2);
    });
    $('preset-gross').textContent = `${s.level} ${s.name}：合成参考年化毛收益假设 ${s.gross_return_pct.toFixed(2)}%（非承诺收益），配比口径：权益 ${s.alloc.equity}% / 固收 ${s.alloc.bond}% / 现金 ${s.alloc.cash}% / 商品 ${s.alloc.commodity}%。`;

    chartGeom = C.renderGrowthChart($('growth-chart'), s.series, state.visible, val => (val / 10000).toFixed(val < 100000 ? 1 : 0) + '万');
    for (const key of ['nominal', 'real', 'invested']) {
      $('lg-' + (key === 'invested' ? 'invested' : key)).setAttribute('aria-pressed', state.visible[key] ? 'true' : 'false');
    }

    const mSet = new Set([0, 3, 5, 10, 15, 20].filter(t => t <= s.inputs.years).concat([s.inputs.years]));
    $('year-tbody').innerHTML = [...mSet].sort((a, b) => a - b).map(t => {
      const p = s.series[t];
      return `<tr data-year="${t}"><td>第 ${t} 年</td><td>¥${M.fmtMoney(p.invested, 2)}</td><td>¥${M.fmtMoney(p.nominal, 2)}</td><td>¥${M.fmtMoney(p.real, 2)}</td></tr>`;
    }).join('');

    $('fee-low-fv').textContent = '¥' + M.fmtMoney(s.fee_low.fv_low, 2);
    $('fee-low-fv').dataset.value = s.fee_low.fv_low.toFixed(2);
    $('fee-high-fv').textContent = '¥' + M.fmtMoney(s.fee_low.fv_high, 2);
    $('fee-high-fv').dataset.value = s.fee_low.fv_high.toFixed(2);
    $('fee-drag').textContent = '¥' + M.fmtMoney(s.fee_low.drag, 2);
    $('fee-drag').dataset.value = s.fee_low.drag.toFixed(2);
    $('fee-drag-pct').textContent = s.fee_low.drag_pct.toFixed(2) + '%';
    $('fee-low-net').textContent = `净收益口径 ${s.fee_low.r_low_pct.toFixed(2)}%（毛 ${s.gross_return_pct.toFixed(2)}% − 0.2%）`;
    $('fee-high-net').textContent = `净收益口径 ${s.fee_low.r_high_pct.toFixed(2)}%（毛 ${s.gross_return_pct.toFixed(2)}% − 1.5%）`;
    const maxB = Math.max(s.fee_low.fv_low, s.fee_low.fv_high, 1);
    $('fee-bar-low').style.width = (s.fee_low.fv_low / maxB * 100).toFixed(2) + '%';
    $('fee-bar-high').style.width = (s.fee_low.fv_high / maxB * 100).toFixed(2) + '%';
    const fSet = new Set([1, 5, 10, 15, 20].filter(t => t <= s.inputs.years).concat([s.inputs.years]));
    $('fee-tbody').innerHTML = [...fSet].sort((a, b) => a - b).map(t => {
      const lo = M.futureValue(s.inputs.principal, (s.gross_return_pct - P.fee_low_pct) / 100, s.inputs.monthly_contrib, t);
      const hi = M.futureValue(s.inputs.principal, (s.gross_return_pct - P.fee_high_pct) / 100, s.inputs.monthly_contrib, t);
      return `<tr data-year="${t}"><td>第 ${t} 年</td><td>¥${M.fmtMoney(lo, 2)}</td><td>¥${M.fmtMoney(hi, 2)}</td><td>¥${M.fmtMoney(lo - hi, 2)}</td></tr>`;
    }).join('');

    for (const slot of ['A', 'B', 'C']) {
      const p = state.plans[slot];
      const put = (f, txt, raw) => { const td = $('cmp-' + slot + '-' + f); if (td) { td.textContent = txt; if (raw !== undefined) td.dataset.value = raw; else delete td.dataset.value; } };
      put('level', p ? `${p.level} · ${p.name}` : '—');
      put('principal', p ? `${M.fmtMoney(p.inputs.principal, 0)} / ${M.fmtMoney(p.inputs.monthly_contrib, 0)}` : '—');
      put('years', p ? `${p.inputs.years} 年` : '—');
      put('fee', p ? `${p.fee_pct.toFixed(2)}%` : '—');
      put('net', p ? `${p.net_return_pct.toFixed(2)}%` : '—');
      put('fv', p ? '¥' + M.fmtMoney(p.final.nominal, 2) : '—', p ? p.final.nominal.toFixed(2) : '');
      put('real', p ? '¥' + M.fmtMoney(p.final.real, 2) : '—', p ? p.final.real.toFixed(2) : '');
      document.querySelector(`.clear-plan[data-slot="${slot}"]`).disabled = !p;
    }

    $('csv-preview').textContent = M.buildSummaryCSV(s).replace(/^﻿/, '');
  }

  function buildQuizDOM() {
    $('quiz-list').innerHTML = D.quiz.map((q, qi) => `
      <fieldset class="quiz-q" data-qid="${q.id}" data-index="${qi}">
        <legend>${qi + 1}. ${q.title}</legend>
        ${q.options.map((o, oi) => `<label><input type="radio" name="${q.id}" value="${oi}" data-score="${o.score}"><span>${o.label}</span></label>`).join('')}
      </fieldset>`).join('');
    $('quiz-list').addEventListener('change', e => {
      const t = e.target;
      if (t && t.matches('input[type="radio"]')) {
        const fs = t.closest('.quiz-q');
        const idx = Number(fs.dataset.index);
        state.quizAnswers[idx] = Number(t.value);
        const done = state.quizAnswers.filter(x => x !== null).length;
        $('quiz-progress').textContent = `已完成 ${done} / 8 题`;
      }
    });
  }

  function bindEvents() {
    const pairMap = { 'principal-num': 'principal', 'principal-range': 'principal', 'years-num': 'years', 'years-range': 'years', 'contrib-num': 'monthly_contrib', 'contrib-range': 'monthly_contrib', 'inflation-num': 'inflation_pct', 'inflation-range': 'inflation_pct' };
    Object.keys(pairMap).forEach(id => {
      $(id).addEventListener('input', e => {
        state.raw[pairMap[id]] = e.target.value;
        state.activeInputId = id;
        render();
        state.activeInputId = '';
      });
    });
    document.querySelectorAll('.risk-btn').forEach(b => b.addEventListener('click', () => { state.level = b.dataset.level; render(); }));
    $('fee-low-switch').addEventListener('change', e => { state.fee_low = e.target.checked; render(); });
    $('btn-reset').addEventListener('click', () => { state.raw = defaultRaw(); state.level = 'R3'; state.fee_low = false; render(); });
    for (const slot of ['A', 'B', 'C']) {
      $('save-' + slot).addEventListener('click', () => { if (currentSnap) { state.plans[slot] = clone(currentSnap); render(); } });
    }
    document.querySelectorAll('.clear-plan').forEach(b => b.addEventListener('click', () => { state.plans[b.dataset.slot] = null; render(); }));
    for (const key of ['nominal', 'real', 'invested']) {
      $('lg-' + key).addEventListener('click', () => { state.visible[key] = !state.visible[key]; render(); });
    }

    const chart = $('growth-chart');
    chart.addEventListener('mousemove', e => {
      if (!chartGeom || !currentSnap) return;
      const rect = chart.getBoundingClientRect();
      const xPx = (e.clientX - rect.left) * (760 / rect.width);
      const frac = (xPx - chartGeom.L) / chartGeom.pw;
      const yr = Math.max(0, Math.min(currentSnap.inputs.years, Math.round(frac * currentSnap.inputs.years)));
      showYearTooltip(yr);
    });
    chart.addEventListener('mouseleave', hideTooltip);

    $('btn-quiz-submit').addEventListener('click', () => {
      const r = M.scoreQuiz(state.quizAnswers, P.risk_bands);
      if (!r.ok) {
        $('quiz-msg').textContent = '请完成全部 8 道题后再生成测评结果（当前已完成 ' + state.quizAnswers.filter(x => x !== null).length + ' 题）。';
        $('quiz-result').hidden = true;
        return;
      }
      $('quiz-msg').textContent = '';
      state.quizResult = r;
      $('quiz-result').hidden = false;
      $('quiz-score').textContent = String(r.score);
      $('quiz-level').textContent = `${r.level} · ${r.band_name}（区间 ${r.min_score}–${r.max_score} 分）`;
      $('btn-quiz-apply').disabled = false;
    });
    $('btn-quiz-apply').addEventListener('click', () => {
      if (state.quizResult) { state.level = state.quizResult.level; render(); $('calculator').scrollIntoView({ block: 'start' }); }
    });

    $('btn-export-csv').addEventListener('click', () => {
      const csv = M.buildSummaryCSV(currentSnap);
      const fn = `hengyuan_portfolio_${state.level}.csv`;
      try {
        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = fn; a.style.display = 'none';
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
      } catch (e) { /* file:// 受限时仍保留预览 */ }
      window.HengyuanApp.lastExport = { filename: fn, csv, bytes: new Blob([csv]).size, rowCount: csv.split(/\r?\n/).length };
      $('export-status').hidden = false;
      $('export-status').textContent = `已生成导出文件 ${fn}（${window.HengyuanApp.lastExport.rowCount} 行，含 UTF-8 BOM），下方预览可核对内容。`;
      $('csv-preview-wrap').open = true;
    });
    $('btn-print').addEventListener('click', () => { window.print(); });
  }

  function showYearTooltip(year) {
    const s = currentSnap; if (!s || !chartGeom) return null;
    const t = Math.max(0, Math.min(s.inputs.years, Math.round(year)));
    const p = s.series[t];
    const x = chartGeom.x(t), y = chartGeom.y(p.nominal), yr = chartGeom.y(p.real);
    const line = $('hover-line'), dn = $('hover-dot-nominal'), dr = $('hover-dot-real');
    line.setAttribute('x1', x); line.setAttribute('x2', x);
    dn.setAttribute('cx', x); dn.setAttribute('cy', y);
    dr.setAttribute('cx', x); dr.setAttribute('cy', yr);
    $('hover-group').setAttribute('opacity', 1);
    const tip = $('chart-tooltip');
    tip.innerHTML = `<strong>第 ${t} 年</strong><br>名义终值：¥${M.fmtMoney(p.nominal, 2)}<br>实际购买力：¥${M.fmtMoney(p.real, 2)}<br>累计本金：¥${M.fmtMoney(p.invested, 2)}`;
    tip.hidden = false;
    const wrapW = $('chart-wrap') ? $('chart-wrap').clientWidth : 760;
    const leftPx = (x / 760) * wrapW;
    tip.style.left = Math.max(0, Math.min(wrapW - 180, leftPx + 12)) + 'px';
    tip.style.top = '14px';
    return { year: t, text: tip.textContent, nominal: p.nominal, real: p.real, x };
  }
  function hideTooltip() {
    $('chart-tooltip').hidden = true;
    const hg = $('hover-group'); if (hg) hg.setAttribute('opacity', 0);
  }

  window.HengyuanApp = {
    ready: false,
    get state() { return state; },
    get snapshot() { return currentSnap; },
    get chartGeom() { return chartGeom; },
    data: D, metrics: M, charts: C,
    lastExport: null,
    setInput(field, val) {
      const map = { principal: 'principal-num', years: 'years-num', monthly_contrib: 'contrib-num', inflation_pct: 'inflation-num' };
      const id = map[field]; if (!id) return false;
      state.raw[field] = String(val); state.activeInputId = id;
      $(id).value = String(val);
      render(); state.activeInputId = '';
      return true;
    },
    setRisk(level) { if (/^R[1-5]$/.test(level)) { state.level = level; render(); return true; } return false; },
    savePlan(slot) { if (state.plans && ['A', 'B', 'C'].includes(slot) && currentSnap) { state.plans[slot] = clone(currentSnap); render(); return true; } return false; },
    resetPlans() { state.plans = { A: null, B: null, C: null }; render(); },
    answerQuiz(indices) {
      state.quizAnswers = Array.isArray(indices) ? indices.slice(0, 8) : [];
      document.querySelectorAll('.quiz-q').forEach(fs => {
        const qi = Number(fs.dataset.index);
        fs.querySelectorAll('input[type=radio]').forEach(r => { r.checked = state.quizAnswers[qi] === Number(r.value); });
      });
      $('quiz-progress').textContent = `已完成 ${state.quizAnswers.filter(x => x !== null).length} / 8 题`;
      render();
    },
    submitQuiz() { $('btn-quiz-submit').click(); return state.quizResult; },
    applyQuiz() { $('btn-quiz-apply').click(); },
    showYearTooltip, hideTooltip,
    buildSummaryCSV() { return M.buildSummaryCSV(currentSnap); },
    reset() { state.raw = defaultRaw(); state.level = 'R3'; state.fee_low = false; state.quizAnswers = Array(8).fill(null); state.quizResult = null; $('quiz-result').hidden = true; $('quiz-msg').textContent = ''; document.querySelectorAll('.quiz-q input').forEach(r => { r.checked = false; }); $('quiz-progress').textContent = '已完成 0 / 8 题'; render(); }
  };

  buildQuizDOM();
  bindEvents();
  render();
  window.HengyuanApp.ready = true;
})();
