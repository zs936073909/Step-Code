/* 应用控制层：状态机（t / playing / speed / active）、控制条、图例联动、导出、空态保护。
 * 对外暴露 window.CoffeeApp 供自动化验证脚本驱动。
 */
(function (root) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var T = root.CoffeeTimeline, CM = root.CoffeeMetrics;
  var svg = document.getElementById('infographic');
  var originalData = root.INFOGRAPHIC_DATA;
  var D = originalData, M = null, refs = null;
  var raf = null, lastTs = null;
  var state = { t: 0, playing: false, speed: 1, active: null, empty: false };
  var pinned = null, hover = null;

  var ui = {};
  ['btn-play', 'btn-replay', 'timeline', 'time-readout', 'btn-export-svg', 'btn-export-png', 'speed-group', 'viewport', 'stage', 'notice']
    .forEach(function (id) { ui[id] = document.getElementById(id); });

  function num(x) { return typeof x === 'number' && isFinite(x); }
  function validate(d) {
    if (!d || !Array.isArray(d.regions) || !Array.isArray(d.stages) || !Array.isArray(d.channels || [])) return { ok: false, reason: 'missing_arrays' };
    if (!d.regions.length || !d.stages.length || !(d.channels || []).length) return { ok: false, reason: 'empty_arrays' };
    var bad = false;
    d.regions.forEach(function (r) { if (!num(r.area_mu) || r.area_mu < 0 || !num(r.yield_ton) || r.yield_ton < 0) bad = true; });
    d.stages.forEach(function (s) { if (!num(s.days) || s.days < 0) bad = true; });
    d.channels.forEach(function (c) { if (!num(c.share_pct) || c.share_pct < 0 || !num(c.avg_price_yuan) || c.avg_price_yuan < 0) bad = true; });
    if (bad) return { ok: false, reason: 'invalid_numbers' };
    if (!d.params || !num(d.params.roast_loss_pct) || d.params.roast_loss_pct < 0 || d.params.roast_loss_pct > 100 || !num(d.params.dose_g) || d.params.dose_g <= 0) return { ok: false, reason: 'invalid_params' };
    var shareSum = d.channels.reduce(function (a, c) { return a + c.share_pct; }, 0);
    if (!(shareSum > 0)) return { ok: false, reason: 'zero_share' };
    return { ok: true };
  }

  function showEmpty(reason) {
    state.empty = true; state.playing = false; state.t = 0; state.active = null; pinned = null; hover = null;
    svg.removeAttribute('data-scene');
    svg.setAttribute('viewBox', '0 0 1080 1920'); svg.setAttribute('width', 1080); svg.setAttribute('height', 1920);
    svg.setAttribute('data-state', 'empty');
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var bg = document.createElementNS(NS, 'rect'); bg.setAttribute('width', 1080); bg.setAttribute('height', 1920); bg.setAttribute('fill', '#14100D'); svg.appendChild(bg);
    var t1 = document.createElementNS(NS, 'text');
    t1.setAttribute('id', 'empty-state'); t1.setAttribute('x', 540); t1.setAttribute('y', 930); t1.setAttribute('text-anchor', 'middle');
    t1.setAttribute('font-size', 64); t1.setAttribute('font-weight', 800); t1.setAttribute('fill', '#F5EDE3'); t1.setAttribute('data-reason', reason || 'empty');
    t1.textContent = '暂无数据'; svg.appendChild(t1);
    var t2 = document.createElementNS(NS, 'text');
    t2.setAttribute('x', 540); t2.setAttribute('y', 1000); t2.setAttribute('text-anchor', 'middle');
    t2.setAttribute('font-size', 28); t2.setAttribute('fill', '#B8A794'); t2.textContent = '数据集为空或字段不合法，请检查数据后重试'; svg.appendChild(t2);
    if (ui.notice) { ui.notice.textContent = '暂无数据：当前数据集为空或含非法数值（' + (reason || 'empty') + '）。'; ui.notice.hidden = false; }
    refs = null;
    syncControls();
  }

  function measure() {
    refs.paths = {
      mountain: { el: svg.querySelector('#mountain-path'), L: 0 },
      route: { el: svg.querySelector('#route-path'), L: 0 }
    };
    refs.paths.mountain.L = refs.paths.mountain.el.getTotalLength();
    refs.paths.route.L = refs.paths.route.el.getTotalLength();
    refs.arrow = svg.querySelector('#route-arrow');
  }

  function render() {
    if (state.empty || !refs) return;
    root.CoffeeCharts.renderFrame(refs, M, T, state.t);
    applyActive(state.active, true);
    syncControls();
  }

  function applyActive(id, keepDetail) {
    state.active = id || null;
    if (!refs) return;
    refs.segs.forEach(function (s) {
      if (!id) { s.el.setAttribute('opacity', '1'); s.el.setAttribute('stroke', 'none'); s.el.setAttribute('stroke-width', '0'); s.el.removeAttribute('data-active'); }
      else if (s.ch.id === id) { s.el.setAttribute('opacity', '1');
        s.el.setAttribute('stroke', '#F5EDE3'); s.el.setAttribute('stroke-width', '3'); s.el.setAttribute('data-active', 'true'); }
      else { s.el.setAttribute('opacity', '0.30'); s.el.setAttribute('stroke', 'none'); s.el.setAttribute('stroke-width', '0'); s.el.removeAttribute('data-active'); }
    });
    refs.rows.forEach(function (r) {
      if (id && r.ch.id === id) { r.el.classList.add('is-active'); r.el.setAttribute('aria-pressed', 'true'); }
      else { r.el.classList.remove('is-active'); r.el.setAttribute('aria-pressed', 'false'); }
    });
    if (refs.detail) {
      if (!id) refs.detail.textContent = refs.detailHome;
      else {
        var c = null; M.channels.forEach(function (x) { if (x.id === id) c = x; });
        if (c) refs.detail.textContent = c.name + ' · 占比 ' + CM.fix(c.share_pct, 1) + '% · ' + CM.fix(c.cups_wan, 1) + ' 万杯 · 均价 ' + CM.fix(c.avg_price_yuan, 2) + ' 元/杯';
      }
    }
  }

  function onHover(id) { hover = id; applyActive(pinned || hover); }
  function onLeave(id) { if (hover === id) hover = null; applyActive(pinned || hover); }
  function onToggle(id) { pinned = (pinned === id) ? null : id; applyActive(pinned || hover); }
  function onBlurRow(id) { if (hover === id) hover = null; applyActive(pinned || hover); }
  function clearActive() { pinned = null; hover = null; applyActive(null); }

  function bindLegend() {
    refs.rows.forEach(function (r) {
      var n = r.el;
      n.addEventListener('mouseenter', function () { onHover(r.ch.id); });
      n.addEventListener('mouseleave', function () { onLeave(r.ch.id); });
      n.addEventListener('click', function () { onToggle(r.ch.id); });
      n.addEventListener('focus', function () { onHover(r.ch.id); });
      n.addEventListener('blur', function () { onBlurRow(r.ch.id); });
      n.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' || ev.key === ' ' || ev.code === 'Space') { ev.preventDefault(); ev.stopPropagation(); onToggle(r.ch.id); }
        else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); clearActive(); }
      });
    });
  }

  function syncControls() {
    if (ui['btn-play']) {
      ui['btn-play'].textContent = state.playing ? '暂停' : '播放';
      ui['btn-play'].setAttribute('aria-pressed', state.playing ? 'true' : 'false');
      ui['btn-play'].disabled = state.empty;
    }
    if (ui.timeline) { ui.timeline.value = String(Math.round(state.t)); ui.timeline.disabled = state.empty; }
    if (ui['time-readout']) ui['time-readout'].textContent = (state.t / 1000).toFixed(2) + ' s / ' + (T.DURATION / 1000).toFixed(2) + ' s';
    if (ui['speed-group']) {
      Array.prototype.forEach.call(ui['speed-group'].querySelectorAll('.speed-btn'), function (b) {
        var on = Number(b.getAttribute('data-speed')) === state.speed;
        b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }
    if (ui['btn-export-svg']) ui['btn-export-svg'].disabled = state.empty;
    if (ui['btn-export-png']) ui['btn-export-png'].disabled = state.empty;
  }

  function tick(now) {
    if (!state.playing) { raf = null; return; }
    if (lastTs == null) lastTs = now;
    var dt = Math.min(Math.max(now - lastTs, 0), 250);
    lastTs = now;
    state.t = Math.min(T.DURATION, state.t + dt * state.speed);
    render();
    if (state.t >= T.DURATION) { state.playing = false; raf = null; syncControls(); return; }
    raf = root.requestAnimationFrame ? root.requestAnimationFrame(tick) : root.setTimeout(function () { tick(now + 16); }, 16);
  }

  function play() {
    if (state.empty) return;
    if (state.t >= T.DURATION) state.t = 0;
    state.playing = true; lastTs = null;
    syncControls();
    if (!raf) raf = root.requestAnimationFrame(tick);
  }
  function pause() {
    state.playing = false; lastTs = null;
    if (raf && root.cancelAnimationFrame) root.cancelAnimationFrame(raf);
    raf = null; syncControls();
  }
  function toggle() { state.playing ? pause() : play(); }
  function replay() { if (state.empty) return; pause(); state.t = 0; render(); play(); }
  function seek(ms) { state.t = Math.max(0, Math.min(T.DURATION, Number(ms) || 0)); render(); }
  function setSpeed(s) { s = Number(s); if (s === 0.5 || s === 1 || s === 2) { state.speed = s; syncControls(); } }

  /* ---------- 导出 ---------- */
  function buildExportSVG() {
    if (!refs) return '';
    var clone = svg.cloneNode(true);
    clone.setAttribute('xmlns', NS);
    clone.setAttribute('width', 1080); clone.setAttribute('height', 1920);
    clone.setAttribute('viewBox', '0 0 1080 1920');
    Array.prototype.forEach.call(clone.querySelectorAll('[tabindex]'), function (n) { n.removeAttribute('tabindex'); });
    var s = new root.XMLSerializer().serializeToString(clone);
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + s + '\n';
  }
  function download(name, blobUrl) {
    var a = document.createElement('a'); a.href = blobUrl; a.download = name; document.body.appendChild(a); a.click();
    setTimeout(function () { document.body.removeChild(a); }, 200);
  }
  function exportSVG() {
    var s = buildExportSVG(); if (!s) return;
    var blob = new Blob([s], { type: 'image/svg+xml;charset=utf-8' });
    download('coffee-journey-frame-' + Math.round(state.t) + 'ms.svg', URL.createObjectURL(blob));
  }
  function buildPNGDataURL() {
    return new Promise(function (resolve, reject) {
      var s = buildExportSVG(); if (!s) { reject(new Error('empty')); return; }
      var img = new Image();
      img.onload = function () {
        var cv = document.createElement('canvas'); cv.width = 1080; cv.height = 1920;
        var ctx = cv.getContext('2d'); ctx.fillStyle = '#14100D'; ctx.fillRect(0, 0, 1080, 1920);
        ctx.drawImage(img, 0, 0, 1080, 1920);
        try { resolve(cv.toDataURL('image/png')); } catch (e) { reject(e); }
      };
      img.onerror = function () { reject(new Error('svg_image_load_failed')); };
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(s);
    });
  }
  function exportPNG() {
    buildPNGDataURL().then(function (url) {
      var bin = atob(url.split(',')[1]); var arr = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      download('coffee-journey-frame-' + Math.round(state.t) + 'ms.png', URL.createObjectURL(new Blob([arr], { type: 'image/png' })));
    });
  }

  /* ---------- 适配缩放（F-12） ---------- */
  function fit() {
    if (!ui.viewport || !ui.stage) return;
    var r = ui.viewport.getBoundingClientRect();
    var s = Math.min(r.width / 1080, r.height / 1920);
    if (!isFinite(s) || s <= 0) s = 1;
    ui.stage.style.transform = 'translate(-50%, -50%) scale(' + s + ')';
    state.scale = s;
  }

  /* ---------- 初始化 / 换数据 ---------- */
  function setData(d) {
    pause();
    var v = validate(d);
    if (!v.ok) { showEmpty(v.reason); return v; }
    state.empty = false; state.t = 0; state.active = null; pinned = null; hover = null;
    D = d; M = CM.computeMetrics(D);
    svg.removeAttribute('data-state');
    refs = root.CoffeeCharts.build(svg, D, M);
    measure(); bindLegend();
    if (ui.notice) ui.notice.hidden = true;
    applyActive(null); render(); syncControls();
    return { ok: true };
  }

  function bindControls() {
    if (ui['btn-play']) ui['btn-play'].addEventListener('click', toggle);
    if (ui['btn-replay']) ui['btn-replay'].addEventListener('click', replay);
    if (ui.timeline) ui.timeline.addEventListener('input', function () {
      if (state.empty) return;
      var v = ui.timeline.value;   // 先取值：pause() 里的 syncControls 会用旧 state.t 回写 range.value
      pause(); seek(v);
    });
    if (ui['speed-group']) ui['speed-group'].addEventListener('click', function (ev) {
      var b = ev.target.closest ? ev.target.closest('.speed-btn') : null; if (b) setSpeed(b.getAttribute('data-speed'));
    });
    if (ui['btn-export-svg']) ui['btn-export-svg'].addEventListener('click', exportSVG);
    if (ui['btn-export-png']) ui['btn-export-png'].addEventListener('click', exportPNG);
    document.addEventListener('keydown', function (ev) {
      if (state.empty) return;
      var tag = (ev.target && ev.target.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea') return;
      if (tag === 'button') return;
      if (ev.key === ' ' || ev.code === 'Space') { ev.preventDefault(); toggle(); }
      else if (ev.key === 'ArrowLeft') { ev.preventDefault(); seek(state.t - 100); }
      else if (ev.key === 'ArrowRight') { ev.preventDefault(); seek(state.t + 100); }
      else if (ev.key === 'Home') { ev.preventDefault(); seek(0); }
      else if (ev.key === 'End') { ev.preventDefault(); seek(T.DURATION); }
      else if (ev.key === 'Escape') { clearActive(); }
    });
  }

  function init() {
    bindControls();
    setData(originalData);
    if (root.ResizeObserver && ui.viewport) { new root.ResizeObserver(fit).observe(ui.viewport); }
    root.addEventListener('resize', fit);
    fit();
    root.CoffeeApp.ready = true;
  }

  root.CoffeeApp = {
    ready: false,
    get data() { return D; },
    get metrics() { return M; },
    get state() { return state; },
    get refs() { return refs; },
    getMetrics: function () { return M; },
    validate: validate,
    setData: setData,
    resetData: function () { return setData(originalData); },
    renderAt: function (ms) { pause(); seek(ms); },
    seek: seek, play: play, pause: pause, toggle: toggle, replay: replay, setSpeed: setSpeed,
    remainingMs: function () { return T.remainingMs(state.t, state.speed); },
    setActiveChannel: function (id) { pinned = id || null; hover = null; applyActive(id || null); },
    getActiveChannel: function () { return state.active; },
    buildExportSVG: buildExportSVG, buildPNGDataURL: buildPNGDataURL,
    exportSVG: exportSVG, exportPNG: exportPNG, fit: fit
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(typeof self !== 'undefined' ? self : this);
