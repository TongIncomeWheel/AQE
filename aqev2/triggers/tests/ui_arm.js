/* ARM ALERTS browser check (PM, 7 Dec). Run:
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_arm.js <triggers_status.json> [screenshot_dir]
   The GitHub connector is mocked with the documented shapes (get_file_contents: a status text block "successfully downloaded text file (SHA: ...)" plus the
   file as a resource, and a rejection when the file does not exist; create_or_update_file: owner, repo, branch, path, content, message, sha when the file exists).
   Checks: the button arms exactly the ticks that have levels and names the rest with the reason; the write goes to branch triggers-data, path armed.json,
   with the file's sha on a re-arm; a refused write is LOUD in red; the page's expanded levels and tiles equal the monitor's (armed.py + tier.py). */
const { chromium } = require('playwright');
const NOWMS = Date.parse('2026-12-07T06:10:00Z');   /* Mon 7 Dec 14:10 SGT */
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aqe-arm-'));
execFileSync('python3', [path.join(__dirname, 'arm_gen.py'), dir, process.argv[2]]);
const shots = process.argv[3] || '';
const rd = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
const st = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const ticks = rd('ticks.json'), exp = rd('expect.json');
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };
const DIST = path.resolve(__dirname, '..', '..', 'dist');
const SHA = 'a'.repeat(40);

async function page(b, mode) {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 1000 } });
  await ctx.clock.setFixedTime(new Date(NOWMS));
  await ctx.addInitScript(([ticks, mode, SHA]) => {
    localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'shortlist', monitoring: true }));
    localStorage.setItem('aqe.shortlist', JSON.stringify(ticks));
    window.__calls = []; window.__exists = mode === 'rearm';
    const mcp = { callTool: async (server, tool, input) => {
      window.__calls.push({ server, tool, input });
      if (server !== 'Github MCP Connector') throw Object.assign(new Error('not mocked'), { code: 'tool_error' });
      if (tool === 'get_file_contents') {
        if (input.path === 'armed.json' && !window.__exists) throw Object.assign(new Error('404 Not Found'), { code: 'tool_error' });
        if (input.path === 'armed.json') return { payload: `successfully downloaded text file (SHA: ${SHA})`, content: [{ type: 'text', text: `successfully downloaded text file (SHA: ${SHA})` }, { type: 'resource', resource: { uri: 'repo://x/armed.json', text: '{}' } }] };
        throw Object.assign(new Error('blocked in this test'), { code: 'tool_error' });
      }
      if (tool === 'create_or_update_file') {
        if (mode === 'refuse') throw Object.assign(new Error('403 Resource not accessible by integration'), { code: 'tool_error' });
        window.__exists = true;
        return { payload: 'successfully created/updated file', content: [{ type: 'text', text: '{"commit":{"sha":"' + 'b'.repeat(40) + '"}}' }] };
      }
      throw new Error('unexpected tool ' + tool);
    } };
    window.claude = { use: async (n) => (n === 'mcp' ? mcp : null) };
  }, [ticks, mode, SHA]);
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.route('http://aqe.local/**', (r) => { const f = path.join(DIST, new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
  await p.route('**/raw.githubusercontent.com/**', (r) => r.abort());
  await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(st) }));
  await p.goto('http://aqe.local/index.html#triggers');
  await p.waitForSelector('#tr-arm-btn', { timeout: 10000 });
  await p.waitForTimeout(1200);
  return { ctx, p, errs };
}

