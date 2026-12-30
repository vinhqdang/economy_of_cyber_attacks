"""Exploratory case study: services taken offline after the PHP flaws of 21 October 2026. Not pre-registered.

Input: data/php_shutdowns.csv, facts taken from the archived list at https://phpvulnerabilities.app/outages/
(last updated 30 October 2026, 11:55 UTC). Listing a service there does not mean that it was breached.
Downtime is right-censored: many services had not been reported back when the list was last checked. The main
estimate is Kaplan-Meier, which assumes that these services behave like the rest. The shortest and longest versions
drop that assumption and give the limits consistent with the list (see durations()).
Column outcome: what the organisation had said by 30 October about its own security, coded twice from excerpts
of the text of the list (outcome_pass_a, outcome_pass_b; "found" and "other" as in the passes) and then reconciled. "incident" in the
reconciled column covers any unauthorised access or attack on the organisation reported at that time, whatever its cause.
Outputs: results/php_shutdowns.json, results/fig_php.png
"""
import json
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results")
PATCH = pd.Timestamp("2026-10-21T14:00Z")
CLOSED = pd.Timestamp("2026-10-30T11:55Z")          # last update of the list
OFFSET = {"JP": 9}                                   # hours ahead of UTC; 2 (central Europe) elsewhere


def bounds(text, country):
    """Earliest and latest UTC time consistent with an entry; a bare date may be a local or a UTC date."""
    if text == "":
        return pd.NaT, pd.NaT
    t = pd.Timestamp(text, tz="UTC") if len(text) == 10 else pd.Timestamp(text)
    if len(text) > 10:
        return t, t
    return t - pd.Timedelta(hours=OFFSET.get(country, 2)), t + pd.Timedelta(hours=24)


def km(hours, event):
    """Kaplan-Meier survival: distinct event times and the share still offline just after each."""
    hours, event = np.asarray(hours, float), np.asarray(event, bool)
    t = np.unique(hours[event])
    at_risk = np.array([(hours >= x).sum() for x in t])
    ended = np.array([((hours == x) & event).sum() for x in t])
    return t, np.cumprod(1 - ended / at_risk)


def quantile(t, s, q):
    hit = np.flatnonzero(s <= 1 - q + 1e-12)
    return round(float(t[hit[0]]), 1) if len(hit) else None


def still_off(t, s, h):
    k = np.searchsorted(t, h, side="right")
    return round(100 * float(s[k - 1] if k else 1.0), 1)


def durations(d, version):
    """Hours offline and whether the end is treated as known. Services only partly back count as not yet back.

    mid:      dates without a time at their midpoint; unfinished stops censored at the last check
    shortest: latest start, earliest return; every unfinished stop ends right after the last check
    longest:  earliest start, latest return; unfinished stops never end
    """
    lo_s, hi_s = zip(*[bounds(a, c) for a, c in zip(d.start, d.country)])
    lo_e, hi_e = zip(*[bounds(a if s == "back" else "", c) for a, c, s in zip(d.end, d.country, d.status)])
    lo_s, hi_s, lo_e, hi_e = (pd.Series(pd.to_datetime(x, utc=True), index=d.index) for x in (lo_s, hi_s, lo_e, hi_e))
    hi_s, hi_e = hi_s.clip(upper=CLOSED), hi_e.clip(upper=CLOSED)
    seen = pd.to_datetime(d.last_checked.where(d.last_checked != "", None), utc=True).fillna(hi_s).clip(upper=CLOSED)
    back = d.status.eq("back")
    a = {"mid": lo_s + (hi_s - lo_s) / 2, "shortest": hi_s, "longest": lo_s}[version]
    b = {"mid": lo_e + (hi_e - lo_e) / 2, "shortest": lo_e, "longest": hi_e}[version]
    h = (b.where(back, seen) - a).dt.total_seconds().clip(lower=0) / 3600
    if version == "longest":
        h = h.where(back, np.inf)
    return h, (back | True if version == "shortest" else back)


def summary(d, version="mid"):
    h, e = durations(d, version)
    t, s = km(h, e)
    return {"n": len(d), "seen_back": int(d.status.eq("back").sum()), "median_h": quantile(t, s, .5), "p75_h": quantile(t, s, .75),
            "still_off_pct": {f"{x}h": still_off(t, s, x) for x in (6, 24, 72, 168)}}


