"""Design-stage power calculations for H1 (binomial share), H2 (listed-firm revenue noise) and H3 (alarm spillover).

No effect of attacks on revenue is estimated here, and the H3 coefficient is not estimated on the real event data.
H3 is a simulation: base rates come from the event file, all outcomes are simulated.
Output: results/power.json, data/listed_event_matches.csv
"""
import difflib
import json
import math
import os
import re
import sys
import time

import numpy as np
import pandas as pd
import requests
from scipy import stats

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVENTS = os.path.join(ROOT, "data", "events_coded.csv")
MATCHES = os.path.join(ROOT, "data", "listed_event_matches.csv")
OUT = os.path.join(ROOT, "results", "power.json")
UA = {"User-Agent": "research-client/1.0"}
SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc",
            "group", "holdings", "holding", "the", "llc", "lp", "llp", "sa", "nv", "ag", "se"}
ALPHA = 0.05
NREP = 2000         # simulated samples per setting
NPERM = 499         # circular shifts per sample
DAYS = 181          # Jan 1 to Jun 30 2027
WEEK_LEN = 7


# ---------- Part A: exact one-sided binomial test ----------
def part_a():
    out = {}
    for p in (0.55, 0.60, 0.63):
        found = {}
        for n in range(10, 5000):
            # binom.isf(a) is the smallest j with P(X > j) <= a, so the critical value is j + 1
            k = int(stats.binom.isf(ALPHA, n, 0.5)) + 1
            pw = float(stats.binom.sf(k - 1, n, p))
            for target in (0.8, 0.9):
                if target not in found and pw >= target:
                    found[target] = dict(n=n, critical_k=k, power=round(pw, 4))
            if len(found) == 2:
                break
        out[str(p)] = {"n_for_80pct": found.get(0.8), "n_for_90pct": found.get(0.9)}
    return out


