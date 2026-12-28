/* 图形渲染层：把合成数据用原生 SVG 节点画成 1080×1920 竖版信息图（无位图、无第三方库）。
 * 只负责「建树 + 按帧更新属性」；动画时间由 timeline.js 给出，状态由 app.js 管。
 */
(function (root) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var W = 1080, H = 1920, PAD = 64, CW = 952;
  var C = {
    ink: '#F5EDE3', muted: '#B8A794', dim: '#8C7B6B', card: '#1E1814', deep: '#191511',
    stroke: '#2C231C', amber: '#E8A94F', leaf: '#79C99E', gold: '#F2C879', track: '#241C16'
  };
  var CHANNEL_COLORS = ['#E8A94F', '#E2725B', '#79C99E', '#6FB3D9', '#C9A7EB'];
  var STAGE_COLORS = ['#59A87A', '#79C99E', '#C9C36A', '#E8A94F', '#D97742'];
  var DONUT = { cx: 290, cy: 1672, ro: 182, ri: 132 };

  function el(name, attrs, parent) {
    var n = document.createElementNS(NS, name);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, String(attrs[k])); });
    if (parent) parent.appendChild(n);
    return n;
  }
  function text(parent, attrs, content) {
    var n = el('text', attrs, parent);
    if (content != null) n.textContent = content;
    return n;
  }
  function fix(x, d) { return Number(x).toFixed(d); }

  /* 极坐标（0° = 12 点方向，顺时针为正） */
  function pt(cx, cy, r, deg) {
    var a = deg * Math.PI / 180;
    return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
  }
  /* 环形扇段路径：起始角 a0，扫角 sweep */
  function sectorPath(cx, cy, ro, ri, a0, sweep) {
    if (sweep <= 0.001) return '';
    if (sweep >= 359.99) {
      return 'M ' + (cx) + ' ' + (cy - ro) + ' A ' + ro + ' ' + ro + ' 0 1 1 ' + (cx) + ' ' + (cy + ro) +
        ' A ' + ro + ' ' + ro + ' 0 1 1 ' + (cx) + ' ' + (cy - ro) + ' Z ' +
        'M ' + (cx) + ' ' + (cy - ri) + ' A ' + ri + ' ' + ri + ' 0 1 0 ' + (cx) + ' ' + (cy + ri) +
        ' A ' + ri + ' ' + ri + ' 0 1 0 ' + (cx) + ' ' + (cy - ri) + ' Z';
    }
    var large = sweep > 180 ? 1 : 0;
    var o0 = pt(cx, cy, ro, a0), o1 = pt(cx, cy, ro, a0 + sweep);
    var i1 = pt(cx, cy, ri, a0 + sweep), i0 = pt(cx, cy, ri, a0);
    return 'M ' + o0[0].toFixed(2) + ' ' + o0[1].toFixed(2) +
      ' A ' + ro + ' ' + ro + ' 0 ' + large + ' 1 ' + o1[0].toFixed(2) + ' ' + o1[1].toFixed(2) +
      ' L ' + i1[0].toFixed(2) + ' ' + i1[1].toFixed(2) +
      ' A ' + ri + ' ' + ri + ' 0 ' + large + ' 0 ' + i0[0].toFixed(2) + ' ' + i0[1].toFixed(2) + ' Z';
  }

  function build(svg, data, M) {
    // index.html 内联的 <style> 必须保留（导出 SVG 自带样式）；空态清理子节点后仍从挂载引用恢复
    var keepStyle = svg.querySelector('style') || svg.__keepStyle || null;
    svg.__keepStyle = keepStyle;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    if (keepStyle) svg.appendChild(keepStyle);
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('width', W);
    svg.setAttribute('height', H);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', data.params.brand + '：' + data.params.theme + '（动态数据信息图）');
    svg.setAttribute('data-scene', '信息图');
    svg.setAttribute('data-theme', 'coffee-journey');

    /* ---------- defs ---------- */
    var defs = el('defs', null, svg);
    var bg = el('linearGradient', { id: 'bg', x1: 0, y1: 0, x2: 0.3, y2: 1 }, defs);
    el('stop', { offset: 0, 'stop-color': '#1A1411' }, bg);
    el('stop', { offset: 0.55, 'stop-color': '#14100D' }, bg);
    el('stop', { offset: 1, 'stop-color': '#0E0B09' }, bg);
    var mg = el('linearGradient', { id: 'gradMountain', x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    el('stop', { offset: 0, 'stop-color': '#79C99E', 'stop-opacity': 0.30 }, mg);
    el('stop', { offset: 1, 'stop-color': '#79C99E', 'stop-opacity': 0.02 }, mg);
    var ag = el('linearGradient', { id: 'gradAccent', x1: 0, y1: 0, x2: 1, y2: 0 }, defs);
    el('stop', { offset: 0, 'stop-color': '#E8A94F' }, ag);
    el('stop', { offset: 0.55, 'stop-color': '#E2725B' }, ag);
    el('stop', { offset: 1, 'stop-color': '#79C99E' }, ag);
    el('clipPath', { id: 'clipCanvas' }, defs).appendChild(el('rect', { x: 0, y: 0, width: W, height: H }));

    el('rect', { x: 0, y: 0, width: W, height: H, fill: 'url(#bg)' }, svg);
    el('rect', { x: 0, y: 0, width: W, height: 8, fill: 'url(#gradAccent)' }, svg);

    var refs = { metricEls: {}, segs: [], rows: [] };

    /* ---------- hero ---------- */
    var hero = el('g', { 'data-section': 'hero' }, svg);
    el('rect', { x: PAD, y: 66, width: 318, height: 46, rx: 23, fill: '#241C16', stroke: '#3A2E24', 'stroke-width': 1.5 }, hero);
    text(hero, { x: PAD + 159, y: 97, 'text-anchor': 'middle', class: 'pill' }, data.params.brand + ' · 数据信息图');
    text(hero, { x: 1016, y: 90, 'text-anchor': 'end', class: 'eyebrow', 'letter-spacing': 3 }, 'INFOGRAPHIC · 2026');
    text(hero, { x: 1016, y: 118, 'text-anchor': 'end', class: 'eyebrow-sm' }, 'VISUAL CODING · SVG + JS');
    text(hero, { x: PAD - 4, y: 212, class: 'h1' }, '一杯咖啡的旅程');
    text(hero, { x: PAD, y: 266, class: 'subtitle' }, '从云南产区到城市门店 · 产业链数据信息图');
    el('rect', { x: PAD, y: 282, width: 124, height: 6, rx: 3, fill: C.amber }, hero);

    /* ---------- metrics ---------- */
    var mets = el('g', { 'data-section': 'metrics' }, svg);
    var heroCards = [
      { key: 'M01', x: PAD, y: 312 },
      { key: 'M02', x: 552, y: 312 },
      { key: 'M04', x: PAD, y: 464 },
      { key: 'M05', x: 552, y: 464 }
    ];
    heroCards.forEach(function (c) {
      var d = M.byKey[c.key];
      el('rect', { x: c.x, y: c.y, width: 464, height: 138, rx: 22, fill: C.card, stroke: C.stroke, 'stroke-width': 1.5 }, mets);
      el('rect', { x: c.x + 1, y: c.y + 28, width: 5, height: 40, rx: 2.5, fill: C.amber }, mets);
      var g = el('g', {
        class: 'metric', 'data-metric': d.key, 'data-name': d.metric,
        'data-target': d.value, 'data-decimals': d.decimals, 'data-start': d.start, 'data-duration': d.duration
      }, mets);
      var t = el('text', { x: c.x + 34, y: c.y + 76, class: 'metric-line' }, g);
      var v = el('tspan', { class: 'metric-value big' }, t); v.textContent = fix(0, d.decimals);
      var u = el('tspan', { class: 'metric-unit big', dx: 12 }, t); u.textContent = d.unit;
      text(g, { x: c.x + 34, y: c.y + 112, class: 'metric-label' }, d.label);
      refs.metricEls[d.key] = { valueEl: v, cfg: d };
    });
    el('rect', { x: PAD, y: 618, width: CW, height: 116, rx: 22, fill: C.deep, stroke: C.stroke, 'stroke-width': 1.5 }, mets);
    ['M03', 'M06', 'M07', 'M08', 'M09'].forEach(function (key, j) {
      var d = M.byKey[key];
      var cx = PAD + 95.2 + 190.4 * j;
      var g = el('g', {
        class: 'metric', 'data-metric': d.key, 'data-name': d.metric,
        'data-target': d.value, 'data-decimals': d.decimals, 'data-start': d.start, 'data-duration': d.duration
      }, mets);
      var t = el('text', { x: cx, y: 672, 'text-anchor': 'middle', class: 'metric-line' }, g);
      var v = el('tspan', { class: 'metric-value small' }, t); v.textContent = fix(0, d.decimals);
      var u = el('tspan', { class: 'metric-unit small', dx: 6 }, t); u.textContent = d.unit;
      text(g, { x: cx, y: 704, 'text-anchor': 'middle', class: 'metric-label sm' }, d.label);
      refs.metricEls[d.key] = { valueEl: v, cfg: d };
    });

    /* ---------- origin（路径生长动画） ---------- */
    var og = el('g', { 'data-section': 'origin' }, svg);
    var oh = el('text', { x: PAD, y: 800, class: 'sec-title' }, og);
    el('tspan', { class: 'sec-no' }, oh).textContent = '01';
    el('tspan', { class: 'sec-name', dx: 18 }, oh).textContent = '产区 · 五座山头的风土';
    var regions = data.regions;
    var xs = [150, 330, 510, 690, 870];
    var baseY = 1076, valleyY = 1026;
    var peaks = regions.map(function (r, i) {
      var h = 58 + (Number(r.altitude_m) - 1000) / 650 * 130;
      return { x: xs[i], y: baseY - h, r: r };
    });
    var md = 'M ' + PAD + ' ' + baseY;
    var prevX = PAD;
    peaks.forEach(function (p, i) {
      var vx = i < peaks.length - 1 ? (p.x + peaks[i + 1].x) / 2 : 1016;
      md += ' Q ' + ((prevX + p.x) / 2).toFixed(1) + ' ' + p.y.toFixed(1) + ' ' + p.x + ' ' + p.y.toFixed(1);
      md += ' Q ' + ((p.x + vx) / 2).toFixed(1) + ' ' + (p.y + 22).toFixed(1) + ' ' + vx + ' ' + valleyY;
      prevX = vx;
    });
    md += ' L 1016 ' + baseY;
    el('path', { d: md + ' L ' + PAD + ' ' + baseY + ' Z', fill: 'url(#gradMountain)' }, og);
    var mountain = el('path', { id: 'mountain-path', class: 'anim-path', d: md, fill: 'none', stroke: C.leaf, 'stroke-width': 6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, og);
    peaks.forEach(function (p) {
      el('circle', { cx: p.x, cy: p.y, r: 8, fill: C.gold, stroke: '#14100D', 'stroke-width': 2 }, og);
      text(og, { x: p.x, y: p.y - 40, 'text-anchor': 'middle', class: 'peak-name' }, p.r.name);
      text(og, { x: p.x, y: p.y - 14, 'text-anchor': 'middle', class: 'peak-val' }, fix(p.r.area_mu / 1e4, 1) + ' 万亩 · ' + p.r.altitude_m + ' m');
    });
    var route = el('path', { id: 'route-path', class: 'anim-path', d: 'M 88 1134 C 300 1104 520 1160 760 1132 S 962 1120 1000 1136', fill: 'none', stroke: C.amber, 'stroke-width': 5, 'stroke-linecap': 'round' }, og);
    var arrow = el('g', { id: 'route-arrow' }, og);
    el('polygon', { points: '994,1124 1016,1136 994,1148', fill: C.amber }, arrow);
    text(og, { x: 1016, y: 1108, 'text-anchor': 'end', class: 'route-cap' }, '冷链干线 · 运抵烘焙中心');

    /* ---------- chain（加工链路泳道） ---------- */
    var cg = el('g', { 'data-section': 'chain' }, svg);
    var ch = el('text', { x: PAD, y: 1224, class: 'sec-title' }, cg);
    el('tspan', { class: 'sec-no' }, ch).textContent = '02';
    el('tspan', { class: 'sec-name', dx: 18 }, ch).textContent = '链路 · ' + M.cycle_days + ' 天从枝头到杯中';
    var rowsG = el('g', { id: 'chain-rows' }, cg);
    refs.chainRows = rowsG;
    var maxDays = M.cycle_days;
    M.stages.forEach(function (s, i) {
      var top = 1240 + i * 33, by = top + 22;
      el('circle', { cx: 82, cy: by - 8, r: 11, fill: '#241C16', stroke: C.stroke, 'stroke-width': 1 }, rowsG);
      text(rowsG, { x: 82, y: by - 3, 'text-anchor': 'middle', class: 'stage-seq' }, String(s.seq));
      text(rowsG, { x: 102, y: by, class: 'stage-name' }, s.stage);
      el('rect', { x: 236, y: by - 14, width: 520, height: 12, rx: 6, fill: C.track }, rowsG);
      el('rect', { x: 236, y: by - 14, width: (s.days / maxDays * 520).toFixed(1), height: 12, rx: 6, fill: STAGE_COLORS[i % 5] }, rowsG);
      text(rowsG, { x: 772, y: by, class: 'stage-days' }, s.days + ' 天');
      text(rowsG, { x: 1016, y: by, 'text-anchor': 'end', class: 'stage-cum' }, '累计第 ' + s.cumDay + ' 天');
    });

    /* ---------- channels（环形图 + 图例联动） ---------- */
    var hg = el('g', { 'data-section': 'channels' }, svg);
    var hh = el('text', { x: PAD, y: 1452, class: 'sec-title' }, hg);
    el('tspan', { class: 'sec-no' }, hh).textContent = '03';
    el('tspan', { class: 'sec-name', dx: 18 }, hh).textContent = '渠道 · ' + fix(M.annual_cups / 1e8, 1) + ' 亿杯去了哪里';
    var cx = DONUT.cx, cy = DONUT.cy, ro = DONUT.ro, ri = DONUT.ri;
    el('circle', { cx: cx, cy: cy, r: (ro + ri) / 2, fill: 'none', stroke: C.track, 'stroke-width': ro - ri }, hg);
    var a0 = 0;
    M.channels.forEach(function (c, i) {
      var color = CHANNEL_COLORS[i % CHANNEL_COLORS.length];
      var ang = c.share_pct * 3.6;
      var p = el('path', {
        class: 'seg', 'data-channel': c.id, 'data-index': i, 'data-share': c.share_pct,
        'data-start-angle': a0.toFixed(2), 'data-sweep': '0.00', d: '', fill: color
      }, hg);
      refs.segs.push({ el: p, ch: c, i: i, color: color, a0: a0, ang: ang });
      a0 += ang;
    });
    var ct = el('text', { x: cx, y: cy + 6, 'text-anchor': 'middle', class: 'donut-line' }, hg);
    el('tspan', { class: 'donut-value', id: 'donut-center-value' }, ct).textContent = fix(M.annual_cups / 1e8, 1);
    el('tspan', { class: 'donut-unit', dx: 8 }, ct).textContent = '亿杯';
    text(hg, { x: cx, y: cy + 42, 'text-anchor': 'middle', class: 'donut-cap' }, '年杯量 · 合成数据');

    var maxShare = Math.max.apply(null, M.channels.map(function (c) { return c.share_pct; }));
    M.channels.forEach(function (c, i) {
      var color = CHANNEL_COLORS[i % CHANNEL_COLORS.length];
      var y0 = 1524 + i * 60;
      var g = el('g', {
        class: 'legend-row', 'data-channel': c.id, 'data-index': i, tabindex: '0', role: 'button',
        'aria-label': c.name + '，占比 ' + fix(c.share_pct, 1) + '%，' + fix(c.cups_wan, 1) + ' 万杯'
      }, hg);
      el('rect', { class: 'legend-hit', x: 512, y: y0 - 30, width: 504, height: 60, rx: 14, fill: 'transparent', stroke: 'none' }, g);
      el('rect', { x: 528, y: y0 - 21, width: 18, height: 18, rx: 5, fill: color }, g);
      text(g, { x: 558, y: y0 - 3, class: 'legend-name' }, c.name);
      text(g, { x: 1016, y: y0 - 3, 'text-anchor': 'end', class: 'legend-pct', fill: color }, fix(c.share_pct, 1) + '%');
      el('rect', { x: 558, y: y0 + 9, width: 250, height: 10, rx: 5, fill: C.track }, g);
      var bar = el('rect', { class: 'legend-bar', x: 558, y: y0 + 9, width: 0, height: 10, rx: 5, fill: color, 'data-max-width': 250, 'data-max-share': maxShare, 'data-share': c.share_pct }, g);
      text(g, { x: 1016, y: y0 + 21, 'text-anchor': 'end', class: 'legend-cups' }, fix(c.cups_wan, 1) + ' 万杯');
      refs.rows.push({ el: g, bar: bar, ch: c, i: i, color: color });
    });
    refs.detail = text(hg, { x: PAD, y: 1872, id: 'channel-detail', class: 'channel-detail' }, '悬停 / 点击 / 聚焦图例查看渠道明细（占比 · 杯量 · 均价）');
    refs.detailHome = refs.detail.textContent;

    /* ---------- footer ---------- */
    var fg = el('g', { 'data-section': 'footer' }, svg);
    text(fg, { x: PAD, y: 1906, class: 'footer' }, '数据：山麓咖啡产业链合成数据集（seed ' + data.params.seed + '）· 全部为虚构演示数据 · 代码 MIT · 文档与数据 CC0-1.0');

    refs.svg = svg;
    refs.geom = { cx: cx, cy: cy, ro: ro, ri: ri };
    return refs;
  }

  function renderFrame(refs, M, T, t) {
    // F-14 路径生长：dashoffset = L × (1 − f)
    [['mountain', T.PATH_MOUNTAIN], ['route', T.PATH_ROUTE]].forEach(function (pair) {
      var key = pair[0], win = pair[1];
      var r = refs.paths && refs.paths[key];
      if (!r) return;
      var f = T.pathProgress(t, win.start, win.end);
      r.el.setAttribute('stroke-dasharray', r.L.toFixed(2));
      r.el.setAttribute('stroke-dashoffset', (r.L * (1 - f)).toFixed(3));
    });
    if (refs.arrow) refs.arrow.setAttribute('opacity', T.pathProgress(t, T.PATH_ROUTE.start, T.PATH_ROUTE.end).toFixed(3));

    // F-15 数字滚动
    Object.keys(refs.metricEls).forEach(function (k) {
      var m = refs.metricEls[k], d = m.cfg;
      var v = T.numberValue(t, Number(d.value), d.start, d.duration);
      m.valueEl.textContent = fix(v, d.decimals);
    });

    // F-16 环形分段展开 + F-10 图例条形
    refs.segs.forEach(function (s) {
      var sweep = T.segmentSweep(t, s.ch.share_pct, s.i);
      s.el.setAttribute('data-sweep', sweep.toFixed(2));
      s.el.setAttribute('d', sectorPath(refs.geom.cx, refs.geom.cy, refs.geom.ro, refs.geom.ri, s.a0, sweep));
    });
    refs.rows.forEach(function (r) {
      var g = T.segmentGrow(t, r.i);
      r.bar.setAttribute('width', (Number(r.ch.share_pct) / Number(r.bar.getAttribute('data-max-share')) * Number(r.bar.getAttribute('data-max-width')) * g).toFixed(2));
    });

    // 链路泳道淡入（装饰）
    if (refs.chainRows) refs.chainRows.setAttribute('opacity', T.chainReveal(t).toFixed(3));
  }

  root.CoffeeCharts = {
    build: build, renderFrame: renderFrame, sectorPath: sectorPath,
    COLORS: C, CHANNEL_COLORS: CHANNEL_COLORS, STAGE_COLORS: STAGE_COLORS, DONUT: DONUT
  };
})(typeof self !== 'undefined' ? self : this);
