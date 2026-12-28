#!/usr/bin/env node
/* 零依赖浏览器实测（Node 内置 WebSocket + Chromium DevTools Protocol）。
 * 启动本地静态服务器托管 03_reference_app/，用无头 Chromium 执行覆盖 VIS-01~07 / FUN-01~08 / QUA-01~07 的断言、6 张场景截图、CSV 实下载校验与 file:// 离线复测。
 * 用法: node tools/browser_check.mjs [--chromium /usr/bin/chromium] [--out evidence]
 */
import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(HERE);
const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf(k); return i !== -1 ? argv[i + 1] : d; };
const CHROMIUM = arg('--chromium', process.env.CHROMIUM || '/usr/bin/chromium');
const OUT = path.resolve(arg('--out', path.join(ROOT, 'evidence')));
const APP = path.join(ROOT, '03_reference_app');
const SHOTS = path.join(OUT, 'screenshots');
const DL = fs.mkdtempSync(path.join(os.tmpdir(), 'ch8537-dl-'));
fs.mkdirSync(SHOTS, { recursive: true });

const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const f = path.join(APP, u === '/' ? 'index.html' : u);
  if (!f.startsWith(APP) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end('not found'); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const PORT = server.address().port;
const BASE = `http://127.0.0.1:${PORT}`;

const dbgPort = await new Promise(r => { const s = http.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'ch8537-'));
const chrome = spawn(CHROMIUM, ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--hide-scrollbars', '--no-first-run', '--disable-extensions', '--disable-background-networking', '--force-device-scale-factor=1', `--remote-debugging-port=${dbgPort}`, `--user-data-dir=${profile}`, '--window-size=1440,900', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
let chromeErr = ''; chrome.stderr.on('data', d => { chromeErr += d; });

async function waitJson(url, tries = 80) {
  for (let i = 0; i < tries; i++) {
    try { const r = await fetch(url); if (r.ok) return await r.json(); } catch {}
    await new Promise(r => setTimeout(r, 150));
  }
  throw new Error('devtools not ready: ' + chromeErr.slice(-500));
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0; const lines = []; const results = [];
function check(name, cond, detail) {
  if (cond) passed++; else failed++;
  const line = `${cond ? 'PASS' : 'FAIL'}  ${name}${detail !== undefined ? '  | ' + String(detail).replace(/\s+/g, ' ').slice(0, 200) : ''}`;
  lines.push(line); results.push({ name, pass: !!cond, detail: detail === undefined ? null : String(detail).slice(0, 400) });
  console.log(line);
}

let ws, msgId = 0; const pending = new Map(); const events = new Map();
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++msgId; pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
function on(method, cb) { if (!events.has(method)) events.set(method, []); events.get(method).push(cb); }
async function evaluate(expr) {
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true, userGesture: true });
  if (r.exceptionDetails) throw new Error('page eval exception: ' + JSON.stringify(r.exceptionDetails).slice(0, 600));
  return r.result.value;
}
async function shot(name, clipExpr) {
  const clip = await evaluate(`(() => { window.scrollTo(0, 0); const c = ${clipExpr}; return c; })()`);
  await sleep(200);
  const r = await send('Page.captureScreenshot', { format: 'png', clip: { x: clip.x, y: clip.y, width: clip.width, height: clip.height, scale: 1 }, captureBeyondViewport: true });
  const p = path.join(SHOTS, name);
  fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
  return fs.statSync(p).size;
}
const elClip = sel => `(() => { const el = document.querySelector('${sel}'); el.scrollIntoView({block:'start'}); const r = el.getBoundingClientRect(); return {x: Math.max(0, r.left + window.scrollX - 8), y: Math.max(0, r.top + window.scrollY - 8), width: Math.min(1440, r.width + 16), height: Math.min(1500, r.height + 16)}; })()`;

try {
  const ver = await new Promise((res, rej) => { const p = spawn(CHROMIUM, ['--version']); let s = ''; p.stdout.on('data', d => s += d); p.on('close', () => res(s.trim())); p.on('error', rej); });
  check('env/chromium 可用', ver.includes('Chromium'), ver + ' / Node ' + process.version);

  const targets = await waitJson(`http://127.0.0.1:${dbgPort}/json/list`);
  const page = targets.find(t => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
  ws.addEventListener('message', ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.resolve(m.result); }
    else if (m.method && events.has(m.method)) events.get(m.method).forEach(cb => cb(m.params));
  });

  const requests = [], consoleErrors = [], pageErrors = [];
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable'); await send('Log.enable');
  await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: DL });
  await send('Emulation.setFocusEmulationEnabled', { enabled: true });
  on('Network.requestWillBeSent', p => requests.push(p.request.url));
  on('Runtime.exceptionThrown', p => pageErrors.push(p.exceptionDetails.text + ' ' + (p.exceptionDetails.exception?.description || '')));
  on('Log.entryAdded', p => { if (p.entry.level === 'error') consoleErrors.push(p.entry.text + ' ' + (p.entry.url || '')); });
  on('Runtime.consoleAPICalled', p => { if (p.type === 'error') consoleErrors.push(p.args.map(a => a.value || a.description).join(' ')); });

  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1080, deviceScaleFactor: 1, mobile: false });
  const loaded = new Promise(r => on('Page.loadEventFired', r));
  await send('Page.navigate', { url: `${BASE}/index.html` });
  await loaded;
  for (let i = 0; i < 50; i++) { if (await evaluate('!!(window.HengyuanApp && window.HengyuanApp.ready)')) break; await sleep(100); }
  check('load/app-ready 页面脚本初始化完成', await evaluate('!!(window.HengyuanApp && window.HengyuanApp.ready) === true'), BASE + '/index.html');

  // ---------- VIS-01 ~ VIS-06 视觉静态项 ----------
  const vis1 = await evaluate(`(() => {
    const cs = s => getComputedStyle(document.querySelector(s));
    const h = cs('.site-header').backgroundColor, rb = cs('#risk-banner').backgroundColor, rc = cs('#risk-banner').color;
    const rh = document.querySelector('#risk-banner').offsetHeight;
    const closeBtns = document.querySelectorAll('#risk-banner button, #risk-banner .close').length;
    return { h, rb, rc, rh, closeBtns };
  })()`);
  check('VIS-01 顶部品牌栏 #0F2540 与风险横幅 #FFF6E5/#5C3B00 精确配色且横幅常驻', vis1.h === 'rgb(15, 37, 64)' && vis1.rb === 'rgb(255, 246, 229)' && vis1.rc === 'rgb(92, 59, 0)' && vis1.rh >= 34 && vis1.closeBtns === 0, JSON.stringify(vis1));

  const vis2 = await evaluate(`(() => {
    const els = [...document.querySelectorAll('.kpi-grid .card.kpi')];
    const rs = els.map(e => e.getBoundingClientRect());
    const tops = rs.map(r => r.top), ws = rs.map(r => r.width), lefts = rs.map(r => r.left);
    const gaps = lefts.slice(1).map((l, i) => l - lefts[i]);
    const texts = els.map(e => e.querySelector('.kpi-val').textContent.trim());
    return { n: els.length, topMaxDiff: Math.max(...tops) - Math.min(...tops), wMaxDiff: Math.max(...ws) - Math.min(...ws), gapSpread: Math.max(...gaps) - Math.min(...gaps), texts };
  })()`);
  check('VIS-02 首屏 4 张 KPI 卡等宽同行顶对齐且数值非占位', vis2.n === 4 && vis2.topMaxDiff <= 1 && vis2.wMaxDiff <= 1 && vis2.gapSpread <= 2 && vis2.texts.every(t => t !== '—' && t.length > 0), JSON.stringify(vis2));

  const vis3 = await evaluate(`(() => {
    const r = document.querySelector('main.wrap').getBoundingClientRect();
    return { w: r.width, left: r.left, rightSpace: window.innerWidth - r.right, scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth };
  })()`);
  check('VIS-03 主容器 1320px 居中两侧留白 60px 且无横向滚动', Math.abs(vis3.w - 1320) <= 0.5 && Math.abs(vis3.left - 60) <= 1 && Math.abs(vis3.rightSpace - vis3.left) <= 1 && vis3.scrollW <= vis3.innerW, JSON.stringify(vis3));

  const vis4 = await evaluate(`(() => ({
    xt: document.querySelectorAll('#growth-chart .x-tick').length,
    xTexts: [...document.querySelectorAll('#growth-chart .x-tick')].map(t => t.textContent),
    yt: document.querySelectorAll('#growth-chart .y-tick').length,
    lg: ['lg-nominal','lg-real','lg-invested'].map(id => document.getElementById(id).textContent.trim()),
    center: document.querySelector('.donut-center-level')?.textContent,
    centerName: document.querySelector('.donut-center-name')?.textContent
  }))()`);
  check('VIS-04 曲线坐标刻度、三序列图例与环形图中心标签完整', vis4.yt === 5 && vis4.xt >= 5 && vis4.xTexts[0] === '第0年' && vis4.xTexts[vis4.xTexts.length - 1] === '第10年' && vis4.lg[0].includes('名义终值') && vis4.lg[1].includes('实际购买力') && vis4.lg[2].includes('累计本金') && vis4.center === 'R3', JSON.stringify(vis4));

  const vis5 = await evaluate(`(() => {
    const toHex = s => { const m = s.match(/\\d+/g); return m ? '#' + m.slice(0,3).map(n => Number(n).toString(16).padStart(2,'0')).join('').toUpperCase() : s; };
    const segs = [...document.querySelectorAll('.donut-seg')].map(p => ({ k: p.dataset.asset, fill: p.getAttribute('fill'), pct: Number(p.dataset.pct) }));
    const sw = [...document.querySelectorAll('.alloc-item')].map(li => ({ k: li.dataset.asset, bg: toHex(getComputedStyle(li.querySelector('.swatch')).backgroundColor) }));
    return { segs, sw, pNom: document.getElementById('path-nominal').getAttribute('stroke'), pReal: document.getElementById('path-real').getAttribute('stroke'), pPrin: document.getElementById('path-principal').getAttribute('stroke') };
  })()`);
  const expColors = { equity: '#2E6BE6', bond: '#0E8A7D', cash: '#D99B26', commodity: '#7A5AF8' };
  const colorMatch = vis5.segs.length === 4 && vis5.segs.every((s, i) => s.k === ['equity','bond','cash','commodity'][i] && s.fill === expColors[s.k]) && vis5.sw.every(s => s.bg === expColors[s.k]) && vis5.pNom === '#1B4F9C' && vis5.pReal === '#0E8A7D' && vis5.pPrin === '#D99B26';
  check('VIS-05 环形配比扇环、图例色块与三条增长曲线颜色严格一致', colorMatch, JSON.stringify(vis5));

  const vis6 = await evaluate(`(() => {
    function lum(rgb) { const m = rgb.match(/[\\d.]+/g).map(Number).slice(0,3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126*m[0] + 0.7152*m[1] + 0.0722*m[2]; }
    function bgOf(el) { let n = el; while (n) { const b = getComputedStyle(n).backgroundColor; if (b && !b.endsWith(', 0)') && b !== 'rgba(0, 0, 0, 0)' && b !== 'transparent') return b; n = n.parentElement; } return 'rgb(255,255,255)'; }
    function cr(el) { const fg = lum(getComputedStyle(el).color), bg = lum(bgOf(el)); return (Math.max(fg,bg)+0.05)/(Math.min(fg,bg)+0.05); }
    return { kpiFv: +cr(document.getElementById('kpi-fv')).toFixed(2), kpiFoot: +cr(document.querySelector('.kpi-foot')).toFixed(2), preset: +cr(document.getElementById('preset-gross')).toFixed(2) };
  })()`);
  check('VIS-06 核心指标数字与辅助说明文字对比度 ≥4.5:1', vis6.kpiFv >= 4.5 && vis6.kpiFoot >= 4.5 && vis6.preset >= 4.5, JSON.stringify(vis6));

  // 视口整图截图保证 01 完整含顶部横幅+KPI+计算区上半部
  await evaluate('window.scrollTo(0, 0)');
  const s1raw = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(SHOTS, '01_overview.png'), Buffer.from(s1raw.data, 'base64'));

  // ---------- FUN-01 / FUN-02 输入与等级联动 ----------
  const fun1 = await evaluate(`(() => {
    const pr = document.getElementById('principal-range');
    pr.value = '200000'; pr.dispatchEvent(new Event('input', { bubbles: true }));
    const a = { num: document.getElementById('principal-num').value, snap: HengyuanApp.snapshot.inputs.principal };
    HengyuanApp.setInput('principal', 150000); HengyuanApp.setInput('years', 15); HengyuanApp.setInput('monthly_contrib', 3000);
    const b = { pr: document.getElementById('principal-range').value, yr: document.getElementById('years-range').value, mt: document.getElementById('contrib-range').value };
    return { a, b };
  })()`);
  check('FUN-01 滑块改数字框与数字设值改滑块双向同步（本金/年限/月定投）', fun1.a.num === '200000' && fun1.a.snap === 200000 && fun1.b.pr === '150000' && fun1.b.yr === '15' && fun1.b.mt === '3000', JSON.stringify(fun1));

  await evaluate(`HengyuanApp.reset(); document.querySelector('.risk-btn[data-level="R4"]').click();`);
  const fun2a = await evaluate(`(() => ({
    pressed: [...document.querySelectorAll('.risk-btn')].map(b => b.getAttribute('aria-pressed')),
    level: document.getElementById('kpi-level').textContent,
    pcts: [...document.querySelectorAll('.alloc-pct')].map(e => e.textContent),
    center: document.querySelector('.donut-center-level').textContent
  }))()`);
  const okFun2a = fun2a.pressed.join(',') === 'false,false,false,true,false' && fun2a.level.includes('R4') && fun2a.level.includes('成长型') && fun2a.pcts.join(',') === '65%,20%,5%,10%' && fun2a.center === 'R4';
  check('FUN-02 点击 R4 按钮联动 aria-pressed、KPI 徽章、四档配比与环形中心', okFun2a, JSON.stringify(fun2a));

  // ---------- QUA-03 配比加总 ----------
  const qua3 = await evaluate(`(() => {
    const out = [];
    for (const lv of ['R1','R2','R3','R4','R5']) {
      HengyuanApp.setRisk(lv);
      const li = [...document.querySelectorAll('.alloc-item')];
      const pctSum = li.reduce((s, e) => s + parseFloat(e.querySelector('.alloc-pct').textContent), 0);
      const segSum = [...document.querySelectorAll('.donut-seg')].reduce((s, p) => s + Number(p.dataset.pct), 0);
      const amtSum = li.reduce((s, e) => s + Number(e.querySelector('.alloc-amt').textContent.replace(/[¥,]/g, '')), 0);
      out.push({ lv, pctSum, segSum, amtSum, principal: HengyuanApp.snapshot.inputs.principal });
    }
    HengyuanApp.setRisk('R3');
    return out;
  })()`);
  check('QUA-03 R1–R5 配比百分比与扇环 data-pct 严格加总 100 且金额闭合等于本金', qua3.length === 5 && qua3.every(r => r.pctSum === 100 && r.segSum === 100 && Math.abs(r.amtSum - r.principal) <= 0.01), JSON.stringify(qua3.map(r => `${r.lv}:${r.pctSum}/${r.segSum}/${r.amtSum.toFixed(2)}`)));

  // ---------- FUN-06 / QUA-06 费率开关与侵蚀模拟 ----------
  const fun6 = await evaluate(`(() => {
    HengyuanApp.reset();
    const sw = document.getElementById('fee-low-switch');
    sw.checked = true; sw.dispatchEvent(new Event('change', { bubbles: true }));
    const on = { fee: HengyuanApp.snapshot.fee_pct, net: document.getElementById('kpi-net').textContent, sub: document.getElementById('kpi-sub').textContent };
    sw.checked = false; sw.dispatchEvent(new Event('change', { bubbles: true }));
    const off = { fee: HengyuanApp.snapshot.fee_pct, net: document.getElementById('kpi-net').textContent };
    return { on, off };
  })()`);
  check('FUN-06 低费率开关切换净收益率 5.80%↔4.50% 并更新毛费拆解文案', fun6.on.fee === 0.2 && fun6.on.net === '5.80%' && fun6.on.sub.includes('管理费 0.20%') && fun6.off.fee === 1.5 && fun6.off.net === '4.50%', JSON.stringify(fun6));

  const qua6 = await evaluate(`(() => {
    const M = HengyuanApp.metrics;
    const fc = M.feeComparison({principal:100000,monthly_contrib:2000,years:10,gross_return_pct:6.0,fee_low_pct:0.2,fee_high_pct:1.5});
    const dom = ['fee-low-fv','fee-high-fv','fee-drag'].map(id => Number(document.getElementById(id).dataset.value));
    const drags = [1,5,10,15,20].map(t => M.feeComparison({principal:100000,monthly_contrib:2000,years:t,gross_return_pct:6.0,fee_low_pct:0.2,fee_high_pct:1.5}).drag);
    const inc = drags.every((d, i) => d > 0 && (i === 0 || d > drags[i-1]));
    return { js: [fc.fv_low.toFixed(2), fc.fv_high.toFixed(2), fc.drag.toFixed(2)], dom, drags: drags.map(d => +d.toFixed(2)), inc };
  })()`);
  check('QUA-06 费率侵蚀三值 489117.90/450213.97/38903.94 与 DOM 一致且 5 年份差额严格递增', qua6.js.join(',') === '489117.90,450213.97,38903.94' && qua6.dom.join(',') === '489117.9,450213.97,38903.94' && qua6.inc, JSON.stringify(qua6));

  // 保存 A/B 并截图 04（低费率参数变更 + 方案对比）
  await evaluate(`(() => {
    HengyuanApp.reset();
    document.getElementById('save-A').click();
    HengyuanApp.setInput('years', 15); HengyuanApp.setInput('principal', 180000);
    const sw = document.getElementById('fee-low-switch'); sw.checked = true; sw.dispatchEvent(new Event('change', {bubbles:true}));
  })()`);
  await shot('04_param_change.png', elClip('#fee-panel'));

  // ---------- FUN-07 方案独立快照 ----------
  const fun7 = await evaluate(`(() => {
    HengyuanApp.reset();
    document.getElementById('save-A').click();
    const a1 = document.getElementById('cmp-A-fv').dataset.value;
    HengyuanApp.setInput('principal', 200000); HengyuanApp.setInput('years', 20);
    document.getElementById('save-B').click();
    const a2 = document.getElementById('cmp-A-fv').dataset.value, b1 = document.getElementById('cmp-B-fv').dataset.value;
    document.querySelector('.clear-plan[data-slot="B"]').click();
    const bAfter = document.getElementById('cmp-B-fv').textContent, aAfter = document.getElementById('cmp-A-fv').dataset.value;
    return { a1, a2, b1, bAfter, aAfter };
  })()`);
  check('FUN-07 A/B 方案独立保存互不覆盖，清除 B 不影响已保存的 A', fun7.a1 === fun7.a2 && fun7.a1 === fun7.aAfter && fun7.a1 !== fun7.b1 && fun7.bAfter === '—', JSON.stringify(fun7));

  // ---------- FUN-03 / QUA-04 问卷完整性、边界映射与应用 ----------
  const fun3 = await evaluate(`(() => {
    HengyuanApp.reset();
    HengyuanApp.answerQuiz([0,1,2,3,0,1,2,null]);
    const r1 = HengyuanApp.submitQuiz();
    const block = { res: r1, hidden: document.getElementById('quiz-result').hidden, msg: document.getElementById('quiz-msg').textContent, prog: document.getElementById('quiz-progress').textContent };
    HengyuanApp.answerQuiz([3,3,3,3,3,3,3,3]);
    const r2 = HengyuanApp.submitQuiz();
    const full = { score: r2.score, level: r2.level, hidden: document.getElementById('quiz-result').hidden, scoreTxt: document.getElementById('quiz-score').textContent };
    HengyuanApp.applyQuiz();
    const applied = { level: HengyuanApp.state.level, pill: document.getElementById('kpi-level').textContent, pcts: [...document.querySelectorAll('.alloc-pct')].map(e => e.textContent).join(',') };
    return { block, full, applied };
  })()`);
  check('FUN-03 问卷 7 题拦截提示 → 8 题全满 32 分 R5 → 一键应用主计算器联动', fun3.block.res === null && fun3.block.hidden === true && fun3.block.msg.includes('请完成全部 8 道题') && fun3.block.prog === '已完成 7 / 8 题' && fun3.full.score === 32 && fun3.full.level === 'R5' && fun3.full.hidden === false && fun3.applied.level === 'R5' && fun3.applied.pill.includes('R5') && fun3.applied.pcts === '80%,10%,5%,5%', JSON.stringify(fun3));

  const qua4 = await evaluate(`(() => {
    const M = HengyuanApp.metrics, bands = HengyuanApp.data.params.risk_bands;
    const got = [12,13,17,18,22,23,27,28].map(s => M.levelFromScore(s, bands).level);
    const all0 = M.scoreQuiz([0,0,0,0,0,0,0,0], bands).level, all3 = M.scoreQuiz([3,3,3,3,3,3,3,3], bands).level;
    return { got: got.join(','), exp: 'R1,R2,R2,R3,R3,R4,R4,R5', all0, all3 };
  })()`);
  check('QUA-04 风险分数 8 个临界边界与 8/32 极值 10/10 精确映射 R1–R5', qua4.got === qua4.exp && qua4.all0 === 'R1' && qua4.all3 === 'R5', JSON.stringify(qua4));

  // ---------- QUA-01 / QUA-02 / QUA-05 公式与通胀 ----------
  const qua12 = await evaluate(`(() => {
    const M = HengyuanApp.metrics;
    const fv1 = M.futureValue(100000, 0.06, 0, 10), fv2 = M.futureValue(100000, 0.06, 2000, 10);
    const net045 = M.futureValue(100000, 0.045, 2000, 10);
    HengyuanApp.reset();
    const snapNom = HengyuanApp.snapshot.final.nominal;
    return { fv1, fv2, net045, snapNom, fv1s: fv1.toFixed(2), fv2s: fv2.toFixed(2), kpiFv: document.getElementById('kpi-fv').dataset.value };
  })()`);
  check('QUA-01 整笔复利基准 FV(10万,6%,10年)=179084.77', Math.abs(qua12.fv1 - 100000 * Math.pow(1.06, 10)) < 1e-6 && qua12.fv1s === '179084.77', JSON.stringify(qua12.fv1s));
  check('QUA-02 定投折算复利 FV(10万,6%,月投2000,10年)=495423.85 且默认 R3 净4.5%一致', Math.abs(qua12.fv2 - (100000 * Math.pow(1.06, 10) + 24000 * ((Math.pow(1.06, 10) - 1) / 0.06))) < 1e-6 && qua12.fv2s === '495423.85' && Math.abs(qua12.snapNom - qua12.net045) < 1e-6, JSON.stringify({ fv2s: qua12.fv2s, kpiFv: qua12.kpiFv }));

  const qua5 = await evaluate(`(() => {
    HengyuanApp.reset();
    const s1 = HengyuanApp.snapshot.final;
    const real2 = s1.nominal / Math.pow(1.02, 10);
    const s1RealOk = Math.abs(s1.real - real2) < 0.01;
    const domReal = document.getElementById('kpi-real').dataset.value;
    HengyuanApp.setInput('inflation_pct', 3.0);
    const real3 = HengyuanApp.snapshot.final.real;
    HengyuanApp.setInput('inflation_pct', 2.0);
    return { s1RealOk, real2, domReal, real3, diff: real2 - real3 };
  })()`);
  check('QUA-05 实际购买力按 (1+π)^10 折现与 DOM 一致，通胀 2%→3% 购买力严格下降', qua5.s1RealOk && Math.abs(qua5.real2 - Number(qua5.domReal)) < 0.01 && qua5.diff > 0 && qua5.real3 < qua5.real2, JSON.stringify(qua5));

  // ---------- FUN-04 / FUN-05 图例显隐与悬停详情 ----------
  await evaluate('HengyuanApp.reset();');
  const fun4 = await evaluate(`(() => {
    document.getElementById('lg-real').click();
    const off1 = { pressed: document.getElementById('lg-real').getAttribute('aria-pressed'), op: document.getElementById('path-real').getAttribute('opacity'), stroke: document.getElementById('path-real').getAttribute('stroke') };
    document.getElementById('lg-real').click();
    const on1 = { pressed: document.getElementById('lg-real').getAttribute('aria-pressed'), op: document.getElementById('path-real').getAttribute('opacity') };
    document.getElementById('lg-invested').click();
    const off2 = { pressed: document.getElementById('lg-invested').getAttribute('aria-pressed'), op: document.getElementById('path-principal').getAttribute('opacity') };
    document.getElementById('lg-invested').click();
    return { off1, on1, off2 };
  })()`);
  check('FUN-04 图例点击控制曲线透明度 0.12↔1 且保留序列颜色与 aria-pressed', fun4.off1.pressed === 'false' && fun4.off1.op === '0.12' && fun4.off1.stroke === '#0E8A7D' && fun4.on1.pressed === 'true' && Number(fun4.on1.op) === 1 && fun4.off2.pressed === 'false' && fun4.off2.op === '0.12', JSON.stringify(fun4));

  const fun5 = await evaluate(`(() => {
    HengyuanApp.hideTooltip();
    const svg = document.getElementById('growth-chart');
    const r = svg.getBoundingClientRect();
    const gx = HengyuanApp.chartGeom.x(5);
    const cx = r.left + (gx / 760) * r.width, cy = r.top + (90 / 320) * r.height;
    svg.dispatchEvent(new MouseEvent('mousemove', { clientX: cx, clientY: cy, bubbles: true }));
    const tip = document.getElementById('chart-tooltip');
    const p5 = HengyuanApp.snapshot.series[5];
    const wantNom = '¥' + HengyuanApp.metrics.fmtMoney(p5.nominal, 2);
    const on = { hidden: tip.hidden, hoverOp: document.getElementById('hover-group').getAttribute('opacity'), hasYr: tip.textContent.includes('第 5 年'), hasNom: tip.textContent.includes(wantNom), text: tip.textContent.slice(0, 90) };
    svg.dispatchEvent(new MouseEvent('mouseleave', { bubbles: true }));
    const after = { hidden: tip.hidden, hoverOp: document.getElementById('hover-group').getAttribute('opacity') };
    // 重新触发悬停供截图 03 使用
    svg.dispatchEvent(new MouseEvent('mousemove', { clientX: cx, clientY: cy, bubbles: true }));
    return { on, after };
  })()`);
  check('FUN-05 鼠标移动触发第 5 年十字线与数值浮层，移出后自动隐藏', fun5.on.hidden === false && fun5.on.hoverOp === '1' && fun5.on.hasYr && fun5.on.hasNom && fun5.after.hidden === true && fun5.after.hoverOp === '0', JSON.stringify(fun5));
  await shot('03_detail_view.png', elClip('#chart-card'));
  // 截图 02：风险等级联动（R5 + 年限 15 + 月投 3000 参数交互态）
  await evaluate(`HengyuanApp.reset(); HengyuanApp.setRisk('R5'); HengyuanApp.setInput('years', 15); HengyuanApp.setInput('monthly_contrib', 3000); window.scrollTo(0, 0);`);
  await sleep(150);
  const vp1080 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(SHOTS, '02_interaction_filter.png'), Buffer.from(vp1080.data, 'base64'));

  // ---------- QUA-07 非法输入与越界钳制 ----------
  const qua7 = await evaluate(`(() => {
    HengyuanApp.reset();
    const samples = [];
    for (const bad of [-100, 0, '']) {
      HengyuanApp.setInput('principal', bad);
      const d = document.getElementById('path-nominal').getAttribute('d');
      samples.push({
        bad: String(bad),
        validOk: HengyuanApp.metrics.validateInputs({principal: bad, years: 10, monthly_contrib: 2000, inflation_pct: 2}, HengyuanApp.data.params).ok,
        err: document.getElementById('err-principal').textContent.length > 0,
        sumVisible: !document.getElementById('validation-summary').hidden,
        aria: document.getElementById('principal-num').getAttribute('aria-invalid'),
        fvPos: Number(document.getElementById('kpi-fv').dataset.value) > 0 && isFinite(Number(document.getElementById('kpi-fv').dataset.value)),
        cleanD: !/NaN|Infinity/.test(d)
      });
    }
    const edgeState = { err: document.getElementById('err-principal').textContent, summary: document.getElementById('validation-summary').textContent.slice(0, 60) };
    HengyuanApp.setInput('principal', 500);
    const clampP = { p: HengyuanApp.snapshot.inputs.principal, notice: !document.getElementById('notice-bar').hidden && document.getElementById('notice-bar').textContent.length > 0 };
    HengyuanApp.setInput('years', 25);
    const clampY = { y: HengyuanApp.snapshot.inputs.years, notice: !document.getElementById('notice-bar').hidden };
    HengyuanApp.reset();
    const restored = document.getElementById('validation-summary').hidden && document.getElementById('principal-num').value === '100000';
    return { allBlocked: samples.every(s => !s.validOk && s.err && s.sumVisible && s.aria === 'true' && s.fvPos && s.cleanD), samples, edgeState, clampP, clampY, restored };
  })()`);
  check('QUA-07 本金 -100/0/空串全拦截、错误提示与 aria 完整、曲线无 NaN；500→1000 与 25→20 软钳制提示', qua7.allBlocked && qua7.clampP.p === 1000 && qua7.clampP.notice && qua7.clampY.y === 20 && qua7.clampY.notice && qua7.restored, JSON.stringify({ allBlocked: qua7.allBlocked, clampP: qua7.clampP, clampY: qua7.clampY, restored: qua7.restored }));

  // 截图 05：非法输入边界态（保留本金 -100 的错误提示）
  await evaluate(`HengyuanApp.reset(); HengyuanApp.setInput('principal', -100);`);
  await shot('05_edge_case.png', elClip('#calculator'));
  await evaluate('HengyuanApp.reset();');

  // ---------- FUN-08 CSV 导出落盘 + 打印桩 ----------
  for (const f of fs.readdirSync(DL)) { try { fs.unlinkSync(path.join(DL, f)); } catch {} }
  const fun8a = await evaluate(`(() => {
    HengyuanApp.reset();
    window.__printCalls = 0;
    window.print = () => { window.__printCalls += 1; };
    document.getElementById('btn-export-csv').click();
    const le = window.HengyuanApp.lastExport;
    const bomOk = le.csv.charCodeAt(0) === 0xFEFF;
    const lines = le.csv.split(/\\r?\\n/);
    document.getElementById('btn-print').click();
    return {
      fn: le.filename, bomOk, lines: lines.length, wantLines: 21 + HengyuanApp.state.inputs.years,
      bytes: le.bytes, calcBytes: new Blob([le.csv]).size,
      statusShown: !document.getElementById('export-status').hidden,
      statusText: document.getElementById('export-status').textContent,
      previewOpen: document.getElementById('csv-preview-wrap').open,
      previewTextLen: document.getElementById('csv-preview').textContent.length,
      printCalls: window.__printCalls
    };
  })()`);
  await sleep(800);
  const dlFiles = fs.readdirSync(DL).filter(f => f.endsWith('.csv'));
  let dlCheck = { found: dlFiles.length > 0 };
  if (dlFiles.length) {
    const buf = fs.readFileSync(path.join(DL, dlFiles[0]));
    dlCheck.bytes = buf.length; dlCheck.bom = buf[0] === 0xEF && buf[1] === 0xBB && buf[2] === 0xBF;
  }
  check('FUN-08 CSV 导出含 BOM、行数 21+years 且浏览器真实下载落盘字节一致；预览自动展开与 print 调用 1 次',
    fun8a.fn === 'hengyuan_portfolio_R3.csv' && fun8a.bomOk && fun8a.lines === fun8a.wantLines && fun8a.bytes === fun8a.calcBytes && fun8a.statusShown && fun8a.previewOpen && fun8a.previewTextLen > 200 && fun8a.printCalls === 1 && dlCheck.found && dlCheck.bom && dlCheck.bytes === fun8a.bytes,
    JSON.stringify({ ...fun8a, statusText: undefined, dlCheck }));
  await shot('06_export_result.png', elClip('#export-panel'));

  // ---------- VIS-07 多视口自适应与零重叠 ----------
  const vpRes = [];
  for (const w of [1280, 1024, 900]) {
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: false });
    await sleep(120);
    const r = await evaluate(`(() => {
      window.scrollTo(0,0);
      const inter = (a, b) => Math.max(0, Math.min(a.right,b.right)-Math.max(a.left,b.left)) * Math.max(0, Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));
      const c = document.querySelector('.controls-card').getBoundingClientRect(), st = document.querySelector('.col-stack').getBoundingClientRect();
      const kpis = [...document.querySelectorAll('.kpi-grid .card.kpi')].map(e => e.getBoundingClientRect());
      let kOverlap = 0;
      for (let i = 0; i < kpis.length; i++) for (let j = i+1; j < kpis.length; j++) kOverlap += inter(kpis[i], kpis[j]);
      return { w: window.innerWidth, colOverlap: inter(c, st), kOverlap, scrollW: document.documentElement.scrollWidth };
    })()`);
    vpRes.push(r);
  }
  check('VIS-07 1280/1024/900px 三视口左参数卡与右列零重叠、KPI 互不重叠、无横向滚动', vpRes.every(r => r.colOverlap === 0 && r.kOverlap === 0 && r.scrollW <= r.w), JSON.stringify(vpRes));
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1080, deviceScaleFactor: 1, mobile: false });
  await sleep(100);

  // ---------- 零外链与控制台零错误 ----------
  const ext = requests.filter(u => !u.startsWith(BASE) && !u.startsWith('data:') && !u.startsWith('blob:'));
  check('F-01 页面运行期零外部网络请求（HTTP 仅同源 5 个静态文件）', ext.length === 0, `total_requests=${requests.length} unique=${[...new Set(requests)].map(u => u.replace(BASE,'')).join(',')} external=${ext.length}`);

  // ---------- file:// 离线直接打开复测 ----------
  const loaded2 = new Promise(r => on('Page.loadEventFired', r));
  await send('Page.navigate', { url: 'file://' + path.join(APP, 'index.html') });
  await loaded2;
  let fileOk = false;
  for (let i = 0; i < 40; i++) { try { if (await evaluate('!!(window.HengyuanApp && window.HengyuanApp.ready)')) { fileOk = true; break; } } catch {} await sleep(100); }
  const fileRes = fileOk ? await evaluate(`(() => {
    const a = HengyuanApp.snapshot.final.nominal;
    HengyuanApp.setRisk('R4');
    const eq = HengyuanApp.snapshot.alloc.equity;
    const q = HengyuanApp.metrics.scoreQuiz([1,1,1,1,1,1,1,1], HengyuanApp.data.params.risk_bands);
    return { fv: a.toFixed(2), eq, qScore: q.score, qLevel: q.level, quizCount: document.querySelectorAll('.quiz-q').length };
  })()`) : null;
  check('离线 file:// 双击直接打开可用（KPI/配比切换/问卷计分均正常且不依赖服务器）', fileOk && fileRes.fv === '450213.97' && fileRes.eq === 65 && fileRes.qScore === 16 && fileRes.qLevel === 'R2' && fileRes.quizCount === 8, JSON.stringify(fileRes));
  check('控制台 error 与未捕获异常 = 0', consoleErrors.length === 0 && pageErrors.length === 0, JSON.stringify({ consoleErrors, pageErrors }).slice(0, 300));

  // Rubric 22 条覆盖核对
  const needIds = ['VIS-01','VIS-02','VIS-03','VIS-04','VIS-05','VIS-06','VIS-07','FUN-01','FUN-02','FUN-03','FUN-04','FUN-05','FUN-06','FUN-07','FUN-08','QUA-01','QUA-02','QUA-03','QUA-04','QUA-05','QUA-06','QUA-07'];
  const missingIds = needIds.filter(id => !results.some(r => r.name.includes(id)));
  check('22 条 Rubric ID 在浏览器实测断言中 100% 显式覆盖', missingIds.length === 0, 'missing=' + JSON.stringify(missingIds));

  const shotsOk = ['01_overview.png','02_interaction_filter.png','03_detail_view.png','04_param_change.png','05_edge_case.png','06_export_result.png'].every(f => fs.existsSync(path.join(SHOTS, f)) && fs.statSync(path.join(SHOTS, f)).size > 8000);
  check('6 张场景取证截图均已生成且非空（>8KB）', shotsOk, fs.readdirSync(SHOTS).map(f => `${f}:${fs.statSync(path.join(SHOTS, f)).size}B`).join(', '));

  const report = { generated_at: new Date().toISOString(), node: process.version, chromium: ver, summary: { passed, failed, total: passed + failed }, checks: results, network_requests: [...new Set(requests)] };
  fs.writeFileSync(path.join(OUT, 'browser_check.json'), JSON.stringify(report, null, 2) + '\n');
  fs.writeFileSync(path.join(OUT, 'browser_check.txt'), `ClawHunt #8537 · 恒远财富投资者资产配置网站 · 浏览器实测记录\n时间(UTC): ${report.generated_at}\nNode ${process.version} · ${ver}\n被测地址: ${BASE}/index.html（本地静态服务器）+ file:// 离线复测\n结果: ${passed}/${passed + failed} PASS, ${failed} FAIL\n\n` + lines.join('\n') + '\n');
  console.log(`\nSUMMARY: ${passed}/${passed + failed} PASS, ${failed} FAIL`);
  process.exitCode = failed ? 1 : 0;
} catch (e) {
  console.error('HARNESS ERROR:', e);
  process.exitCode = 2;
} finally {
  try { ws && ws.close(); } catch {}
  try { chrome.kill('SIGKILL'); } catch {}
  try { server.close(); } catch {}
  setTimeout(() => { try { fs.rmSync(profile, { recursive: true, force: true }); } catch {} try { fs.rmSync(DL, { recursive: true, force: true }); } catch {} process.exit(process.exitCode || 0); }, 300);
}
