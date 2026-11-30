"""AQEv2 REFERENCE SCAN  (research reference, not production code)

What it does: for one scan date, sorts every stock into an AQEv2 set-up grade (or none), removes the weak names,
shows each stock once at its highest rank, and attaches the backtested odds for that rank.

Inputs
  panel      daily bars: ticker, date, open, high, low, close, volume
  universe   the AQE universe (one ticker per line, or a parquet with a ticker column)
  profile    ticker -> industry
  extract    AQE fields per ticker and date: rs_spy_score_v2, accum_score_v2, fip_quality_v2
  odds       AQEv2_odds.csv (the frozen odds table, 'shown at this rank' rows)
  repo       path to the AQE repo (read-only) for two readings: bullish divergence count and 30-week average slope

Usage
  python AQEv2_reference_scan.py scan     <panel> <profile> <universe> <extract> <odds_csv> <repo> <YYYY-MM-DD> <out_csv>
  python AQEv2_reference_scan.py validate <panel> <profile> <universe> <labels_parquet>

All thresholds below are FROZEN. Do not tune them.
"""
import sys
import numpy as np
import pandas as pd

# ---------------------------------------------------------------- frozen thresholds
MIN_PRICE = 5.0
ATR_PCT_FLOOR, ATR_PCT_CAP = 1.5, 15.0     # eligible: ATR(14) between 1.5% and 15% of price
MOVER_ATR_PCT = 4.0                         # Step 2: keep stocks whose ATR(14) is at least 4% of price
RETRACE_PULLBACK_ATR = 2.0                  # at least 2 ATR below the 20-day high
RETRACE_LEADER_12M = 1.00                   # up more than 100% in 12 months (252 sessions)
RETRACE_VOL_DRY = 0.80                      # 20-day average volume under 80% of the 100-day average
RETRACE_OVERSOLD_RSI = 40.0
MH_12M = 0.50                               # up more than 50% in 12 months
MH_NEAR_HIGH = 0.10                         # within 10% of the 52-week high
MH_INDUSTRY_RANK = 0.80                     # industry in the top fifth by 6-month return
MH_SHAKEOUT_DAY = -0.03                     # a down day of 3% or more
MF_ATR_PCT, MF_CMF, MF_MFI = 7.0, 0.10, 60.0
FLUSH_ATR_PCT, FLUSH_RSI = 7.0, 30.0
FLUSH_READY_ADX, FLUSH_READY_DAY = 35.0, -0.03
COIL_ATR100_PCT, COIL_ATR_RATIO, COIL_VOL_RATIO, COIL_NEAR_HIGH = 4.0, 0.85, 0.90, 0.15
TOP_FIFTH, BOTTOM_FIFTH = 0.80, 0.20        # day rank among stocks passing Step 2
STEEP_30WK_SLOPE = 9.0                      # 30-week average up 9% or more over 4 weeks
DIVERGENCE_MIN = 2                          # bullish divergence on 2 or more of the 5 oscillators

LADDER = [  # (rank, set-up shown on the scan, list)
    (1, 'Flush, with bullish divergence', 'MAIN'), (2, 'Flush Ready', 'MAIN'),
    (3, 'Retrace Ready, with divergence or accumulation', 'MAIN'), (4, 'Retrace Ready oversold', 'MAIN'),
    (5, 'Momentum high Money flow', 'MAIN'), (6, 'Flush Building', 'MAIN'), (7, 'Retrace Ready', 'MAIN'),
    (8, 'Momentum high Ready', 'WATCH'), (9, 'Coil', 'WATCH'), (10, 'Retrace Building', 'WATCH'),
    (11, 'Momentum high Building', 'WATCH'), (12, 'Momentum high Watch', 'WATCH')]


