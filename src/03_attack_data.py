"""
03_attack_data.py -- ransomware leak-site victims (2022-01 .. 2026-12) and an outcome-only power check.

1. Raw monthly files data/raw/YYYYMM.json: copied from the session scratch cache when present,
   otherwise downloaded from https://api.ransomware.live/v2/victims/YYYY/MM. Raw files are gitignored.
2. Victims are assigned to months by `attackdate` (UTC). Only exact repeats of
   (claim_url, victim, group, attackdate) are dropped: claim_url alone is often a page shared by many
   victims. Victim names are used in memory for this check and never written out.
   Group "first seen" = earliest attackdate of the group in the full file set (from 2021-12).
   For a victim in month m with group first seen in month f, age = m - f (months):
     incumbent  : age >= 12   (group first seen >= 12 months before the month)
     newer3     : 1 <= age <= 3 (first seen in the previous 3 months)
     newer      : age < 12    (everything that is not incumbent)
   Only information up to month m is used to classify a victim as incumbent or not.
   Outputs: data/ransomware_country_sector_month.csv, data/ransomware_month.csv
3. Q4 2026 (1 Oct - 29 Dec, data cut) vs Q4 2025 and vs Q3 2026, total and incumbents-only.
   December 2026 is partial (through 29 Dec).
4. Power check using outcome data only (no attack effect is estimated or reported):
   Eurostat monthly manufacturing production index (sts_inpr_m, SCA, I21, NACE C), EU27,
   monthly log differences, two-way (country and month) demeaning. Regressor: Manufacturing
   victims per country-month, FE-residualised and standardised. SE from 500 permutations of the
   attack series across countries (placebo coefficients). MDE = 2.8 * SE (80% power, 5% two-sided).
   The coefficient on the actual attack series is never computed.
5. Figure results/fig_monthly_victims.png (300 dpi).

Outputs also: data/eurostat_ip_C.csv, results/attack_data_summary.json.
"""

import glob
import json
import os
import shutil
import sys

import numpy as np
import pandas as pd
import requests
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
RES = os.path.join(ROOT, "results")
SCRATCH = os.environ.get("RL_CACHE_DIR", "")   # optional folder holding YYYYMM.json; otherwise download
os.makedirs(RAW, exist_ok=True)
os.makedirs(RES, exist_ok=True)

MONTHS = pd.period_range("2022-01", "2026-12", freq="M")
DATA_CUTOFF = pd.Timestamp("2026-12-29")
RL_URL = "https://api.ransomware.live/v2/victims/{y}/{m}"
EUROSTAT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_inpr_m"
                "?s_adj=SCA&unit=I21&nace_r2=C&sinceTimePeriod=2022-01")
EU27 = ["AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "EL", "HU", "IE", "IT",
        "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"]
N_PERM = 500
SEED = 20260101
MISSING = "(missing)"


def mi(p):
    """Integer month index for a monthly Period (or Timestamp)."""
    return p.year * 12 + p.month


# ---------------------------------------------------------------- 1. raw files
def ensure_raw():
    copied, downloaded = 0, 0
    for p in MONTHS:
        ym = p.strftime("%Y%m")
        dst = os.path.join(RAW, f"{ym}.json")
        if os.path.exists(dst):
            continue
        src = os.path.join(SCRATCH, f"{ym}.json") if SCRATCH else ""
        if src and os.path.exists(src):
            shutil.copy(src, dst)
            copied += 1
            continue
        r = requests.get(RL_URL.format(y=p.year, m=p.month), timeout=120)
        r.raise_for_status()
        with open(dst, "wb") as fh:
            fh.write(r.content)
        downloaded += 1
    return copied, downloaded


