"""
Project MarginSpring - D6 prototype: the quarterly batch run.

Run once each quarter, after Wipro and peers publish results:
    python d6_quarterly_run.py MarginSpring_D2_Dataset_v1.3.xlsx

It does five things, in order:
  1. Checks the new data (schema, ranges, no missing quarters).
  2. Rebuilds the model inputs and refits the linear model on all quarters before the newest one.
  3. Scores the newest quarter and the rolling record (model vs "no change").
  4. Checks for drift in the inputs and in the utilisation effect.
  5. Writes Wipro's "clean margin" (margin with hike and one-off effects removed) for the pilot tracker.
Outputs: D6_monitoring_report.csv, D6_wipro_pilot_tracker.csv, D6_alerts.txt and two charts.
"""
import sys, json, hashlib, warnings
warnings.filterwarnings('ignore')
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.linear_model import LinearRegression
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ---------------- configuration (one place, versioned with the code) ----------------
CONFIG = {
    'sheet': 'Quarterly_Panel',
    'inputs': ['util_change', 'wage_hike_qtr', 'one_off_flag', 'rupee_change_pct', 'hiring_last_q_pct'],
    'firms': ['Wipro', 'Infosys', 'LTIMindtree', 'Tech Mahindra'],
    'first_scored_quarter': 'Q1 FY21',      # walk-forward record starts here (as in D4/D5)
    'rolling_window': 4,                    # quarters in the rolling error check
    'alert_model_vs_naive': 1.10,           # alert if model RMSE > 110% of naive over the window
    'alert_rmse_bps': 150,                  # alert if rolling model RMSE above this
    'drift_z': 3.0,                         # alert if an input is more than 3 sd from its training mean
    'util_valid_range': (70, 95),           # % - values outside are data errors
    'margin_valid_range': (5, 30),          # %
    'pilot_firm': 'Wipro',
    'pilot_start': 'Q3 FY27',               # bench-window change effective 1 Oct 2026
    'pilot_util_target': 85.4,              # % by Q2 FY28 (about +2 pts, D5)
    # one-off size disclosed by the company overrides the model's average one-off effect
    'disclosed_one_off_bps': {('Wipro', 'Q2 FY26'): -50},   # 16.7% reported vs 17.2% excluding the provision
}

FILE = sys.argv[1] if len(sys.argv) > 1 else 'MarginSpring_D2_Dataset_v1.3.xlsx'
alerts = []

# ---------------- 1. data checks ----------------
raw = pd.read_excel(FILE, sheet_name=CONFIG['sheet'])
need = ['firm', 'fiscal_quarter', 'op_margin_pct', 'util_excl_trainees_pct', 'headcount', 'usd_inr_qavg',
        'wage_hike_qtr', 'one_off_flag', 'it_rev_usd_mn']
missing_cols = [c for c in need if c not in raw.columns]
if missing_cols:
    sys.exit('STOP: missing columns ' + str(missing_cols))

df = raw.rename(columns={'op_margin_pct': 'margin', 'util_excl_trainees_pct': 'util', 'usd_inr_qavg': 'usd_inr'})
df = df[df['firm'].isin(CONFIG['firms'])].copy()
df['fy'] = df['fiscal_quarter'].str[-2:].astype(int)
df['quarter_no'] = df['fy'] * 4 + df['fiscal_quarter'].str[1].astype(int)
df = df.sort_values(['firm', 'quarter_no']).reset_index(drop=True)

checks = {
    'duplicate firm-quarters': int(df.duplicated(['firm', 'quarter_no']).sum()),
    'utilisation outside valid range': int((~df['util'].dropna().between(*CONFIG['util_valid_range'])).sum()),
    'margin outside valid range': int((~df['margin'].dropna().between(*CONFIG['margin_valid_range'])).sum()),
    'gaps in quarter sequence': int((df.groupby('firm')['quarter_no'].diff().dropna() != 1).sum()),
}
for name, n in checks.items():
    if n:
        alerts.append(f'DATA: {n} rows with {name}')