def indicators(p, profile):
    """Every indicator the rules use, from raw daily bars. One row per ticker and date."""
    p = p.sort_values(['ticker', 'date']).reset_index(drop=True)
    tk = p['ticker']
    g = p.groupby('ticker', sort=False)
    c, h, l, v = p['close'], p['high'], p['low'], p['volume']

    def roll(s, w, f='mean', mp=None):
        return s.groupby(tk, sort=False).transform(lambda x: getattr(x.rolling(w, min_periods=mp or w), f)())

    def wilder(x, n=14):
        return pd.Series(np.asarray(x, float), index=p.index).groupby(tk, sort=False).transform(
            lambda s: s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean())

    pc = g['close'].shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)      # true range
    p['atr'] = roll(tr, 14, 'mean', 7)                                               # ATR(14): SIMPLE average, not Wilder
    p['atr_pct'] = p['atr'] / c * 100
    p['atr100'] = roll(tr, 100, 'mean', 60)
    p['eligible'] = (c >= MIN_PRICE) & p['atr_pct'].between(ATR_PCT_FLOOR, ATR_PCT_CAP)
    for k in (20, 50, 100, 200):
        p[f'sma{k}'] = roll(c, k)
    p['vol20'], p['vol100'] = roll(v, 20), roll(v, 100)
    p['hi20'] = roll(h, 20, 'max')
    p['hi252'] = roll(h, 252, 'max', 200)
    p['ret252'] = c / g['close'].shift(252) - 1
    p['ret126'] = c / g['close'].shift(126) - 1
    p['ret1'] = c / pc - 1
    dlt = g['close'].diff()                                                          # RSI(14), Wilder
    au, ad = wilder(dlt.clip(lower=0)), wilder((-dlt).clip(lower=0))
    p['rsi'] = 100 - 100 / (1 + au / ad.replace(0, np.nan))
    upm, dnm = g['high'].diff(), -g['low'].diff()                                    # ADX(14), Wilder
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    ndm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    atrw = wilder(tr)
    pdi, ndi = 100 * wilder(pdm) / atrw, 100 * wilder(ndm) / atrw
    p['adx'] = wilder(100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan))
    rng = (h - l).replace(0, np.nan)                                                 # Chaikin money flow (20)
    p['cmf'] = roll(((2 * c - h - l) / rng).fillna(0) * v, 20, 'sum') / roll(v, 20, 'sum')
    tp = (h + l + c) / 3                                                             # Money flow index (14)
    mf = tp * v
    dtp = tp - tp.groupby(tk, sort=False).shift(1)
    p['mfi'] = 100 - 100 / (1 + roll(mf * (dtp > 0), 14, 'sum') / roll(mf * (dtp < 0), 14, 'sum').replace(0, np.nan))
    p['pullback_atr'] = (p['hi20'] - c) / p['atr']
    ind = p[['ticker']].merge(profile[['ticker', 'industry']], on='ticker', how='left')['industry'].fillna('NA').to_numpy()
    p['industry'] = ind
    # industry rank: average 6-month return of the ELIGIBLE stocks in the industry, ranked across all stocks that day
    gi = pd.Series(np.where(p['eligible'], p['ret126'], np.nan)).groupby([p['date'].to_numpy(), ind]).transform('mean')
    p['industry_rank'] = gi.groupby(p['date'].to_numpy()).rank(pct=True).to_numpy()
    return p


def setups(p):
    """The four set-up types and their grades. Returns boolean columns."""
    c = p['close']
    el = p['eligible']
    mover = el & (p['atr_pct'] >= MOVER_ATR_PCT)
    r0 = mover & (p['sma50'] > p['sma100']) & (p['sma100'] > p['sma200']) & (c > p['sma200']) \
        & (p['pullback_atr'] >= RETRACE_PULLBACK_ATR) & (c < p['sma20'])
    r1 = r0 & (p['ret252'] > RETRACE_LEADER_12M)
    r2 = r1 & (p['vol20'] < RETRACE_VOL_DRY * p['vol100'])
    r3 = r2 & (p['rsi'] < RETRACE_OVERSOLD_RSI)
    m0 = mover & (p['ret252'] > MH_12M) & (c >= (1 - MH_NEAR_HIGH) * p['hi252']) & (c > p['sma50']) & (c > p['sma200'])
    m1 = m0 & (p['industry_rank'] >= MH_INDUSTRY_RANK)
    m2 = m1 & (p['ret1'] <= MH_SHAKEOUT_DAY)
    m3 = m0 & (p['atr_pct'] > MF_ATR_PCT) & (p['cmf'] > MF_CMF) & (p['mfi'] > MF_MFI)
    c0 = el & (p['atr100'] / c * 100 >= COIL_ATR100_PCT) & (p['atr'] < COIL_ATR_RATIO * p['atr100']) \
        & (p['vol20'] < COIL_VOL_RATIO * p['vol100']) & (c > p['sma50']) & (c >= (1 - COIL_NEAR_HIGH) * p['hi252'])
    f1 = el & (p['atr_pct'] > FLUSH_ATR_PCT) & (p['rsi'] < FLUSH_RSI)
    f2 = f1 & (p['adx'] > FLUSH_READY_ADX) & (p['ret1'] <= FLUSH_READY_DAY)
    out = pd.DataFrame({'mover': mover, 'R0': r0, 'R1': r1, 'R2': r2, 'R3': r3, 'M0': m0, 'M1': m1, 'M2': m2, 'M3': m3,
                        'C0': c0, 'F1': f1, 'F2': f2}).fillna(False).astype(bool)
    return out


