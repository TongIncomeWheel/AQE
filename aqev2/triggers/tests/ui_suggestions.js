/* Browser check for the Control page.
   Run (with `python3 -m http.server 8765` serving aqev2/dist):
     NODE_PATH=$(npm root -g) node aqev2/triggers/tests/ui_suggestions.js <triggers_status.json>
   Mocks the market flag for each call word and checks the fixed suggestion table, the small control card and the three blocks. */
const { chromium } = require('playwright');
const fs = require('fs');
const status = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const CASES = [
  ['BULLISH', 'Bullish', 'blue', 2, ['Entry Scanner set-up', 'ADVANCE names that are near']],
  ['MILDLY BULLISH', 'Mildly bullish', 'blue', 2, ['Entry Scanner set-up']],
  ['NEUTRAL', 'Neutral', 'gold', 1, ['keep it narrow']],
  ['BEARISH', 'Bearish', 'red', 2, ['wrong-if levels (stops)', 'switch off the buy-side']],
];
let bad = 0;
const ok = (c, m) => { if (!c) { bad++; console.log('FAIL', m); } else console.log('ok  ', m); };
(async () => {
  const b = await chromium.launch();
  for (const [call, word, tone, n, needles] of CASES) {
    const p = await b.newPage({ viewport: { width: 1200, height: 900 } });
    const errs = [];
    p.on('pageerror', (e) => errs.push(e.message));
    const st = JSON.parse(JSON.stringify(status));
    Object.assign(st.flag, { call, word, tone, level_hit: call === 'BEARISH' });
    await p.route('**/triggers_status.json*', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(st) }));
    await p.goto('http://localhost:8765/index.html#trig-control');
    await p.waitForTimeout(2200);
    const txt = await p.textContent('#v-trig-control');
    ok(['Watching now', 'Default today', 'Suggested by the Market read'].every((t) => txt.includes(t)), `${call}: the three blocks are there`);
    ok((await p.$$('#v-trig-control .trsug')).length === n, `${call}: ${n} suggestion rows`);
    needles.forEach((x) => ok(txt.includes(x), `${call}: "${x}"`));
    if (call === 'BEARISH') ok(txt.includes('Level hit: Market read to re-rate'), `${call}: level-hit note`);
    await p.goto('http://localhost:8765/index.html#triggers');
    await p.waitForTimeout(1500);
    const mini = await p.textContent('.trmini');
    ok(/Monitoring (ON|OFF)/.test(mini) && /of 7 sources on/.test(mini) && mini.includes('More control'), `${call}: small control card`);
    ok(mini.includes('Suggestion pending'), `${call}: Suggestion pending chip`);
    await p.goto('http://localhost:8765/index.html#trig-control');
    await p.waitForTimeout(800);
    const before = await p.textContent('#v-trig-control p b');
    const add = await p.$('[data-trsug]');
    if (add) {
      await add.click();
      await p.waitForTimeout(800);
      const after = await p.textContent('#v-trig-control p b');
      ok(before !== after || call === 'BEARISH' || call === 'NEUTRAL', `${call}: Add pressed (${before.slice(0, 70)} -> ${after.slice(0, 70)})`);
    }
    ok(errs.length === 0, `${call}: no page errors ${errs.join('|')}`);
    await p.close();
  }
  await b.close();
  process.exit(bad ? 1 : 0);
})();