# ---------------------------------------------------------------- 2. victims
def load_victims():
    rows = []
    for p in MONTHS:
        path = os.path.join(RAW, f"{p.strftime('%Y%m')}.json")
        if not os.path.exists(path):
            sys.exit(f"STOP: missing raw file {path}")
        with open(path) as fh:
            for r in json.load(fh):
                rows.append({
                    "victim": r.get("victim"),   # dropped after the duplicate check
                    "file_month": p.strftime("%Y-%m"),
                    "attackdate": r.get("attackdate"),
                    "discovered": r.get("discovered"),
                    "claim_url": r.get("claim_url"),
                    "country": (r.get("country") or "").strip(),
                    "activity": (r.get("activity") or "").strip(),
                    "group": (r.get("group") or "").strip(),
                })
    df = pd.DataFrame(rows)
    n_raw = len(df)
    df = df.drop_duplicates(["claim_url", "victim", "group", "attackdate"]).drop(columns="victim")
    n_dedup = n_raw - len(df)
    df["ad"] = pd.to_datetime(df["attackdate"], utc=True, format="ISO8601", errors="coerce").dt.tz_localize(None)
    n_bad_date = int(df["ad"].isna().sum())
    df = df[df["ad"].notna()].copy()
    df["date"] = df["ad"].dt.normalize()
    df["month"] = df["ad"].dt.to_period("M")
    df["country"] = df["country"].replace("", MISSING)
    anomalies = None
    if df["discovered"].notna().any():
        disc = pd.to_datetime(df["discovered"], utc=True, format="ISO8601", errors="coerce").dt.tz_localize(None)
        anomalies = int(((df["ad"] - disc).dt.days > 1).sum())
    stats = {"raw_records": n_raw, "duplicates_dropped": int(n_dedup), "unparseable_attackdate": n_bad_date,
             "attackdate_after_discovered_by_over_1_day": anomalies,
             "file_month_equals_attack_month_share": round(float((df["file_month"] == df["month"].astype(str)).mean()), 4),
             "records_after_cutoff": int((df["date"] > DATA_CUTOFF).sum()),
             "max_attackdate": str(df["ad"].max())}
    return df, stats


def add_age_flags(df):
    fs = df.groupby("group")["month"].min()
    df["first_seen"] = df["group"].map(fs)
    df["age"] = df["month"].map(mi) - df["first_seen"].map(mi)
    df["incumbent"] = df["age"] >= 12
    df["newer3"] = (df["age"] >= 1) & (df["age"] <= 3)
    return df


# ---------------------------------------------------------------- 3. aggregates and comparisons
def monthly_tables(df):
    d = df[df["month"].isin(MONTHS)]
    m = d.groupby("month").agg(
        victims=("group", "size"),
        groups=("group", "nunique"),
        victims_newer3=("newer3", "sum"),
        victims_incumbent12=("incumbent", "sum"),
        share_missing_country=("country", lambda s: float((s == MISSING).mean())),
    ).reindex(MONTHS)
    m.index = m.index.strftime("%Y-%m")
    m.index.name = "month"
    m = m.reset_index()
    m["victims_newer3"] = m["victims_newer3"].astype(int)
    m["victims_incumbent12"] = m["victims_incumbent12"].astype(int)
    m["share_missing_country"] = m["share_missing_country"].round(4)
    cs = d.assign(country=d["country"]).groupby(["month", "country", "activity"]).agg(
        group_count=("group", "nunique"), n_victims=("group", "size")).reset_index()
    cs["month"] = cs["month"].astype(str)
    return m, cs


def window_stats(df, start, end):
    d = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
    d = d[d["month"].isin(MONTHS)]
    days = (min(pd.Timestamp(end), DATA_CUTOFF) - pd.Timestamp(start)).days + 1
    tot = len(d)
    inc = int(d["incumbent"].sum())
    return {"start": start, "end": str(min(pd.Timestamp(end), DATA_CUTOFF).date()), "days": days,
            "victims_total": tot, "victims_incumbent": inc,
            "per_day_total": round(tot / days, 2), "per_day_incumbent": round(inc / days, 2),
            "groups_total": int(d["group"].nunique())}


def comparisons(df):
    windows = {
        "Q4 2026 (1 Oct - 29 Dec, Dec partial)": ("2026-10-01", "2026-12-31"),
        "Q4 2025 (full quarter)": ("2025-10-01", "2025-12-31"),
        "Q3 2026 (full quarter)": ("2026-07-01", "2026-09-30"),
        "1 Oct - 29 Dec 2025": ("2025-10-01", "2025-12-29"),
        "1 Oct - 29 Dec 2026": ("2026-10-01", "2026-12-29"),
    }
    out = {k: window_stats(df, *v) for k, v in windows.items()}
    return out


def pct(a, b):
    return round(100 * (a / b - 1), 1)


# ---------------------------------------------------------------- 4. Eurostat and power
def fetch_eurostat():
    r = requests.get(EUROSTAT_URL, timeout=180)
    r.raise_for_status()
    js = r.json()
    ids = js["id"]
    sizes = js["size"]
    dims = js["dimension"]
    labels = {}
    for dname in ids:
        cats = dims[dname]["category"]["index"]
        if isinstance(cats, list):
            inv = {i: c for i, c in enumerate(cats)}
        else:
            inv = {pos: code for code, pos in cats.items()}
        labels[dname] = inv
    vals = js["value"]
    items = vals.items() if isinstance(vals, dict) else enumerate(vals)
    recs = []
    for k, v in items:
        if v is None:
            continue
        k = int(k)
        idx = {}
        for dname, size in zip(reversed(ids), reversed(sizes)):
            idx[dname] = k % size
            k //= size
        rec = {dname: labels[dname][idx[dname]] for dname in ids}
        rec["value"] = float(v)
        recs.append(rec)
    df = pd.DataFrame(recs)
    df = df[df["geo"].isin(EU27)].copy()
    df["country"] = df["geo"].replace({"EL": "GR"})
    df["month"] = pd.PeriodIndex(df["time"], freq="M")
    out = df[["geo", "country", "time", "value"]].rename(columns={"geo": "eurostat_geo", "time": "month_label"})
    out = out.sort_values(["country", "month_label"]).reset_index(drop=True)
    return out, sorted(df["geo"].unique().tolist())


