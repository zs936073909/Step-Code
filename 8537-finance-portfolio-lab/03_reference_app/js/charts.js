/* SVG 图形渲染层：环形配比图 + 三条增长曲线（无外部库） */
(function (root) {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  function el(tag, attrs, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in (attrs || {})) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    return n;
  }

  /* 环形图：用 path 扇环精确绘制（避免 stroke 边界累计误差） */
  function donutArc(cx, cy, rOuter, rInner, startFrac, endFrac) {
    const a0 = startFrac * Math.PI * 2 - Math.PI / 2;
    const a1 = endFrac * Math.PI * 2 - Math.PI / 2;
    const x0 = cx + rOuter * Math.cos(a0), y0 = cy + rOuter * Math.sin(a0);
    const x1 = cx + rOuter * Math.cos(a1), y1 = cy + rOuter * Math.sin(a1);
    const x2 = cx + rInner * Math.cos(a1), y2 = cy + rInner * Math.sin(a1);
    const x3 = cx + rInner * Math.cos(a0), y3 = cy + rInner * Math.sin(a0);
    const large = (endFrac - startFrac) > 0.5 ? 1 : 0;
    return `M${x0.toFixed(3)},${y0.toFixed(3)} A${rOuter},${rOuter} 0 ${large} 1 ${x1.toFixed(3)},${y1.toFixed(3)} L${x2.toFixed(3)},${y2.toFixed(3)} A${rInner},${rInner} 0 ${large} 0 ${x3.toFixed(3)},${y3.toFixed(3)} Z`;
  }

  function renderDonut(svg, alloc, M) {
    svg.innerHTML = '';
    const cx = 120, cy = 120;
    svg.appendChild(el('circle', { cx, cy, r: 96, fill: 'none', stroke: '#EEF2F7', 'stroke-width': 32 }));
    let acc = 0;
    for (const k of M.ASSET_KEYS) {
      const pct = alloc[k];
      if (pct <= 0) continue;
      const f0 = acc / 100, f1 = Math.min(1, (acc + pct) / 100);
      // 同一点起止时避免 360° 退化：留 1e-4 微缝仅视觉用，data-frac 仍记录精确值
      const d = donutArc(cx, cy, 100, 68, f0, f1 - (f1 - f0 >= 0.9999 ? 0 : 1e-4));
      const p = el('path', { d, fill: M.ASSET_COLORS[k], class: 'donut-seg', 'data-asset': k, 'data-pct': String(pct), 'data-frac': String(pct / 100) });
      svg.appendChild(p);
      acc += pct;
    }
    svg.appendChild(el('text', { x: cx, y: cy - 4, 'text-anchor': 'middle', class: 'donut-center-level', 'font-size': 28, 'font-weight': 700, fill: '#0F2540' }, alloc.level));
    svg.appendChild(el('text', { x: cx, y: cy + 22, 'text-anchor': 'middle', class: 'donut-center-name', 'font-size': 14, fill: '#52627A' }, alloc.name));
  }

  /* 增长曲线：viewBox 0 0 760 320 */
  function renderGrowthChart(svg, series, visible, fmtAxis) {
    const W = 760, H = 320, L = 76, R = 26, T = 22, B = 44;
    const pw = W - L - R, ph = H - T - B;
    const maxVal = Math.max(1, ...series.map(p => Math.max(p.nominal, p.real, p.invested)));
    const niceMax = niceCeil(maxVal);
    const maxYear = series.length > 1 ? series[series.length - 1].year : 1;
    const x = yr => L + (yr / Math.max(1, maxYear)) * pw;
    const y = v => T + ph - (v / niceMax) * ph;
    svg.innerHTML = '';
    // 网格与 Y 轴刻度
    for (let i = 0; i <= 4; i++) {
      const val = niceMax * i / 4, yy = y(val);
      svg.appendChild(el('line', { x1: L, y1: yy, x2: W - R, y2: yy, stroke: i === 0 ? '#B8C5D6' : '#E7EDF5', 'stroke-width': 1 }));
      svg.appendChild(el('text', { x: L - 10, y: yy + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#52627A', class: 'y-tick' }, fmtAxis(val)));
    }
    // X 轴年份刻度（最多 11 个）
    const step = maxYear <= 10 ? 1 : maxYear <= 16 ? 2 : 4;
    const yrs = [];
    for (let t = 0; t <= maxYear; t += step) yrs.push(t);
    if (yrs[yrs.length - 1] !== maxYear) yrs.push(maxYear);
    for (const t of yrs) {
      svg.appendChild(el('text', { x: x(t), y: H - 16, 'text-anchor': 'middle', 'font-size': 11, fill: '#52627A', class: 'x-tick' }, '第' + t + '年'));
    }
    const defs = [['nominal', '#1B4F9C', 3, 'path-nominal'], ['real', '#0E8A7D', 2.5, 'path-real'], ['invested', '#D99B26', 2.5, 'path-principal']];
    for (const [key, color, sw, id] of defs) {
      const d = series.map((p, i) => (i === 0 ? 'M' : 'L') + x(p.year).toFixed(2) + ',' + y(p[key]).toFixed(2)).join(' ');
      svg.appendChild(el('path', { id, d, fill: 'none', stroke: color, 'stroke-width': sw, 'stroke-linejoin': 'round', opacity: visible[key] ? 1 : 0.12, 'data-series': key }));
    }
    // 数据点圆（每年一个名义值锚点供断言）
    for (const p of series) {
      svg.appendChild(el('circle', { cx: x(p.year).toFixed(2), cy: y(p.nominal).toFixed(2), r: 3.2, fill: '#1B4F9C', class: 'pt-nominal', 'data-year': p.year, opacity: visible.nominal ? 1 : 0.12 }));
    }
    // 悬停十字线
    const gHover = el('g', { id: 'hover-group', opacity: 0, 'pointer-events': 'none' });
    gHover.appendChild(el('line', { id: 'hover-line', y1: T, y2: T + ph, stroke: '#0F2540', 'stroke-dasharray': '4 3', 'stroke-width': 1.2 }));
    gHover.appendChild(el('circle', { id: 'hover-dot-nominal', r: 5, fill: '#1B4F9C', stroke: '#fff', 'stroke-width': 2 }));
    gHover.appendChild(el('circle', { id: 'hover-dot-real', r: 5, fill: '#0E8A7D', stroke: '#fff', 'stroke-width': 2 }));
    svg.appendChild(gHover);
    const hit = el('rect', { id: 'chart-hit', x: L, y: T, width: pw, height: ph, fill: 'transparent', style: 'cursor:crosshair' });
    svg.appendChild(hit);
    return { x, y, L, R, T, B, W, H, pw, ph, maxYear, niceMax };
  }

  function niceCeil(v) {
    const pow = Math.pow(10, Math.floor(Math.log10(v)));
    const n = v / pow;
    const m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10;
    return m * pow;
  }

  root.PortfolioCharts = { renderDonut, renderGrowthChart, donutArc };
})(window);
