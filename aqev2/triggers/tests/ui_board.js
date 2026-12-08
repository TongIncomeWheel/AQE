/* Browser check for the live board on the Monitor page.
   Run (the test serves the page from disk itself):
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_board.js <triggers_status.json> [screenshot_dir]
   Builds a mocked price check with 2 GO, 3-4 READY and 1 BROKEN (the open-rebound names are neither: the open check is a skip filter only) and checks: the top strip (call, nearest change, price check time,
   pulsing dot only when fresh), the three tiers and their counts, the GO tile's arithmetic, the drawer (chart, levels, sources, close),
   the 60-second re-read with a tier change, the open/closed test, and the phone layout (2-up tiles, full-screen drawer). */
const { chromium } = require('playwright');
const NOWMS = Date.parse('2026-12-04T15:00:00Z');
const fs = require('fs');
const path = require('path');
const base = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const shots = process.argv[3] || '';
const book = JSON.parse(fs.readFileSync(path.join(__dirname, '../../dist/triggers.json'), 'utf8'));
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };

/* pick stocks from the book */
const by = {};
book.triggers.filter((t) => t.scope !== 'market').forEach((t) => (by[t.ticker] = by[t.ticker] || []).push(t));
const S = Object.fromEntries(book.stocks.map((s) => [s.ticker, s]));
const firm = (t) => t.sources.some((x) => /^(Entry Scanner|Daily Scan)/.test(x));
const used = new Set();
/* a stock that would be GO once its acts-when level is met (firm source, a stop within 8%, nothing blocking it) */
const findGo = () => {
  for (const [tk, rows] of Object.entries(by)) {
    if (used.has(tk)) continue;
    const s = S[tk];
    if (s.blocked_by && s.blocked_by.length) continue;
    if (s.entry && s.entry.stop_ok === false) continue;
    const a = rows.find((t) => t.role === 'acts' && t.kind === 'close_above' && firm(t) && !t.unwatched && !t.through_at_build);
    if (!a) continue;
    const w = rows.filter((t) => t.role === 'wrong' && t.level != null && t.level < a.level && (a.level - t.level) / a.level < 0.06);   /* the GO rule caps the stop at 8% of the price */
    if (!w.length || rows.some((t) => t.role === 'block' && t.level != null)) continue;
    used.add(tk);
    return { tk, a, stop: Math.max(...w.map((t) => t.level)) };
  }
  return null;
};
const go = findGo();
const r1 = findGo(); /* READY now (near); the re-read turns it into GO */
const pickActs = (n) => {
  const out = [];
  for (const [tk, rows] of Object.entries(by)) {
    if (used.has(tk)) continue;
    const a = rows.find((t) => t.role === 'acts' && t.kind === 'close_above' && t.level != null && !t.unwatched && !t.through_at_build);   /* an Undercut-and-rally set-up outside a strong group is not watched */
    if (a) { out.push({ tk, a }); used.add(tk); }
    if (out.length === n) break;
  }
  return out;
};
const [r2, r3] = pickActs(2);
/* the committee's one ADVANCE name: READY, but the furthest from its level, so only the ADVANCE-first sort puts it at the front */
let adv = null;
for (const s of book.stocks) {
  if (used.has(s.ticker) || !s.aic || s.aic.verdict !== 'ADVANCE') continue;
  const a = (by[s.ticker] || []).find((t) => t.role === 'acts' && t.kind === 'close_above' && t.level != null);
  if (a) { adv = { tk: s.ticker, a }; used.add(s.ticker); break; }
}
const lanes = [];
for (const [tk, rows] of Object.entries(by)) {
  const og = rows.find((t) => t.kind === 'open_gap');
  if (!og || used.has(tk)) continue;
  const stop = Math.max(0, ...rows.filter((t) => t.role === 'wrong' && t.level != null && t.level < og.level * 0.99).map((t) => t.level));
  lanes.push({ tk, og, stop, ok: stop > 0 && (og.level * 0.99 - stop) / (og.level * 0.99) < 0.06 && !(S[tk].blocked_by || []).length });
}
const lane1 = lanes.find((l) => !l.ok) || lanes[0];   /* not yet checked at the open: no buy level, so not READY (the open check is a skip filter only) */
const lane2 = lanes.find((l) => l.ok && l !== lane1);   /* opened under its skip line: not skipped, but never GO on that alone */
used.add(lane1.tk); used.add(lane2.tk);
const RDY_ALL = 3 + (adv ? 1 : 0);   /* READY in the mock: three near or through-short, and the ADVANCE name (the open check is never READY or GO) */
let brk = null;
for (const [tk, rows] of Object.entries(by)) {
  if (used.has(tk)) continue;
  if (rows.some((t) => t.unwatched)) continue;   /* a name that is not watched never reaches a tier */
  const w = rows.find((t) => t.role === 'wrong' && t.level != null);
  if (w) { brk = { tk, w }; used.add(tk); break; }
}