def residualize(X):
    """Two-way (country, month) demeaning for a balanced N x T panel."""
    return X - X.mean(axis=1, keepdims=True) - X.mean(axis=0, keepdims=True) + X.mean()


def power_check(ip_long, df):
    ip = ip_long.pivot(index="country", columns="month_label", values="value")
    ip = ip.dropna(how="any")                      # keep countries with complete series
    months = list(ip.columns)
    dlog = np.log(ip.values)
    dlog = np.diff(dlog, axis=1)                   # months 2nd .. last
    dl_months = months[1:]
    countries = list(ip.index)
    N, T = dlog.shape
    # attacks: manufacturing victims, EU27 countries, same months, balanced
    man = df[(df["activity"] == "Manufacturing") & (df["country"].isin(countries))]
    cnt = man.groupby(["country", man["month"].astype(str)]).size()
    A = np.zeros((N, T))
    for i, c in enumerate(countries):
        for t, mth in enumerate(dl_months):
            A[i, t] = cnt.get((c, mth), 0)
    dof = N * T - N - T + 1
    y_res = residualize(dlog)
    sd_y = np.sqrt((y_res ** 2).sum() / dof)
    A_res = residualize(A)
    sd_A = np.sqrt((A_res ** 2).sum() / dof)
    z = A_res / sd_A
    rng = np.random.default_rng(SEED)
    betas = np.empty(N_PERM)
    for k in range(N_PERM):
        perm = rng.permutation(N)
        zp = residualize(A[perm]) / sd_A
        betas[k] = (y_res * zp).sum() / (zp ** 2).sum()
    se = float(betas.std(ddof=1))
    mde_sd = 2.8 * se
    mde_victim_pct = 100 * mde_sd / sd_A
    return {
        "N_countries": N, "N_months_dlog": T, "months_range": [dl_months[0], dl_months[-1]],
        "countries_dropped_incomplete_IP": sorted(set(ip_long["country"].unique()) - set(countries)),
        "dlog_residual_sd": round(float(sd_y), 5),
        "dlog_residual_sd_note": "sqrt(RSS/(NT-N-T+1)) after two-way demeaning; log points",
        "manufacturing_victims_resid_sd_per_victim": round(float(sd_A), 4),
        "manufacturing_victims_total_in_sample": int(A.sum()),
        "placebo_permutations": N_PERM,
        "placebo_coef_mean": float(betas.mean()),
        "placebo_SE_per_SD_of_victims": se,
        "MDE_80pct_5pct_per_SD_of_victims": mde_sd,
        "MDE_per_additional_victim_pct_of_monthly_output": mde_victim_pct,
        "note": "MDE in % of the monthly manufacturing production index, log points x 100. "
                "The coefficient on the actual attack series is not computed or reported.",
    }