def day_ranks(day, extract_day):
    """Percentile rank of three AQE fields among the stocks passing Step 2 on that day."""
    x = day[['ticker', 'mover']].merge(extract_day, on='ticker', how='left')
    out = pd.DataFrame({'ticker': x['ticker'].to_numpy()})
    for f in ('rs_spy_score_v2', 'accum_score_v2', 'fip_quality_v2'):
        out[f + '_rank'] = pd.Series(np.where(x['mover'], pd.to_numeric(x[f], errors='coerce'), np.nan)).rank(pct=True).to_numpy()
    return out


def assign(row):
    """row: one stock on the scan day with set-up flags, day ranks and the two readings. Returns (rank, removed_reason)."""
    weak = row['rs_spy_score_v2_rank'] <= BOTTOM_FIFTH
    acc_lo = row['accum_score_v2_rank'] <= BOTTOM_FIFTH
    acc_hi = row['accum_score_v2_rank'] >= TOP_FIFTH
    choppy_steep = (row['fip_quality_v2_rank'] <= BOTTOM_FIFTH) and (row['slope_30wk'] >= STEEP_30WK_SLOPE)
    div = row['bull_div_count'] >= DIVERGENCE_MIN
    mh_ok = not (acc_lo or choppy_steep)
    fl_ok = not weak
    if row['F1'] and fl_ok and div: return 1, ''
    if row['F2'] and fl_ok: return 2, ''
    if row['R2'] and (div or acc_hi): return 3, ''
    if row['R3']: return 4, ''
    if row['M3'] and mh_ok: return 5, ''
    if row['F1'] and fl_ok: return 6, ''
    if row['R2']: return 7, ''
    if row['M2'] and mh_ok: return 8, ''
    if row['C0']: return 9, ''
    if row['R1']: return 10, ''
    if row['M1'] and mh_ok: return 11, ''
    if row['M0'] and mh_ok: return 12, ''
    if row['F1'] and weak: return 0, 'Flush removed: weak against SPY'
    if row['M0'] and acc_lo: return 0, 'Momentum high removed: being sold into'
    if row['M0'] and choppy_steep: return 0, 'Momentum high removed: choppy and overextended'
    return 0, ''


def read_universe(path):
    """The AQE universe: a text file with one ticker per line, or a parquet with a ticker column."""
    if path.endswith('.txt'):
        return {t.strip() for t in open(path) if t.strip()}
    return set(pd.read_parquet(path, columns=['ticker'])['ticker'].astype(str).unique())


def load(panel_path, profile_path, universe_path):
    ex_tk = read_universe(universe_path)
    p = pd.read_parquet(panel_path)
    p['date'] = pd.to_datetime(p['date']).astype('datetime64[ns]')
    p['ticker'] = p['ticker'].astype(str)
    p = p[p['ticker'].isin(set(ex_tk))]
    prof = pd.read_parquet(profile_path, columns=['ticker', 'industry'])
    prof['ticker'] = prof['ticker'].astype(str)
    p = indicators(p, prof)
    return pd.concat([p, setups(p)], axis=1)


