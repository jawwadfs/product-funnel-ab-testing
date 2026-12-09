"""Part B: Rigorous A/B Test Analysis (Cookie Cats + Marketing A/B Testing)."""
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)


def required_sample_size_prop(p1: float, mde_abs: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Two-sided sample size per arm for comparing two proportions."""
    p2 = p1 + mde_abs
    p_bar = 0.5 * (p1 + p2)
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_beta = stats.norm.ppf(power)
    num = (z_alpha * math.sqrt(2 * p_bar * (1 - p_bar)) + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return math.ceil(num / (mde_abs ** 2))


def two_prop_test(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> dict:
    """Two-proportion z-test, chi-square test, and 95% CI for difference (p2 - p1)."""
    p1 = x1 / n1
    p2 = x2 / n2
    diff = p2 - p1
    rel_lift = (p2 - p1) / p1 * 100 if p1 > 0 else 0.0

    # Pooled z-test
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z_stat = diff / se_pool
    p_val_z = 2 * (1 - stats.norm.cdf(abs(z_stat)))

    # Unpooled SE for 95% CI
    se_unpooled = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    ci_low = diff - z_crit * se_unpooled
    ci_high = diff + z_crit * se_unpooled

    # Chi-square test of independence
    table = np.array([[x1, n1 - x1], [x2, n2 - x2]])
    chi2, p_val_chi2, _, _ = stats.chi2_contingency(table, correction=False)

    return {
        "n_control": int(n1),
        "conv_control": int(x1),
        "rate_control": round(p1, 6),
        "n_treat": int(n2),
        "conv_treat": int(x2),
        "rate_treat": round(p2, 6),
        "abs_diff": round(diff, 6),
        "ci_95_abs": [round(ci_low, 6), round(ci_high, 6)],
        "rel_lift_pct": round(rel_lift, 3),
        "z_stat": round(z_stat, 4),
        "p_value_z": float(f"{p_val_z:.6g}"),
        "chi2_stat": round(chi2, 4),
        "p_value_chi2": float(f"{p_val_chi2:.6g}"),
    }


def srm_check(observed: list, expected_props: list) -> dict:
    """Chi-square goodness-of-fit test for Sample Ratio Mismatch."""
    total = sum(observed)
    expected = [total * p for p in expected_props]
    chi2, p_val = stats.chisquare(f_obs=observed, f_exp=expected)
    return {
        "observed": [int(x) for x in observed],
        "expected": [round(x, 1) for x in expected],
        "chi2": round(float(chi2), 4),
        "p_value": float(f"{p_val:.6g}"),
        "srm_detected": bool(p_val < 0.01),
    }


def bootstrap_diff_means(a: np.ndarray, b: np.ndarray, n_boot: int = 5000, seed: int = 42) -> dict:
    """Vectorized bootstrap CI for difference in means (b - a)."""
    rng = np.random.default_rng(seed)
    na, nb = len(a), len(b)
    # Use normal-approx or chunked bootstrap for speed
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        sa = rng.choice(a, size=na, replace=True)
        sb = rng.choice(b, size=nb, replace=True)
        diffs[i] = sb.mean() - sa.mean()
    ci = np.percentile(diffs, [2.5, 97.5])
    return {
        "mean_control": round(float(a.mean()), 3),
        "mean_treat": round(float(b.mean()), 3),
        "diff_means": round(float(b.mean() - a.mean()), 3),
        "bootstrap_ci_95": [round(float(ci[0]), 3), round(float(ci[1]), 3)],
        "p_value_boot": round(float(2 * min((diffs <= 0).mean(), (diffs >= 0).mean())), 4),
    }


# ==============================================================================
# 1. COOKIE CATS A/B TEST (gate_30 vs gate_40)
# ==============================================================================
cc = pd.read_csv(RAW_DIR / "cookie_cats.csv")
cc["retention_1"] = cc["retention_1"].astype(int)
cc["retention_7"] = cc["retention_7"].astype(int)

g30 = cc[cc["version"] == "gate_30"]
g40 = cc[cc["version"] == "gate_40"]

# Outlier check
max_rounds = int(cc["sum_gamerounds"].max())
cc_clean = cc[cc["sum_gamerounds"] < 10000].copy()  # removes the single 49,854 outlier
g30_c = cc_clean[cc_clean["version"] == "gate_30"]
g40_c = cc_clean[cc_clean["version"] == "gate_40"]

# Power analysis for Cookie Cats (baseline retention_7 ~ 19.0%, MDE = 1.0 pp)
n_req_cc = required_sample_size_prop(p1=0.19, mde_abs=0.01, alpha=0.05, power=0.80)

# Welch's t-test on sum_gamerounds (raw and outlier-removed)
t_raw, p_raw = stats.ttest_ind(g40["sum_gamerounds"], g30["sum_gamerounds"], equal_var=False)
t_cln, p_cln = stats.ttest_ind(g40_c["sum_gamerounds"], g30_c["sum_gamerounds"], equal_var=False)

# Bootstrap on outlier-removed sum_gamerounds
boot_rounds = bootstrap_diff_means(g30_c["sum_gamerounds"].to_numpy(), g40_c["sum_gamerounds"].to_numpy(), n_boot=2000)

# Segment check (Simpson's paradox / reach-gate check)
cc["rounds_bucket"] = pd.cut(
    cc["sum_gamerounds"],
    bins=[-1, 9, 29, 39, 100000],
    labels=["0-9 rounds", "10-29 rounds", "30-39 rounds", "40+ rounds"],
)
cc_segments = []
for bkt, grp in cc.groupby("rounds_bucket", observed=False):
    a = grp[grp["version"] == "gate_30"]
    b = grp[grp["version"] == "gate_40"]
    res = two_prop_test(a["retention_7"].sum(), len(a), b["retention_7"].sum(), len(b))
    cc_segments.append({"segment": str(bkt), **res})

cookie_cats_results = {
    "experiment": "Cookie Cats Gate Placement (Control: gate_30 vs Treatment: gate_40)",
    "power_calculation": {
        "baseline_ret7": 0.19,
        "mde_abs": 0.01,
        "alpha": 0.05,
        "power": 0.80,
        "required_n_per_arm": n_req_cc,
        "actual_n_per_arm": [len(g30), len(g40)],
    },
    "srm_check_50_50": srm_check([len(g30), len(g40)], [0.5, 0.5]),
    "outlier_note": f"Detected 1 extreme outlier in gate_30 with sum_gamerounds={max_rounds}.",
    "retention_1": two_prop_test(g30["retention_1"].sum(), len(g30), g40["retention_1"].sum(), len(g40)),
    "retention_7": two_prop_test(g30["retention_7"].sum(), len(g30), g40["retention_7"].sum(), len(g40)),
    "guardrail_gamerounds_raw": {
        "mean_gate_30": round(float(g30["sum_gamerounds"].mean()), 3),
        "mean_gate_40": round(float(g40["sum_gamerounds"].mean()), 3),
        "welch_t": round(float(t_raw), 4),
        "p_value": float(f"{p_raw:.6g}"),
    },
    "guardrail_gamerounds_clean": {
        "welch_t": round(float(t_cln), 4),
        "p_value": float(f"{p_cln:.6g}"),
        **boot_rounds,
    },
    "segment_ret7_breakdown": cc_segments,
}

# ==============================================================================
# 2. MARKETING A/B TEST (psa vs ad)
# ==============================================================================
mab = pd.read_csv(RAW_DIR / "marketing_AB.csv")
mab["converted_int"] = mab["converted"].astype(int)
psa = mab[mab["test group"] == "psa"]
ad = mab[mab["test group"] == "ad"]

# Power analysis (baseline PSA conversion ~ 1.79%, MDE = 0.5 pp)
n_req_mab = required_sample_size_prop(p1=0.0179, mde_abs=0.005, alpha=0.05, power=0.80)

# Segment check across ad exposure quartiles & day of week (Simpson's Paradox check)
mab["ads_quartile"] = pd.qcut(mab["total ads"], q=4, labels=["Q1 (Lowest)", "Q2", "Q3", "Q4 (Highest)"])
mab_segments = []
for q, grp in mab.groupby("ads_quartile", observed=False):
    c_grp = grp[grp["test group"] == "psa"]
    t_grp = grp[grp["test group"] == "ad"]
    res = two_prop_test(c_grp["converted_int"].sum(), len(c_grp), t_grp["converted_int"].sum(), len(t_grp))
    mab_segments.append({"segment": str(q), **res})

marketing_ab_results = {
    "experiment": "Marketing Ad Campaign (Control: psa vs Treatment: ad)",
    "power_calculation": {
        "baseline_conv": 0.0179,
        "mde_abs": 0.005,
        "alpha": 0.05,
        "power": 0.80,
        "required_n_per_arm": n_req_mab,
        "actual_n_psa": len(psa),
        "actual_n_ad": len(ad),
    },
    "srm_check_96_4": srm_check([len(ad), len(psa)], [0.96, 0.04]),
    "conversion": two_prop_test(psa["converted_int"].sum(), len(psa), ad["converted_int"].sum(), len(ad)),
    "segment_by_ads_quartile": mab_segments,
}

output = {"cookie_cats": cookie_cats_results, "marketing_ab": marketing_ab_results}
(PROC_DIR / "ab_test_results.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
print(json.dumps(output, indent=2))
