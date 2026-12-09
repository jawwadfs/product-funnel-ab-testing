"""Part A: REES46 E-Commerce Clickstream Funnel Analysis (view -> cart -> purchase)."""
from pathlib import Path
import json
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
PROC_DIR = BASE_DIR / "data" / "processed"
REP_DIR = BASE_DIR / "reports"
PROC_DIR.mkdir(parents=True, exist_ok=True)
REP_DIR.mkdir(parents=True, exist_ok=True)

CSV_FILES = sorted(RAW_DIR.glob("20*.csv"))
print(f"Found {len(CSV_FILES)} REES46 monthly files: {[f.name for f in CSV_FILES]}")

# Process in chunks to keep memory low across ~20M events
event_counts = {}
hourly_stats = {}      # (hour, event_type) -> count
dow_stats = {}         # (dow, event_type) -> count
price_stats = {}       # (price_tier, event_type) -> count
brand_stats = {}       # (brand, event_type) -> count
session_flags = {}     # sample or full? Let's aggregate session flags per file to be exact!

# To compute exact session-level funnel without blowing RAM, process each monthly file's
# session-level flags (a user_session rarely spans across months)
total_rows = 0
session_totals = {"sessions": 0, "view": 0, "cart": 0, "remove_from_cart": 0, "purchase": 0,
                  "view_to_cart": 0, "cart_to_purchase": 0, "view_to_purchase": 0}
hour_session_totals = {}  # hour -> {sessions, view, cart, purchase}
dow_session_totals = {}   # dow -> {sessions, view, cart, purchase}

USE_COLS = ["event_time", "event_type", "brand", "price", "user_session"]

for fpath in CSV_FILES:
    print(f"Processing {fpath.name}...")
    # Read per-file in chunks and accumulate
    sess_chunks = []
    for chunk in pd.read_csv(fpath, usecols=USE_COLS, chunksize=500_000):
        total_rows += len(chunk)
        # Parse hour & day of week fast via string slicing / to_datetime
        dt = pd.to_datetime(chunk["event_time"].str.slice(0, 19), format="%Y-%m-%d %H:%M:%S", errors="coerce")
        chunk["hour"] = dt.dt.hour
        chunk["dow"] = dt.dt.day_name()

        # Price tiers
        p = chunk["price"].fillna(0)
        chunk["price_tier"] = np.select(
            [p <= 5, p <= 15, p <= 40, p > 40],
            ["1. Budget (<=$5)", "2. Mid ($5-$15)", "3. Premium ($15-$40)", "4. Luxury (>$40)"],
            default="Unknown",
        )
        chunk["brand_clean"] = chunk["brand"].fillna("unbranded").astype(str)

        # Event counts
        for et, cnt in chunk["event_type"].value_counts().items():
            event_counts[et] = event_counts.get(et, 0) + int(cnt)

        # Price tier x event_type
        for (pt, et), cnt in chunk.groupby(["price_tier", "event_type"]).size().items():
            price_stats[(pt, et)] = price_stats.get((pt, et), 0) + int(cnt)

        # Brand x event_type (top brands later)
        for (br, et), cnt in chunk.groupby(["brand_clean", "event_type"]).size().items():
            brand_stats[(br, et)] = brand_stats.get((br, et), 0) + int(cnt)

        # Compact session summary per chunk
        chunk["is_view"] = (chunk["event_type"] == "view").astype(np.int8)
        chunk["is_cart"] = (chunk["event_type"] == "cart").astype(np.int8)
        chunk["is_remove"] = (chunk["event_type"] == "remove_from_cart").astype(np.int8)
        chunk["is_purch"] = (chunk["event_type"] == "purchase").astype(np.int8)

        g = chunk.groupby("user_session", as_index=False).agg(
            hour=("hour", "first"),
            dow=("dow", "first"),
            v=("is_view", "max"),
            c=("is_cart", "max"),
            r=("is_remove", "max"),
            p=("is_purch", "max"),
        )
        sess_chunks.append(g)

    file_sess = (
        pd.concat(sess_chunks, ignore_index=True)
        .groupby("user_session", as_index=False)
        .agg(hour=("hour", "first"), dow=("dow", "first"), v=("v", "max"), c=("c", "max"), r=("r", "max"), p=("p", "max"))
    )
    session_totals["sessions"] += len(file_sess)
    session_totals["view"] += int(file_sess["v"].sum())
    session_totals["cart"] += int(file_sess["c"].sum())
    session_totals["remove_from_cart"] += int(file_sess["r"].sum())
    session_totals["purchase"] += int(file_sess["p"].sum())
    session_totals["view_to_cart"] += int(((file_sess["v"] == 1) & (file_sess["c"] == 1)).sum())
    session_totals["cart_to_purchase"] += int(((file_sess["c"] == 1) & (file_sess["p"] == 1)).sum())
    session_totals["view_to_purchase"] += int(((file_sess["v"] == 1) & (file_sess["c"] == 1) & (file_sess["p"] == 1)).sum())

    # Hour breakdown
    hg = file_sess.groupby("hour").agg(
        sessions=("user_session", "count"),
        view=("v", "sum"),
        cart=("c", "sum"),
        purchase=("p", "sum"),
    )
    for hr, row in hg.iterrows():
        if pd.isna(hr):
            continue
        hr = int(hr)
        d = hour_session_totals.setdefault(hr, {"sessions": 0, "view": 0, "cart": 0, "purchase": 0})
        for k in ["sessions", "view", "cart", "purchase"]:
            d[k] += int(row[k])

    # Day-of-week breakdown
    dg = file_sess.groupby("dow").agg(
        sessions=("user_session", "count"),
        view=("v", "sum"),
        cart=("c", "sum"),
        purchase=("p", "sum"),
    )
    for dw, row in dg.iterrows():
        d = dow_session_totals.setdefault(dw, {"sessions": 0, "view": 0, "cart": 0, "purchase": 0})
        for k in ["sessions", "view", "cart", "purchase"]:
            d[k] += int(row[k])

