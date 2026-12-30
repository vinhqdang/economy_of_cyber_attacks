"""Figures and small tables for paper/manuscript.tex, built from data/events_coded.csv and the two coding passes.

Outputs: results/fig_events.png, results/events_robustness.json
"""
import json
import os

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D, RES = os.path.join(ROOT, "data"), os.path.join(ROOT, "results")
ORDER = [("self_initiated", "Self-initiated", "#1f4e79"), ("mixed", "Mixed", "#7ba3c7"),
         ("unclear", "Unclear", "#c9c9c9"), ("forced", "Forced", "#c0621a")]
SECTORS = {"public": "Public sector", "ict_media": "IT and media", "finance": "Finance", "education": "Education",
           "health": "Health", "retail": "Retail", "energy_utilities": "Energy, utilities", "other": "Other",
           "manufacturing": "Manufacturing", "transport": "Transport"}


def main():
    f = pd.read_csv(os.path.join(D, "events_coded.csv"), keep_default_na=False)
    c = f[(f.disruption == 1) & (f.cyber_status != "noncyber")]
    out = {"n": len(c), "by_region": pd.crosstab(c.region, c.stop_type).to_dict("index"),
           "restored": c.restored.value_counts().to_dict(),
           "ai_assisted_flag_in_source": int(c.ai_assisted.astype(str).str.lower().isin(["true", "1"]).sum())}
    for k in "ab":                                   # headline share under each raw pass, no adjudication
        x = pd.read_csv(os.path.join(D, "coding", f"pass_{k}.csv"), keep_default_na=False)
        x = x[x.id.isin(f.id) & (x.disruption == 1) & (x.cyber_status != "noncyber")]
        out[f"pass_{k}_only"] = {"n": len(x), "self_initiated_pct": round(100 * (x.stop_type == "precautionary").mean(), 1)}
    gains = {"0.07%": 0.07, "0.18%": 0.18, "0.25%": 0.25, "0.60%": 0.60, "0.65%": 0.65,
             "0.68%": 0.68, "1.30%": 1.30}   # see src/05_balance_sheet.py
    out["share_of_economy_shut_once_a_year_pct"] = {     # s = gain in days / (half of output lost * days stopped)
        g: {f"{d} days": round(100 * v / 100 * 365 / (0.5 * d), 1) for d in (2, 5, 14)} for g, v in gains.items()}
    json.dump(out, open(os.path.join(RES, "events_robustness.json"), "w"), indent=2)
    print(json.dumps(out, indent=1))

    t = pd.crosstab(c.sector, c.stop_type).reindex(columns=[o[0] for o in ORDER], fill_value=0)
    t = t.loc[t.sum(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(8, 4))
    left = pd.Series(0, index=t.index)
    names = [SECTORS[s] for s in t.index]
    for key, lab, col in ORDER:
        ax.barh(names, t[key], left=left, color=col, label=lab, edgecolor="white", linewidth=0.8)
        left = left + t[key]
    for n, v in zip(names, left):
        ax.text(v + 0.8, n, int(v), va="center", fontsize=9, color="0.3")
    ax.set_xlabel("Number of events")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(RES, "fig_events.png"), dpi=300)


if __name__ == "__main__":
    main()
