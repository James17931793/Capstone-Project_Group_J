# D6: Deployment and monitoring (tag d6-v1)

| File | What it is |
|---|---|
| `ANCP_TJ_D6_v1.pdf` | 3-page deployment and monitoring plan |
| `d6_quarterly_run.py` | Prototype: the quarterly batch job (data checks, refit, monitoring, pilot tracker) |
| `D6_monitoring_report.csv` | Run status: data checks, rolling error vs baseline, utilisation-effect drift, alert count |
| `D6_rolling_performance.csv` | Rolling 4-quarter error, model vs "no change" |
| `D6_drift_check.csv` | Newest quarter's inputs vs training data |
| `D6_wipro_pilot_tracker.csv` | Wipro utilisation and clean margin by quarter |
| `D6_alerts.txt` | Alerts raised by the run |

**Run:** `python D6/d6_quarterly_run.py D2/MarginSpring_D2_Dataset_v1.3.xlsx` (about 2 seconds).