# Build summary DataFrames
hour_df = pd.DataFrame([{"hour": h, **vals} for h, vals in sorted(hour_session_totals.items())])
hour_df["view_to_cart_pct"] = (hour_df["cart"] / hour_df["view"] * 100).round(2)
hour_df["cart_to_purchase_pct"] = (hour_df["purchase"] / hour_df["cart"] * 100).round(2)
hour_df["view_to_purchase_pct"] = (hour_df["purchase"] / hour_df["view"] * 100).round(2)
hour_df.to_csv(PROC_DIR / "funnel_by_hour.csv", index=False)

dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
dow_df = pd.DataFrame([{"dow": d, **vals} for d, vals in dow_session_totals.items()])
dow_df["dow"] = pd.Categorical(dow_df["dow"], categories=dow_order, ordered=True)
dow_df = dow_df.sort_values("dow")
dow_df["view_to_cart_pct"] = (dow_df["cart"] / dow_df["view"] * 100).round(2)
dow_df["cart_to_purchase_pct"] = (dow_df["purchase"] / dow_df["cart"] * 100).round(2)
dow_df["view_to_purchase_pct"] = (dow_df["purchase"] / dow_df["view"] * 100).round(2)
dow_df.to_csv(PROC_DIR / "funnel_by_dow.csv", index=False)

# Price tier event funnel
price_rows = []
for pt in sorted({k[0] for k in price_stats}):
    v = price_stats.get((pt, "view"), 0)
    c = price_stats.get((pt, "cart"), 0)
    r = price_stats.get((pt, "remove_from_cart"), 0)
    p = price_stats.get((pt, "purchase"), 0)
    price_rows.append({
        "price_tier": pt, "views": v, "carts": c, "removes": r, "purchases": p,
        "cart_per_view_pct": round(c / v * 100, 2) if v else 0,
        "purchase_per_cart_pct": round(p / c * 100, 2) if c else 0,
        "purchase_per_view_pct": round(p / v * 100, 2) if v else 0,
    })
price_df = pd.DataFrame(price_rows)
price_df.to_csv(PROC_DIR / "funnel_by_price_tier.csv", index=False)

# Top 15 brands by views
brand_rows = []
for br in {k[0] for k in brand_stats}:
    if br == "unbranded":
        continue
    v = brand_stats.get((br, "view"), 0)
    c = brand_stats.get((br, "cart"), 0)
    p = brand_stats.get((br, "purchase"), 0)
    if v >= 50_000:
        brand_rows.append({
            "brand": br, "views": v, "carts": c, "purchases": p,
            "cart_per_view_pct": round(c / v * 100, 2) if v else 0,
            "purchase_per_cart_pct": round(p / c * 100, 2) if c else 0,
            "purchase_per_view_pct": round(p / v * 100, 2) if v else 0,
        })
brand_df = pd.DataFrame(brand_rows).sort_values("views", ascending=False).head(15)
brand_df.to_csv(PROC_DIR / "funnel_top_brands.csv", index=False)

