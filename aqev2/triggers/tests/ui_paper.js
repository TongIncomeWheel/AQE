/* Paper book browser check (PM, 8 Dec 2026). Run:
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_paper.js <triggers_status.json with a paper block> [screenshot_dir]
   (a status file from `monitor.py --force --paper <file>` has one). The GitHub connector is mocked with the documented shapes, as in ui_arm.js.
   Checks: the page's ppMark / ppEntrySes / ppSummary give exactly what paper.py gives (paper_gen.py); the panel is on the Monitor above the board,
   labelled PAPER, answer first, one row per open trade with every column; Add paper trade shows the risk as you type and writes paper.json to
   triggers-data with the file's sha; Close writes the exit; a refused write or no connector is LOUD in red and changes nothing;
   a missing paper book is LOUD. */
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const NOWMS = Date.parse('2026-12-08T16:10:00Z');   /* Wed 9 Dec 00:10 SGT: the market is open (after the seed's last change) */
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aqe-paper-'));
execFileSync('python3', [path.join(__dirname, 'paper_gen.py'), dir]);
const rd = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
const st = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const shots = process.argv[3] || '';
const DIST = path.resolve(__dirname, '..', '..', 'dist');
const SHA = 'c'.repeat(40);
const SEED = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'paper_seed.json'), 'utf8'));
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };

/* deep compare: numbers within a cent, everything else exactly; a missing key equals null */
function diff(a, b, p = '') {
  if (a === undefined) a = null; if (b === undefined) b = null;
  if (typeof a === 'number' && typeof b === 'number') return Math.abs(a - b) <= 0.011 ? [] : [`${p}: page ${a} vs python ${b}`];
  if (a && b && typeof a === 'object' && typeof b === 'object') { const ks = new Set([...Object.keys(a), ...Object.keys(b)]); return [...ks].flatMap((k) => diff(a[k], b[k], p + '.' + k)); }
  return JSON.stringify(a) === JSON.stringify(b) ? [] : [`${p}: page ${JSON.stringify(a)} vs python ${JSON.stringify(b)}`];
}

