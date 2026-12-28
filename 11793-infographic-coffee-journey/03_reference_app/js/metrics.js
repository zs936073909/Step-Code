/* 指标计算纯函数层（无 DOM、无副作用；浏览器挂 window.CoffeeMetrics，Node 可 require）
 * 所有口径见 01_requirement/demand_spec.md 的 F-01 ~ F-10。
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.CoffeeMetrics = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  function roundTo(x, d) {
    var f = Math.pow(10, d);
    return Math.round((x + Number.EPSILON) * f) / f;
  }
  function fix(x, d) { return Number(x).toFixed(d); }
  function sum(arr, key) {
    return arr.reduce(function (a, it) { return a + Number(it[key]); }, 0);
  }
  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }

  /* 9 个展示指标的格式化规则：{key, value:number, decimals, text:string, unit, label} */
  function computeMetrics(data) {
    var regions = data.regions || [];
    var stages = data.stages || [];
    var channels = data.channels || [];
    var params = data.params || {};
    var months = data.monthly_output || [];

    // F-02 / F-03 / F-04
    var totalAreaMu = sum(regions, 'area_mu');                 // 125000
    var totalYieldTon = sum(regions, 'yield_ton');             // 18000
    var monthlyTotal = sum(months, 'yield_ton');               // 18000.0（与年度合计互为校验）
    var yieldPerMuKg = totalAreaMu ? totalYieldTon * 1000 / totalAreaMu : 0; // 144.0

    // F-05 各环节累计天数
    var cum = 0;
    var stageRows = stages.slice().sort(function (a, b) { return a.seq - b.seq; }).map(function (s) {
      cum += Number(s.days);
      return { seq: s.seq, stage: s.stage, days: Number(s.days), operation: s.operation, cumDay: cum };
    });
    var cycleDays = cum;                                        // 45

    // F-06 / F-07 / F-08
    var lossPct = Number(params.roast_loss_pct);               // 16
    var roastedTon = totalYieldTon * (1 - lossPct / 100);      // 15120
    var doseG = Number(params.dose_g);                         // 18
    var annualCups = roundTo(roastedTon * 1000 / (doseG / 1000), 6); // 840000000（roundTo 消除 15120/0.018 的浮点尾数）
    var daysPerYear = Number(params.days_per_year);            // 365
    var dailyCups = daysPerYear ? annualCups / daysPerYear : 0; // 2301369.86…

    // F-09 / F-10
    var shareSum = sum(channels, 'share_pct');                 // 100
    var weightedAvgPrice = shareSum ? channels.reduce(function (a, c) {
      return a + Number(c.share_pct) * Number(c.avg_price_yuan);
    }, 0) / shareSum : 0;                                      // 20.88
    var retailYuan = annualCups * weightedAvgPrice;            // 17539200000
    var channelRows = channels.map(function (c) {
      var cups = shareSum ? annualCups * Number(c.share_pct) / shareSum : 0;
      return {
        id: c.channel_id, name: c.name,
        share_pct: Number(c.share_pct), avg_price_yuan: Number(c.avg_price_yuan),
        cups: cups, cups_wan: cups / 1e4
      };
    });
    var channelCupsTotal = channelRows.reduce(function (a, c) { return a + c.cups; }, 0);

    var metrics = {
      total_area_mu: totalAreaMu,
      total_yield_ton: totalYieldTon,
      monthly_total_ton: monthlyTotal,
      monthly_consistent: Math.abs(monthlyTotal - totalYieldTon) < 1e-6,
      yield_per_mu_kg: yieldPerMuKg,
      cycle_days: cycleDays,
      stages: stageRows,
      roast_loss_pct: lossPct,
      roasted_yield_ton: roastedTon,
      dose_g: doseG,
      days_per_year: daysPerYear,
      annual_cups: annualCups,
      daily_cups: dailyCups,
      share_sum: shareSum,
      weighted_avg_price: weightedAvgPrice,
      retail_value_yuan: retailYuan,
      channels: channelRows,
      channel_cups_total: channelCupsTotal,
      channels_consistent: Math.abs(channelCupsTotal - annualCups) < 1e-3
    };

    // 9 个展示指标（顺序即数字滚动动画的起播顺序 i=0..8）
    metrics.display = [
      { key: 'M01', metric: 'area_wan',    value: totalAreaMu / 1e4,      decimals: 1, unit: '万亩',   label: '种植面积' },
      { key: 'M02', metric: 'yield_wan',   value: totalYieldTon / 1e4,   decimals: 1, unit: '万吨',   label: '年产量' },
      { key: 'M03', metric: 'per_mu_kg',   value: yieldPerMuKg,          decimals: 1, unit: 'kg/亩',  label: '亩均产量' },
      { key: 'M04', metric: 'cycle_days',  value: cycleDays,             decimals: 0, unit: '天',     label: '生长至烘焙周期' },
      { key: 'M05', metric: 'loss_pct',    value: lossPct,               decimals: 0, unit: '%',      label: '烘焙损耗率' },
      { key: 'M06', metric: 'annual_cups', value: annualCups / 1e8,      decimals: 1, unit: '亿杯',   label: '年杯量' },
      { key: 'M07', metric: 'daily_cups',  value: dailyCups / 1e4,      decimals: 1, unit: '万杯/日', label: '日均杯量' },
      { key: 'M08', metric: 'retail_value', value: retailYuan / 1e8,     decimals: 1, unit: '亿元',   label: '终端零售额' },
      { key: 'M09', metric: 'avg_price',   value: weightedAvgPrice,      decimals: 2, unit: '元/杯',  label: '渠道加权均价' }
    ];
    metrics.display.forEach(function (d, i) {
      d.text = fix(d.value, d.decimals);
      d.start = 800 + i * 200;   // ms
      d.duration = 1600;         // ms
    });
    metrics.byKey = {};
    metrics.display.forEach(function (d) { metrics.byKey[d.key] = d; });
    return metrics;
  }

  return {
    roundTo: roundTo, fix: fix, sum: sum, clamp01: clamp01,
    computeMetrics: computeMetrics
  };
});
