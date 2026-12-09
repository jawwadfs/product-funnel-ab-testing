# Product Funnel & A/B Test Decision Memo

**Business Question:** *"Where do users drop off, and did the new feature or campaign actually improve conversion?"*

---

## Part 1: E-Commerce Funnel Diagnosis (REES46 Clickstream — 20.69M Events, 4.55M Sessions)

- **Overall Session Funnel:**
  - **Viewed Product:** 4,292,298 sessions
  - **View → Cart:** 791,270 sessions (**18.43%**)
  - **Cart → Purchase:** 127,103 sessions (**12.81%** of cart sessions; 3.98M `remove_from_cart` events)
  - **Overall View → Purchase:** 107,243 sessions (**2.50%**)
- **Where Users Drop Off:**
  1. **Checkout / Cart Abandonment Is the Biggest Leak (87.2% drop-off from Cart to Purchase):** Even when users add items to cart, nearly 9 out of 10 sessions fail to complete checkout.
  2. **Price Sensitivity Drives Pre-Cart Drop-Off:** Event-level `Cart / View` drops sharply from **84.5%** for Budget ($\le\$5$) to **44.4%** for Mid (\$5–\$15), **23.4%** for Premium (\$15–\$40), and **8.7%** for Luxury ($>\$40$).
  3. **Time-of-Day Pattern (UTC):** Checkout completion (`View → Purchase`) peaks during **07:00–11:00 UTC (3.97%–4.07%)** and dips late at night (**23:00–02:00 UTC: 2.65%–2.90%**) despite high `View → Cart` intent (~24–26%), signaling evening/nighttime checkout friction or comparison-shopping behavior.

*(Note: The REES46 cosmetics dataset does not include a `device` column; funnel segmentation was performed across time of day, day of week, price tier, and brand.)*

---

## Part 2: Experiment 1 — Cookie Cats Gate Placement (`gate_30` vs. `gate_40`)

### Experiment Design
- **Hypothesis ($H_1$):** Moving the first progression gate from level 30 (`gate_30`, control) to level 40 (`gate_40`, treatment) will change 7-day player retention.
- **Primary Metrics:** `retention_1` (Day-1) and `retention_7` (Day-7).
- **Guardrail Metric:** `sum_gamerounds` (total rounds played in first 14 days).
- **Power Calculation:** At baseline `retention_7 = 19.0%`, $\text{MDE} = 1.0\text{ pp}$, $\alpha = 0.05$, power $1-\beta = 0.80$, required $n = \mathbf{24,641}$ per arm. Actual sample ($44,700$ vs. $45,489$) is well-powered.

### Statistical Results & Pitfall Checks
| Check / Metric | Control (`gate_30`) | Treatment (`gate_40`) | Difference / Lift (95% CI) | Test Stat & $p$-value |
| :--- | :---: | :---: | :---: | :---: |
| **SRM Check (50/50)** | 44,700 (49.56%) | 45,489 (50.44%) | — | $\chi^2 = 6.90, p = \mathbf{0.0086}$ (**SRM!**) |
| **Day-1 Retention** | 44.82% | 44.23% | $-0.59\text{ pp}$ $[-1.24\text{ pp}, +0.06\text{ pp}]$ | $z = -1.78, p = 0.0744$ |
| **Day-7 Retention** | **19.02%** | **18.20%** | **$-0.82\text{ pp}$** $[-1.33\text{ pp}, -0.31\text{ pp}]$ ($-4.31\%$ rel) | $z = -3.16, p = \mathbf{0.00155}$ |
| **Game Rounds (Clean)** | 51.34 | 51.30 | $-0.043$ $[-1.365, +1.307]$ (Bootstrap) | Welch $t = -0.06, p = 0.9495$ |

- **Pitfall 1 — Outlier Distortion:** A single `gate_30` user recorded `sum_gamerounds = 49,854`, inflating the raw mean from 51.34 to 52.46. Removing that anomaly + running a 2,000-resample bootstrap confirms no difference in rounds played.
- **Pitfall 2 — Delayed / Novelty Effect:** Day-1 retention appeared inconclusive ($p = 0.074$), but by Day-7 a statistically significant **$-0.82\text{ pp}$ drop** emerged—concentrated in the `40+ rounds` cohort (**50.29% → 48.51%**, $p = 0.0032$), where players actually experience the gate shift.
- **Pitfall 3 — Sample Ratio Mismatch:** The 44,700 vs. 45,489 split triggers an SRM flag ($p = 0.0086 < 0.01$), warranting a randomization-pipeline audit.

### Decision: **DO NOT SHIP `gate_40` (Keep `gate_30`)**
Moving the gate to level 40 significantly **reduces Day-7 retention by 0.82 pp** ($95\%$ CI: $[-1.33\text{ pp}, -0.31\text{ pp}], p = 0.00155$) without improving total rounds played. Keeping the gate at level 30 likely preserves natural rest/anticipation pacing (hedonic adaptation prevention). Additionally, engineering should investigate the minor SRM ($p = 0.0086$) in assignment logging.

---

## Part 3: Experiment 2 — Marketing Ad Campaign (`psa` vs. `ad`)

- **SRM Check (96/4 split):** 564,577 (`ad`) vs. 23,524 (`psa`), $\chi^2 = 0.0, p = 0.9998$ (Pass).
- **Overall Conversion:** **2.55%** (`ad`) vs. **1.79%** (`psa`), **$+0.77\text{ pp}$** ($95\%$ CI: $[+0.60\text{ pp}, +0.94\text{ pp}]$, $+43.1\%$ relative lift, $p = 1.71 \times 10^{-13}$).
- **Segment Heterogeneity (Simpson's Paradox / Dose-Response Check):**
  - **Q1–Q3 Ad Exposure (Bottom 75% of users):** Conversion lift is **statistically indistinguishable from zero or slightly negative** (Q2: $-0.12\text{ pp}, p = 0.21$; Q3: $-0.07\text{ pp}, p = 0.67$).
  - **Q4 Highest Exposure (Top 25%):** **8.35% (`ad`) vs. 5.36% (`psa`)**, **$+2.99\text{ pp}$** ($95\%$ CI: $[+2.39\text{ pp}, +3.60\text{ pp}], p = 1.1 \times 10^{-15}$).

### Decision: **SHIP TARGETED (Retargeting / High-Frequency Only), DO NOT SHIP BROADLY**
While the aggregate test is highly significant, **100% of the incremental conversion comes from high-frequency users (Q4)**. Broad low-frequency impressions (Q1–Q3) show zero lift. Cap spend on low-intent/low-frequency impressions and reallocate budget to high-frequency retargeting, subject to marginal ROAS vs. ad cost.