async function page(b, mode, status) {
  const ctx = await b.newContext({ viewport: { width: 1400, height: 1100 } });
  await ctx.clock.setFixedTime(new Date(NOWMS));
  await ctx.addInitScript(([mode, SHA, seed]) => {
    window.__calls = []; window.__file = mode === 'nofile' ? null : JSON.parse(JSON.stringify(seed));
    const mcp = { callTool: async (server, tool, input) => {
      window.__calls.push({ server, tool, input });
      if (server === 'FMP') throw Object.assign(new Error('not mocked'), { code: 'server_unavailable' });
      if (server !== 'Github MCP Connector') throw Object.assign(new Error('not mocked'), { code: 'tool_error' });
      if (tool === 'get_file_contents') {
        if (input.path === 'paper.json' && window.__file) return { payload: `successfully downloaded text file (SHA: ${SHA})`, content: [{ type: 'text', text: `successfully downloaded text file (SHA: ${SHA})` }, { type: 'resource', resource: { uri: 'repo://x/paper.json', text: JSON.stringify(window.__file) } }] };
        throw Object.assign(new Error('404 Not Found'), { code: 'tool_error' });
      }
      if (tool === 'create_or_update_file') {
        if (mode === 'refuse') throw Object.assign(new Error('403 Resource not accessible by integration'), { code: 'tool_error' });
        window.__file = JSON.parse(input.content);
        return { payload: 'successfully created/updated file', content: [{ type: 'text', text: '{"commit":{"sha":"' + 'd'.repeat(40) + '"}}' }] };
      }
      throw new Error('unexpected tool ' + tool);
    } };
    if (mode !== 'noconnector') window.claude = { use: async (n) => (n === 'mcp' ? mcp : null) };
  }, [mode, SHA, SEED]);
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.route('http://aqe.local/**', (r) => { const f = path.join(DIST, new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
  await p.route('**/raw.githubusercontent.com/**', (r) => r.abort());
  await p.route(/\/(live|triggers)_status\.json/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(status || st) }));
  await p.goto('http://aqe.local/index.html#triggers');
  await p.waitForSelector('#tr-paper', { timeout: 10000 });
  await p.waitForTimeout(1500);
  return { ctx, p, errs };
}

(async () => {
  const b = await chromium.launch();
  /* 1) the same marking rule in the page and in Python; the panel itself */
  {
    const { ctx, p, errs } = await page(b, 'exists');
    const cases = rd('cases.json');
    const got = await p.evaluate((cs) => cs.map((c) => AQE_PP.mark(c.t, c.q, c.ctx, c.priors, 620)), cases);
    let n = 0;
    cases.forEach((c, i) => { const d = diff(got[i], c.expect); if (d.length) { n++; if (n < 6) console.log('  ', c.name, d.slice(0, 3).join('; ')); } });
    ok(n === 0, `the page marks all ${cases.length} cases exactly as paper.py does (P&L, R, risk, stop states, confirmed on the close, target, the sentence)`);
    const ses = rd('sessions.json');
    const gs = await p.evaluate((L) => L.map(([iso]) => AQE_PP.entrySes(iso)), ses);
    ok(ses.every(([, want], i) => gs[i] === want), `the entry session agrees on ${ses.length} times (after the close, weekends, holidays, summer time)`);
    const sm = rd('summary.json');
    const gsum = await p.evaluate((x) => AQE_PP.summary(x.trades, x.marks), sm);
    ok(diff(gsum, sm.expect).length === 0, `the one-line summary agrees: "${sm.expect.headline}"`);
    /* the panel */
    const order = await p.evaluate(() => { const a = document.getElementById('trb-paper'), pr = document.getElementById('pr-body'); return !!(a && pr && (pr.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING)); });
    ok(order, 'the Paper book is on the Monitor, after the Execution List, the signals, the held book and the GO record (19 Dec)');
    const txt = await p.textContent('#tr-paper');
    ok(/Paper book/.test(txt) && /PAPER · no orders/.test(txt) && /Nothing here places or suggests an order/.test(txt), 'labelled PAPER, no orders');
    const lede = (await p.textContent('#pp-main .lede')).trim();
    ok(lede === st.paper.headline, `answer first, the same line the monitor wrote: "${lede}"`);
    const rows = await p.$$eval('#pp-main tr[data-pprow]', (L) => L.map((r) => r.textContent.replace(/\s+/g, ' ').trim()));
    ok(rows.length === st.paper.trades.filter((t) => t.status === 'open').length, `one row per open trade (${rows.length})`);
    const dis = rows.find((r) => r.startsWith('DIS')) || '';
    ok(/% under entry/.test(dis) && !/cap/.test(dis) && /acts on a close under/.test(dis) && /½R/.test(dis), 'the DIS row reports how far under the entry its stop is (no cap: FUNNEL.md row 16), acts on a close, and the trade is half R');
    const words = await p.$$eval('#pp-main tr.pp-words', (L) => L.map((r) => r.textContent.trim()));
    const gw = words.find((w) => w.startsWith('GMAB')) || '';
    ok(!st.paper.trades.some((t) => t.ticker === 'GMAB') || (/Size: full 1R \(\$619\) by your choice; volume had not confirmed/.test(gw) && /Levels: buy point 56\.61 is the Daily Scan's own check/.test(gw) && rows.some((r) => r.startsWith('GMAB') && /1R/.test(r))), 'GMAB says plainly it is a full 1R by his choice, with volume not confirmed, and where its levels come from');
    ok(/open risk \d+\.\d\dR \(\$[\d,]+\) from the entries to the stops/.test(lede), 'the summary line carries the total open risk in R');
    ok(words.length === rows.length && words.every((w) => / entry, [+-]\d\.\d\dR \([+-]\$/.test(w) || /not marked yet/.test(w)), 'every row has its plain sentence');
    const heads = await p.$$eval('#pp-main table.pp-t th', (L) => L.map((x) => x.textContent));
    ok(['Shares', 'Entry', 'Stop', 'Buy point', 'Target', 'Price', 'P&L $', 'P&L R', 'Risk at entry', 'To the stop', 'Confirmed on the close'].every((h) => heads.includes(h)), 'every column is there');
    ok(/Marked .* SGT by the 5-minute check/.test(txt), 'says when and by what it was marked (Singapore time)');
    ok(!/paper\.json|database|\bbook\b|baseline|triggers-data/i.test(txt.replace(/Paper book/g, '')), 'no file names or jargon on the panel');
    if (shots) { await p.evaluate(() => document.getElementById('tr-paper').scrollIntoView()); await p.screenshot({ path: path.join(shots, 'paper_panel.png'), clip: await p.evaluate(() => { const r = document.getElementById('tr-paper').getBoundingClientRect(); return { x: 0, y: Math.max(0, r.top - 6), width: 1400, height: Math.min(1100, r.height + 12) }; }) }); }
    /* Add paper trade: the risk as he types, then the write */
    await p.click('[data-pp="add"]');
    await p.fill('#pp-f-tk', 'abcd'); await p.fill('#pp-f-sh', '50'); await p.fill('#pp-f-en', '40'); await p.fill('#pp-f-st', '33.8');
    const live = await p.textContent('#pp-f-live');
    ok(/Risk at entry: \$310, 0\.50R of your \$620 \(½R\)/.test(live) && /The stop is 15\.5% under the entry\./.test(live) && !/cap/.test(live), `the risk shows as he types, the stop's distance reported with no cap: "${live.trim()}"`);
    await p.fill('#pp-f-st', '38'); await p.fill('#pp-f-bp', '39.5'); await p.fill('#pp-f-tg', '46');
    await p.waitForTimeout(30500);   /* a 30-second board refresh must not wipe the form */
    ok((await p.inputValue('#pp-f-tk')) === 'abcd' && (await p.inputValue('#pp-f-st')) === '38', 'the 30-second refresh leaves the form alone');
    if (shots) { await p.evaluate(() => document.getElementById('pp-form').scrollIntoView()); await p.screenshot({ path: path.join(shots, 'paper_add.png') }); }
    await p.click('[data-pp="add-save"]');
    await p.waitForFunction(() => /Saved on GitHub|Not saved/.test(document.getElementById('pp-msg').textContent), null, { timeout: 8000 });
    const w = await p.evaluate(() => window.__calls.filter((c) => c.tool === 'create_or_update_file'));
    ok(w.length === 1 && w[0].input.branch === 'triggers-data' && w[0].input.path === 'paper.json' && /^tongincomewheel$/i.test(w[0].input.owner) && /^aqe$/i.test(w[0].input.repo) && w[0].input.sha === SHA, 'written to triggers-data/paper.json with the file\'s sha');
    const doc = w[0] ? JSON.parse(w[0].input.content) : {};
    const nt = (doc.trades || []).find((t) => t.ticker === 'ABCD') || {};
    ok(doc.trades && doc.trades.length === SEED.trades.length + 1 && nt.shares === 50 && nt.entry === 40 && nt.stop === 38 && nt.stop_on === 'trade' && nt.buy_point === 39.5 && nt.target === 46 && nt.status === 'open'
       && /^ABCD-20261209-\d{4}$/.test(nt.id) && /SGT$/.test(nt.entered_at) && /\+08:00$/.test(nt.entered_at_iso) && doc.version === 1 && doc.updated_at_iso, 'the new trade is added to the trades already there, in the agreed shape');
    await p.waitForTimeout(300);
    const rows2 = await p.$$eval('#pp-main tr[data-pprow]', (L) => L.length);
    ok(rows2 === rows.length + 1, 'the panel shows it at once');
    /* Close MGNI */
    const mg = SEED.trades.find((t) => t.ticker === 'MGNI');
    await p.click(`[data-pp="close"][data-id="${mg.id}"]`);
    await p.fill('#pp-x-px', '32.10');
    ok(/Result: \+\$173, \+0\.28R/.test(await p.textContent('#pp-x-live')), 'the close form shows the result as he types');
    await p.selectOption('#pp-x-why', 'My call');
    await p.click('[data-pp="close-save"]');
    await p.waitForFunction(() => /is closed at|Not saved/.test(document.getElementById('pp-msg').textContent), null, { timeout: 8000 });
    const w2 = await p.evaluate(() => window.__calls.filter((c) => c.tool === 'create_or_update_file').pop());
    const d2 = JSON.parse(w2.input.content), c2 = d2.trades.find((t) => t.id === mg.id);
    ok(c2.status === 'closed' && c2.exit === 32.1 && c2.exit_reason === 'My call' && /SGT$/.test(c2.exit_at) && d2.trades.some((t) => t.ticker === 'ABCD'), 'Close writes the exit, the time and the reason, and keeps the other trades');
    const cl = await p.textContent('#pp-main details');
    ok(/1 closed paper trade/.test(cl) && /\+\$173/.test(cl), 'the closed trade is in the collapsed list with its result');
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  /* 2) the write is refused: red, the paper book is unchanged */
  {
    const { ctx, p, errs } = await page(b, 'refuse');
    await p.click('[data-pp="add"]');
    await p.fill('#pp-f-tk', 'XYZ'); await p.fill('#pp-f-sh', '10'); await p.fill('#pp-f-en', '20'); await p.fill('#pp-f-st', '19'); await p.fill('#pp-f-bp', '20');
    await p.click('[data-pp="add-save"]');
    await p.waitForFunction(() => /Not saved/.test(document.getElementById('pp-msg').textContent), null, { timeout: 8000 });
    const m = await p.textContent('#pp-msg');
    ok(/Not saved: the paper book on GitHub is unchanged/.test(m) && /403/.test(m), 'a refused write is LOUD with the reason');
    ok(await p.evaluate(() => !!document.getElementById('pp-f-tk') && document.getElementById('pp-f-tk').value === 'XYZ'), 'the form keeps what he typed');
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    if (shots) { await p.evaluate(() => document.getElementById('pp-msg').scrollIntoView()); await p.screenshot({ path: path.join(shots, 'paper_refused.png') }); }
    await ctx.close();
  }
  /* 3) no connector on this view: red, nothing written */
  {
    const { ctx, p, errs } = await page(b, 'noconnector');
    await p.click('[data-pp="add"]');
    await p.fill('#pp-f-tk', 'XYZ'); await p.fill('#pp-f-sh', '10'); await p.fill('#pp-f-en', '20'); await p.fill('#pp-f-st', '19'); await p.fill('#pp-f-bp', '20');
    await p.click('[data-pp="add-save"]');
    await p.waitForFunction(() => /Not saved/.test(document.getElementById('pp-msg').textContent), null, { timeout: 8000 });
    ok(/GitHub connector is not available/.test(await p.textContent('#pp-msg')), 'no connector: LOUD, in words');
    await p.click('[data-pp="add"]'); await p.fill('#pp-f-tk', 'XYZ'); await p.fill('#pp-f-sh', '10'); await p.fill('#pp-f-en', '20'); await p.fill('#pp-f-st', '21');
    ok(/must be under the entry/.test(await p.textContent('#pp-f-live')), 'a stop over the entry is refused in words');
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  /* 4) the paper book is missing on the last check: LOUD */
  {
    const st2 = JSON.parse(JSON.stringify(st)); st2.paper = { status: 'MISSING', reason: 'The paper book could not be read (JSONDecodeError): nothing is marked until it is fixed.', trades: null, marks: {} };
    const { ctx, p, errs } = await page(b, 'nofile', st2);
    const t = await p.textContent('#tr-paper');
    ok(/could not be read/.test(t), 'a missing paper book on the last check is LOUD');
    ok(errs.length === 0, 'no page errors ' + errs.join('|'));
    await ctx.close();
  }
  await b.close();
  console.log(bad ? `${bad} FAILED` : 'all ok');
  process.exit(bad ? 1 : 0);
})();
