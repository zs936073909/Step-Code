/* 恒远财富实验室 · 金融计算纯函数层（零 DOM 依赖，可在浏览器与 Node 中独立加载） */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.PortfolioMetrics = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const ASSET_KEYS = ['equity', 'bond', 'cash', 'commodity'];
  const ASSET_NAMES = { equity: '权益类', bond: '固定收益类', cash: '现金管理类', commodity: '商品与另类' };
  const ASSET_COLORS = { equity: '#2E6BE6', bond: '#0E8A7D', cash: '#D99B26', commodity: '#7A5AF8' };

  function allocationFor(level, presets) {
    const p = (presets || []).find(x => x.level === level) || (presets || [])[2] || null;
    if (!p) return null;
    return {
      level: p.level, name: p.name,
      equity: p.equity_pct, bond: p.bond_pct, cash: p.cash_pct, commodity: p.commodity_pct,
      gross_return_pct: p.gross_return_pct,
      sum_pct: p.equity_pct + p.bond_pct + p.cash_pct + p.commodity_pct
    };
  }

  /* 名义终值：FV = P*(1+r)^t + (PMT*12)*[((1+r)^t - 1)/r]，按年复利、月定投折算年末年金 */
  function futureValue(principal, annualRate, monthlyContrib, years) {
    const P = Number(principal), r = Number(annualRate), A = Number(monthlyContrib) * 12, t = Number(years);
    if (!(P >= 0) || !isFinite(r) || !isFinite(A) || !(t >= 0)) return NaN;
    const base = 1 + r;
    if (base <= 0) return NaN;
    const pow = Math.pow(base, t);
    const ann = Math.abs(r) < 1e-12 ? A * t : A * ((pow - 1) / r);
    return P * pow + ann;
  }

  function totalInvested(principal, monthlyContrib, years) {
    return Number(principal) + Number(monthlyContrib) * 12 * Number(years);
  }

  function realPurchasingPower(nominal, inflationPct, year) {
    return Number(nominal) / Math.pow(1 + Number(inflationPct) / 100, Number(year));
  }

  function validateInputs(raw, params) {
    const errors = {};
    const notices = [];
    const v = {};
    const pRaw = raw.principal === undefined ? '' : raw.principal;
    const p = typeof pRaw === 'string' && pRaw.trim() === '' ? NaN : Number(pRaw);
    if (!isFinite(p) || p <= 0) errors.principal = '本金须为大于 0 的有效数字';
    else if (p < params.principal_min) { v.principal = params.principal_min; notices.push(`本金低于下限 ${params.principal_min} 元，已按 ${params.principal_min} 元计算`); }
    else if (p > params.principal_max) { v.principal = params.principal_max; notices.push(`本金高于上限 ${params.principal_max} 元，已按 ${params.principal_max} 元计算`); }
    else v.principal = p;

    const yRaw = raw.years === undefined ? '' : raw.years;
    const y = typeof yRaw === 'string' && yRaw.trim() === '' ? NaN : Number(yRaw);
    if (!isFinite(y) || y <= 0) errors.years = '投资年限须为大于 0 的年数（1–20）';
    else {
      const yc = Math.min(params.years_max, Math.max(params.years_min, Math.round(y)));
      if (yc !== y) notices.push(`投资年限已按 ${yc} 年取值（允许 ${params.years_min}–${params.years_max} 整数年）`);
      v.years = yc;
    }

    const mRaw = raw.monthly_contrib === undefined ? '' : raw.monthly_contrib;
    const m = typeof mRaw === 'string' && mRaw.trim() === '' ? NaN : Number(mRaw);
    if (!isFinite(m) || m < 0) errors.monthly_contrib = '月定投金额不能为负数或空值';
    else if (m > params.monthly_contrib_max) { v.monthly_contrib = params.monthly_contrib_max; notices.push(`月定投高于上限 ${params.monthly_contrib_max} 元，已按上限计算`); }
    else v.monthly_contrib = m;

    const iRaw = raw.inflation_pct === undefined ? '' : raw.inflation_pct;
    const inf = typeof iRaw === 'string' && iRaw.trim() === '' ? NaN : Number(iRaw);
    if (!isFinite(inf)) errors.inflation_pct = '通胀率须为数字';
    else {
      const ic = Math.min(params.inflation_max_pct, Math.max(params.inflation_min_pct, inf));
      if (ic !== inf) notices.push(`通胀率已按 ${ic}% 取值（允许 ${params.inflation_min_pct}%–${params.inflation_max_pct}%）`);
      v.inflation_pct = ic;
    }

    return { ok: Object.keys(errors).length === 0, errors, notices, values: v };
  }

  /* 返回 t=0..years 的年度序列（名义终值、实际购买力、累计投入本金） */
  function buildSeries(opts) {
    const years = Number(opts.years);
    const rNetPct = Number(opts.gross_return_pct) - Number(opts.fee_pct);
    const r = rNetPct / 100;
    const out = [];
    for (let t = 0; t <= years; t++) {
      const nominal = futureValue(opts.principal, r, opts.monthly_contrib, t);
      out.push({
        year: t,
        nominal,
        real: realPurchasingPower(nominal, opts.inflation_pct, t),
        invested: totalInvested(opts.principal, opts.monthly_contrib, t),
        net_return_pct: rNetPct
      });
    }
    return out;
  }

  function feeComparison(opts) {
    const low = Number(opts.fee_low_pct), high = Number(opts.fee_high_pct), gross = Number(opts.gross_return_pct);
    const fvLow = futureValue(opts.principal, (gross - low) / 100, opts.monthly_contrib, opts.years);
    const fvHigh = futureValue(opts.principal, (gross - high) / 100, opts.monthly_contrib, opts.years);
    const drag = fvLow - fvHigh;
    return { fee_low_pct: low, fee_high_pct: high, r_low_pct: gross - low, r_high_pct: gross - high, fv_low: fvLow, fv_high: fvHigh, drag, drag_pct: fvLow > 0 ? (drag / fvLow) * 100 : 0 };
  }

  function scoreQuiz(answers, bands) {
    if (!Array.isArray(answers) || answers.length !== 8) return { ok: false, error: 'incomplete' };
    let score = 0;
    for (const a of answers) {
      if (typeof a !== 'number' || a < 0 || a > 3 || !Number.isInteger(a)) return { ok: false, error: 'invalid_option' };
      score += a + 1;
    }
    const band = levelFromScore(score, bands);
    return { ok: true, score, level: band.level, band_name: band.name, min_score: band.min_score, max_score: band.max_score };
  }

  function levelFromScore(score, bands) {
    return bands.find(b => score >= b.min_score && score <= b.max_score) || bands[bands.length - 1];
  }

  function fmtMoney(n, decimals) {
    if (!isFinite(n)) return '—';
    return Number(n).toLocaleString('en-US', { minimumFractionDigits: decimals === undefined ? 2 : decimals, maximumFractionDigits: decimals === undefined ? 2 : decimals });
  }

  function csvCell(s) {
    const str = String(s);
    return /[",\n]/.test(str) ? '"' + str.replace(/"/g, '""') + '"' : str;
  }

  /* 配置摘要 CSV（含 UTF-8 BOM，Excel 直接打开不乱码） */
  function buildSummaryCSV(snap) {
    const rows = [];
    rows.push(['类别', '指标', '数值', '单位/说明']);
    rows.push(['基础信息', '品牌', '恒远财富实验室（虚构演示）', '非投资建议']);
    rows.push(['参数', '风险等级', snap.level + ' ' + snap.name, 'R1–R5']);
    rows.push(['参数', '可投资本金', snap.inputs.principal.toFixed(2), '元']);
    rows.push(['参数', '投资年限', snap.inputs.years, '年']);
    rows.push(['参数', '月定投金额', snap.inputs.monthly_contrib.toFixed(2), '元']);
    rows.push(['参数', '通胀率假设', snap.inputs.inflation_pct.toFixed(2), '%']);
    rows.push(['参数', '参考年化毛收益率假设', snap.gross_return_pct.toFixed(2), '%']);
    rows.push(['参数', '管理费率', snap.fee_pct.toFixed(2), '%/年']);
    rows.push(['参数', '参考年化净收益率', snap.net_return_pct.toFixed(2), '%']);
    rows.push(['资产配比', '权益类', snap.alloc.equity, '%']);
    rows.push(['资产配比', '固定收益类', snap.alloc.bond, '%']);
    rows.push(['资产配比', '现金管理类', snap.alloc.cash, '%']);
    rows.push(['资产配比', '商品与另类', snap.alloc.commodity, '%']);
    rows.push(['资产配比', '配比合计', snap.alloc.sum_pct, '%']);
    rows.push(['核心结果', '预计名义终值', snap.final.nominal.toFixed(2), '元']);
    rows.push(['核心结果', '通胀后实际购买力', snap.final.real.toFixed(2), '元（今日购买力口径）']);
    rows.push(['核心结果', '累计投入本金', snap.final.invested.toFixed(2), '元']);
    rows.push(['费率侵蚀', `低费率 ${snap.fee_low.fee_low_pct}% 终值`, snap.fee_low.fv_low.toFixed(2), '元']);
    rows.push(['费率侵蚀', `标准费率 ${snap.fee_low.fee_high_pct}% 终值`, snap.fee_low.fv_high.toFixed(2), '元']);
    rows.push(['费率侵蚀', '费率差额（低费率多获得）', snap.fee_low.drag.toFixed(2), '元']);
    for (const pt of snap.series) {
      if (pt.year === 0) continue;
      rows.push(['年度序列', `第 ${pt.year} 年`, `${pt.invested.toFixed(2)}|${pt.nominal.toFixed(2)}|${pt.real.toFixed(2)}`, '累计本金|名义终值|实际购买力（元）']);
    }
    return '\ufeff' + rows.map(r => r.map(csvCell).join(',')).join('\r\n');
  }

  return {
    ASSET_KEYS, ASSET_NAMES, ASSET_COLORS,
    allocationFor, futureValue, totalInvested, realPurchasingPower,
    validateInputs, buildSeries, feeComparison, scoreQuiz, levelFromScore, fmtMoney, buildSummaryCSV
  };
});
