/* 时间轴与帧计算纯函数层（F-14 ~ F-16）
 * 设计时长 DURATION = 8000 ms。所有公式均为闭式，任意 t 可确定性地渲染同一帧。
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.CoffeeTimeline = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var DURATION = 8000;

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function easeOutCubic(p) { p = clamp01(p); var q = 1 - p; return 1 - q * q * q; }
  function lerp(a, b, f) { return a + (b - a) * f; }

  /* 路径生长：f = clamp((t - start) / (end - start), 0, 1)；dashoffset = L * (1 - f) */
  var PATH_MOUNTAIN = { start: 600, end: 3000 };
  var PATH_ROUTE = { start: 1200, end: 3600 };
  function pathProgress(t, start, end) { return clamp01((t - start) / (end - start)); }

  /* 数字滚动：v(t) = round(target * easeOutCubic(clamp((t - start) / dur, 0, 1)), decimals) */
  function numberProgress(t, start, dur) { return clamp01((t - start) / dur); }
  function numberValue(t, target, start, dur) {
    return target * easeOutCubic(numberProgress(t, start, dur));
  }

  /* 环形图分段：段 i 起播 3400 + 180*i，时长 800；sweep_i(t) = share_i * 3.6 * clamp((t - start_i)/800, 0, 1) */
  var DONUT = { baseStart: 3400, stagger: 180, segDuration: 800 };
  function donutStart(i) { return DONUT.baseStart + i * DONUT.stagger; }
  function donutGrow(t, i) { return clamp01((t - donutStart(i)) / DONUT.segDuration); }
  function segmentSweep(t, sharePct, i) { return sharePct * 3.6 * donutGrow(t, i); }
  function segmentGrow(t, i) { return donutGrow(t, i); }

  /* 链路泳道条形淡入（装饰）：clamp((t - 2000) / 600) */
  function chainReveal(t) { return clamp01((t - 2000) / 600); }

  /* 剩余播放时间（毫秒），用于倍速断言 */
  function remainingMs(t, speed) { return Math.max(0, DURATION - t) / speed; }

  return {
    DURATION: DURATION,
    PATH_MOUNTAIN: PATH_MOUNTAIN,
    PATH_ROUTE: PATH_ROUTE,
    DONUT: DONUT,
    clamp01: clamp01, easeOutCubic: easeOutCubic, lerp: lerp,
    pathProgress: pathProgress,
    numberProgress: numberProgress, numberValue: numberValue,
    donutStart: donutStart, donutGrow: donutGrow,
    segmentSweep: segmentSweep, segmentGrow: segmentGrow,
    chainReveal: chainReveal, remainingMs: remainingMs
  };
});