# ---------------- 2. inputs ----------------
g = df.groupby('firm')
df['margin_last_q'] = g['margin'].shift(1)
df['util_change'] = df['util'] - g['util'].shift(1)
df['margin_change_bps'] = (df['margin'] - df['margin_last_q']) * 100
df['rupee_change_pct'] = g['usd_inr'].pct_change() * 100
df['hiring_last_q_pct'] = g['headcount'].pct_change().groupby(df['firm']).shift(1) * 100
T, X = 'margin_change_bps', CONFIG['inputs']
data = df.dropna(subset=[T] + X).copy()
formula = T + ' ~ ' + ' + '.join(X)

# ---------------- 3. walk-forward record: each quarter predicted from earlier quarters only ----------------
start_q = int(CONFIG['first_scored_quarter'][-2:]) * 4 + int(CONFIG['first_scored_quarter'][1])
rows = []
for q in sorted(data['quarter_no'].unique()):
    if q < start_q:
        continue
    past, now = data[data['quarter_no'] < q], data[data['quarter_no'] == q]
    pred = LinearRegression().fit(past[X], past[T]).predict(now[X])
    for (_, r), p in zip(now.iterrows(), pred):
        rows.append({'firm': r['firm'], 'fiscal_quarter': r['fiscal_quarter'], 'quarter_no': q,
                     'actual_bps': r[T], 'model_bps': float(p), 'naive_bps': 0.0})
rec = pd.DataFrame(rows)
rec['model_err'] = rec['actual_bps'] - rec['model_bps']

quarters = sorted(rec['quarter_no'].unique())
roll = []
for i in range(CONFIG['rolling_window'] - 1, len(quarters)):
    win = rec[rec['quarter_no'].isin(quarters[i - CONFIG['rolling_window'] + 1: i + 1])]
    m = np.sqrt(np.mean(win['model_err'] ** 2)); n = np.sqrt(np.mean(win['actual_bps'] ** 2))
    roll.append({'quarter_no': quarters[i], 'fiscal_quarter': win.sort_values('quarter_no')['fiscal_quarter'].iloc[-1],
                 'model_rmse_4q': round(m, 1), 'naive_rmse_4q': round(n, 1), 'ratio': round(m / n, 2)})
roll = pd.DataFrame(roll)
latest = roll.iloc[-1]
if latest['ratio'] > CONFIG['alert_model_vs_naive']:
    alerts.append(f"PERFORMANCE: rolling {CONFIG['rolling_window']}-quarter model error is {latest['ratio']:.2f}x naive (limit {CONFIG['alert_model_vs_naive']})")
if latest['model_rmse_4q'] > CONFIG['alert_rmse_bps']:
    alerts.append(f"PERFORMANCE: rolling model error {latest['model_rmse_4q']} bps above {CONFIG['alert_rmse_bps']} bps")
breaches = int((roll['ratio'] > CONFIG['alert_model_vs_naive']).sum())

# ---------------- 4. drift checks ----------------
newest_q = data['quarter_no'].max()
train, newest = data[data['quarter_no'] < newest_q], data[data['quarter_no'] == newest_q]
drift = []
for c in ['util_change', 'rupee_change_pct', 'hiring_last_q_pct']:
    mu, sd = train[c].mean(), train[c].std()
    for _, r in newest.iterrows():
        z = (r[c] - mu) / sd
        drift.append({'input': c, 'firm': r['firm'], 'value': round(r[c], 2), 'train_mean': round(mu, 2), 'z': round(z, 2)})
        if abs(z) > CONFIG['drift_z']:
            alerts.append(f"DRIFT: {c} for {r['firm']} is {z:.1f} sd from the training mean")
drift = pd.DataFrame(drift)

# utilisation effect: full data vs data without the newest 4 quarters
def util_effect(d):
    f = smf.ols(formula, data=d).fit()
    return float(round(f.params['util_change'], 1)), [float(round(v, 1)) for v in f.conf_int().loc['util_change']]
