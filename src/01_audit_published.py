"""
01_audit_published.py -- arithmetic audit of the published numbers in
Uguet & Jung, "The economic impact of cyberattacks" (Journal of Digital Economy 6, 2027).

Model in the paper (log form):
    log Y = a + alpha*log(K - dK*C) + beta*log(L - dL*C) + gamma*log(BB - dBB*C)
with L in thousands of persons and C the DDoS attack count per semester
(or count x average duration in minutes).

Steps
  0. Read the hand-entered Table 5 (data/uguet_jung_table5.csv) and check that the
     country columns add up to the printed totals row (totals are not in the CSV).
  1. Fetch World Bank labour force (SL.TLF.TOTL.IN) and unemployment (SL.UEM.TOTL.ZS),
     2023, for the 25 countries. employment = LF * (1 - u/100).
     Written to data/wb_employment_2023.csv.  Raw API responses cached in data/raw/.
  2. (a) Table 3 col (i):  dL = 0.02525, C = attack frequency.
  3. (b) Table 3 col (ii): dL = 0.0001 (range 0.00005-0.00015), beta = 0.14272,
     C = frequency x duration. Loss share = 1 - (1 - dL*C/L)^beta.
     This is a share of the model's own fitted output. It is NOT comparable with the printed
     % GDP column, which divides a fitted loss by actual GDP, so no gap is computed.
  4. (c) Table 4 col (i): gamma = -0.20161, dBB = 0.00007, US C = 1,220,896,
     compared with the sample maximum MBB = 94.1 (Table 2 of the paper).

Outputs: results/audit_published.csv, results/audit_summary.json
Runtime: a few seconds (two HTTP requests).
"""

import json
import os
import sys

import numpy as np
import pandas as pd
import requests

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
RES = os.path.join(ROOT, "results")
os.makedirs(RAW, exist_ok=True)
os.makedirs(RES, exist_ok=True)

# Published constants (Tables 3, 4 and 2 of the paper)
DL_T3I = 0.02525          # Table 3 col (i), attack frequency, SE 0.00135
DL_T3II = 0.00010         # Table 3 col (ii) printed value (rounded)
DL_T3II_SE = 0.00005      # printed SE, used for the +/- 1 SE range
BETA_T3II = 0.14272       # Table 3 col (ii)
GAMMA_T4I = -0.20161      # Table 4 col (i)
DBB_T4I = 0.00007         # Table 4 col (i) printed value (rounded)
DBB_T4I_RANGE = (0.000065, 0.000075)
US_C = 1220896            # US attack frequency, Table 5
MBB_MAX = 94.1            # Table 2, max of mobile broadband penetration
HOURS_PER_WORKER_SEMESTER = 900   # OUR ASSUMPTION, not from the paper
KOKAJI_IT_HOURS = 40.3    # quoted in the paper (Kokaji & Goto 2022), per incident


def load_table5():
    t = pd.read_csv(os.path.join(DATA, "uguet_jung_table5.csv"))
    # Printed totals row of Table 5
    printed = {"frequency": 3749446, "duration_min": 78, "loss_usd_m": 111140, "loss_pct_gdp": 0.32}
    sums = {
        "frequency": int(t["frequency"].sum()),
        "loss_usd_m": int(t["loss_usd_m"].sum()),
        "loss_pct_gdp_implied_by_sums": None,
        "duration_mean_simple": round(float(t["duration_min"].mean()), 2),
        "duration_mean_freq_weighted": round(float((t["duration_min"] * t["frequency"]).sum() / t["frequency"].sum()), 2),
    }
    gdp = t["loss_usd_m"] / (t["loss_pct_gdp"] / 100.0)          # implied semester GDP, USD m
    sums["loss_pct_gdp_implied_by_sums"] = round(100 * t["loss_usd_m"].sum() / gdp.sum(), 4)
    checks = {
        "frequency_sum_vs_printed": int(sums["frequency"] - printed["frequency"]),
        "loss_usd_m_sum_vs_printed": int(sums["loss_usd_m"] - printed["loss_usd_m"]),
        "duration_simple_mean_vs_printed_78": round(sums["duration_mean_simple"] - 78, 2),
        "duration_freq_weighted_vs_printed_78": round(sums["duration_mean_freq_weighted"] - 78, 2),
        "loss_pct_from_sums_vs_printed_0.32": round(sums["loss_pct_gdp_implied_by_sums"] - 0.32, 4),
    }
    return t, sums, checks, printed


