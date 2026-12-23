/* Cockpit browser check (PM, 21 Dec 2026). Run:
     NODE_PATH=$(npm root -g) node aqev2/trade_cockpit/tests/ui_cockpit.js [screenshot_dir]
   It builds its own cases and its own status file with cockpit_gen.py (the Python engine), so it needs no file from outside.
   The GitHub connector is mocked with the documented shapes, as in triggers/tests/ui_paper.js.
   Checks: (1) the page's JavaScript mirrors give exactly what the Python engine gives (sizing with the four worked examples, fees,
   breakeven, position rows, totals, reminders, closed-trade R, the risk mode, the entry review, the session, every paper move);
   (2) the page: the rail entry, PAPER, the orders switch OFF on every load, the ticket sized like the engine, Buy with orders off
   writes nothing, Buy with orders on writes ONE paper trade with its original stop, the stop's source and the shares seen, five fast
   clicks write one, an expired review and an old price write nothing, the hide button masks dollars and shares, trim / breakeven /
   move stop / close all through the paper book, a refused write is LOUD, a missing block is LOUD, a missing price is a dash with
   the ticker and no partial total. */
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aqe-cockpit-'));
execFileSync('python3', [path.join(__dirname, 'cockpit_gen.py'), dir]);
const rd = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
const CASES = rd('cases.json'), ST = rd('status.json'), PAPER = rd('paper.json'), EXP = rd('expect.json');
const shots = process.argv[2] || '';
const DIST = path.resolve(__dirname, '..', '..', 'dist');
const SHA = 'c'.repeat(40);
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };

/* deep compare: numbers within a cent, everything else exactly; a missing key equals null */
function diff(a, b, p = '') {
  if (a === undefined) a = null; if (b === undefined) b = null;
  if (typeof a === 'number' && typeof b === 'number') return Math.abs(a - b) <= 0.011 ? [] : [`${p}: page ${a} vs python ${b}`];
  if (a && b && typeof a === 'object' && typeof b === 'object') { const ks = new Set([...Object.keys(a), ...Object.keys(b)]); return [...ks].flatMap((k) => diff(a[k], b[k], p + '.' + k)); }
  return JSON.stringify(a) === JSON.stringify(b) ? [] : [`${p}: page ${JSON.stringify(a)} vs python ${JSON.stringify(b)}`];
}