# ---------- Part B: SEC listed-firm noise ----------
def fetch_json(url, tries=5):
    """GET with short retries; SEC answers rate limits with 403/429 HTML pages."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            last = repr(e)
        time.sleep(3)
    raise RuntimeError(f"{url}: {last} after {tries} tries")


def norm_name(s):
    s = str(s).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(t for t in s.split() if t not in SUFFIXES)


def fetch_frames():
    """Revenue frames for CY2023Q3..CY2025Q3, both tags. Returns {(tag, period): {cik: (value, entityName)}}."""
    tags = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"]
    periods = ["CY2023Q3", "CY2024Q3", "CY2025Q3"]
    data = {}
    for t in tags:
        for p in periods:
            js = fetch_json(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{t}/USD/{p}.json")
            data[(t, p)] = {d["cik"]: (d["val"], d.get("entityName", "")) for d in js["data"]
                            if d.get("val", 0) and d["val"] > 0}
    return tags, data


def part_b_matches(ev, data, tags):
    """Match event organisation/name to entityName values of firms reporting revenue in the frames.
    Only firms that report revenue in XBRL frames can match (coverage limit, stated in the output)."""
    index = {}
    for (t, p), dd in data.items():
        for cik, (_, nm) in dd.items():
            index.setdefault(norm_name(nm), {}).setdefault(cik, nm)
    titles = list(index.keys())
    f = ev[(ev.disruption == 1) & ev.cyber_status.isin(["confirmed", "suspected"])
           & ev.stop_type.isin(["self_initiated", "mixed", "forced", "unclear"])].copy()
    rows, near = [], []
    for _, r in f.iterrows():
        hit, how = None, None
        for col in ("organisation", "name"):
            key = norm_name(r[col])
            if key and key in index:
                hit, how = index[key], f"exact_{col}"
                break
        if hit is None:
            best = None
            for col in ("organisation", "name"):
                key = norm_name(r[col])
                for t in difflib.get_close_matches(key, titles, n=1, cutoff=0.9) if key else []:
                    sc = difflib.SequenceMatcher(None, key, t).ratio()
                    if best is None or sc > best[0]:
                        best = (sc, t)
            if best:
                ciks = index[best[1]]
                near.append(dict(id=r["id"], organisation=r["organisation"], stop_type=r["stop_type"],
                                 sec_title=list(ciks.values())[0], cik=list(ciks)[0],
                                 similarity=round(best[0], 3)))
            continue
        if len(hit) > 1:
            near.append(dict(id=r["id"], organisation=r["organisation"], stop_type=r["stop_type"],
                             sec_title="AMBIGUOUS: " + "; ".join(hit.values()), cik=None, similarity=1.0))
            continue
        cik, nm = next(iter(hit.items()))
        rows.append(dict(id=r["id"], organisation=r["organisation"], cik=int(cik), sec_title=nm,
                         stop_type=r["stop_type"], match_type=how))
    m = pd.DataFrame(rows, columns=["id", "organisation", "cik", "sec_title", "stop_type", "match_type"])
    m.to_csv(MATCHES, index=False)
    return f, m, pd.DataFrame(near)


def part_b_noise(data, tags):
    ciks = set()
    for t in tags:
        ciks |= set(data[(t, "CY2025Q3")])
    recs = []
    for c in ciks:
        tag = next((t for t in tags if c in data[(t, "CY2025Q3")] and c in data[(t, "CY2024Q3")]), None)
        if tag is None:
            continue
        v25, v24 = data[(tag, "CY2025Q3")][c][0], data[(tag, "CY2024Q3")][c][0]
        v23 = data[(tag, "CY2023Q3")][c][0] if c in data[(tag, "CY2023Q3")] else None
        recs.append(dict(cik=c, tag=tag, rev25=v25, rev24=v24, rev23=v23))
    d = pd.DataFrame(recs)
    d = d[d.rev25 >= 50e6].copy()
    d["g25"] = np.log(d.rev25 / d.rev24)
    d["g24"] = np.where(d.rev23.notna(), np.log(d.rev24 / d.rev23.fillna(1)), np.nan)
    raw = d.g25.values
    lag = d.dropna(subset=["g24"])
    slope, icpt = np.polyfit(lag.g24, lag.g25, 1)
    x = (lag.g25 - (icpt + slope * lag.g24)).values
    lo, hi = np.percentile(x, [1, 99])
    return dict(
        universe_n_rev_ge_50m=int(len(d)),
        raw_growth_sd=float(np.std(raw, ddof=1)),
        raw_growth_iqr_over_1349=float((np.percentile(raw, 75) - np.percentile(raw, 25)) / 1.349),
        residual_n=int(len(x)),
        residual_slope_on_lag=float(slope),
        residual_sd=float(np.std(x, ddof=1)),
        residual_sd_winsor_1_99=float(np.std(np.clip(x, lo, hi), ddof=1)),
        residual_iqr_over_1349=float((np.percentile(x, 75) - np.percentile(x, 25)) / 1.349),
        tag_counts=d.tag.value_counts().to_dict(),
    )


# ---------- Part C: H3 spillover simulation ----------
def cell_rates(ev):
    ev = ev.copy()
    ev["start"] = ev["start"].fillna("")
    win = ev[(ev.start >= "2026-11-01") & (ev.start <= "2026-12-28")]
    ndays = (pd.Timestamp("2026-12-28") - pd.Timestamp("2026-11-01")).days + 1
    cells = ev[["sector", "region"]].drop_duplicates().sort_values(["sector", "region"]).values.tolist()
    att = win[win.cyber_status == "confirmed"].groupby(["sector", "region"]).size()
    out = win[(win.stop_type == "self_initiated") & win.cyber_status.isin(["suspected", "unknown"])] \
        .groupby(["sector", "region"]).size()
    rows = []
    for s, r in cells:
        rows.append(dict(sector=s, region=r, lam=att.get((s, r), 0) / ndays, base=out.get((s, r), 0) / ndays))
    t = pd.DataFrame(rows)
    return t, ndays


def h3_rejections(lam, base, rr, reps, rng):
    """Share of simulated samples in which the randomisation test rejects at 5%, two-sided.

    Statistic: score of a Poisson model with cell and week effects, sum(z * (y - fitted under no effect)).
    With two-way effects the null fit has a closed form (row total * column total / grand total).
    Null distribution: independent circular shifts of z within cells, all shifts obtained at once by FFT.
    """
    b, cells = math.log(rr) / math.log(2), len(lam)
    week = np.arange(DAYS) // WEEK_LEN
    size = np.bincount(week)
    hits, outcomes = 0, 0
    for _ in range(reps):
        a = rng.poisson(lam[:, None], size=(cells, DAYS + WEEK_LEN))
        cs = np.concatenate([np.zeros((cells, 1)), np.cumsum(a, axis=1)], axis=1)
        t = np.arange(DAYS)
        z = np.log1p(cs[:, t + WEEK_LEN] - cs[:, t])        # attacks in the previous 7 days
        y = rng.poisson(base[:, None] * np.exp(b * (z - z.mean(axis=1, keepdims=True))))
        outcomes += y.sum()
        if y.sum() == 0:
            continue
        by_day = (np.bincount(week, weights=y.sum(axis=0)) / size)[week]
        resid = y - y.sum(axis=1, keepdims=True) * by_day / y.sum()
        shifted = np.fft.irfft(np.fft.rfft(resid, axis=1) * np.conj(np.fft.rfft(z, axis=1)), n=DAYS, axis=1)
        obs = shifted[:, 0].sum()
        draws = shifted[np.arange(cells), rng.integers(1, DAYS, size=(NPERM, cells))].sum(axis=1)
        hits += (1 + (np.abs(draws) >= abs(obs) - 1e-9).sum()) / (NPERM + 1) <= ALPHA
    return hits / reps, outcomes / reps


def part_c(rates):
    u = rates[rates.base > 0]
    lam, base = u.lam.to_numpy(), u.base.to_numpy()
    rng = np.random.default_rng(20270101)
    power = {}
    for scale in (1, 3, 10):                                # 1 = the sample as planned; 3 and 10 = more cells
        power[f"cells_x{scale}"] = {}
        for rr in (1.0, 1.25, 1.5, 2.0, 3.0):
            share, n = h3_rejections(np.tile(lam, scale), np.tile(base, scale), rr, NREP, rng)
            power[f"cells_x{scale}"][f"rate_ratio_{rr}"] = dict(rejects=round(share, 3), mean_outcomes=round(n, 1))
    return dict(usable_cells=len(u), expected_outcomes=round(float(base.sum() * DAYS), 1), reps=NREP, permutations=NPERM,
                note="rate_ratio_1.0 is the size of the test and should be close to 0.05", power=power)


def main():
    t0 = time.time()
    ev = pd.read_csv(EVENTS)
    result = {"part_a_binomial": part_a()}
    # Part B
    try:
        tags, data = fetch_frames()
        f, m, near = part_b_matches(ev, data, tags)
        counts = m.stop_type.value_counts().to_dict()
        noise = part_b_noise(data, tags)
        N = int(len(m))
        mde = {}
        for key in ("residual_sd", "residual_sd_winsor_1_99", "residual_iqr_over_1349"):
            sd = noise[key]
            mde[key] = {str(n): round(2.8 * sd / math.sqrt(n), 5) for n in sorted({N, 25, 50, 100, 200}) if n > 0}
        result["part_b_listed_revenue"] = dict(
            matching_scope="firms reporting revenue in XBRL frames CY2023Q3-CY2025Q3 (entityName index); "
                           "company_tickers.json not used (403 from www.sec.gov)",
            candidate_events=int(len(f)), candidate_stop_type_counts=f.stop_type.value_counts().to_dict(),
            exact_matches=N, matched_stop_type_counts=counts, near_miss_for_review=near.to_dict("records"),
            noise=noise, mde_2p8_sd_over_sqrt_n=mde)
        print("Part B candidates:", len(f), "exact matches:", N, counts)
        print("Near misses (review):")
        print(near.to_string(index=False) if len(near) else "none")
        print("Matched list:")
        print(m.to_string(index=False) if N else "none")
        print("Noise:", json.dumps(noise, indent=1))
    except Exception as e:  # report, do not invent
        result["part_b_listed_revenue"] = {"error": str(e)}
        print("Part B FAILED:", e)
    # Part C
    rates, ndays = cell_rates(ev)
    result["part_c_h3_simulation"] = part_c(rates)
    result["part_c_h3_simulation"]["rate_window"] = dict(start="2026-11-01", end="2026-12-28", days=ndays)
    result["runtime_seconds"] = round(time.time() - t0, 1)
    json.dump(result, open(OUT, "w"), indent=2, default=str)
    print(json.dumps(result["part_a_binomial"], indent=1))
    print(json.dumps({k: v for k, v in result["part_c_h3_simulation"].items() if k != "cells"}, indent=1))
    print("runtime", result["runtime_seconds"], "s")


if __name__ == "__main__":
    main()