def wb_fetch(iso_list, indicator):
    """World Bank API v2, one request for all countries. Stops on any missing value."""
    url = ("https://api.worldbank.org/v2/country/" + ";".join(iso_list) +
           f"/indicator/{indicator}?format=json&date=2023&per_page=500")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    payload = r.json()
    with open(os.path.join(RAW, f"wb_{indicator}_2023.json"), "w") as fh:
        json.dump(payload, fh)
    rows = payload[1] if isinstance(payload, list) and len(payload) > 1 and payload[1] else []
    out = {}
    for row in rows:
        if row.get("value") is not None:
            out[row["countryiso3code"]] = float(row["value"])
    missing = [c for c in iso_list if c not in out]
    if missing:
        sys.exit(f"STOP: World Bank {indicator} 2023 missing for {missing}. Nothing was invented.")
    return out


def main():
    t5, sums, checks, printed = load_table5()
    print("Table 5 column sums vs printed totals:")
    print(f"  frequency sum {sums['frequency']:,} (printed {printed['frequency']:,}) diff {checks['frequency_sum_vs_printed']}")
    print(f"  loss sum {sums['loss_usd_m']:,} (printed {printed['loss_usd_m']:,}) diff {checks['loss_usd_m_sum_vs_printed']}")
    print(f"  duration simple mean {sums['duration_mean_simple']} / freq-weighted {sums['duration_mean_freq_weighted']} (printed 78)")
    print(f"  loss %GDP from sums {sums['loss_pct_gdp_implied_by_sums']} (printed 0.32)")

    isos = t5["iso3"].tolist()
    lf = wb_fetch(isos, "SL.TLF.TOTL.IN")          # persons
    ue = wb_fetch(isos, "SL.UEM.TOTL.ZS")          # percent
    emp_df = pd.DataFrame({
        "country": t5["country"], "iso3": isos,
        "year": 2023,
        "labour_force_persons": [lf[c] for c in isos],
        "unemployment_pct": [ue[c] for c in isos],
    })
    emp_df["employment_persons"] = emp_df["labour_force_persons"] * (1 - emp_df["unemployment_pct"] / 100.0)
    emp_df.to_csv(os.path.join(DATA, "wb_employment_2023.csv"), index=False, float_format="%.4f")

    # L in the paper is in thousands of persons; employment is the L used here.
    L = emp_df["employment_persons"].values / 1000.0
    LF_k = emp_df["labour_force_persons"].values / 1000.0
    C_freq = t5["frequency"].values.astype(float)
    C_att = (t5["frequency"] * t5["duration_min"]).values.astype(float)

    out = pd.DataFrame({
        "country": t5["country"], "iso3": isos,
        "employment_thousand": L.round(1),
        "labour_force_thousand": LF_k.round(1),
        "frequency": t5["frequency"],
        "duration_min": t5["duration_min"],
        "freq_x_duration": C_att,
        "published_loss_usd_m": t5["loss_usd_m"],
        "published_pct_gdp": t5["loss_pct_gdp"],
    })

    # (a) Table 3 col (i)
    lost_k_a = DL_T3I * C_freq                               # thousand workers
    out["a_workers_lost_thousand"] = lost_k_a.round(1)
    out["a_share_of_employment_pct"] = (100 * lost_k_a / L).round(3)
    hours_per_attack_model = DL_T3I * 1000 * HOURS_PER_WORKER_SEMESTER   # 25.25 workers x 900 h
    ratio_hours = hours_per_attack_model / KOKAJI_IT_HOURS
    a_total_lost = lost_k_a.sum()
    a_summary = {
        "dL": DL_T3I,
        "workers_lost_per_attack": DL_T3I * 1000,
        "assumed_hours_per_worker_semester": HOURS_PER_WORKER_SEMESTER,
        "implied_hours_per_attack": round(hours_per_attack_model, 1),
        "kokaji_goto_it_hours_per_incident": KOKAJI_IT_HOURS,
        "ratio_implied_to_kokaji": round(ratio_hours, 1),
        "implied_worker_equivalents_per_attack_at_40_3h": round(KOKAJI_IT_HOURS / HOURS_PER_WORKER_SEMESTER, 4),
        "total_workers_lost_thousand_all_countries": round(float(a_total_lost), 1),
        "share_of_total_employment_pct": round(float(100 * a_total_lost / L.sum()), 2),
        "max_country_share_pct": round(float((100 * lost_k_a / L).max()), 2),
        "max_country": t5["country"].iloc[int(np.argmax(lost_k_a / L))],
    }

    # (b) Table 3 col (ii)
    def loss_pct(dl):
        share = dl * C_att / L
        return share, 1 - (1 - share) ** BETA_T3II

    share_b, pct_b = loss_pct(DL_T3II)
    _, pct_lo = loss_pct(DL_T3II - DL_T3II_SE)
    _, pct_hi = loss_pct(DL_T3II + DL_T3II_SE)
    if np.any(share_b >= 1):
        sys.exit("STOP: dL*C/L >= 1 for some country; model undefined.")
    out["b_worker_share_lost_pct"] = (100 * share_b).round(4)
    out["b_implied_loss_pct_output"] = (100 * pct_b).round(4)
    out["b_implied_loss_pct_lo_dL"] = (100 * pct_lo).round(4)
    out["b_implied_loss_pct_hi_dL"] = (100 * pct_hi).round(4)
    agg = {
        "definition": "loss as % of model-fitted output; not comparable with printed % of actual GDP",
        "median_country_pct_dL_central": round(float(np.median(100 * pct_b)), 4),
        "median_country_pct_dL_minus_1SE": round(float(np.median(100 * pct_lo)), 4),
        "median_country_pct_dL_plus_1SE": round(float(np.median(100 * pct_hi)), 4),
        "max_worker_share_lost_pct": round(float(100 * share_b.max()), 2),
        "max_worker_share_country": t5["country"].iloc[int(np.argmax(share_b))],
    }

    # (c) Table 4 col (i), US
    dbb_c_central = DBB_T4I * US_C
    dbb_c_lo = DBB_T4I_RANGE[0] * US_C
    dbb_c_hi = DBB_T4I_RANGE[1] * US_C
    headroom = MBB_MAX - dbb_c_central
    # d logY / dC through the BB channel = -gamma*dBB / (BB - dBB*C)
    deriv_at_max = -GAMMA_T4I * DBB_T4I / (MBB_MAX - dbb_c_central)
    deriv_at_max_lo = -GAMMA_T4I * DBB_T4I_RANGE[0] / (MBB_MAX - DBB_T4I_RANGE[0] * US_C)
    deriv_at_max_hi = -GAMMA_T4I * DBB_T4I_RANGE[1] / (MBB_MAX - DBB_T4I_RANGE[1] * US_C)
    c_part = {
        "dBB": DBB_T4I,
        "dBB_times_US_C": round(dbb_c_central, 3),
        "dBB_times_US_C_range_low": round(dbb_c_lo, 3),
        "dBB_times_US_C_range_high": round(dbb_c_hi, 3),
        "sample_max_MBB": MBB_MAX,
        "ratio_dBBC_to_max_MBB": round(dbb_c_central / MBB_MAX, 4),
        "headroom_MBB_minus_dBBC_at_max": round(headroom, 3),
        "headroom_at_range_high_dBB": round(MBB_MAX - dbb_c_hi, 3),
        "dlogY_dC_via_BB_at_MBB_max": deriv_at_max,
        "dlogY_dC_via_BB_at_MBB_max_range_low_dBB": deriv_at_max_lo,
        "dlogY_dC_via_BB_at_MBB_max_range_high_dBB": deriv_at_max_hi,
        "sign": "positive" if deriv_at_max > 0 else "negative",
        "per_1000_attacks_log_change_at_max": deriv_at_max * 1000,
        "note": "BB is the sample max, not the US value (country BB not published); "
                "the derivative grows without bound as BB approaches dBB*C",
    }

    # Save the per-country table
    out.to_csv(os.path.join(RES, "audit_published.csv"), index=False)

    summary = {
        "table5_checks": {"sums": sums, "differences_vs_printed": checks},
        "employment_definition": "employment = LF * (1 - unemployment/100), WB 2023",
        "L_units": "thousand persons (employment)",
        "a_table3_col_i": a_summary,
        "b_table3_col_ii": agg,
        "c_table4_col_i_US": c_part,
        "lf_vs_employment_check": {
            "india_LF_thousand": round(float(LF_k[isos.index("IND")]), 1),
            "india_employment_thousand": round(float(L[isos.index("IND")]), 1),
            "paper_table2_L_max_thousand": 486546.2,
        },
    }
    with open(os.path.join(RES, "audit_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)

    print("\n(a) Table 3 col (i), dL=0.02525:")
    for k, v in a_summary.items():
        print(f"   {k}: {v}")
    print("\n(b) Table 3 col (ii), dL=0.0001, beta=0.14272:")
    for k, v in agg.items():
        print(f"   {k}: {v}")
    print("\n(c) Table 4 col (i), US:")
    for k, v in c_part.items():
        print(f"   {k}: {v}")
    print("\nLF vs employment check (India, paper Table 2 max L = 486,546.2 thousand):")
    print("  ", summary["lf_vs_employment_check"])
    print("\nWrote:", os.path.join(DATA, "wb_employment_2023.csv"), ",",
          os.path.join(RES, "audit_published.csv"), ",", os.path.join(RES, "audit_summary.json"))


if __name__ == "__main__":
    main()