async function page(b, mode, status, nowMs) {
  const ctx = await b.newContext({ viewport: { width: 1400, height: 1000 } });
  await ctx.clock.setFixedTime(new Date(nowMs || EXP.now_ms));
  await ctx.addInitScript(([mode, SHA, seed, live]) => {
    window.__calls = []; window.__file = JSON.parse(JSON.stringify(seed));
    const mcp = { callTool: async (server, tool, input) => {
      window.__calls.push({ server, tool, input });
      if (server !== 'Github MCP Connector') throw Object.assign(new Error('not mocked'), { code: 'server_unavailable' });
      if (tool === 'get_file_contents') {
        if (input.path === 'paper.json') return { payload: `successfully downloaded text file (SHA: ${SHA})`, content: [{ type: 'text', text: `successfully downloaded text file (SHA: ${SHA})` }, { type: 'resource', resource: { uri: 'repo://x/paper.json', text: JSON.stringify(window.__file) } }] };
        /* the Claude app: a small file comes back as a resource; a file over 1 MB only as text and a link (the real reply, 22 Dec 2026) */
        if (mode === 'app' && input.path === 'live_status.json') return { content: [{ type: 'text', text: 'successfully downloaded text file' }, { type: 'resource', resource: { uri: 'repo://x/live_status.json', text: JSON.stringify(live) } }] };
        if (mode === 'app' && input.path === 'triggers_status.json') return { content: [{ type: 'text', text: 'File triggers_status.json is too large to display (1233574 bytes).' }, { type: 'resource_link', uri: 'repo://x/triggers_status.json', name: 'triggers_status.json' }] };
        throw Object.assign(new Error('404 Not Found'), { code: 'tool_error' });
      }
      if (tool === 'create_or_update_file') {
        if (mode === 'refuse') throw Object.assign(new Error('403 Resource not accessible by integration'), { code: 'tool_error' });
        await new Promise((r) => setTimeout(r, 60));
        window.__file = JSON.parse(input.content);
        return { payload: 'successfully created/updated file', content: [{ type: 'text', text: '{"commit":{"sha":"' + 'd'.repeat(40) + '"}}' }] };
      }
      throw new Error('unexpected tool ' + tool);
    } };
    window.claude = { use: async (n) => (n === 'mcp' ? mcp : null) };
  }, [mode, SHA, PAPER, status || ST]);
  const p = await ctx.newPage();
  const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.route('http://aqe.local/**', (r) => { const f = path.join(DIST, new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
  await p.route('**/raw.githubusercontent.com/**', (r) => r.abort());
  await p.route('**/fonts.googleapis.com/**', (r) => r.abort());
  if (mode !== 'app') await p.route(/\/(live|triggers)_status\.json/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(status || ST) }));
  await p.goto('http://aqe.local/index.html#cockpit');
  await p.waitForSelector('#tc-head', { timeout: 10000 });
  await p.waitForFunction(() => window.PPDOC_READY || (document.getElementById('tc-ticket') && document.getElementById('tc-ticket').textContent.length > 0) || document.querySelector('#tc-loud .warn'), null, { timeout: 10000 });
  await p.waitForTimeout(1800);
  return { ctx, p, errs };
}
const writes = (p) => p.evaluate(() => window.__calls.filter((c) => c.tool === 'create_or_update_file').length);
const file = (p) => p.evaluate(() => window.__file);
const txt = (p, sel) => p.evaluate((s) => { const e = document.querySelector(s); return e ? e.innerText.replace(/\s+/g, ' ').trim() : null; }, sel);
const settle = async (p) => { await p.waitForFunction(() => !AQE_TC.state.busy, null, { timeout: 5000 }); await p.waitForTimeout(150); };

(async () => {
  const b = await chromium.launch();
  /* ---------- 1) the same rules in the page and in Python ---------- */
  {
    const { ctx, p, errs } = await page(b, 'ok');
    const got = await p.evaluate((C) => {
      const T = AQE_TC, safe = (f) => { try { return { v: f() }; } catch (e) { if (e instanceof T.Refuse) return { refuse: e.message }; throw e; } };
      const paper = (c) => safe(() => ({ enter: () => T.paperEnter(c.doc, ...c.args), trim: () => T.paperTrim(c.doc, ...c.args, [10, 20, 25, 33, 50]), move: () => T.paperMoveStop(c.doc, ...c.args),
        breakeven: () => T.paperBreakeven(c.doc, c.args[0], c.args[1], C.fee.find((x) => x.args[0].key === 'paper_book').args[0], c.args[2]), close: () => T.paperClose(c.doc, ...c.args) })[c.op]());
      return {
        size: C.size.map((c) => T.size(c.args[0], c.args[1], c.args[2], c.args[3], c.args[4], c.args[5], c.args[6], c.args[7], c.args[8])),
        fee: C.fee.map((c) => T.fee(...c.args)), breakeven: C.breakeven.map((c) => T.breakeven(...c.args)),
        kind: C.kind.map((c) => T.kindAllowed(...c.args)), typed: C.typed.map((c) => T.typedOk(...c.args)),
        row: C.row.map((c) => T.row(c.ticker, c.lots, c.px, c.ctx)), totals: C.totals.map((c) => T.totals(...c.args)),
        reminders: C.reminders.map((c) => T.reminders(c.args[0], c.args[1], c.args[2], ppEntrySes, c.args[3])),
        closed_r: C.closed_r.map((c) => T.closedR(...c.args)), risk_mode: C.risk_mode.map((c) => T.riskMode(...c.args)),
        review: C.review.map((c) => T.reviewEntry(...c.args)),
        session: C.session.map((c) => { const s = T.sesNow(c.block, c.now_ms); return { session: s.session, orders: s.orders, label: s.label }; }),
        paper: C.paper.map(paper),
      };
    }, CASES);
    for (const k of Object.keys(CASES)) {
      let n = 0;
      CASES[k].forEach((c, i) => {
        const g = got[k][i];
        const d = k === 'paper' ? (c.refuse !== undefined ? (g.refuse === c.refuse ? [] : [`refusal: page ${JSON.stringify(g.refuse || 'wrote it')} vs python ${JSON.stringify(c.refuse)}`]) : (g.refuse ? [`page refused (${g.refuse}), python wrote it`] : diff(g.v, c.expect))) : diff(g, c.expect);
        if (d.length) { n++; if (n < 4) console.log('  ', k, c.name || c.op || JSON.stringify(c.args).slice(0, 90), d.slice(0, 3).join('; ')); }
      });
      ok(n === 0, `mirror: ${k} gives what the Python engine gives in all ${CASES[k].length} cases`);
    }
    const four = CASES.size.slice(0, 4).map((c) => [c.expect.shares, c.expect.loss == null ? null : c.expect.loss]);
    ok(JSON.stringify(four) === JSON.stringify([[81, 248.42], [203, 249.9], [283, 62.37], [0, null]]) && got.size.slice(0, 4).every((g, i) => g.shares === four[i][0]), 'the four worked sizing examples: 81, 203, 283 shares and a refusal, in the engine and on the page');
    ok(errs.length === 0, 'no page error (' + errs.slice(0, 2).join(' | ') + ')');
    await ctx.close();
  }
  /* ---------- 2) the page ---------- */
  {
    const { ctx, p, errs } = await page(b, 'ok');
    ok(await p.evaluate(() => { const a = [...document.querySelectorAll('#nav a')], i = a.findIndex((x) => x.getAttribute('href') === '#cockpit'); return i > 0 && a[i - 1].getAttribute('href') === '#trig-levels' && a[i].getAttribute('aria-current') === 'page'; }), 'the rail has Cockpit in the Triggers group, after Levels, and it is the page shown');
    ok((await txt(p, '.tc-paper')) === 'PAPER', 'PAPER is on the page in large letters');
    ok(await p.evaluate(() => AQE_TC.state.on === false && document.getElementById('tc-sw').getAttribute('aria-pressed') === 'false' && /OFF/.test(document.getElementById('tc-sw').textContent) && !document.getElementById('tc-sw').classList.contains('on')), 'the orders switch is OFF on load');
    const head = await txt(p, '#tc-head');
    ok(/^Risk per trade is \$310 \(reduced: only 1 closed trade so far/.test(head) && /2 paper positions open/.test(head), 'answer first: ' + head.slice(0, 110));
    ok(/5-minute read, not a live feed/.test(await txt(p, '#tc-ses')) && /This is the paper book/.test(await txt(p, '#tc-honest')) && /Not built in this phase: live orders; any broker connection/.test(await txt(p, '#tc-honest')), 'the page says it is the paper book, a 5-minute read and not live, and what is not built');
    /* the page's own book equals the block the Python engine wrote */
    const bk = await p.evaluate(() => { const k = AQE_TC.book(); return { totals: k.totals, rem: k.rem, risk: k.risk, rows: k.rows.map((r) => { const x = Object.assign({}, r); delete x.block; delete x.price_from; delete x.price_why; return x; }) }; });
    const pyRows = EXP.positions.map((r) => { const x = Object.assign({}, r); ['suggestion', 'price_from', 'price_reason', 'state', 'stop_state', 'stop_on', 'stop_sources', 'from', 'adr_pct', 'engine_refuses', 'thread'].forEach((k) => delete x[k]); return x; });
    const d1 = diff(bk.totals, EXP.totals).concat(diff(bk.rem, EXP.reminders), diff(bk.risk, EXP.risk), diff(bk.rows, pyRows));
    ok(d1.length === 0, 'tiles and positions on the page equal the monitor block (totals, reminders, risk, every row) ' + d1.slice(0, 3).join('; '));
    ok((await p.locator('#tc-tiles .tc-tile').count()) === 7 && /No price Corp|NOPX/i.test(await txt(p, '#tc-focus')), 'seven tiles; the focus list shows the name with no price');
    ok(/no price for NOPX/.test(await txt(p, '#tc-focus')) && /PARTIAL\..*no price at this check for NOPX/.test(await txt(p, '#tc-loud')), 'a missing price is LOUD and names the ticker');
    /* the watchlist: filters, sorting, and the market weather table */
    const tks = () => p.evaluate(() => [...document.querySelectorAll('#tc-focus tr.tc-w')].map((x) => x.dataset.tk));
    ok(JSON.stringify(await tks()) === JSON.stringify(['BB', 'AHR', 'NOPX', 'ALKS', 'DIS', 'NVDA']), 'the watchlist opens with GO first, then Watch, held, tracking: ' + (await tks()).join(' '));
    ok(/1 GO, 2 on watch, 2 held, 1 tracking/.test(await txt(p, '#tc-focus')), 'the counts by state are said first');
    await p.click('[data-tc=fstate][data-v=watch]');
    ok(JSON.stringify(await tks()) === JSON.stringify(['AHR', 'NOPX']) && /Showing 2 of 6/.test(await txt(p, '#tc-fcount')), 'the Watch button shows only the names on watch');
    await p.click('[data-tc=fclear]'); await p.selectOption('[data-tcf=vote]', 'Hold');
    ok(JSON.stringify(await tks()) === JSON.stringify(['ALKS']) && /2 of 7 advance/.test(await txt(p, '#tc-focus')), 'the committee filter shows only names with that vote');
    await p.selectOption('[data-tcf=vote]', ''); await p.selectOption('[data-tcf=sector]', 'Technology');
    ok(JSON.stringify(await tks()) === JSON.stringify(['BB', 'NVDA']), 'the sector filter works, and a tracked name has its sector');
    /* where the money is, joined to the names and the book */
    await p.selectOption('[data-tcf=sector]', ''); await p.selectOption('[data-tcf=money]', 'Not where the money is');
    ok(JSON.stringify(await tks()) === JSON.stringify(['ALKS', 'DIS']), 'the money filter shows the names outside the money');
    await p.selectOption('[data-tcf=money]', '');
    const ms = await txt(p, '#tc-ms');
    ok(/Leading over 5 days: Technology/.test(ms) && /2 of 3 names on the list are with it/.test(ms) && /0 of 2 positions you hold are with it; outside it: ALKS, DIS/.test(ms) && /Not known: NOPX/.test(ms), 'the strip lines up the list and the book: ' + ms.slice(0, 160));
    ok(/With the money/.test(await txt(p, '#tc-th')) && /Momentum breakout/.test(await txt(p, '#tc-th')) && /none yet: the ticket below sizes it/.test(await txt(p, '#tc-th')), 'the ticket runs money, set-up, committee, trigger, position in one thread');
    const pt = await txt(p, '#tc-pt-ALKS');
    ok(/Not where the money is Today: Health Care 9th over 5 days.*committee: Hold, 2 of 7 advance/.test(pt) && /Bought on \(10 Dec read\): Momentum high; committee Advance, 3 of 7 advance; Health Care 1st of 11/.test(pt), 'a position shows the case it was bought on beside today: ' + pt);
    ok(/the case was not kept/.test(await txt(p, '#tc-pt-DIS')), 'a position with no recorded case says so');
    await p.click('#tc-pos [data-tc=pick][data-tk=ALKS]'); await p.waitForTimeout(150);
    ok(/Bought on \(10 Dec read\): Health Care 1st/.test(await txt(p, '#tc-th')) && /90 shares from 53\.50, stop 53\.55/.test(await txt(p, '#tc-th')), 'clicking a position opens the same thread');
    await p.click('#tc-focus [data-tc=pick][data-tk=BB]'); await p.waitForTimeout(150);
    await p.selectOption('[data-tcf=sector]', ''); await p.selectOption('[data-tcf=source]', 'Entry Scanner'); await p.selectOption('[data-tcf=setup]', 'Undercut and rally');
    ok(JSON.stringify(await tks()) === JSON.stringify(['AHR', 'NOPX']), 'the source and set-up filters work together');
    await p.selectOption('[data-tcf=source]', 'Entry Scanner'); await p.click('[data-tc=fstate][data-v=held]');
    ok(/No name matches these filters/.test(await txt(p, '#tc-focus')), 'filters that match nothing say so');
    await p.click('[data-tc=fclear]'); await p.click('[data-tc=fsort][data-v=ticker]'); const up = await tks(); await p.click('[data-tc=fsort][data-v=ticker]'); const dn = await tks();
    ok(up[0] === 'AHR' && dn[0] === 'NVDA', 'a column heading sorts, and a second click turns it round'); await p.click('[data-tc=fsort][data-v=state]');
    await p.click('[data-tc=view][data-v=market]'); const mk = await txt(p, '#tc-focus');
    ok(/Turned good/.test(mk) && /Turned bad/.test(mk) && /QQQ 650/.test(mk) && /QQQ 600/.test(mk) && /Treasury yield table publishes a day late/.test(mk), 'the market weather table shows the close against now and says why a signal is not live');
    ok((await p.locator('#tc-sec tbody tr').count()) === 1 && /up 3/.test(await txt(p, '#tc-sec')) && (await p.locator('#tc-focus tr[data-tk=SPY]').count()) === 1, 'sectors show places gained, and the index funds are there');
    await p.click('[data-tc=view][data-v=alerts]');
    ok((await p.locator('#tc-al tr').count()) === 1 && /BB through the flag line 11\.79/.test(await txt(p, '#tc-al')) && /In step: all 3 armed names are on this page, and so is every GO alert \(1\)/.test(await txt(p, '#tc-sync')), 'the alerts view shows the phone text, and the page says it is in step');
    await p.click('[data-tc=view][data-v=watch]');
    /* the ticket */
    ok(await p.evaluate(() => AQE_TC.state.tk === 'BB' && AQE_TC.state.stopKey === 'day'), 'the ticket opens on the first GO name with the day low as the stop');
    const c0 = await p.evaluate(() => { const c = AQE_TC.calc(Date.now()); return { shares: c.shares, loss: c.loss, entry: c.entry, stop: c.stop, pos: c.pos, next: c.size.next_loss }; });
    ok(c0.shares === EXP.size.shares && Math.abs(c0.loss - EXP.size.loss) < 0.011 && c0.entry === EXP.price && c0.stop === EXP.day_low && Math.abs(c0.next - EXP.size.next_loss) < 0.011, `the ticket sizes like the engine: ${c0.shares} shares, loss $${c0.loss} of $${EXP.budget}`);
    ok((await txt(p, '#tc-r-sh')) === EXP.size.shares.toLocaleString('en-US') && (await txt(p, '#tc-r-loss')) === '$' + EXP.size.loss.toFixed(2) && (await txt(p, '#tc-r-st')) === EXP.day_low.toFixed(2), 'the four readings show the shares, the stop and the loss if stopped');
    ok(/11:25 to 11:30 New York candle/.test(await txt(p, '#tc-s-c5-src')) && /regular session, 09:30 to 11:30 New York/.test(await txt(p, '#tc-s-day-src')), 'each stop choice says which candle it came from');
    ok(await p.evaluate(() => document.querySelector('#tc-s-premarket input').disabled && /No finished pre-market candle/.test(document.getElementById('tc-s-premarket-src').textContent)), 'a stop choice that cannot be given says why and cannot be chosen');
    /* a GO opens the ticket on its name with its stop prefilled (the Monitor's "Size it in the Cockpit" button calls this) */
    await p.evaluate(() => AQE_TC.open('AHR', 63.11)); await p.waitForTimeout(150);
    ok(await p.evaluate(() => AQE_TC.state.tk === 'AHR' && AQE_TC.state.stopKey === 'typed' && AQE_TC.calc(Date.now()).stop === 63.11) && /^AHR/.test(await txt(p, '#tc-ticket div b')), 'a GO opens the ticket on its name with its stop prefilled');
    await p.click('#tc-focus [data-tc=pick][data-tk=BB]'); await p.waitForTimeout(150);
    /* orders OFF: nothing is written, whatever is clicked */
    await p.click('#tc-buy'); await settle(p);
    ok((await writes(p)) === 0 && /Nothing was written\. Orders are switched off/.test(await txt(p, '#tc-t-msg')), 'orders off: Buy writes nothing and says so');
    await p.click('[data-tc=manage][data-tk=ALKS]'); await p.click('[data-tc=act][data-k="close"]'); await p.waitForTimeout(100); await p.click('[data-tc=act][data-k="close"]'); await settle(p);
    ok((await writes(p)) === 0 && /Orders are switched off/.test(await txt(p, '#tc-mg-msg')), 'orders off: Close all writes nothing either');
    /* lock 1R: the size doubles to the engine's full-R size; follow results puts it back */
    await p.click('[data-tc=lock][data-v=normal]'); await p.waitForTimeout(150);
    ok((await p.evaluate(() => AQE_TC.calc(Date.now()).shares)) === EXP.size_full.shares && /locked by you at normal risk/.test(await txt(p, '#tc-tiles')), `lock 1R sizes from $620: ${EXP.size_full.shares} shares`);
    await p.click('[data-tc=lock][data-v=follow]'); await p.waitForTimeout(150);
    /* a typed stop on the wrong side and text are refused in words */
    await p.fill('#tc-i-typed', '14'); await p.waitForTimeout(100);
    ok(/already at or under this stop/.test(await txt(p, '#tc-s-typed-src')) && (await txt(p, '#tc-r-sh')) === '–' && await p.evaluate(() => document.getElementById('tc-buy').disabled), 'a typed stop above the price is refused and nothing can be bought');
    await p.fill('#tc-i-typed', 'abc'); await p.waitForTimeout(100);
    ok(/The typed stop is not a number/.test(await txt(p, '#tc-s-typed-src')), 'a typed stop that is text is refused');
    await p.click('#tc-s-day input'); await p.waitForTimeout(100);
    /* orders ON: five fast clicks write ONE paper trade */
    await p.click('#tc-sw'); await p.waitForTimeout(100);
    ok(await p.evaluate(() => AQE_TC.state.on === true && document.getElementById('tc-sw').classList.contains('on') && /ON/.test(document.getElementById('tc-sw').textContent)), 'the switch turns on by the click, and looks different');
    await p.evaluate(() => { const x = document.getElementById('tc-buy'); for (let i = 0; i < 5; i++) x.click(); });
    await settle(p);
    const f1 = await file(p), t1 = f1.trades.filter((t) => t.ticker === 'BB');
    ok((await writes(p)) === 1 && t1.length === 1, 'five fast clicks write one paper trade');
    const t = t1[0] || {};
    ok(t.shares === EXP.size.shares && t.entry === EXP.price && t.stop === EXP.day_low && t.initial_stop === EXP.day_low && t.stop_shares === t.shares && t.initial_shares === t.shares && t.shares_seen === EXP.size.shares, 'the entry and its stop are written together, same size, with the original stop and the shares seen');
    ok(t.thread && t.thread.money && t.thread.money.side === 'with' && t.thread.setup === 'Momentum breakout' && /^BB through the flag line/.test(t.thread.trigger || ''), 'the paper trade keeps the case it was bought on: money, set-up, committee, trigger');
    ok(/^Day's low: the low of today's regular session/.test(t.stop_source || '') && t.cockpit === true && t.from === 'Cockpit (paper)' && t.status === 'open' && t.entry_kind === 'market' && !!t.review_id && /sized by the Cockpit from a \$310\.00 budget/.test(t.size_note || ''), 'the trade carries the stop source and says the Cockpit sized it');
    ok(f1.cockpit_log.length === 1 && /^Bought on paper: 1003 BB at 13\.17, stop 12\.90/.test(f1.cockpit_log[0].text) && f1.trades.length === PAPER.trades.length + 1, 'the write is in the log and no other trade changed');
    ok(/Written to your paper book: 1,003 BB at 13\.17, stop 12\.90/.test(await txt(p, '#tc-t-msg')) && /3 paper positions open/.test(await txt(p, '#tc-head')) && /1 of 3 trades today/.test(await txt(p, '#tc-head')), 'the page says what was written and the tiles count it at once');
    await p.click('#tc-buy'); await settle(p);
    ok((await writes(p)) === 1 && /You clicked BB a moment ago/.test(await txt(p, '#tc-t-msg')), 'a second click within 5 seconds writes nothing');
    if (shots) await p.screenshot({ path: path.join(shots, 'cockpit_after_buy.png'), fullPage: true });
    /* an expired review writes nothing (the page did not tick for 20 seconds) */
    await ctx.clock.setFixedTime(new Date(EXP.now_ms + 20000)); await p.click('#tc-buy'); await settle(p);
    ok((await writes(p)) === 1 && /That review has expired/.test(await txt(p, '#tc-t-msg')), 'an expired review writes nothing');
    /* managing through the paper book: each button asks once more */
    await p.click('[data-tc=manage][data-tk=BB]');
    await p.click('[data-tc=act][data-k="trim-25"]'); await p.waitForTimeout(100);
    ok((await writes(p)) === 1 && /Confirm: sell 250 BB at 13\.17/.test(await txt(p, '[data-tc=act][data-k="trim-25"]')), 'a trim asks once more before it writes');
    await p.click('[data-tc=act][data-k="trim-25"]'); await settle(p);
    const f2 = await file(p), lot = f2.trades.find((x) => x.ticker === 'BB' && x.status === 'open'), part = f2.trades.find((x) => x.trim_of === (lot || {}).id);
    ok((await writes(p)) === 2 && lot && lot.shares === 753 && lot.stop_shares === 753 && lot.initial_shares === 1003 && lot.initial_stop === 12.9 && part && part.shares === 250 && part.status === 'closed' && part.exit === 13.17, 'trim 25%: 250 sold as its own closed record; stop shares equal shares held (753)');
    await p.click('[data-tc=act][data-k="be"]'); await p.waitForTimeout(100); await p.click('[data-tc=act][data-k="be"]'); await settle(p);
    ok((await writes(p)) === 2 && /would fill at once/.test(await txt(p, '#tc-mg-msg')), 'stop to breakeven is refused when breakeven is above the price (it would fill at once)');
    await p.fill('#tc-i-move', '13.00'); await p.click('[data-tc=act][data-k="move"]'); await p.waitForTimeout(100); await p.click('[data-tc=act][data-k="move"]'); await settle(p);
    const f3 = await file(p), lot3 = f3.trades.find((x) => x.ticker === 'BB' && x.status === 'open');
    ok((await writes(p)) === 3 && lot3.stop === 13 && lot3.initial_stop === 12.9 && lot3.stop_shares === 753 && !!lot3.stop_set_at_iso, 'move stop: the stop is 13.00, the original stop is kept (R is unchanged)');
    await p.click('[data-tc=manage][data-tk=ALKS]');
    await p.click('[data-tc=act][data-k="be"]'); await p.waitForTimeout(100); await p.click('[data-tc=act][data-k="be"]'); await settle(p);
    ok((await writes(p)) === 3 && /already at or above breakeven \(53\.55\)/.test(await txt(p, '#tc-mg-msg')), 'a stop already at breakeven is not moved');
    await p.click('[data-tc=manage][data-tk=DIS]');
    await p.click('[data-tc=act][data-k="close"]'); await p.waitForTimeout(100); await p.click('[data-tc=act][data-k="close"]'); await settle(p);
    const f4 = await file(p), dis = f4.trades.find((x) => x.ticker === 'DIS');
    ok((await writes(p)) === 4 && dis.status === 'closed' && dis.exit === 129.78 && dis.exit_reason === 'Close all (Cockpit)' && dis.initial_stop === 115.11 && /2 paper positions open/.test(await txt(p, '#tc-head')), 'close all: DIS is flat at the last read, with its original stop on the record');
    await p.click('[data-tc=tab][data-v=activity]');
    ok(/Closed on paper: 17 DIS at 129\.78/.test(await txt(p, '#tc-tabs')) && /Trimmed 25% on paper: sold 250 BB/.test(await txt(p, '#tc-tabs')) && /BB through the flag line/.test(await txt(p, '#tc-tabs')), 'activity lists the paper moves and the session pushes');
    await p.click('[data-tc=tab][data-v=curve]');
    ok((await p.locator('#tc-tabs svg polyline').count()) === 1 && (await p.locator('#tc-tabs .tc-legend').count()) === 1 && /2 closed paper trades/.test(await txt(p, '#tc-tabs')), 'the equity curve has a chart with a legend and its table');
    await p.click('[data-tc=tab][data-v=pending]');
    ok(/2 paper stops are working/.test(await txt(p, '#tc-tabs')) && /Cockpit · Day's low/.test(await txt(p, '#tc-tabs')), 'pending orders are the paper stops, with where each stop came from');
    /* the hide button masks dollars and share counts */
    await p.click('#tc-hide'); await p.waitForTimeout(150);
    const masked = await txt(p, '#tc-tiles'), posT = await txt(p, '#tc-pos'), tick = await txt(p, '#tc-r-sh');
    ok(!/66,699|\$\d/.test(masked) && /\$•••/.test(masked) && !/\b753\b/.test(posT) && tick === '•••' && !/\$\d/.test(await txt(p, '#tc-head')), 'hide masks every dollar and share count in the tiles, the headline, the positions and the ticket');
    await p.click('#tc-hide');
    /* an old price writes nothing */
    await ctx.clock.setFixedTime(new Date(EXP.now_ms + 20 * 60000)); await p.evaluate(() => AQE_TC.state.last.BB = 0); await p.waitForTimeout(5600);
    ok(/old: prices below are greyed/.test(await txt(p, '#tc-ses')) && (await p.locator('#tc-pos .tc-old').count()) > 0 && /PLANNING ONLY/.test(await txt(p, '#tc-t-why')), 'twenty minutes on, prices are greyed, marked old, and the size is planning only');
    await p.click('#tc-buy'); await settle(p);
    ok((await writes(p)) === 4 && /The price is too old/.test(await txt(p, '#tc-t-msg')), 'an old price writes nothing');
    ok(errs.length === 0, 'no page error in the flows (' + errs.slice(0, 2).join(' | ') + ')');
    await ctx.close();
  }
  /* ---------- 3) every load starts with orders off; a refused write is loud; a missing block is loud ---------- */
  {
    const { ctx, p } = await page(b, 'refuse');
    await p.click('#tc-sw'); await p.reload(); await p.waitForSelector('#tc-sw'); await p.waitForTimeout(1500);
    ok(await p.evaluate(() => AQE_TC.state.on === false && /OFF/.test(document.getElementById('tc-sw').textContent)), 'after a reload the orders switch is off again');
    await p.click('#tc-sw'); await p.waitForTimeout(700); await p.click('#tc-buy'); await settle(p);
    ok(/Nothing was written: the paper book is unchanged\..*403/.test(await txt(p, '#tc-t-msg')) && (await file(p)).trades.length === PAPER.trades.length, 'a write GitHub refuses is LOUD and changes nothing');
    await ctx.close();
  }
  {
    const st = JSON.parse(JSON.stringify(ST)); delete st.cockpit;
    const { ctx, p } = await page(b, 'ok', st);
    ok(/MISSING\..*no cockpit block/.test(await txt(p, '#tc-loud')) && (await txt(p, '#tc-tiles')) === '' && await p.evaluate(() => getComputedStyle(document.getElementById('tc-ticket')).display === 'none'), 'a status file with no cockpit block is LOUD: no tiles, no ticket');
    await ctx.close();
  }
  {
    const st = JSON.parse(JSON.stringify(ST)); st.cockpit.positions.find((x) => x.ticker === 'DIS').price = null;
    st.cockpit.focus.groups.forEach((g) => g.names.forEach((n) => { if (n.ticker === 'DIS') { n.price = null; n.price_reason = 'no price for DIS at this check'; } }));
    const { ctx, p } = await page(b, 'ok', st);
    const tiles = await txt(p, '#tc-tiles'), pos = await txt(p, '#tc-pos');
    ok(/Exposure – not totalled: no price for DIS/.test(tiles) && /open profit is not totalled \(no price for DIS\)/.test(pos) && /no price for DIS/.test(pos) && /Total open risk \$/.test(tiles), 'a missing price: a dash with the ticker, and no partial total');
    await ctx.close();
  }
  {
    const st = JSON.parse(JSON.stringify(ST));
    st.cockpit.focus.groups.forEach((g) => g.names.forEach((n) => { if (n.ticker === 'BB') n.go[0].stop_hit_iso = '2026-12-18T23:00+08:00'; }));
    const { ctx, p } = await page(b, 'ok', st);
    ok(/0 GO, 2 on watch, 1 stopped after a GO/.test(await txt(p, '#tc-focus')) && /GO, stop hit/.test(await txt(p, '#tc-focus tr[data-tk=BB]')) && (await p.evaluate(() => AQE_TC.state.tk)) !== 'BB', 'a GO whose stop was hit is not counted, shown or opened as a live GO');
    await ctx.close();
  }
  {
    const st = JSON.parse(JSON.stringify(ST)); st.execution_list.names.push({ ticker: 'ZZZ' }); st.pushes.items.push({ id: 'sig-QQ', kind: 'go', at: '2026-12-18T22:40+08:00', text: 'QQ', ticker: 'QQ' });
    const { ctx, p } = await page(b, 'ok', st);
    ok(/OUT OF STEP\. armed but not on this page: ZZZ; a GO alert with no GO on this page: QQ/.test(await txt(p, '#tc-sync')), 'an armed name or a GO alert missing from the page is LOUD');
    const own = ST.paper.trades.find((t) => (t.status || 'open') === 'open').ticker;   /* PM, 24 Dec: a GO he bought sits with his positions, not on the watchlist: that is in step */
    const st2 = JSON.parse(JSON.stringify(ST)); st2.pushes.items.push({ id: 'sig-own', kind: 'go', at: '2026-12-18T22:40+08:00', text: own, ticker: own });
    const two = await page(b, 'ok', st2);
    ok(/^In step/.test(await txt(two.p, '#tc-sync')), `a GO alert on a name now held (${own}) is in step`);
    await two.ctx.close();
    await ctx.close();
  }
  {
    /* PM, 22 Dec: "MISSING. The latest check could not be read": inside the Claude app the direct read is blocked and the connector refuses big files */
    const { ctx, p, errs } = await page(b, 'app');
    ok(/In step: all 3 armed names/.test((await txt(p, '#tc-sync')) || '') && !errs.length, 'inside the Claude app the Cockpit fills from the small live file');
    await ctx.close();
  }
  {
    /* Monday 21 Dec, before the first check of the day: Friday's block never opens today's session */
    const { ctx, p } = await page(b, 'ok', ST, Date.parse('2026-12-21T15:00:00Z'));
    await p.click('#tc-sw'); await p.waitForTimeout(300); await p.click('#tc-buy'); await settle(p);
    ok(/planning size only/.test(await txt(p, '#tc-ses')) && /PLANNING ONLY/.test(await txt(p, '#tc-t-why')) && (await writes(p)) === 0 && /Nothing was written/.test(await txt(p, '#tc-t-msg')), 'a check from another day is planning only: nothing can be written');
    await ctx.close();
  }
  await b.close();
  console.log(bad ? `\n${bad} FAILED` : '\nall passed');
  process.exit(bad ? 1 : 0);
})();