def main():
    d = pd.read_csv(os.path.join(ROOT, "data", "php_shutdowns.csv"), keep_default_na=False)
    n = len(d)
    out = {"n": n, "status": d.status.value_counts().to_dict(), "type": d.type.value_counts().to_dict(),
           "country": d.country.replace("", "not given").value_counts().head(8).to_dict(),
           "japan_pct": round(100 * d.country.eq("JP").mean(), 1),
           "start_day": d.start.str[:10].value_counts().sort_index().to_dict()}

    clock = d.start.str.len() > 10
    start = pd.to_datetime(d.start.where(clock, None), utc=True)
    first_day_only = ~clock & d.start.eq("2026-10-21")
    out["before_fix"] = {"yes": int((start < PATCH).sum()), "unclear": int(first_day_only.sum()),
                         "recorded_after": int(n - (start < PATCH).sum() - first_day_only.sum())}

    out["downtime"] = {v: summary(d, v) for v in ("mid", "shortest", "longest")}
    both = d[clock & (d.end.str.len() > 10) & d.status.eq("back")]
    h = durations(both, "mid")[0]
    out["downtime"]["clock_times_only_no_censoring"] = {"n": len(both), "median_h": round(float(h.median()), 1),
                                                        "p75_h": round(float(h.quantile(.75)), 1)}
    groups = {"Japan": d[d.country == "JP"], "elsewhere": d[d.country != "JP"], "government": d[d.type == "government"],
              "other owners": d[d.type != "government"], "before the fix": d[start < PATCH],
              "21-22 October": d[d.start.str[:10] <= "2026-10-22"], "from 23 October": d[d.start.str[:10] > "2026-10-22"]}
    out["downtime_by_group"] = {k: summary(g) for k, g in groups.items()}
    for k in ("Japan", "elsewhere"):
        out["downtime_by_group"][k]["median_limits_h"] = [summary(groups[k], v)["median_h"] for v in ("shortest", "longest")]

    said = d[d.outcome != "no_statement"]
    out["outcome"] = {"counts": d.outcome.value_counts().to_dict(), "said_anything": len(said),
                      "by_status": pd.crosstab(d.outcome, d.status).to_dict("index")}
    a, b = d.outcome_pass_a, d.outcome_pass_b
    pe = sum((a == k).mean() * (b == k).mean() for k in set(a) | set(b))
    po = (a == b).mean()
    out["outcome"]["coding"] = {"rows_read_twice": n, "agreement_pct": round(100 * po, 1),
                                "kappa": round((po - pe) / (1 - pe), 2)}
    # Cutoff rule of Khurana et al.: stop if p > V * hours * q / B, with their V = 1,500, q = 0.5, B = 1,000,000 USD
    dt = out["downtime"]
    hours = {"assumed_by_khurana": 6, "clock_times_only": dt["clock_times_only_no_censoring"]["median_h"],
             **{v: dt[v]["median_h"] for v in ("shortest", "mid", "longest")}}
    out["cutoff_pct"] = {k: round(100 * 1500 * v * .5 / 1e6, 2) for k, v in hours.items()}
    json.dump(out, open(os.path.join(RES, "php_shutdowns.json"), "w"), indent=2)
    print(json.dumps(out, indent=1))

    fig, ax = plt.subplots(figsize=(6.3, 3.3))
    lo, hi = [km(*durations(d, v)) for v in ("shortest", "longest")]
    grid = np.linspace(0, 192, 1500)
    curve = lambda ts: np.array([still_off(*ts, g) for g in grid])  # noqa: E731
    ax.fill_between(grid, curve(lo), curve(hi), color="#1f4e79", alpha=.15, lw=0, label="Limits consistent with the list")
    ax.plot(grid, curve(km(*durations(d, "mid"))), color="#1f4e79", lw=1.8, label="Kaplan-Meier estimate")
    ax.set(xlabel="Hours since going offline", ylabel="Still offline or limited (%)", xlim=(0, 192), ylim=(0, 100),
           xticks=range(0, 193, 24))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(RES, "fig_php.png"), dpi=300)


if __name__ == "__main__":
    main()
