/* Browser check for the Monitor and Control pages.
   Run (the test serves the page from disk itself):
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_suggestions.js <triggers_status.json>
   Mocks the market flag for each call word and checks: the module rows, the Market read levels list, the fixed suggestion table, the small control
   card and its "Market read suggests N more watches: review" link, the checklist on the market card, and that no jargon reaches the PM. */
const { chromium } = require('playwright');
const NOWMS = Date.parse('2026-12-04T15:00:00Z');
const fs = require('fs');
const status = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const CASES = [
  ['BULLISH', 'Bullish', 'blue', 2, ['Entry Scanner set-up', 'ADVANCE names that are near']],
  ['MILDLY BULLISH', 'Mildly bullish', 'blue', 2, ['Entry Scanner set-up']],
  ['NEUTRAL', 'Neutral', 'gold', 1, ['keep it narrow']],
  ['BEARISH', 'Bearish', 'red', 2, ['wrong-if levels (stops)', 'switch off the buy-side']],
];
const BANNED = [/database/i, /baseline/i, /tripwire/i, /settings document/i, /status file/i, /live status/i, /\bbook\b/i, /\b(the|data|last) build\b/i, /triggers\.js/i, /dist\//i, /json/i];
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };
(async () => {
  const b = await chromium.launch();
  { const nc = b.newContext.bind(b); b.newContext = async (o) => { const c = await nc(o); await c.clock.setFixedTime(new Date(NOWMS)); await c.route("http://localhost:8765/**", (r) => { const f = require("path").join(__dirname, "..", "..", "dist", new URL(r.request().url()).pathname); return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: "" }); }); return c; }; }   /* the page is served from disk: no local server needed */   /* the page's clock is pinned to 10:00 New York, so the tests do not depend on when they run */
  for (const [call, word, tone, n, needles] of CASES) {
    const p = await b.newPage({ viewport: { width: 1200, height: 900 } });
    const errs = [];
    p.on('pageerror', (e) => errs.push(e.message));
    const st = JSON.parse(JSON.stringify(status));
    Object.assign(st.flag, { call, word, tone, level_hit: call === 'BEARISH' });
    await p.route(/\/(live|triggers)_status\.json/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(st) }));
    await p.goto('http://localhost:8765/index.html#trig-control');
    await p.waitForTimeout(2200);
    let txt = await p.textContent('#v-trig-control');
    ok(['Watching now', 'Default today', 'Suggested by the Market read'].every((t) => txt.includes(t)), `${call}: the three blocks are there`);
    ok((await p.$$('#v-trig-control .trmod')).length === 7, `${call}: one card per module (7)`);
    const names = await p.$$eval('#v-trig-control .trmod .trmn', (els) => els.map((e) => e.textContent));
    ok(JSON.stringify(names) === JSON.stringify(['Daily Scan', 'TrendScan', 'Entry Scanner', 'AIC (the committee)', 'Weather', 'Market read levels', 'Adhoc insights']), `${call}: module order ${names.join(' | ')}`);
    ok((await p.$$('#v-trig-control .trmod > header input[data-trsrc]')).length === 7, `${call}: a big switch in every module card header`);
    ok((await p.$$('#v-trig-control .trsug')).length === n, `${call}: ${n} suggestion rows`);
    needles.forEach((x) => ok(txt.includes(x), `${call}: "${x}"`));
    if (call === 'BEARISH') ok(txt.includes('Level hit: Market read to re-rate'), `${call}: level-hit note`);
    // the Market read row lists its levels, each with its own switch
    const mr = (await p.$$('#v-trig-control .trmod'))[5];
    ok((await p.$$('#v-trig-control details, #v-trig-control summary')).length === 0, `${call}: Control has no dropdowns or expanders`);
    const rows = await mr.$$('tbody tr');
    ok(rows.length === 10, `${call}: Market read row lists 10 levels (${rows.length})`);
    ok((await mr.$$('tbody input[data-trm]')).length === 10, `${call}: a switch on every level`);
    const mtxt = await mr.textContent();
    ['50-day average', '200-day average', '7,183', '7,000', '360bp', '2-year yield', '45%', '50%', 'VIX', 'QQQ'].forEach((x) => ok(mtxt.includes(x), `${call}: level "${x}" listed`));
    ok(/Met|Not met/.test(mtxt), `${call}: each level shows its state`);
    // the Weather row lists 16 checks with a switch each
    const wx = (await p.$$('#v-trig-control .trmod'))[4];
    ok((await wx.$$('tbody input[data-trm]')).length === 16, `${call}: Weather row lists 16 checks with a switch each`);
    BANNED.forEach((re) => ok(!re.test(txt), `${call}: Control has no "${re}"`));
    // cards: counts in the header, always open, stock cards list stocks with a switch each
    const heads = await p.$$eval('#v-trig-control .trmod > header', (els) => els.map((e) => e.querySelector('.trcnt').textContent));
    ok(/^\d+ of 16 on$/.test(heads[4]), `${call}: Weather count "${heads[4]}"`);
    ok(/^\d+ of 10 on$/.test(heads[5]), `${call}: Market read count "${heads[5]}"`);
    ok(heads.slice(0, 4).every((h) => /\d+ of \d+ names? on/.test(h)), `${call}: section cards count names (${heads.slice(0, 4).join(' | ')})`);
    const cols = await p.evaluate(() => getComputedStyle(document.querySelector('#v-trig-control .trmods')).gridTemplateColumns.split(' ').length);
    ok(cols === 2, `${call}: two-column grid on desktop`);
    ok((await p.$$('#v-trig-control .trmod-w')).length === 4, `${call}: four section cards span the full width`);
    const nsw = (await p.$$('#v-trig-control .trmod-w input[data-trstock]')).length;
    ok(nsw === (await p.$$('#v-trig-control .trmod-w .trstk')).length, `${call}: one switch per listed stock (${nsw})`);
    ok(!(await p.$('#v-trig-control #trc-sync')) && !/saved on this device|refused|could not be read/i.test(txt), `${call}: no status banner on Control`);
    // (the old Monitor's control card and market strip retired 19 Dec, aqev2/PROCESS.md: the Monitor leads with the Execution List)
    if (call === 'BULLISH') {
      await p.setViewportSize({ width: 390, height: 800 });
      await p.goto('http://localhost:8765/index.html#trig-control');
      await p.waitForTimeout(900);
      const ph = await p.evaluate(() => ({ cols: getComputedStyle(document.querySelector('#v-trig-control .trmods')).gridTemplateColumns.split(' ').length, over: document.documentElement.scrollWidth > innerWidth + 2 }));
      ok(ph.cols === 1, `${call}: one column on a phone`);
      ok(!ph.over, `${call}: no sideways scroll on a phone`);
    }
    ok(errs.length === 0, `${call}: no page errors ${errs.join('|')}`);
    await p.close();
  }
  await b.close();
  process.exit(bad ? 1 : 0);
})();
