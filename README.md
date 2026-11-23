# Project MarginSpring (ANCP Capstone, Team J)

**Question:** How many utilisation points would Wipro need to regain to lift its IT Services margin from 16.5% (Q2 FY27) to 17.0–17.5%, and does a shorter bench window deliver that?

**Team J:** Abhiroop Ghosh · James Mathew · Ashutosh Mishra  
**Faculty guide:** Nikhil D Jonathan · Analytics Capstone Project (ANCP), XIME Bangalore, Term 5, 2026

## Progress

| Milestone | Folder | Status | What it contains |
|---|---|---|---|
| D1 Project charter | `D1/` | Done | Problem, decision, success metrics, data plan, owners |
| D2 Data audit and dataset | `D2/` | Done | Dataset v1.3 (134 firm-quarters, 718 sourced values, 120 sources) and audit report with datasheet |
| D3 Exploratory analysis | `D3/` | Done | EDA notebook, HTML and 2-page summary; 7 hypotheses tested |
| D4 Modelling | `D4/` | Done (tag `d4-v1`) | Baselines, 4 candidate models, time-aware validation, 57-run experiment log |
| D5 Evaluation | `D5/` | Done | 11 models compared; leakage checklist, 95% ranges, cost of errors, robustness; memo to Wipro leadership |
| D6 Deployment and monitoring | `D6/` | Done | Quarterly batch job + dashboard plan; monitoring, retraining, technical debt; working prototype |
| D7 Draft report, model card, dry run | `D7/` | To do | |

The team's weekly meeting log is in `meeting_log.md`; tasks are tracked on the repository's Projects (Kanban) board.

## Main findings so far

- Within a quarter, utilisation barely moves margin (−3 bps per point). Salary-hike quarters (about −70 bps) and one-off charges (about −143 bps) drive the quarterly swings.
- Across firms and years, one point of utilisation goes with about +25 bps of margin (range 8.7–40.6), so Wipro would need about 2 points for 17.0% and 4 points for 17.5%. This depends on the FY21–FY23 COVID years; for Wipro alone the effect cannot be told apart from zero.
- No model forecasts next quarter's margin better than "margin stays the same". Linear regression is kept to explain margin moves, not to forecast them.
- Recommendation: treat Wipro's October 2026 bench-window change as a pilot and judge it on the next 3–4 quarters (tracked by the D6 job).

## How to run

All code runs in Google Colab or locally (`pip install -r requirements.txt`). Each notebook needs `D2/MarginSpring_D2_Dataset_v1.3.xlsx` (SHA-256 starts `e83ae4fbda01`) and uses only that file. See the README in each folder.

## Data note

Every value in the panel comes from company filings (fact sheets, 6-K, NSE/BSE disclosures, transcripts) and the US Federal Reserve G.5 release. Bloomberg exports were not used in the panel.

Full drive folder: https://drive.google.com/drive/folders/1jgL-yZ68l4pia01JHxVYuuy4fZpBzGjK?usp=sharing