function mock(ageMin, tierChange) {
  const st = JSON.parse(JSON.stringify(base));
  const now = NOWMS;
  st.checked_at_iso = new Date(now - ageMin * 60000).toISOString();
  st.status = 'OK';
  st.reason = '';
  st.phase = 'open';
  st.book_built_at = book.built_at;
  st.items = {};
  book.triggers.forEach((t) => { st.items[t.id] = t.kind === 'open_gap' ? { state: 'SKIPPED', label: 'Skip: it opened too high', price: null, last_checked: 'now' } : { state: 'NOT_YET', label: 'Not yet', price: null, dist_pct: null, last_checked: 'now' }; });
  st.items[lane1.og.id] = { state: 'NOT_YET', label: 'Not yet', price: null, last_checked: 'now' };
  st.items[lane2.og.id] = { state: 'OPEN_OK', label: 'Opened under the skip line: not skipped', price: +(lane2.og.level * 0.99).toFixed(2), open: +(lane2.og.level * 0.985).toFixed(2), gap_pct: 0.5, vs_open_pct: 0.51, decided_on: st.session_date, last_checked: 'now' };
  st.items[go.a.id] = { state: 'MET', label: 'Met', price: +(go.a.level * 1.01).toFixed(2), dist_pct: -1, first_met_at: 'Fri 04 Dec 22:40 SGT', last_checked: 'now' };
  if (adv) st.items[adv.a.id] = { state: 'NEAR', label: 'Near', price: +(adv.a.level * 0.991).toFixed(2), dist_pct: 0.9, last_checked: 'now' };
  st.items[r1.a.id] = { state: 'NEAR', label: 'Near', price: +(r1.a.level * 0.992).toFixed(2), dist_pct: 0.8, last_checked: 'now' };
  st.items[r2.a.id] = { state: 'NEAR', label: 'Near', price: +(r2.a.level * 0.995).toFixed(2), dist_pct: 0.5, last_checked: 'now' };   /* a live trade through a level is GO now (PM 4 Dec), so the READY mock uses a near name */
  st.items[r3.a.id] = { state: 'PARTIAL', gated: "the Entry Scanner's own entry test (a close back above the undercut level) is not met", label: "Price through; the scanner's own entry test is not met", price: +(r3.a.level * 1.006).toFixed(2), dist_pct: -0.6, last_checked: 'now' };   /* volume never holds a cross (PM, 4 Dec): the only READY "through" is the scanner's own entry test */
  st.items[brk.w.id] = { state: 'MET', label: 'Met', price: +(brk.w.level * 0.99).toFixed(2), dist_pct: -1, last_checked: 'now' };
  st.names = { [go.tk]: { tier: 'go', word: 'ACT', since: st.checked_at_iso, changes: [{ from: 'ready', to: 'go', at: 'Fri 04 Dec 23:03 SGT', at_iso: '2026-12-04T15:03:00+00:00', session_date: st.session_date, price: 101.2, level: 100, word: 'ACT',
      reason: 'closed above 100.00, volume 1.7× normal, 1.2% past the level, stop 5.1% away', checks: { level: { ok: true, text: 'closed above 100.00' }, volume: { ok: true, text: 'volume 1.7× normal (needs 1.4×)' }, extension: { ok: false, text: '3.4% past the level: extended' } } }] } };
  if (tierChange) st.items[brk.w.id] = { state: 'EXPIRED', label: 'Expired', price: null, dist_pct: null, last_checked: 'now' };
  if (tierChange) st.log = [{ session_date: st.session_date, at: 'Fri 04 Dec 22:33 SGT', ticker: brk.tk, role: 'expired', level: brk.w.level, from: 'live', to: 'EXPIRED', label: 'Expired', plain: '1 level passed its valid-until date and dropped off the board.', price: null }];
  if (tierChange) st.items[r1.a.id] = { state: 'MET', label: 'Met', price: +(r1.a.level * 1.01).toFixed(2), dist_pct: -1, last_checked: 'now' };
  return st;
}

