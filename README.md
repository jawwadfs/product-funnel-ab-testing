# Project 2: Product Funnel & A/B Test Analysis

## Structure
- `scripts/01_funnel_analysis.py` — Chunked clickstream funnel analysis across all 5 REES46 monthly CSVs (`2019-Oct` to `2020-Feb`, ~20M events): session-level `view -> cart -> purchase` conversion, drop-off by hour of day, day of week, price tier, and top brands.
- `scripts/02_ab_test_analysis.py` — Experiment design (power & sample size calculation), Sample Ratio Mismatch (SRM) chi-square check, outlier detection, two-proportion z-test + chi-square + 95% CIs, Welch's t-test + 2,000-resample Bootstrap 95% CI, novelty/decay check, and Simpson's Paradox / segment heterogeneity analysis across Cookie Cats (`gate_30` vs `gate_40`) and Marketing A/B (`psa` vs `ad`).
- `reports/funnel_dashboard.html` — Interactive Plotly funnel dashboard.
- `reports/ab_test_decision_memo.md` — Formal product & marketing decision memo with Ship / Don't Ship recommendations.
