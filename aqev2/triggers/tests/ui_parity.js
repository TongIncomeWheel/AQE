/* Parity check: the page's JavaScript must give the same answers as the monitor's Python.
   Run (the page is served from disk by the test itself):
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_parity.js <triggers_status.json>
   1) trEvaluate (the port of check.evaluate) against made-up quotes, 2) trStock (the tile rule) against tier.stock_state for every stock,
   on the real status file and on a status where every level is pushed through every state. */
const { chromium } = require('playwright');
const NOWMS = Date.parse('2026-12-04T15:00:00Z');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aqe-parity-'));
execFileSync('python3', [path.join(__dirname, 'parity_gen.py'), dir, process.argv[2]]);
const rd = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
const norm = (v) => JSON.parse(JSON.stringify(v === undefined ? null : v));
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };

(async () => {
  const b = await chromium.launch();
  { const nc = b.newContext.bind(b); b.newContext = async (o) => { const c = await nc(o); await c.clock.setFixedTime(new Date(NOWMS)); return c; }; }   /* the page's clock is pinned to 10:00 New York, so the tests do not depend on when they run */
  const evalCases = rd('eval.json');
  for (const scen of ['real', 'cycle']) {
    const ctx = await b.newContext({ viewport: { width: 1200, height: 900 } });
    await ctx.addInitScript(() => { localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); });
    const p = await ctx.newPage();
    const errs = [];
    p.on('pageerror', (e) => errs.push(e.message));
    const st = rd(`status_${scen}.json`);
    const DIST = path.resolve(__dirname, '..', '..', 'dist');   /* the page and its data files are served straight from disk (no local server needed) */
    await p.route('http://aqe.local/**', (r) => { const f = path.join(DIST, new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
    await p.route('**/raw.githubusercontent.com/**', (r) => r.abort());
    await p.route(/\/(live|triggers)_status\.json/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(st) }));
    await p.goto('http://aqe.local/index.html#trig-levels');
    await p.waitForSelector('#trb-board', { timeout: 8000 });
    await p.waitForTimeout(1200);
    if (scen === 'real') {
      const got = await p.evaluate((cases) => cases.map((c) => AQE_TR.evaluate(c.t, c.q, c.ctx, c.prev)), evalCases);
      evalCases.forEach((c, i) => {
        const a = norm(got[i]), e = norm(c.expected);
        const keys = [...new Set([...Object.keys(a), ...Object.keys(e)])];
        const diff = keys.filter((k) => JSON.stringify(a[k] ?? null) !== JSON.stringify(e[k] ?? null));
        ok(diff.length === 0, `evaluate: ${c.name}${diff.length ? ' differs on ' + diff.map((k) => `${k}: page ${JSON.stringify(a[k])} vs python ${JSON.stringify(e[k])}`).join('; ') : ''}`);
      });
    }
    const exp = rd(`expect_${scen}.json`);
    const got = await p.evaluate((tks) => Object.fromEntries(tks.map((t) => { const r = AQE_TR.stock(t); return [t, { cls: r.cls, word: r.word, reason: r.reason, lvl: r.lvl, stop: r.stop, px: r.px, level_text: r.level_text, pace: r.pace, vol_text: r.vol_text, vol_light: r.vol_light, gate_hold: r.gate_hold, funnel: r.funnel, funnel_note: r.funnel_note, setup: r.setup, funnel_read: r.funnel_read }]; })), Object.keys(exp));
    let n = 0; const words = {};
    for (const [tk, e] of Object.entries(exp)) {
      const a = norm(got[tk]);
      words[e.word] = (words[e.word] || 0) + 1;
      const diff = Object.keys(e).filter((k) => JSON.stringify(a[k] ?? null) !== JSON.stringify(norm(e[k])));
      if (diff.length) { ok(false, `${scen} ${tk}: ${diff.map((k) => `${k}: page ${JSON.stringify(a[k])} vs python ${JSON.stringify(e[k])}`).join('; ')}`); n++; if (n > 6) break; }
    }
    ok(n === 0, `${scen}: the tile rule agrees for all ${Object.keys(exp).length} stocks (${Object.entries(words).map(([w, c]) => w + ' ' + c).join(', ')})`);
    ok(errs.length === 0, `${scen}: no page errors ${errs.join('|')}`);
    await ctx.close();
  }
  await b.close();
  process.exit(bad ? 1 : 0);
})();