(async () => {
  const b = await chromium.launch();
  /* 1) first arm: the file does not exist yet, so no sha */
  {
    const { ctx, p, errs } = await page(b, 'first');
    ok(await p.isVisible('#tr-arm-btn'), 'the ARM ALERTS button is on the Monitor');
    ok((await p.textContent('#tr-arm-btn')).trim() === 'ARM ALERTS', 'the button says ARM ALERTS');
    if (shots) await p.screenshot({ path: path.join(shots, 'arm_before.png'), fullPage: false });
    await p.click('#tr-arm-btn');
    await p.waitForFunction(() => !document.querySelector('#tr-arm-btn').disabled && /Armed/.test(document.querySelector('#tr-arm-msg').textContent), null, { timeout: 10000 });
    const calls = await p.evaluate(() => window.__calls.filter((c) => c.server === 'Github MCP Connector' && c.input.path === 'armed.json'));
    const w = calls.find((c) => c.tool === 'create_or_update_file');
    ok(!!w, 'the armed set is written through the GitHub connector');
    ok(w && w.input.branch === 'triggers-data' && w.input.path === 'armed.json' && /^tongincomewheel$/i.test(w.input.owner) && /^aqe$/i.test(w.input.repo), 'to branch triggers-data, path armed.json, in the AQE repository');
    ok(w && !('sha' in w.input), 'no sha on the first write (the file did not exist)');
    const a = w ? JSON.parse(w.input.content) : {};
    const want = Object.keys(exp).filter((k) => !k.startsWith('_')).sort();
    ok(JSON.stringify(Object.keys(a.names || {}).sort()) === JSON.stringify(want), `exactly the ${want.length} ticks with levels are armed`);
    ok(Object.keys(a.none || {}).length === exp._none_n && /no module lists it/.test(a.none.ZZZNOWHERE || ''), `the ${exp._none_n} tick(s) without a level are named with the reason in words`);
    const sd = exp._std_names.map((t) => (a.names[t] || {}).triggers || []);
    ok(exp._std_names.length > 0 && sd.every((L) => L.length === 3 && L.every((t) => t.sources[0] === 'Desk standard levels (no set-up on the chart)')
       && /20-day high/.test(L[0].texts[0]) && /21-day average/.test(L[1].texts[0]) && /50-day average/.test(L[2].texts[0]) && L[1].kind === 'price_below'),
       `a name no module gives a level is armed on the desk's three standard levels (${exp._std_names.join(', ')})`);
    ok(a.session && a.armed_at && /SGT$/.test(a.armed_at) && a.armed_at_iso, `armed_at in SGT with the date (${a.armed_at}) and the session of the levels (${a.session})`);
    const msg = await p.textContent('#tr-arm-msg');
    ok(/Armed \d+ names, \d+ levels: /.test(msg) && /no level the desk can check/.test(msg) && /Saved on GitHub/.test(msg) && /Armed at Mon 07 Dec 14:10 SGT/.test(msg), 'the confirmation says it in words: names, levels, per module, no-level names, the time armed, saved');
    ok(!/armed\.json|database|\bbook\b|baseline/i.test(msg), 'no file names or jargon in the confirmation');
    /* the page now watches the armed names, on the same levels and with the same tiles as the monitor */
    const got = await p.evaluate((tks) => Object.fromEntries(tks.map((t) => { const x = AQE_TR.stock(t); return [t, { cls: x.cls, word: x.word, reason: x.reason, lvl: x.lvl, stop: x.stop, px: x.px, pace: x.pace, gate_hold: x.gate_hold }]; })), want);
    let n = 0;
    for (const tk of want) { const e = exp[tk], g = got[tk]; const d = Object.keys(e).filter((k) => JSON.stringify(g[k] ?? null) !== JSON.stringify(e[k] ?? null)); if (d.length) { n++; if (n < 6) console.log('  ', tk, d.map((k) => `${k}: page ${JSON.stringify(g[k])} vs python ${JSON.stringify(e[k])}`).join('; ')); } }
    ok(n === 0, `the tile of every armed name agrees with the monitor's rule (${want.length} names)`);
    const pt = await p.evaluate(() => Object.fromEntries(window.AQE_TRIGGERS.triggers.filter((t) => t.armed && t._armadd).map((t) => [t.id, t])));
    let m = 0;
    for (const [id, t] of Object.entries(exp._triggers)) { const g = pt[id]; if (!g) { m++; if (m < 4) console.log('  missing on the page', id, t.ticker); continue; } for (const k of ['ticker', 'scope', 'role', 'kind', 'level', 'plain', 'valid_until', 'active_from', 'cand', 'armed']) if (JSON.stringify(g[k] ?? null) !== JSON.stringify(t[k] ?? null)) { m++; if (m < 4) console.log('  ', id, k, g[k], t[k]); } if (JSON.stringify(g.ref) !== JSON.stringify(t.ref)) { m++; if (m < 4) console.log('  ref', id, JSON.stringify(g.ref), JSON.stringify(t.ref)); } }
    ok(m === 0, `the page expands all ${Object.keys(exp._triggers).length} armed levels exactly as the monitor does`);
    const board = await p.textContent('#trb-board');
    ok(/Watching|GO|READY|waiting|Not yet|nothing/i.test(board), 'the board redraws');
    await p.goto('http://aqe.local/index.html#trig-control');
    await p.waitForTimeout(800);
    const ctl = await p.textContent('#v-trig-control');
    ok(exp._module_names.slice(0, 5).every((t) => ctl.includes(t)), 'Control lists the armed names under their modules');
    ok(/Your ticks: this module's own levels/.test(ctl), 'each module card has the "Your ticks" switch');
    await p.goto('http://aqe.local/index.html#triggers');
    await p.waitForTimeout(800);
    if (shots) { await p.evaluate(() => document.getElementById('tr-arm').scrollIntoView()); await p.screenshot({ path: path.join(shots, 'arm_after.png'), fullPage: false }); }
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  /* 2) re-arm: the file exists, so its sha is sent */
  {
    const { ctx, p, errs } = await page(b, 'rearm');
    await p.click('#tr-arm-btn');
    await p.waitForFunction(() => /Armed/.test(document.querySelector('#tr-arm-msg').textContent), null, { timeout: 10000 });
    const w = await p.evaluate(() => window.__calls.find((c) => c.tool === 'create_or_update_file'));
    ok(w && w.input.sha === SHA, 're-arming replaces the file with its current sha');
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  /* 3) the write is refused: LOUD, in red, and the page still watches them */
  {
    const { ctx, p, errs } = await page(b, 'refuse');
    await p.click('#tr-arm-btn');
    await p.waitForFunction(() => /Armed/.test(document.querySelector('#tr-arm-msg').textContent), null, { timeout: 10000 });
    const msg = await p.textContent('#tr-arm-msg');
    ok(/Not armed on the server: the 5-minute monitor will not see these\./.test(msg) && /403/.test(msg), 'a refused write says so in red, with the reason');
    const red = await p.evaluate(() => [...document.querySelectorAll('#tr-arm-msg p')].some((x) => /Not armed on the server/.test(x.textContent) && getComputedStyle(x).color === getComputedStyle(document.documentElement).getPropertyValue('--red').trim() || /Not armed/.test(x.textContent) && x.style.color.includes('--red')));
    ok(red, 'the refusal is red');
    const st2 = await p.textContent('#tr-arm-st');
    ok(/Not armed on the server/.test(st2), 'the card keeps saying it is not armed on the server');
    if (shots) { await p.evaluate(() => document.getElementById('tr-arm').scrollIntoView()); await p.screenshot({ path: path.join(shots, 'arm_refused.png'), fullPage: false }); }
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  await b.close();
  console.log(bad ? `${bad} FAILED` : 'all ok');
  process.exit(bad ? 1 : 0);
})();