def readings(repo, bars, tickers, day):
    """Two readings from the AQE repo's own functions, on bars up to and including the scan day."""
    sys.path.insert(0, repo)
    from src.engines import divergence
    from src.stages import classify as SC
    out = []
    for t in tickers:
        df = bars[(bars['ticker'] == t) & (bars['date'] <= day)].sort_values('date').reset_index(drop=True)
        rec = {'ticker': t, 'bull_div_count': np.nan, 'slope_30wk': np.nan}
        try:
            rec['bull_div_count'] = divergence.compute_divergence(df.iloc[-400:]).get('div_bull_count', np.nan)
        except Exception as e:
            rec['reading_error'] = str(e)[:60]
        try:
            w = df.set_index('date').resample('W-FRI').agg({'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
            w = w[w.index <= day]                                           # completed weeks only
            ss = SC.stage_series(w['close'], w['high'], w['low'])
            rec['slope_30wk'] = float(ss['slope_pct'].iloc[-1])
        except Exception as e:
            rec['reading_error'] = str(e)[:60]
        out.append(rec)
    return pd.DataFrame(out)


def scan(panel_path, profile_path, universe_path, extract_path, odds_path, repo, day, out_path):
    day = pd.Timestamp(day)
    p = load(panel_path, profile_path, universe_path)
    d = p[p['date'] == day].reset_index(drop=True)
    if not len(d):
        raise SystemExit(f'NO PANEL ROWS FOR {day.date()} - scan not produced')
    ex = pd.read_parquet(extract_path, columns=['ticker', 'date', 'rs_spy_score_v2', 'accum_score_v2', 'fip_quality_v2'])
    ex['ticker'] = ex['ticker'].astype(str)
    ex = ex[pd.to_datetime(ex['date']) == day].drop(columns='date')
    if len(ex) < 0.8 * d['mover'].sum():
        print(f'WARNING: AQE fields found for only {len(ex)} stocks on {day.date()} - ranks may be unreliable')
    d = d.merge(day_ranks(d, ex), on='ticker', how='left')
    cand = d[d[['R1', 'M0', 'C0', 'F1']].any(axis=1)].copy()
    cand = cand.merge(readings(repo, p[['ticker', 'date', 'open', 'high', 'low', 'close', 'volume']], cand['ticker'].tolist(), day), on='ticker', how='left')
    res = cand.apply(lambda r: assign(r), axis=1)
    cand['rank'] = [x[0] for x in res]
    cand['removed'] = [x[1] for x in res]
    odds = pd.read_csv(odds_path)
    odds = odds[odds['basis'].str.startswith('shown')].set_index('rank')
    lad = {r: (nm, lst) for r, nm, lst in LADDER}
    keep = cand[cand['rank'] > 0].copy()
    keep['setup'] = keep['rank'].map(lambda r: lad[r][0])
    keep['list'] = keep['rank'].map(lambda r: lad[r][1])
    for col, src in (('chance_15pct_rise', 'rise15'), ('chance_10pct_drop', 'drop10'), ('typical_best_rise_pct', 'typical_best_rise'), ('typical_worst_dip_pct', 'typical_worst_dip')):
        keep[col] = keep['rank'].map(odds[src])
    keep['from_52wk_high_pct'] = (keep['close'] / keep['hi252'] - 1) * 100
    keep['gain_12m_pct'] = keep['ret252'] * 100
    cols = ['rank', 'list', 'setup', 'ticker', 'industry', 'close', 'chance_15pct_rise', 'chance_10pct_drop', 'typical_best_rise_pct', 'typical_worst_dip_pct',
            'atr_pct', 'rsi', 'gain_12m_pct', 'from_52wk_high_pct', 'pullback_atr', 'bull_div_count']
    keep = keep.sort_values(['rank', 'atr_pct'], ascending=[True, False])[cols].round(1)
    keep.to_csv(out_path, index=False)
    print(f'AQEv2 scan {day.date()}: {int(d["eligible"].sum())} eligible, {int(d["mover"].sum())} pass the mover filter, '
          f'{len(keep)} on the scan ({int((keep["list"] == "MAIN").sum())} main, {int((keep["list"] == "WATCH").sum())} watch), '
          f'{int((cand["removed"] != "").sum())} removed as weak')
    print(cand.loc[cand['removed'] != '', 'removed'].value_counts().to_string())
    return keep


def validate(panel_path, profile_path, universe_path, labels_path):
    """Checks this file against the research run: same set-up flags on the same stock-days."""
    p = load(panel_path, profile_path, universe_path)
    lab = pd.read_parquet(labels_path)
    lab['ticker'] = lab['ticker'].astype(str)
    lab['date'] = pd.to_datetime(lab['date']).astype('datetime64[ns]')
    m = lab.merge(p[['ticker', 'date', 'R0', 'R1', 'R2', 'R3', 'M0', 'M1', 'M2', 'M3', 'C0', 'F1', 'F2']], on=['ticker', 'date'], how='left', suffixes=('_research', '_ref'))
    print('stock-days compared', len(m), '| not found in reference', int(m['R0_ref'].isna().sum()))
    for k in ('R0', 'R1', 'R2', 'R3', 'M0', 'M1', 'M2', 'M3', 'C0', 'F1', 'F2'):
        a, b = m[k + '_research'].astype(bool), m[k + '_ref'].fillna(False).astype(bool)
        print(f'{k}: research {int(a.sum()):6d}  reference {int(b.sum()):6d}  agree on {np.mean(a == b) * 100:.3f}% of stock-days')


if __name__ == '__main__':
    if sys.argv[1] == 'scan':
        scan(*sys.argv[2:10])
    elif sys.argv[1] == 'validate':
        validate(*sys.argv[2:6])