eff_all = util_effect(data)
eff_old = util_effect(data[data['quarter_no'] <= newest_q - 4])
lo, hi = eff_old[1]
if not (lo <= eff_all[0] <= hi):
    alerts.append(f'DRIFT: utilisation effect moved to {eff_all[0]} bps, outside earlier range {eff_old[1]}')

# ---------------- 5. Wipro clean margin for the pilot tracker ----------------
full = smf.ols(formula, data=data).fit()
w = df[df['firm'] == CONFIG['pilot_firm']].copy()
w['hike_effect_bps'] = w['wage_hike_qtr'] * full.params['wage_hike_qtr']
w['oneoff_effect_bps'] = w['one_off_flag'] * full.params['one_off_flag']
for (firm, fq), bps in CONFIG['disclosed_one_off_bps'].items():
    if firm == CONFIG['pilot_firm']:
        w.loc[w['fiscal_quarter'] == fq, 'oneoff_effect_bps'] = bps
w['clean_margin_pct'] = w['margin'] - (w['hike_effect_bps'] + w['oneoff_effect_bps']) / 100
tracker = w[w['fy'] >= 25][['fiscal_quarter', 'margin', 'util', 'wage_hike_qtr', 'one_off_flag', 'clean_margin_pct']].round(2)

# ---------------- outputs ----------------
report = {
    'data_file_sha256_12': hashlib.sha256(open(FILE, 'rb').read()).hexdigest()[:12],
    'newest_quarter': newest['fiscal_quarter'].iloc[0],
    'rows_used': len(data),
    'data_checks': checks,
    'rolling_model_rmse_bps': latest['model_rmse_4q'], 'rolling_naive_rmse_bps': latest['naive_rmse_4q'],
    'rolling_ratio': latest['ratio'], 'windows_breaching_ratio': f'{breaches} of {len(roll)}',
    'util_effect_bps_all': eff_all, 'util_effect_bps_without_last_4q': eff_old,
    'alerts': len(alerts),
}
pd.Series(report).to_csv('D6_monitoring_report.csv', header=['value'])
roll.to_csv('D6_rolling_performance.csv', index=False)
drift.to_csv('D6_drift_check.csv', index=False)
tracker.to_csv('D6_wipro_pilot_tracker.csv', index=False)
open('D6_alerts.txt', 'w').write('\n'.join(alerts) if alerts else 'No alerts')
print(json.dumps(report, indent=1, default=str))
print('\nALERTS:\n' + ('\n'.join(alerts) if alerts else 'none'))
print('\n', roll.tail(8).to_string(index=False))
print('\n', drift.to_string(index=False))
print('\n', tracker.to_string(index=False))

# chart 1: rolling performance
fig, ax = plt.subplots(figsize=(9, 2.9))
ax.plot(roll['quarter_no'], roll['model_rmse_4q'], color='#2a78d6', lw=2, label='Model (rolling 4-quarter error)')
ax.plot(roll['quarter_no'], roll['naive_rmse_4q'], color='#9aa5b1', lw=2, ls='--', label='"No change" baseline')
bad = roll[roll['ratio'] > CONFIG['alert_model_vs_naive']]
ax.scatter(bad['quarter_no'], bad['model_rmse_4q'], color='#eb6834', zorder=3, s=30, label='Alert: model > 110% of baseline')
ticks = roll['quarter_no'][::4]
ax.set_xticks(ticks); ax.set_xticklabels(roll['fiscal_quarter'][::4], fontsize=8)
ax.set_ylabel('Error (RMSE, bps)', fontsize=9); ax.tick_params(labelsize=8)
ax.legend(frameon=False, fontsize=8, ncol=3, loc='upper center', bbox_to_anchor=(0.5, 1.2))
ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='y', alpha=0.3)
plt.tight_layout(); plt.savefig('fig_monitor.png', dpi=200)
