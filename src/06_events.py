"""Merge the two coding passes, report agreement, and describe the disruption events.

Inputs: data/tracker_incidents_2026-12-28.csv, data/coding/pass_a.csv, data/coding/pass_b.csv,
        data/coding/adjudicated.csv (final decision where the passes disagree on disruption or stop_type)
        data/coding/consistency_fixes.csv (the no-named-actor rule applied to rows where the passes agreed)
Outputs: data/events_coded.csv, results/events_summary.json
"""
import json
import os

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data")
KEY = ["disruption", "stop_type"]
DUPLICATES = ["jennings-county-schools-cyberattack-2026-12-07"]   # same incident as the 6 December entry
# The coding label "precautionary" covers every shutdown chosen by the organisation, including containment
# after a confirmed breach. Outputs use the more accurate name.
RENAME = {"precautionary": "self_initiated"}


def kappa(a, b):
    a, b = a.astype(str), b.astype(str)
    po = float((a == b).mean())
    pe = sum(float((a == c).mean() * (b == c).mean()) for c in set(a) | set(b))
    return {"agreement": round(po, 3), "kappa": round((po - pe) / (1 - pe), 3)}


def main():
    t = pd.read_csv(os.path.join(D, "tracker_incidents_2026-12-28.csv")).set_index("id")
    t = t[t.start >= "2026-10-01"].drop(index=DUPLICATES)
    a, b = (pd.read_csv(os.path.join(D, "coding", f"pass_{k}.csv"), keep_default_na=False).set_index("id").loc[t.index] for k in "ab")
    out = {"n_events": len(t), "agreement": {c: kappa(a[c], b[c]) for c in
           ["disruption", "stop_type", "cyber_status", "restored", "sector", "loss_stated"]}}
    both = (a.disruption == 1) & (b.disruption == 1)
    out["agreement"]["stop_type_if_both_say_disrupted"] = kappa(a.stop_type[both], b.stop_type[both])

    out["raw_counts_per_pass"] = {k: x.stop_type.replace(RENAME).value_counts().to_dict() for k, x in (("a", a), ("b", b))}
    f = b[KEY + ["cyber_status", "restored", "sector", "loss_stated", "evidence"]].copy()
    dis = (a[KEY].astype(str) != b[KEY].astype(str)).any(axis=1)
    adj = pd.read_csv(os.path.join(D, "coding", "adjudicated.csv"), keep_default_na=False).set_index("id")
    assert set(adj.index) == set(t.index[dis]), "every disagreement needs exactly one decision"
    f.loc[adj.index, KEY] = adj[KEY]
    fix = pd.read_csv(os.path.join(D, "coding", "consistency_fixes.csv")).set_index("id")   # same rule, agreed rows
    f.loc[fix.index, KEY] = fix[KEY]
    f.loc[f.disruption == 0, "restored"] = "na"
    f["stop_type"] = f["stop_type"].fillna("none").replace(RENAME)
    f["passes_agreed"] = (~dis).astype(int)
    f["other_fields_agreed"] = (a[["cyber_status", "sector"]] == b[["cyber_status", "sector"]]).all(axis=1).astype(int)
    f = t[["name", "organisation", "countries", "region", "start", "end", "duration_hours_low", "duration_hours_high",
           "duration_kind", "ai_assisted", "url"]].join(f)
    f.to_csv(os.path.join(D, "events_coded.csv"))
    out["disagreements_adjudicated"] = int(dis.sum())

    f["month"] = f.start.str[:7]
    c = f[(f.disruption == 1) & (f.cyber_status != "noncyber")]
    n = c.stop_type.value_counts()
    prec, mix, unc = (int(n.get(k, 0)) for k in ("self_initiated", "mixed", "unclear"))
    out["disrupted"] = int((f.disruption == 1).sum())
    out["disrupted_excluding_noncyber"] = len(c)
    out["stop_type"] = {k: int(v) for k, v in n.items()}
    out["share_self_initiated_pct"] = {"low: self-initiated only": round(100 * prec / len(c), 1),
                                      "high: plus mixed and unclear": round(100 * (prec + mix + unc) / len(c), 1),
                                      "among cases with a stated type": round(100 * prec / (len(c) - unc), 1)}
    k = c[c.cyber_status == "confirmed"]
    out["share_self_initiated_pct"]["confirmed attacks only"] = round(100 * (k.stop_type == "self_initiated").mean(), 1)
    k = c[c.cyber_status != "unknown"]
    out["share_self_initiated_pct"]["confirmed or suspected attacks"] = round(100 * (k.stop_type == "self_initiated").mean(), 1)
    out["by_month"] = pd.crosstab(c.month, c.stop_type).to_dict("index")
    out["by_sector"] = pd.crosstab(c.sector, c.stop_type).to_dict("index")
    out["cyber_status_by_stop_type"] = pd.crosstab(c.stop_type, c.cyber_status).to_dict("index")
    # Durations are not summarised: the tracker often leaves `end` empty even when service is back.
    full = c[c.restored == "full"]
    out["fully_restored"] = {"events": len(full), "of_which_without_end_date": int(full.end.isna().sum())}
    json.dump(out, open(os.path.join(ROOT, "results", "events_summary.json"), "w"), indent=2)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