(async () => {
  const b = await chromium.launch();
  { const nc = b.newContext.bind(b); b.newContext = async (o) => { const c = await nc(o); await c.clock.setFixedTime(new Date(NOWMS)); await c.route("http://localhost:8765/**", (r) => { const f = path.join(__dirname, "..", "..", "dist", new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: "" }); }); return c; }; }   /* the page is served from disk: no local server needed */   /* the page's clock is pinned to 10:00 New York, so the tests do not depend on when they run */
  const errs = [];
  for (const [name, w, h] of [['desk', 1280, 900], ['phone', 390, 844]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h } });
    await ctx.addInitScript(() => { localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); });
    const p = await ctx.newPage();
    p.on('pageerror', (e) => errs.push(name + ': ' + e.message));
    p.on('console', (m) => { if (m.type() === 'error' && !/404|ERR_|Failed to load resource/.test(m.text())) errs.push(name + ': ' + m.text()); });
    let current = mock(5, false);
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(current) }));
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForSelector('.tile', { timeout: 8000 });
    await p.waitForTimeout(800);
    // top strip
    const strip = (await p.textContent('#trb-strip')).replace(/\s+/g, ' ');
    ok(/Price check \d+ \w+ \d\d:\d\d/.test(strip) && /next \d+ \w+ \d\d:\d\d/.test(strip), `${name}: strip shows the price check and the next check with date and time (${strip.slice(-60)})`);
    ok(/Nearest change|Level hit/.test(strip), `${name}: strip shows the nearest change`);
    ok((await p.$$('#trb-strip .tb-dot.live')).length === 1, `${name}: pulsing dot when fresh`);
    ok((await p.$$('#trb-strip .flagcard, #trb-strip details')).length === 0, `${name}: strip is one line, no card`);
    // tiers
    const sum = (await p.textContent('.tbd-sum')).trim();
    const RDY = RDY_ALL;
    ok(sum === `GO 1 · READY ${RDY} · BROKEN 1`, `${name}: counts "${sum}"`);
    ok((await p.$$('.tier-go .tile')).length === 1 && (await p.$$('.tier-ready .tile')).length === RDY && (await p.$$('.tier-broken .tile')).length === 1, `${name}: tile counts per tier`);
    const goTile = (await p.textContent(`.tier-go .tile[data-tk="${go.tk}"]`)).replace(/\s+/g, ' ');
    for (const l of [lane1, lane2]) ok(!(await p.$(`.tier-go .tile[data-tk="${l.tk}"], .tier-ready .tile[data-tk="${l.tk}"]`)), `${name}: an open-rebound name with no buy level is neither GO nor READY (${l.tk}): the open check is a skip filter only`);
    const lr = await p.evaluate((t) => AQE_TR.stock(t).reason, lane2.tk);
    ok(/no buy level set/.test(lr) && /not skipped/.test(lr), `${name}: the open-rebound line says "no buy level set ... not skipped" (${lr})`);
    ok(goTile.includes(go.tk) && goTile.includes('above') && goTile.includes('✓'), `${name}: GO tile shows ticker and "above level ✓" (${goTile})`);
    const px = +(go.a.level * 1.01).toFixed(2), risk = px - go.stop, shares = Math.floor(620 / risk);
    ok(goTile.includes('stop') && goTile.includes('for 1R $620') && goTile.includes(String(shares)), `${name}: GO tile risk arithmetic ${shares} shares for 1R $620`);
    const rd = (await p.textContent('.tier-ready')).replace(/\s+/g, ' ');
    ok(/% to /.test(rd) && /needs a close above/.test(rd) && /through/.test(rd) && /entry test is not met/.test(rd) && !/volume short/i.test(rd), `${name}: READY tiles say what they wait for (and none waits on volume)`);
    const bk = (await p.textContent('.tier-broken .tile')).replace(/\s+/g, ' ');
    ok(bk.includes(brk.tk) && /(closed|traded) under/.test(bk), `${name}: BROKEN tile says closed or traded under (${bk})`);
    const page = (await p.textContent('#v-triggers')).replace(/\s+/g, ' ');
    ok(/Watching \d+ names? · \d+ levels?/.test(page), `${name}: one muted watching line`);
    ok(!(await p.$(".gstrip")) && !/Getting close/.test(page), `${name}: no old green strip or getting-close table`);
    ok((await p.$$('.tier-go .tile, .tier-ready .tile, .tier-broken .tile')).length === 2 + RDY, `${name}: only the three tiers carry tiles`);
    if (name === 'phone') {
      const cols = await p.evaluate(() => getComputedStyle(document.querySelector('.tier-ready .tiles')).gridTemplateColumns.split(' ').length);
      ok(cols === 2, `${name}: tiles 2-up on a phone`);
      ok(!(await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 2)), `${name}: no sideways scroll`);
    }
    if (shots) await p.screenshot({ path: path.join(shots, `board-${name}.png`), fullPage: false });
    // verdict badge with the price state, ADVANCE first, valid-until on every tile
    const tiles = await p.$$eval('.tile', (els) => els.map((e) => ({ t: e.dataset.tk, verd: (e.querySelector('.tl-verd') || {}).textContent || '', until: /valid until \d+ \w+/.test(e.textContent) })));
    ok(tiles.every((x) => x.until), `${name}: every tile says when it is valid until`);
    if (adv) {
      const first = await p.$eval('.tier-ready .tile', (e) => ({ t: e.dataset.tk, v: (e.querySelector('.tl-verd') || {}).textContent || '' }));
      ok(first.t === adv.tk, `${name}: the ADVANCE name is first in READY (${first.t})`);
      ok(/^ADVANCE \d\/7 · READY · \d+\.\d% to [\d,.]+$/.test(first.v), `${name}: verdict badge with the price state "${first.v}"`);
    }
    // drawer
    await p.click(`.tile[data-tk="${go.tk}"]`);
    await p.waitForTimeout(700);
    ok(await p.evaluate(() => document.getElementById('drw').classList.contains('on')), `${name}: drawer opens on tap`);
    const dtxt = (await p.textContent('#drw')).replace(/\s+/g, ' ');
    ok(dtxt.includes(go.tk) && /Acts when/.test(dtxt) && /Source/.test(dtxt), `${name}: drawer shows levels and who asked`);
    ok((await p.$$('#drw svg')).length >= 1, `${name}: drawer has a chart`);
    if (name === 'phone') {
      const wd = await p.evaluate(() => document.getElementById('drw').getBoundingClientRect().width);
      ok(wd >= 388, `${name}: drawer is full screen (${wd}px)`);
      ok(await p.evaluate(() => { const d = document.getElementById('drw'); return d.scrollWidth <= d.clientWidth + 2; }), `${name}: drawer does not scroll sideways`);
    }
    if (shots) await p.screenshot({ path: path.join(shots, `board-drawer-${name}.png`) });
    await p.click('#drw-x');
    await p.waitForTimeout(500);
    ok(!(await p.evaluate(() => document.getElementById('drw').classList.contains('on'))), `${name}: drawer closes with X`);
    if (name === 'desk') {
      // 60-second re-read: change one READY name to GO without reloading; the tile flips
      current = mock(1, true);
      await p.evaluate(() => AQE_TR.load(true));
      await p.waitForTimeout(800);
      const s2 = (await p.textContent('.tbd-sum')).trim();
      ok(s2 === `GO 2 · READY ${RDY - 1} · BROKEN 0`, `${name}: board updates in place after a re-read: "${s2}"`);
      ok(!(await p.$$eval('.tile', (els) => els.map((e) => e.dataset.tk))).includes(brk.tk), `${name}: an expired level drops its tile off the board`);
      await p.evaluate(() => { document.querySelector('#tr-more').open = true; });
      ok(/dropped off the board/.test(await p.textContent('#tr-more')), `${name}: the Log carries the expiry line`);
      ok((await p.$$('.tile.tl-flip')).length >= 1, `${name}: the tile that changed tier animates`);
      // stale: a check from 3 hours ago -> grey dot
      current = mock(180, false);
      await p.evaluate(() => AQE_TR.load(true));
      await p.waitForTimeout(600);
      ok((await p.$$('#trb-strip .tb-dot.live')).length === 0 && (await p.$$('#trb-strip .tb-dot')).length === 1, `${name}: grey dot when stale`);
      // ONE cadence (5 minutes): the next check, the fresh dot and the late line all follow it
      const nx = await p.evaluate(() => [AQE_TR.next(Date.parse('2026-12-04T14:31:00Z')), AQE_TR.next(Date.parse('2026-12-04T21:03:00Z')), AQE_TR.next(Date.parse('2026-12-04T21:50:00Z'))].map((d) => d && d.toISOString()));
      ok(JSON.stringify(nx) === JSON.stringify(['2026-12-04T14:35:00.000Z', '2026-12-04T21:05:00.000Z', '2026-12-07T13:00:00.000Z']), `${name}: the next check is on the 5-minute mark from the 08:00 New York premarket to the close (${nx.join(', ')})`);
      current = mock(10, false);
      await p.evaluate(() => AQE_TR.load(true));
      await p.waitForTimeout(500);
      ok((await p.$$('#trb-strip .tb-dot.live')).length === 1, `${name}: a 10-minute-old check is fresh`);
      current = mock(16, false);
      await p.evaluate(() => AQE_TR.load(true));
      await p.waitForTimeout(500);
      ok((await p.$$('#trb-strip .tb-dot.live')).length === 0, `${name}: a 16-minute-old check is not fresh`);
      ok(!/every 30 min|30-minute/.test(await p.textContent('#v-triggers')), `${name}: no 30-minute wording is left on Monitor`);
      // open/closed from the clock, not from the last check
      const ph = await p.evaluate(() => [
        AQE_TR.phase(new Date('2026-12-04T12:15:00Z')), // Fri 20:15 SGT = 07:15 New York
        AQE_TR.phase(new Date('2026-12-04T15:00:00Z')), // 10:00 New York
        AQE_TR.phase(new Date('2026-12-04T21:10:00Z')), // 16:10 New York
        AQE_TR.phase(new Date('2026-12-05T15:00:00Z')), // Saturday
        AQE_TR.phase(new Date('2026-12-25T15:00:00Z')), // Christmas
      ]);
      ok(JSON.stringify(ph) === JSON.stringify(['closed', 'open', 'settle', 'closed', 'closed']), `${name}: open/closed test ${ph.join(',')}`);
      ok(await p.evaluate(() => AQE_TR.phase(new Date('2026-12-04T13:30:00Z')) + ',' + AQE_TR.phase(new Date('2026-12-04T14:29:00Z')) + ',' + AQE_TR.phase(new Date('2026-12-04T12:59:00Z'))) === 'premarket,premarket,closed', `${name}: premarket is 08:00 to 09:30 New York`);
    }
    await ctx.close();
  }
  // Tick + Refresh ticked, the changes strip, the history (PM, 4 Dec)
  {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
    await ctx.addInitScript(() => {
      localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true }));
      window.__calls = []; window.__Q = {};
      window.claude = { use: async (n) => n !== 'mcp' ? null : { callTool: async (srv, tool, input) => {
        window.__calls.push(srv + ':' + tool + ':' + input.symbol);
        if (input.symbol.includes(',')) return { payload: { status: 'not_found' } };   // the connector does not take a comma batch: the page must fall back to one call per name
        const q = window.__Q[input.symbol];
        return { payload: q ? [q] : { status: 'not_found' } };
      } } };
    });
    const p = await ctx.newPage();
    const cur = mock(5, false);
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForSelector('.tile', { timeout: 8000 });
    await p.waitForTimeout(900);
    ok((await p.$$('.tw .tl-tick input')).length === (await p.$$('.tile')).length, 'tick: every tile has a tickbox');
    ok(await p.$eval('#trb-refresh', (e) => e.disabled) && /Refresh ticked \(0\)/.test(await p.textContent('#trb-refresh')), 'tick: the refresh button is idle at 0 ticked');
    const rtext = (await p.textContent('#trb-tools')).replace(/\s+/g, ' ');
    ok(/Run the full check on GitHub/.test(rtext) && (await p.$eval('#trb-tools a', (a) => a.href)).includes('github.com/TongIncomeWheel/AQE/actions/workflows/triggers-monitor.yml'), 'tick: the GitHub fallback link is there');
    // tick two names; one of them gets a fresh quote through the connector
    const t1 = r1.tk, t2 = go.tk;
    await p.check(`.tw:has(.tile[data-tk="${t1}"]) input[data-trtick]`);
    await p.check(`.tw:has(.tile[data-tk="${t2}"]) input[data-trtick]`);
    ok(/Refresh ticked \(2\)/.test(await p.textContent('#trb-refresh')), 'tick: the button counts the ticked names');
    const lvl = r1.a.level;
    await p.evaluate(([a, b, px, ses]) => { window.__Q[a] = { symbol: a, price: px, dayHigh: px, dayLow: px * 0.99, volume: 50_000_000, open: px * 0.995, previousClose: px * 0.99, timestamp: Date.parse(ses + 'T18:00:00Z') / 1000 };
      window.__Q[b] = { symbol: b, price: 50, dayHigh: 51, dayLow: 49, volume: 1000, open: 50, previousClose: 50, timestamp: Date.parse(ses + 'T18:00:00Z') / 1000 }; },
      [t1, t2, +(lvl * 1.005).toFixed(2), cur.session_date]);
    await p.click('#trb-refresh');
    await p.waitForTimeout(1500);
    const calls = await p.evaluate(() => window.__calls);
    ok(calls[0].endsWith(`${t1},${t2}`) || calls[0].endsWith(`${t2},${t1}`), `refresh: the page tries the batch first (${calls[0]})`);
    ok(calls.slice(1).sort().join('|') === [`FMP:quote:${t1}`, `FMP:quote:${t2}`].sort().join('|'), `refresh: it then falls back to one call per name (${calls.slice(1).join(', ')})`);
    ok(/Refreshed 2 of 2 at \d+ \w+ \d\d:\d\d SGT, by you/.test(await p.textContent('#trb-rnote')), `refresh: the note says what was refreshed (${await p.textContent('#trb-rnote')})`);
    const ft1 = (await p.textContent(`.tile[data-tk="${t1}"]`)).replace(/\s+/g, ' ');
    ok(/checked \d+ \w+ \d\d:\d\d SGT by you/.test(ft1), `refresh: the refreshed tile says it was checked by you (${ft1.slice(-60)})`);
    const other = await p.$$eval('.tile', (els, skip) => els.filter((e) => !skip.includes(e.dataset.tk)).map((e) => /checked \d+ \w+ \d\d:\d\d SGT by the monitor/.test(e.textContent)), [t1, t2]);
    ok(other.length > 0 && other.every(Boolean), 'refresh: every other tile still says it was checked by the monitor');
    const tierOf1 = await p.evaluate((tk) => { const w = document.querySelector(`.tile[data-tk="${tk}"]`).closest('.tier'); return w ? w.className : ''; }, t1);
    ok(/tier-(go|ready)/.test(tierOf1), `refresh: the refreshed name is re-ranked by the same rule (${tierOf1})`);
    ok(await p.evaluate(() => window.__calls.every((c) => c.startsWith('FMP:quote:'))), 'refresh: only the FMP quote tool is called');
    // the changes strip and the history
    const strip = (await p.textContent('#trb-changes')).replace(/\s+/g, ' ');
    ok(strip.includes('Changes today') && strip.includes(t2) && /READY → GO at 4 Dec 23:03 SGT: closed above 100.00, volume 1.7× normal/.test(strip), `changes: the strip has the line (${strip.slice(0, 160)})`);
    const lc = (await p.textContent(`.tile[data-tk="${t2}"] .tl-chg`)).replace(/\s+/g, ' ');
    ok(/READY → GO at 4 Dec 23:03 SGT: closed above 100.00/.test(lc), `changes: the tile carries its last change (${lc})`);
    await p.click(`.chg[data-tk="${t2}"]`);
    await p.waitForTimeout(700);
    const hist = (await p.textContent('#drw')).replace(/\s+/g, ' ');
    ok(/History/.test(hist) && /READY → GO/.test(hist) && /✓ The level: closed above 100.00/.test(hist) && /✗ Not stretched: 3.4% past the level: extended/.test(hist), `changes: the drawer's history shows ticks and crosses in words`);
    ok(await p.evaluate(() => document.getElementById('drw').classList.contains('on')), 'changes: tapping a line opens the name');
    await ctx.close();
    // outside Claude (no connector): the button is greyed and says why
    const c2 = await b.newContext({ viewport: { width: 1280, height: 900 } });
    await c2.addInitScript(() => { localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); localStorage.setItem('aqe.tr-tick', JSON.stringify([])); });
    const p2 = await c2.newPage();
    await p2.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
    await p2.goto('http://localhost:8765/index.html#triggers');
    await p2.waitForSelector('.tile', { timeout: 8000 });
    await p2.waitForTimeout(1500);
    ok(await p2.$eval('#trb-refresh', (e) => e.disabled) && /Live refresh works when the desk is opened in Claude/.test(await p2.textContent('#trb-rnote')), 'tick: without the connector the button is greyed and says why in plain words');
    await c2.close();
  }
  // HIGHLIGHTS, the intraday money card and Refresh now (PM, 4 Dec night)
  {
    const money = (iso) => ({ status: 'OK', reason: null, checked_at: 'Fri 04 Dec 23:05 SGT', checked_at_iso: iso, session_date: '2026-12-04', ref_session: '2026-12-03', headline: 'Money is moving into Utilities and Lidar, out of Technology.',
      groups: [{ kind: 'market', name: 'S&P 500', symbol: 'SPY', members: [], priced: 1, of: 1, vs_open_pct: 0.2, vs_prev_close_pct: 0.4, vs_week_pct: 1.1, build_rank: null, build_side: null, live_rank: null, rank_move: null },
        { kind: 'sector', name: 'Utilities', symbol: 'XLU', members: [], priced: 5, of: 5, vs_open_pct: 0.62, vs_prev_close_pct: 1.1, vs_week_pct: 2.3, build_rank: 1, build_side: 'strong', live_rank: 3, rank_move: -2 },
        { kind: 'sector', name: 'Technology', symbol: 'XLK', members: [], priced: 5, of: 5, vs_open_pct: -0.4, vs_prev_close_pct: -0.9, vs_week_pct: -1.2, build_rank: 2, build_side: 'strong', live_rank: 9, rank_move: -7 },
        { kind: 'theme', name: 'Lidar', symbol: null, members: ['AAA'], priced: 3, of: 4, vs_open_pct: 1.5, vs_prev_close_pct: 2.2, vs_week_pct: 4.0, build_rank: 5, build_side: 'middle', live_rank: 1, rank_move: 4 }],
      into: ['Utilities', 'Lidar'], out_of: ['Technology'], changes: [] });
    const REF = "window.AQE_MONEY_REF={groups:[{kind:'sector',name:'Utilities',symbol:'XLU',members:[],build_rank:1,build_side:'strong'},{kind:'sector',name:'Technology',symbol:'XLK',members:[],build_rank:2,build_side:'strong'},{kind:'market',name:'S&P 500',symbol:'SPY'}],symbols:{XLU:{prev_close:100,week_close:98},XLK:{prev_close:200,week_close:205},SPY:{prev_close:400,week_close:398}}};";
    const mk = async (withMoney) => {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
      await ctx.addInitScript(() => {
        localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); localStorage.removeItem('aqe.tr-tick');
        window.__calls = [];
        const T = { XLU: { price: 101, open: 100, previousClose: 100 }, XLK: { price: 198, open: 200, previousClose: 200 } };
        window.claude = { use: async (n) => n !== 'mcp' ? null : { callTool: async (srv, tool, input) => {
          window.__calls.push(srv + ':' + tool + ':' + input.symbol);
          if (input.symbol.includes(',')) return { payload: { status: 'not_found' } };
          const q = T[input.symbol] || { price: 50, open: 50, previousClose: 50 };
          return { payload: [{ symbol: input.symbol, dayHigh: q.price, dayLow: q.price, volume: 1000, timestamp: Math.floor(Date.now() / 1000), ...q }] };
        } } };
      });
      const p = await ctx.newPage();
      const cur = mock(5, false);
      await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
      await p.route('**/money_status.json*', (r) => withMoney ? r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(money(new Date(Date.now() - 4 * 60000).toISOString())) }) : r.fulfill({ status: 404, body: 'nope' }));
      await p.route('**/money_live_ref.js*', (r) => withMoney ? r.fulfill({ status: 200, contentType: 'application/javascript', body: REF }) : r.fulfill({ status: 404, body: '' }));
      await p.goto('http://localhost:8765/index.html#triggers');
      await p.waitForSelector('.tile', { timeout: 8000 });
      await p.waitForTimeout(1500);
      return { ctx, p };
    };
    {
      const { ctx, p } = await mk(true);
      const first = await p.$eval('#v-triggers', (e) => [...e.children].filter((c) => c.id !== 'trb-loud' || c.textContent.trim()).map((c) => c.id || c.tagName).slice(0, 3).join(','));   /* the LOUD band is empty when the status reads fine */
      ok(first === 'H2,trb-hl,trb-strip', `highlights: the card sits at the very top, above the market flag (${first})`);
      const hl = await p.textContent('#trb-hl');
      ok(/GO now/.test(hl) && hl.includes(go.tk) && /closed above 100\.00/.test(hl) && /4 Dec 23:03 SGT/.test(hl), `highlights: GO now names the name, why and when (${hl.slice(0, 120)})`);
      ok(/Market/.test(hl) && /Money today/.test(hl) && /into Utilities and Lidar/.test(hl) && /Last check .*\(by the monitor\)/.test(hl), 'highlights: market, money and last check lines are there');
      const nl = (await p.$$('#trb-hl .hl-l')).length;
      ok(nl >= 4 && nl <= 6, `highlights: a few short lines (${nl})`);
      await p.click(`#trb-hl .chg[data-tk="${go.tk}"]`);
      await p.waitForTimeout(500);
      ok(await p.evaluate(() => document.getElementById('drw').classList.contains('on')), 'highlights: tapping a name opens it');
      await p.evaluate(() => { document.getElementById('drw').classList.remove('on'); document.getElementById('drw-back').classList.remove('on'); });
      const mt = await p.textContent('#trb-money');
      ok(/Where the money is, today/.test(mt) && /Money is moving into Utilities and Lidar/.test(mt), 'money: the card carries the headline');
      ok(/Since the open/.test(mt) && /Since last close/.test(mt) && /Since last week's close/.test(mt) && /Rank now vs at the last close/.test(mt), 'money: the four columns are labelled');
      ok(/Utilities[\s\S]*\+1\.10%/.test(mt) && /3rd, was 1st/.test(mt) && /9th, was 2nd/.test(mt), 'money: numbers and "rank now, was" are shown');
      const order = await p.$$eval('#trb-money tbody tr td:first-child b', (e) => e.map((x) => x.textContent));
      ok(order.indexOf('Utilities') < order.indexOf('Technology'), `money: sorted by today's move (${order.join(', ')})`);
      ok((await p.$$('#trb-money .trm-chip.up')).length === 2 && (await p.$$('#trb-money .trm-chip.dn')).length === 1, 'money: into and out of are chips');
      ok((await p.$$('#trb-money td .up')).length > 0 && (await p.$$('#trb-money td .dn')).length > 0 && /Green is up, red is down/.test(mt), 'money: green and red numbers with a legend line');
      // REFRESH NOW
      await p.click('#trb-refreshnow');
      await p.waitForFunction(() => /Refreshed \d+ of \d+/.test(document.getElementById('trb-rnote').textContent), null, { timeout: 20000 });
      const calls = await p.evaluate(() => window.__calls);
      const names = await p.evaluate(() => AQE_TR.watchedNames());
      ok(calls.every((c) => /^FMP:quote:[^,]+$/.test(c)) && calls.some((c) => c.endsWith(':^VIX')) && ['SPY', 'QQQ', 'IWM', 'XLU', 'XLK', 'XLRE', 'XLC'].every((x) => calls.includes('FMP:quote:' + x)), `refresh now: one symbol per call, indexes and sector funds included (${calls.length} calls)`);
      const pex = (await p.evaluate(() => AQE_PP.refreshExtra())).length;   /* the open paper trades not on the board (PM, 8 Dec) */
      ok(calls.length === names + 4 + 11 + pex, `refresh now: every name on the board + 4 indexes + 11 sector funds + ${pex} paper names (${calls.length} = ${names}+15+${pex})`);
      ok(new Set(calls).size === calls.length, 'refresh now: nothing is read twice');
      const note = await p.textContent('#trb-rnote');
      ok(/Refreshed \d+ of \d+ at \d+ \w+ \d\d:\d\d SGT, by you/.test(note) && /themes stay as of the last GitHub check/.test(note), `refresh now: the note says what was done (${note.slice(0, 140)})`);
      const mt2 = await p.textContent('#trb-money');
      ok(/Utilities[\s\S]*\+1\.00%/.test(mt2) && /Technology[\s\S]*-1\.00%/.test(mt2), 'refresh now: the sector rows are recomputed from the fund quotes and the build reference');
      ok(/Lidar/.test(mt2) && /themes stay as of the last GitHub check/.test(mt2), 'refresh now: themes are kept as of the last GitHub check, and it says so');
      ok(/\(by you\)/.test(await p.textContent('#trb-hl')), 'refresh now: highlights say the last check was by you');
      ok(await p.$eval('#trb-refreshnow', (e) => !e.disabled), 'refresh now: the button is free again');
      ok((await p.$$eval('#trb-tools a', (a) => a.map((x) => x.href))).some((h) => h.includes('triggers-monitor.yml')), 'refresh now: the GitHub fallback link is still there');
      await ctx.close();
    }
    {
      const { ctx, p } = await mk(false);
      const mt = await p.textContent('#trb-money');
      ok(/No intraday money read yet: it starts with the first check after the open/.test(mt), 'money: absent file is loud and plain');
      ok((mt.match(/No intraday money read yet/g) || []).length === 1, 'money: the missing message appears once');
      ok(/Money today[\s\S]*no intraday read yet/.test(await p.textContent('#trb-hl')), 'highlights: the money line says there is no read yet');
      ok((await p.$$('.tile')).length > 0, 'money: the board still works without the file');
      await ctx.close();
    }
  }
  // PREMARKET (PM, 4 Dec night): the first sync of the day reads bid and ask; nothing is marked met
  {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
    await ctx.clock.setFixedTime(new Date('2026-12-04T13:20:00Z'));   // 08:20 New York, 21:20 Singapore
    await ctx.addInitScript(() => {
      localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); localStorage.removeItem('aqe.tr-tick');
      window.__calls = [];
      window.claude = { use: async (n) => n !== 'mcp' ? null : { callTool: async (srv, tool, input) => {
        window.__calls.push(srv + ':' + tool + ':' + input.symbol);
        const ts = Math.floor(Date.now() / 1000) - 300;
        return { payload: [{ symbol: input.symbol, bidPrice: 99.9, askPrice: 100.1, volume: 1000, timestamp: ts }] };
      } } };
    });
    const p = await ctx.newPage();
    const cur = mock(2, false);
    cur.phase = 'premarket'; cur.checked_at_iso = '2026-12-04T13:18:00.000Z';
    const at = '2026-12-04T13:15:00+00:00';
    const lvl = (tk) => book.triggers.filter((t) => t.ticker === tk && t.role === 'acts' && ['close_above', 'price_above'].includes(t.kind))[0];
    const a1 = lvl(r1.tk), ogT = book.triggers.find((t) => t.id === lane1.og.id);
    cur.premarket = { names: {
      [r1.tk]: { reliable: true, mid: +(a1.level * 1.007).toFixed(2), bid: 1, ask: 1, spread_pct: 0.1, volume: 4042, at_iso: at, last_close: +(a1.level * 0.99).toFixed(2), gap_pct: 1.7, levels: [{ id: a1.id, kind: a1.kind, level: a1.level, above: true, dist_pct: -0.7 }] },
      [lane1.tk]: { reliable: true, mid: +(ogT.level * 1.01).toFixed(2), at_iso: at, last_close: 50, gap_pct: 3.0, levels: [{ id: ogT.id, kind: 'open_gap', level: ogT.level, would_skip: true }] },
      [r2.tk]: { reliable: false, reason: 'no reliable premarket price: no bid or ask', last_close: 10, levels: [], last_trade: { price: 10.2, at_iso: '2026-12-04T13:12:00+00:00' } } },
      summary: {} };
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
    await p.route('**/money_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'OK', premarket: true, phase: 'premarket', headline: 'Money is going into Utilities in the premarket.', checked_at: 'Fri 04 Dec 21:15 SGT', checked_at_iso: at,
      groups: [{ kind: 'sector', name: 'Utilities', symbol: 'XLU', members: [], priced: 1, of: 1, vs_open_pct: null, vs_prev_close_pct: 0.9, vs_week_pct: 2.0, build_rank: 1, build_side: 'strong', live_rank: 1, rank_move: 0 }], into: ['Utilities'], out_of: [], changes: [] }) }));
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForSelector('.tile', { timeout: 8000 });
    await p.waitForTimeout(1500);
    const tile = async (tk) => p.textContent(`.tile[data-tk="${tk}"]`).catch(() => '');
    const foot = async (tk) => p.$eval(`.tw:has(.tile[data-tk="${tk}"])`, (e) => e.textContent).catch(() => '');
    const t1 = await foot(r1.tk);
    ok(/premarket 4 Dec \d\d:\d\d SGT: [\d,.]+ \(\+1\.7% vs close\), above [\d,.]+, the open and close decide/.test(t1), `premarket: the tile says what the premarket mid is and that the open and close decide (${t1.slice(-120)})`);
    ok((await p.$$('.tw .tl-pm')).length >= 2, 'premarket: the line is muted (its own class)');
    ok(!(await p.$(`.tier-go .tile[data-tk="${lane1.tk}"], .tier-ready .tile[data-tk="${lane1.tk}"]`)), 'premarket: an open-rebound name over its skip line is no tile (no buy level); it is listed under "Over a skip line"');
    ok(/no reliable premarket price/.test(await foot(r2.tk)) && /last premarket trade 10\.20 at 4 Dec \d\d:\d\d SGT \(shown only, never used for the skip test\)/.test(await foot(r2.tk)), 'premarket: an unreliable quote says so, and a fresh last trade is shown labelled');
    const strip = await p.textContent('#trb-strip');
    ok(/Premarket 4 Dec \d\d:\d\d SGT: indicative only/.test(strip) && !/market (is )?closed/i.test(strip) && !/market (is )?closed/i.test(await p.textContent('#trb-hl')), `premarket: the strip (${strip.slice(0, 200)} / ${(await p.textContent('#trb-hl')).slice(0, 300)}) says Premarket, indicative only, and never reads as market closed`);
    const hl = await p.textContent('#trb-hl');
    ok(/Premarket\s*indicative only[^]*biggest gaps/.test(hl) && /Over a skip line:/.test(hl) && hl.indexOf('Premarket') < hl.indexOf('Market '), `premarket: the Highlights card has a Premarket line before the Market line (${hl.slice(0, 200)})`);
    ok(new RegExp(lane1.tk).test(hl.slice(hl.indexOf('Over a skip line'))) && new RegExp(r1.tk).test(hl.slice(hl.indexOf('Indicated above'))), 'premarket: skip-line names and names indicated above a buy level are listed');
    const mt = await p.textContent('#trb-money');
    ok(/Premarket \(vs last close\)/.test(mt) && !/Since the open/.test(mt) && /Premarket numbers are the bid and ask mid/.test(mt), 'premarket: the money card says Premarket (vs last close) instead of Since the open');
    ok(/read in the premarket/.test(await p.textContent('#tr-more')), 'premarket: the price check line says it was read in the premarket');
    const goBefore = (await p.$$('.tier-go .tile')).length;
    await p.click('#trb-refreshnow');
    await p.waitForFunction(() => /Refreshed \d+ of \d+ premarket prices/.test(document.getElementById('trb-rnote').textContent), null, { timeout: 20000 });
    const calls = await p.evaluate(() => window.__calls), names = await p.evaluate(() => AQE_TR.watchedNames());
    ok(calls.length === names + 15 && calls.every((c) => /^FMP:aftermarket-quote:[^,]+$/.test(c)) && !calls.some((c) => c.startsWith('FMP:quote:')), `premarket: Refresh now reads the aftermarket quote, one symbol per call (${calls.length} = ${names}+15)`);
    ok((await p.$$('.tier-go .tile')).length === goBefore, 'premarket: Refresh now never turns a name GO');
    ok(/by you \(bid and ask mid; nothing is marked met before the open\)/.test(await p.textContent('#trb-rnote')), 'premarket: the note says nothing is marked met');
    ok(/premarket 4 Dec \d\d:\d\d SGT: 100\.00/.test(await foot(r1.tk)) || /premarket 4 Dec \d\d:\d\d SGT: 100/.test(await foot(r1.tk)), `premarket: the refreshed name shows the new mid (${(await foot(r1.tk)).slice(-100)})`);
    ok(/Premarket \(vs last close\)/.test(await p.textContent('#trb-money')), 'premarket: the money card stays in premarket mode after Refresh now');
    // parity with the monitor's premarket_price (test_premarket.py uses the same cases)
    const nowMs = Date.parse('2026-12-04T13:20:00Z'), ts = Math.floor(Date.parse('2026-12-04T13:10:00Z') / 1000), old = Math.floor(Date.parse('2026-12-03T23:00:00Z') / 1000);
    const cases = await p.evaluate(({ nowMs, ts, old }) => [
      AQE_TR.pmPrice({ bidPrice: 259.67, askPrice: 260.8, volume: 4042, timestamp: ts }, nowMs), AQE_TR.pmPrice({ bidPrice: 0, askPrice: 260.8, timestamp: ts }, nowMs), AQE_TR.pmPrice({ askPrice: 260.8, timestamp: ts }, nowMs),
      AQE_TR.pmPrice({ bidPrice: 100, askPrice: 103, timestamp: ts }, nowMs), AQE_TR.pmPrice({ bidPrice: 100, askPrice: 102, timestamp: ts }, nowMs), AQE_TR.pmPrice({ bidPrice: 100, askPrice: 100.5, timestamp: old }, nowMs),
      AQE_TR.pmPrice({ bidPrice: 100, askPrice: 100.5, timestamp: ts * 1000 }, nowMs), AQE_TR.pmPrice(null, nowMs)], { nowMs, ts, old });
    ok(cases[0].reliable && cases[0].mid === 260.24 && cases[0].volume === 4042, 'premarket parity: the mid of 259.67 / 260.80 is 260.24');
    ok(!cases[1].reliable && !cases[2].reliable && /no bid or ask/.test(cases[2].reason), 'premarket parity: no bid or ask is not used');
    ok(!cases[3].reliable && /3\.0% apart/.test(cases[3].reason) && cases[4].reliable, 'premarket parity: a spread over 2% is not used, 2% is the limit');
    ok(!cases[5].reliable && /before today's premarket/.test(cases[5].reason) && cases[6].reliable && !cases[7].reliable, "premarket parity: yesterday's after-hours quote is not used; milliseconds are accepted");
    await ctx.close();
  }
  // FILTERS on Monitor (PM, 4 Dec): read-only viewing filters with counts, remembered
  {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
    await ctx.addInitScript(() => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'all', monitoring: true })); localStorage.removeItem('aqe.tr-view'); localStorage.removeItem('aqe.tr-tick'); sessionStorage.setItem('seeded', '1'); } });
    const p = await ctx.newPage();
    const cur = mock(5, false);
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForSelector('.tile', { timeout: 8000 });
    await p.waitForTimeout(900);
    const cnt = async (k) => +(await p.textContent(`.trv[data-trv="${k}"] b`));
    const tilesOf = async () => p.$$eval('.tile', (e) => e.map((x) => x.dataset.tk));
    const total = (await tilesOf()).length;
    ok(total === 2 + RDY_ALL, `filters: with none on, the board shows the three tiers (${total} tiles)`);
    ok((await cnt('status:go')) === 1 && (await cnt('status:ready')) === RDY_ALL && (await cnt('status:broken')) === 1 && (await cnt('status:waiting')) >= 1, 'filters: every status chip carries its count');
    ok((await p.$$('.trv')).length >= 14 && !!(await p.$('#trv-q')), 'filters: status, source, committee, strong group, ticked, changed today and a search box are all there');
    // status: one tier only
    await p.click('.trv[data-trv="status:go"]');
    await p.waitForTimeout(300);
    ok((await tilesOf()).length === 1 && (await p.$$('.tier-ready')).length === 0, 'filters: the GO chip shows only the GO tier');
    ok(/filtered: a view only/.test(await p.textContent('.tbd-head')), 'filters: the board says it is a view only');
    await p.click('.trv[data-trv="status:go"]');
    // waiting shows its own tier
    await p.click('.trv[data-trv="status:waiting"]');
    await p.waitForTimeout(300);
    ok((await p.$$('.tier-waiting .tile')).length === (await cnt('status:waiting')) && (await p.$$('.tier-go')).length === 0, 'filters: the Waiting chip shows the waiting names');
    await p.click('.trv[data-trv="status:waiting"]');
    // committee verdict
    if (adv) {
      await p.click('.trv[data-trv="verdict:ADVANCE"]');
      await p.waitForTimeout(300);
      const shown = await tilesOf();
      ok(shown.length >= 1 && shown.includes(adv.tk) && shown.length === (await cnt('verdict:ADVANCE')) , `filters: ADVANCE shows the committee's ADVANCE names (${shown.join(', ')})`);
      await p.click('.trv[data-trv="verdict:ADVANCE"]');
    }
    // source
    await p.click('.trv[data-trv="source:Entry Scanner"]');
    await p.waitForTimeout(300);
    const es = await tilesOf();
    ok(es.length === (await cnt('source:Entry Scanner')) && es.length > 0 && es.length <= total, `filters: the Entry Scanner source chip filters by source (${es.length})`);
    await p.click('.trv[data-trv="source:Entry Scanner"]');
    // strong group (the book's own flag when the Entry Scanner list is not published)
    await p.click('.trv[data-trv="toggle:strong"]');
    await p.waitForTimeout(300);
    ok((await tilesOf()).length <= total, 'filters: strong group only narrows the board');
    await p.click('.trv[data-trv="toggle:strong"]');
    // changed today: the GO name has a change in the mock
    ok((await cnt('toggle:changed')) === 1, 'filters: Changed today counts the names that changed today');
    await p.click('.trv[data-trv="toggle:changed"]');
    await p.waitForTimeout(300);
    ok(JSON.stringify(await tilesOf()) === JSON.stringify([go.tk]), 'filters: Changed today shows only the name that changed');
    await p.click('.trv[data-trv="toggle:changed"]');
    // ticked only
    await p.check(`.tw:has(.tile[data-tk="${r2.tk}"]) input[data-trtick]`);
    await p.click('.trv[data-trv="toggle:ticked"]');
    await p.waitForTimeout(300);
    ok(JSON.stringify(await tilesOf()) === JSON.stringify([r2.tk]), 'filters: Ticked only shows only the ticked name');
    await p.click('.trv[data-trv="toggle:ticked"]');
    // search
    await p.fill('#trv-q', go.tk.slice(0, 3).toLowerCase());
    await p.waitForTimeout(300);
    const sr = await tilesOf();
    ok(sr.includes(go.tk) && sr.every((x) => (x + ' ' + (book.stocks.find((s) => s.ticker === x) || {}).name).toLowerCase().includes(go.tk.slice(0, 3).toLowerCase())), `filters: the search box finds by ticker or name (${sr.join(', ')})`);
    // remembered across a reload; the groups combine as AND
    await p.click('.trv[data-trv="status:ready"]');
    await p.waitForTimeout(300);
    await p.reload();
    await p.waitForSelector('#trv-chips .trv', { timeout: 8000 });   // (the saved filters may leave no tile at all)
    await p.waitForTimeout(900);
    ok((await p.$eval('#trv-q', (e) => e.value)) === go.tk.slice(0, 3).toLowerCase() && (await p.$eval('.trv[data-trv="status:ready"]', (e) => e.classList.contains('on'))), 'filters: the choice is remembered after a reload');
    await p.click('.trv-clear');
    await p.waitForTimeout(300);
    ok((await tilesOf()).length === total && (await p.$eval('#trv-q', (e) => e.value)) === '', 'filters: Clear the filters puts everything back');
    ok((await p.$$('.drw.on')).length === 0, 'filters: they only change the view');
    await ctx.close();
  }
  // an empty shortlist says so in words instead of showing empty tiers
  {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
    await ctx.addInitScript(() => { localStorage.setItem('aqe.tr-ctl', JSON.stringify({ mode: 'shortlist' })); localStorage.removeItem('aqe.shortlist'); });
    const p = await ctx.newPage();
    const cur = mock(5, false);
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cur) }));
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForSelector('#trb-board', { timeout: 8000 });
    await p.waitForTimeout(900);
    const t = (await p.textContent('#trb-board')).replace(/\s+/g, ' ');
    ok(/No stock is being watched/.test(t) && /shortlist is empty/.test(t) && (await p.$$('.tile')).length === 0, `empty shortlist: says so in words (${t.slice(0, 90)})`);
    await ctx.close();
  }
  await b.close();
  ok(errs.length === 0, `no page errors ${errs.join(' | ')}`);
  process.exit(bad ? 1 : 0);
})();