summary = {
    "total_events": total_rows,
    "event_counts": event_counts,
    "session_totals": session_totals,
    "session_view_to_cart_pct": round(session_totals["view_to_cart"] / session_totals["view"] * 100, 2),
    "session_cart_to_purchase_pct": round(session_totals["cart_to_purchase"] / session_totals["cart"] * 100, 2),
    "session_overall_conversion_pct": round(session_totals["view_to_purchase"] / session_totals["view"] * 100, 2),
}
(PROC_DIR / "funnel_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

# Build interactive HTML report
html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>REES46 Clickstream Funnel Analysis</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background:#0f172a; color:#f1f5f9; margin:0; padding:24px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:14px; margin:16px 0 24px; }}
  .kpi {{ background:#1e293b; border:1px solid #334155; border-radius:10px; padding:14px; }}
  .kpi .lbl {{ font-size:12px; color:#94a3b8; text-transform:uppercase; }}
  .kpi .val {{ font-size:22px; font-weight:700; color:#38bdf8; margin-top:4px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(480px,1fr)); gap:16px; }}
  .card {{ background:#1e293b; border:1px solid #334155; border-radius:10px; padding:16px; }}
</style></head><body>
<h1>REES46 E-Commerce Clickstream Funnel (Oct 2019 – Feb 2020)</h1>
<p style="color:#94a3b8;margin-top:4px;">{total_rows:,} events across {session_totals['sessions']:,} user sessions</p>
<div class="kpis">
  <div class="kpi"><div class="lbl">View Sessions</div><div class="val">{session_totals['view']:,}</div></div>
  <div class="kpi"><div class="lbl">Cart Sessions</div><div class="val">{session_totals['cart']:,}</div></div>
  <div class="kpi"><div class="lbl">Purchase Sessions</div><div class="val">{session_totals['purchase']:,}</div></div>
  <div class="kpi"><div class="lbl">View → Cart</div><div class="val">{summary['session_view_to_cart_pct']}%</div></div>
  <div class="kpi"><div class="lbl">Cart → Purchase</div><div class="val">{summary['session_cart_to_purchase_pct']}%</div></div>
  <div class="kpi"><div class="lbl">View → Purchase</div><div class="val">{summary['session_overall_conversion_pct']}%</div></div>
</div>
<div class="grid">
  <div class="card"><h3>Overall Session Funnel</h3><div id="f1" style="height:320px;"></div></div>
  <div class="card"><h3>Conversion by Hour of Day (UTC)</h3><div id="f2" style="height:320px;"></div></div>
  <div class="card"><h3>Funnel Conversion by Price Tier</h3><div id="f3" style="height:320px;"></div></div>
  <div class="card"><h3>Top 15 Brands: View → Purchase %</h3><div id="f4" style="height:320px;"></div></div>
</div>
<script>
const base = {{ paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)', font:{{color:'#e2e8f0',size:11}}, margin:{{t:20,r:30,b:45,l:60}} }};
Plotly.newPlot('f1', [{{ type:'funnel', y:['Viewed Product','Added to Cart','Purchased'], x:[{session_totals['view']},{session_totals['view_to_cart']},{session_totals['view_to_purchase']}], textinfo:'value+percent initial+percent previous', marker:{{color:['#38bdf8','#818cf8','#34d399']}} }}], {{...base, margin:{{t:20,r:20,b:30,l:120}}}}, {{responsive:true}});
const hrs = {json.dumps(hour_df.to_dict(orient='records'))};
Plotly.newPlot('f2', [
  {{ x:hrs.map(d=>d.hour), y:hrs.map(d=>d.view_to_cart_pct), name:'View→Cart %', type:'scatter', mode:'lines+markers', line:{{color:'#38bdf8'}} }},
  {{ x:hrs.map(d=>d.hour), y:hrs.map(d=>d.view_to_purchase_pct), name:'View→Purchase %', yaxis:'y2', type:'scatter', mode:'lines+markers', line:{{color:'#34d399'}} }}
], {{...base, yaxis:{{title:'View→Cart %'}}, yaxis2:{{title:'View→Purchase %',overlaying:'y',side:'right'}}, legend:{{orientation:'h',y:1.12}}}}, {{responsive:true}});
const pts = {json.dumps(price_df.to_dict(orient='records'))};
Plotly.newPlot('f3', [
  {{ x:pts.map(d=>d.price_tier), y:pts.map(d=>d.cart_per_view_pct), name:'Cart / View %', type:'bar', marker:{{color:'#818cf8'}} }},
  {{ x:pts.map(d=>d.price_tier), y:pts.map(d=>d.purchase_per_view_pct), name:'Purchase / View %', type:'bar', marker:{{color:'#34d399'}} }}
], {{...base, barmode:'group', legend:{{orientation:'h',y:1.12}}}}, {{responsive:true}});
const brs = {json.dumps(brand_df.to_dict(orient='records'))}.reverse();
Plotly.newPlot('f4', [{{ y:brs.map(d=>d.brand), x:brs.map(d=>d.purchase_per_view_pct), type:'bar', orientation:'h', marker:{{color:'#fbbf24'}} }}], {{...base, margin:{{t:10,r:20,b:35,l:110}}}}, {{responsive:true}});
</script></body></html>"""
(REP_DIR / "funnel_dashboard.html").write_text(html, encoding="utf-8")
print("Funnel analysis complete! Summary:")
print(json.dumps(summary, indent=2))
