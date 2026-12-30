"""Smallest revenue effect that the registered H2 test could detect, by simulation with placebo events.

Follows docs/preregistration.md: year-on-year log growth in quarterly revenue, winsorised at 1% and 99%, four
quarters before and four after, matched controls, average of quarters 0 to 3. Two simplifications: controls are
matched on size only, because the SEC frames carry no industry code, and only firms reporting to the SEC are used.
All quarters end before October 2025, so nothing here is an outcome of the 2026 events. Output: results/h2_power.json
"""
import importlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
fetch_json = importlib.import_module("08_power").fetch_json
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"]
QUARTERS = [f"CY{y}Q{q}" for y in range(2021, 2026) for q in range(1, 5) if (y, q) <= (2025, 3)]
YEARS = [f"CY{y}" for y in range(2021, 2025)]
MIN_REVENUE, CONTROLS, REPS, SEED = 50e6, 5, 4000, 20261230
SIZES = [47, 50, 100, 200, 400]


def load():
    jobs = [(t, p) for t in TAGS for p in QUARTERS + YEARS]
    with ThreadPoolExecutor(4) as ex:                    # below the SEC limit of ten requests a second
        got = ex.map(lambda j: fetch_json(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{j[0]}/USD/{j[1]}.json"), jobs)
        tables = {j: {d["cik"]: d["val"] for d in g["data"] if d.get("val", 0) > 0} for j, g in zip(jobs, got)}
    panels = []
    for t in TAGS:
        x = pd.DataFrame({p: pd.Series(tables[(t, p)], dtype=float) for p in QUARTERS + YEARS})
        for y in range(2021, 2025):                      # fourth quarters are often reported only within the year
            q4 = x[f"CY{y}"] - x[[f"CY{y}Q{q}" for q in (1, 2, 3)]].sum(axis=1, min_count=3)
            x[f"CY{y}Q4"] = x[f"CY{y}Q4"].fillna(q4.where(q4 > 0))
        panels.append(x[QUARTERS])
    first, second = panels
    best = first.notna().sum(axis=1).reindex(first.index.union(second.index), fill_value=0) >= \
        second.notna().sum(axis=1).reindex(first.index.union(second.index), fill_value=0)
    return pd.concat([first.loc[[i for i in first.index if best[i]]], second.loc[[i for i in second.index if not best[i]]]])


def placebo(rev, floor):
    """Change in growth around every possible event quarter, minus the mean change of the nearest firms in size."""
    logs = np.log(rev)
    growth = pd.DataFrame(logs.values[:, 4:] - logs.values[:, :-4], index=rev.index, columns=QUARTERS[4:])
    lo, hi = np.nanpercentile(growth.values, [1, 99])
    diffs, events = [], []
    for k in range(4, growth.shape[1] - 3):              # k = quarter of the placebo event
        w = growth.iloc[:, k - 4:k + 4]
        size = rev[QUARTERS[4:][k - 1]]
        w = w[w.notna().all(axis=1) & (size >= floor)].clip(lo, hi)
        s = np.log(size[w.index]).sort_values()
        w = w.loc[s.index].values
        change = w[:, 4:].mean(axis=1) - w[:, :4].mean(axis=1)
        for i in range(len(w)):                          # nearest firms in size
            near = np.argsort(np.abs(s.values - s.values[i]), kind="stable")
            near = near[near != i][:CONTROLS]
            diffs.append(change[i] - change[near].mean())
        events.append(len(w))
    return np.array(diffs), events


def main():
    rev = load()
    d, events = placebo(rev, MIN_REVENUE)
    sd = float(d.std(ddof=1))
    rng = np.random.default_rng(SEED)
    out = {}
    for n in SIZES:
        def power(eff):
            x = rng.choice(d, (REPS, n)) - d.mean() - eff
            t = x.mean(axis=1) / (x.std(axis=1, ddof=1) / np.sqrt(n))
            return float((np.abs(t) > stats.t.ppf(0.975, n - 1)).mean())
        a, b = 0.0, 1.0
        for _ in range(14):
            m = (a + b) / 2
            a, b = (a, m) if power(m) >= 0.8 else (m, b)
        out[str(n)] = dict(mde_log=round(b, 4), mde_pct=round(100 * (1 - np.exp(-b)), 1),
                           days_of_yearly_sales=round(365 * (1 - np.exp(-b)), 1), size_of_test=round(power(0.0), 3))
    larger = {}
    for floor in (1e9, 20e9):                            # normal approximation, for comparison
        x, _ = placebo(rev, floor)
        larger[f"quarterly revenue above USD {floor / 1e9:.0f} billion"] = dict(
            placebo_events=len(x), mde_pct_100_firms=round(100 * (1 - np.exp(-0.28 * x.std(ddof=1))), 1))
    loss = {f"{days} days, half of sales lost, whole firm": round(100 * days * 0.5 / 365, 2) for days in (5, 14, 30)}
    res = dict(quarters=f"{QUARTERS[0]} to {QUARTERS[-1]}", placebo_events=len(d), firms_per_event_quarter=events,
               sd_of_matched_change=round(sd, 4), smallest_detectable_fall=out, larger_firms=larger, loss_as_pct_of_yearly_sales=loss)
    json.dump(res, open(os.path.join(ROOT, "results", "h2_power.json"), "w"), indent=2)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