# ---------------------------------------------------------------- 5. figure
def figure(month_df, path):
    # Group age is undefined for 2022: the data start in 2022-01, so no group can be 12 months old.
    m = month_df[month_df["month"] >= "2023-01"].reset_index(drop=True)
    x = pd.PeriodIndex(m["month"], freq="M").to_timestamp()
    inc = m["victims_incumbent12"].values
    newer = m["victims"].values - inc
    fig, ax = plt.subplots(figsize=(11, 5))
    w = 25
    ax.bar(x, inc, width=w, color="#1f4e79", label="Incumbent groups (first seen 12+ months earlier)")
    ax.bar(x, newer, width=w, bottom=inc, color="#e08a1e", label="Newer groups (first seen < 12 months earlier)")
    last = x[-1]
    ax.bar([last], [inc[-1]], width=w, color="white", edgecolor="#1f4e79", hatch="///", linewidth=0.8)
    ax.bar([last], [newer[-1]], width=w, bottom=[inc[-1]], color="white", edgecolor="#e08a1e", hatch="///",
           linewidth=0.8)
    ax.annotate("Dec 2026 partial\n(data to 29 Dec)", xy=(last, m["victims"].values[-1]),
                xytext=(-120, 20), textcoords="offset points", fontsize=9,
                arrowprops=dict(arrowstyle="-", lw=0.6, color="0.3"))
    ax.set_ylim(0, max(m["victims"].max() * 1.12, 10))
    ax.set_ylabel("Victims posted on leak sites (by attack date month)")
    ax.set_title("Monthly ransomware leak-site victims by group age, 2023-2026")
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color="0.9")
    ax.set_axisbelow(True)
    fig.text(0.01, 0.01, "Source: ransomware.live. Unverified claims by criminal groups. Series starts in 2022, so early group ages are understated.",
             fontsize=7.5, color="0.35")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main():
    copied, downloaded = ensure_raw()
    print(f"Raw files: copied {copied} from scratch, downloaded {downloaded}; total {len(glob.glob(RAW + '/*.json'))}")

    df, vstats = load_victims()
    df = add_age_flags(df)
    print("Victim records:", json.dumps(vstats))

    m, cs = monthly_tables(df)
    m.to_csv(os.path.join(DATA, "ransomware_month.csv"), index=False)
    cs.to_csv(os.path.join(DATA, "ransomware_country_sector_month.csv"), index=False)
    print("\nMonthly table: %d months, %d country-sector-month rows" % (len(m), len(cs)))
    print(m.tail(6).to_string(index=False))

    comp = comparisons(df)
    print("\nWindow comparisons (incumbents = groups first seen >= 12 months before the victim's month):")
    print("%-40s %8s %8s %10s %10s %6s" % ("window", "total", "incumb.", "tot/day", "inc/day", "days"))
    for k, v in comp.items():
        print("%-40s %8d %8d %10.2f %10.2f %6d" % (k, v["victims_total"], v["victims_incumbent"],
                                                  v["per_day_total"], v["per_day_incumbent"], v["days"]))
    q4_26, q4_25, q3_26 = comp["Q4 2026 (1 Oct - 29 Dec, Dec partial)"], comp["Q4 2025 (full quarter)"], comp["Q3 2026 (full quarter)"]
    d_26_25, d_1229_25, d_1229_26 = comp["Q4 2026 (1 Oct - 29 Dec, Dec partial)"], comp["1 Oct - 29 Dec 2025"], comp["1 Oct - 29 Dec 2026"]
    changes = {
        "Q4 2026 vs Q4 2025 total % (count)": pct(q4_26["victims_total"], q4_25["victims_total"]),
        "Q4 2026 vs Q4 2025 incumbents % (count)": pct(q4_26["victims_incumbent"], q4_25["victims_incumbent"]),
        "Q4 2026 vs Q4 2025 total % (per day)": pct(q4_26["per_day_total"], q4_25["per_day_total"]),
        "Q4 2026 vs Q4 2025 incumbents % (per day)": pct(q4_26["per_day_incumbent"], q4_25["per_day_incumbent"]),
        "Q4 2026 vs Q3 2026 total % (count)": pct(q4_26["victims_total"], q3_26["victims_total"]),
        "Q4 2026 vs Q3 2026 incumbents % (count)": pct(q4_26["victims_incumbent"], q3_26["victims_incumbent"]),
        "Q4 2026 vs Q3 2026 total % (per day)": pct(q4_26["per_day_total"], q3_26["per_day_total"]),
        "1 Oct-29 Dec 2026 vs 2025 total % (count)": pct(d_1229_26["victims_total"], d_1229_25["victims_total"]),
        "1 Oct-29 Dec 2026 vs 2025 incumbents % (count)": pct(d_1229_26["victims_incumbent"], d_1229_25["victims_incumbent"]),
    }
    print("\nPercent changes:")
    for k, v in changes.items():
        print("  %-50s %+.1f%%" % (k, v))

    ip_long, geos = fetch_eurostat()
    ip_long.to_csv(os.path.join(DATA, "eurostat_ip_C.csv"), index=False)
    print("\nEurostat rows saved: %d; EU27 codes present: %d (%s)" % (len(ip_long), len(geos), ",".join(geos)))
    pw = power_check(ip_long, df)
    print("\nPower check (outcome data only):")
    for k, v in pw.items():
        print("  %s: %s" % (k, v))

    figure(m, os.path.join(RES, "fig_monthly_victims.png"))

    summary = {"raw_records_and_cleaning": vstats, "comparisons": comp, "percent_changes": changes,
               "power_check": pw, "months_available_eurostat_last": str(ip_long["month_label"].max())}
    with open(os.path.join(RES, "attack_data_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2, default=str)
    print("\nWrote data/ransomware_month.csv, data/ransomware_country_sector_month.csv, data/eurostat_ip_C.csv,")
    print("      results/fig_monthly_victims.png, results/attack_data_summary.json")


if __name__ == "__main__":
    main()
