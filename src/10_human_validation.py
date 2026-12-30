"""Blind human validation of the machine coding: draw a sample, collect two independent codings, score them.

make   Draw 100 of the 412 coded events (seed 20261229). Write data/validation/key.csv (neutral id -> event id)
       and two coder workbooks with the same 100 events in different random row orders. Existing files are
       not overwritten unless --force is given.
score  Validate the returned workbooks strictly, report human-human agreement with 95% bootstrap CIs and write
       disagreements.csv. If adjudicated.csv is present, build the human final codes, compare them with
       data/events_coded.csv and write results/human_validation.json.

Inputs:  data/events_coded.csv, data/tracker_incidents_2026-12-28.csv, docs/validation/guide.md (make)
         data/validation/key.csv, coder_1.xlsx, coder_2.xlsx, adjudicated.csv (score)
Outputs: data/validation/key.csv, coder_1.xlsx, coder_2.xlsx (make)
         data/validation/disagreements.csv, results/human_validation.json (score)
"""
import argparse
import datetime
import json
import math
import os
import re
import sys

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D = os.path.join(ROOT, "data")
VAL = os.path.join(D, "validation")
SEED = 20261229
N = 100
REPS = 2000
FIRST = 4                      # first data row of the Coding sheet (row 3 is the header)
LAST = FIRST + N - 1
LINE_PT = 13.5                 # row height per line at font size 10
MAX_PT = 409                   # Excel's maximum row height
COLS = ["event", "organisation", "countries", "start", "description", "disruption", "stop_type",
        "cyber_status", "evidence", "notes"]
INPUT_COLS = ["disruption", "stop_type", "cyber_status", "evidence", "notes"]
VALUES = {"disruption": ["1", "0"],
          "stop_type": ["precautionary", "forced", "mixed", "unclear", "none"],
          "cyber_status": ["confirmed", "suspected", "unknown", "noncyber"]}
# Coders use "precautionary"; events_coded.csv uses the name below. Both names are accepted and compared as one.
STOP_NORM = {"precautionary": "self_initiated"}
STOP_LABELS = ["self_initiated", "forced", "mixed", "unclear", "none"]
FIELDS = ["disruption", "stop_type", "cyber_status"]


def kappa(a, b):
    """Raw agreement and Cohen's kappa. Kappa is NaN when chance agreement is 1 (only one category present)."""
    a, b = np.asarray(a, dtype=str), np.asarray(b, dtype=str)
    po = float((a == b).mean())
    pe = sum(float((a == c).mean() * (b == c).mean()) for c in set(a) | set(b))
    return {"agreement": po, "kappa": (po - pe) / (1 - pe) if pe < 1 else float("nan")}


def summarise(a, b, seed=SEED):
    """kappa() plus 95% percentile bootstrap CIs (REPS resamples of events, NaN resamples dropped)."""
    a, b = np.asarray(a, dtype=str), np.asarray(b, dtype=str)
    out = dict(kappa(a, b), n=len(a))
    rng = np.random.default_rng(seed)
    draws = {"agreement": [], "kappa": []}
    for _ in range(REPS):
        i = rng.integers(0, len(a), len(a))
        s = kappa(a[i], b[i])
        draws["agreement"].append(s["agreement"])
        draws["kappa"].append(s["kappa"])
    out["ci95"] = {k: ci(v) for k, v in draws.items()}
    out["kappa_valid_resamples"] = int(np.sum(~np.isnan(draws["kappa"])))
    return out


def ci(values):
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else [float("nan")] * 2


def lines(text, width):
    """Estimated wrapped line count (conservative: one width unit per character)."""
    return sum(max(1, math.ceil(len(p) / max(1, width))) for p in str(text).split("\n"))


def description_width(texts):
    """Narrowest description column (60 to 255) whose longest row still fits Excel's 409 pt limit."""
    w = min(255, max(60, math.ceil(max(len(t) for t in texts) / 25)))
    while w < 255 and max(lines(t, w) for t in texts) * LINE_PT + 4 > MAX_PT:
        w = min(255, w + 5)
    return w


def guide_blocks(md):
    """Split the guide into ('h', text), ('p', text) and ('table', rows). Markdown marks are removed."""
    def clean(t):
        t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
        return re.sub(r"\*\*|\*|`", "", t).strip()
    blocks, table = [], []
    for raw in md.splitlines() + [""]:
        s = raw.strip()
        if s.startswith("|"):
            cells = [clean(c) for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                table.append(cells)
            continue
        if table:
            blocks.append(("table", table))
            table = []
        if not s:
            continue
        m = re.match(r"#+\s*(.*)", s)
        if m:
            blocks.append(("h", clean(m.group(1))))
        elif s.startswith("- "):
            blocks.append(("p", "\u2022 " + clean(s[2:])))
        else:
            blocks.append(("p", clean(s)))
    return blocks


def write_guide(ws, blocks):
    widths = [30, 36, 44, 20, 50]
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    grey = PatternFill("solid", fgColor="D9D9D9")
    wrap = Alignment(wrap_text=True, vertical="top")
    r = 1
    for kind, val in blocks:
        if kind == "table":
            for k, row in enumerate(val):
                for j, text in enumerate(row, 1):
                    c = ws.cell(r, j, text)
                    c.alignment, c.border = wrap, box
                    c.font = Font(bold=k == 0, size=11)
                    if k == 0:
                        c.fill = grey
                h = max(lines(t, widths[j]) for j, t in enumerate(row))
                ws.row_dimensions[r].height = h * 15 + 4
                r += 1
            r += 1
        else:
            if kind == "h" and r > 1:
                r += 1                                  # blank row before each heading
            c = ws.cell(r, 1, val)
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
            c.alignment = wrap
            c.font = Font(bold=kind == "h", size=13 if kind == "h" else 11)
            ws.row_dimensions[r].height = lines(val, sum(widths)) * 15 + 4
            r += 1
    ws.sheet_view.showGridLines = False
    page_setup(ws, rows=0)


def write_coding(ws, rows):
    desc_w = description_width([r["description"] for r in rows])
    widths = {"A": 10, "B": 28, "C": 20, "D": 12, "E": desc_w, "F": 12, "G": 16, "H": 14, "I": 44, "J": 44}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")
    entry = PatternFill("solid", fgColor="FFF2CC")
    grey = PatternFill("solid", fgColor="D9D9D9")
    bold = Font(bold=True, size=10)

    ws["A1"] = "Coding sheet: 100 events"
    ws["A1"].font = Font(bold=True, size=12)
    ws["D1"] = "Coder name"
    ws["D1"].font = bold
    ws["E1"].fill = entry
    ws["E1"].border = box
    ws["A2"] = "Missing"
    ws["C2"] = "Problems"
    ws["A2"].font = ws["C2"].font = bold
    ws["B2"] = (f'=SUMPRODUCT(--((($F${FIRST}:$F${LAST}="")+($G${FIRST}:$G${LAST}="")'
                f'+($H${FIRST}:$H${LAST}="")+($I${FIRST}:$I${LAST}=""))>0))')
    ws["D2"] = (f'=SUMPRODUCT(($F${FIRST}:$F${LAST}<>"")*($G${FIRST}:$G${LAST}<>"")'
                f'*((($F${FIRST}:$F${LAST}&"")="0")<>($G${FIRST}:$G${LAST}="none")))')
    ws["E2"] = "Read the Guide sheet first. Both counts must be 0 before the file is returned."
    ws["E2"].font = Font(italic=True, size=10)
    ws["B2"].font = ws["D2"].font = bold
    ws["B2"].alignment = ws["D2"].alignment = Alignment(horizontal="left")

    for j, name in enumerate(COLS, 1):
        c = ws.cell(3, j, name)
        c.font, c.fill, c.border, c.alignment = bold, grey, box, wrap

    for i, r in enumerate(rows):
        rr = FIRST + i
        for j, name in enumerate(COLS, 1):
            c = ws.cell(rr, j, None if name in INPUT_COLS else r[name])
            c.font = Font(size=10)
            c.alignment, c.border = wrap, box
            if name in INPUT_COLS:
                c.fill = entry
        h = max(lines(r["description"], desc_w), lines(r["organisation"], widths["B"]),
                lines(r["countries"], widths["C"]))
        ws.row_dimensions[rr].height = min(MAX_PT, h * LINE_PT + 4)

    for col, field in (("F", "disruption"), ("G", "stop_type"), ("H", "cyber_status")):
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(VALUES[field]), allow_blank=True,
                            showErrorMessage=True, errorTitle="Invalid value",
                            error="Choose a value from the list.")
        ws.add_data_validation(dv)
        dv.add(f"{col}{FIRST}:{col}{LAST}")
    ws.freeze_panes = "B4"
    page_setup(ws, rows=3)


def page_setup(ws, rows):
    """Landscape, one page wide; repeat the Coding header row (row 3) on each printed page if rows is set."""
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    if rows:
        ws.print_title_rows = "3:3"


def build_workbook(path, rows, guide_md):
    wb = openpyxl.Workbook()
    write_guide(wb.active, guide_blocks(guide_md))
    wb.active.title = "Guide"
    write_coding(wb.create_sheet("Coding"), rows)
    p = wb.properties
    p.creator = p.lastModifiedBy = "Quang-Vinh Dang"
    p.title = "Coding sheet"
    p.created = p.modified = datetime.datetime(2026, 12, 29)
    wb.active = 0
    wb.save(path)


def make(outdir, force):
    """Write key.csv and the two coder workbooks for a fresh sample."""
    names = ["key.csv", "coder_1.xlsx", "coder_2.xlsx"]
    existing = [n for n in names if os.path.exists(os.path.join(outdir, n))]
    if existing and not force:
        sys.exit(f"Refusing to overwrite {', '.join(existing)} (a coder may have filled them in). Use --force.")
    ev = pd.read_csv(os.path.join(D, "events_coded.csv"), dtype=str, keep_default_na=False)
    tr = pd.read_csv(os.path.join(D, "tracker_incidents_2026-12-28.csv"), dtype=str,
                     keep_default_na=False).set_index("id")
    ids = sorted(ev.id)
    missing = set(ids) - set(tr.index)
    if missing:
        sys.exit(f"{len(missing)} coded ids are not in the tracker file")

    rng = np.random.default_rng(SEED)
    picked = [ids[i] for i in rng.choice(len(ids), size=N, replace=False)]
    order = rng.permutation(N)                       # neutral numbering: E001 is picked[order[0]]
    neutral = [picked[i] for i in order]
    key = pd.DataFrame({"event": [f"E{i:03d}" for i in range(1, N + 1)], "id": neutral})
    rows = [dict(event=e, organisation=tr.at[i, "organisation"], countries=tr.at[i, "countries"],
                 start=tr.at[i, "start"][:10], description=tr.at[i, "description"])
            for e, i in zip(key.event, key.id)]

    perms = []                                       # two different row orders, neither equal to the key order
    while len(perms) < 2:
        p = rng.permutation(N)
        if not (p == np.arange(N)).all() and not any((p == q).all() for q in perms):
            perms.append(p)

    os.makedirs(outdir, exist_ok=True)
    key.to_csv(os.path.join(outdir, "key.csv"), index=False)
    with open(os.path.join(ROOT, "docs", "validation", "guide.md"), encoding="utf-8") as f:
        guide_md = f.read()
    for k, p in enumerate(perms, 1):
        build_workbook(os.path.join(outdir, f"coder_{k}.xlsx"), [rows[i] for i in p], guide_md)
    print(f"Wrote key.csv and coder_1.xlsx, coder_2.xlsx ({N} events) to {outdir}")


def load_key(outdir):
    k = pd.read_csv(os.path.join(outdir, "key.csv"), dtype=str, keep_default_na=False)
    if len(k) != N or k.event.nunique() != N or k.id.nunique() != N:
        sys.exit("key.csv must hold 100 unique events and 100 unique ids")
    return dict(zip(k.event, k.id))


def norm_disruption(v):
    try:
        f = float(str(v).strip())
    except ValueError:
        return None
    return int(f) if f in (0.0, 1.0) else None


def squash(s):
    """Lower-case text with uniform quotes and spaces, for matching evidence quotes to descriptions."""
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-")):
        s = s.replace(a, b)
    return " ".join(s.lower().split()).strip(" .\"'")


def tracker():
    return pd.read_csv(os.path.join(D, "tracker_incidents_2026-12-28.csv"), dtype=str, keep_default_na=False).set_index("id")


def read_coder(path, key, who, problems):
    """Read one coder workbook. Every problem is appended to `problems`; returns the coded rows."""
    ws = openpyxl.load_workbook(path, data_only=True)["Coding"]
    if ws["A3"].value != "event":
        problems.append(f"{who}: header row 3 has been changed")
    name = str(ws["E1"].value or "").strip()
    if not name:
        problems.append(f"{who}: coder name (cell E1) is missing")
    source, unmatched = tracker(), []
    seen, recs = set(), []
    for rownum, row in enumerate(ws.iter_rows(min_row=FIRST, max_col=10, values_only=True), FIRST):
        ev, dis, stop, cyber, evid = (("" if v is None else str(v).strip()) for v in
                                      (row[0], row[5], row[6], row[7], row[8]))
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        ev, cyber = ev.upper(), cyber.lower()
        if ev not in key:
            problems.append(f"{who}: row {rownum}: event '{ev}' is not in the key (stray text or a changed id?)")
            continue
        text = source.loc[key[ev]]
        shown = [str(v or "").split() for v in (row[1], row[4])]
        if shown != [text.organisation.split(), text.description.split()]:
            problems.append(f"{who}: {ev}: organisation or description does not match this event (was the sheet partly sorted?)")
        if evid and squash(evid) not in squash(text.description):
            unmatched.append(ev)
        if ev in seen:
            problems.append(f"{who}: {ev}: appears more than once")
        seen.add(ev)
        d = norm_disruption(dis) if dis else None
        if not dis:
            problems.append(f"{who}: {ev}: disruption is missing")
        elif d is None:
            problems.append(f"{who}: {ev}: disruption must be 1 or 0 (found '{dis}')")
        s = stop.lower()
        if not s:
            problems.append(f"{who}: {ev}: stop_type is missing")
        elif s not in VALUES["stop_type"]:
            problems.append(f"{who}: {ev}: stop_type '{stop}' is not allowed")
        if not cyber:
            problems.append(f"{who}: {ev}: cyber_status is missing")
        elif cyber not in VALUES["cyber_status"]:
            problems.append(f"{who}: {ev}: cyber_status '{cyber}' is not allowed")
        if not evid:
            problems.append(f"{who}: {ev}: evidence is missing")
        if d is not None and s in VALUES["stop_type"] and (d == 0) != (s == "none"):
            problems.append(f"{who}: {ev}: disruption={d} but stop_type='{s}' (0 pairs with none only)")
        recs.append(dict(event=ev, disruption=d, stop_raw=s, stop_type=STOP_NORM.get(s, s),
                         cyber_status=cyber, evidence=evid))
    for ev in sorted(set(key) - seen):
        problems.append(f"{who}: {ev}: no row found")
    if unmatched:                                    # a few paraphrases are harmless; many mean misaligned rows
        print(f"Warning: {who}: evidence not found word for word in {len(unmatched)} descriptions: {', '.join(unmatched)}")
        if len(unmatched) > N / 4:
            problems.append(f"{who}: evidence does not fit the descriptions in {len(unmatched)} rows (were the columns sorted apart?)")
    out = pd.DataFrame(recs).set_index("event") if recs else pd.DataFrame()
    out.attrs["name"] = name.lower()
    return out


def read_adjudication(path, c1, c2, disagree, problems):
    adj = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig", sep=None, engine="python")
    lacking = {"event", "reason", *FIELDS} - set(adj.columns)
    if lacking:
        problems.append(f"adjudicated.csv: missing columns {', '.join(sorted(lacking))}")
        return {}
    adj["event"] = adj.event.str.strip().str.upper()
    adj["cyber_status"] = adj.cyber_status.str.strip().str.lower()
    if adj.event.duplicated().any():
        problems.append("adjudicated.csv: duplicate events " + ", ".join(adj.event[adj.event.duplicated()]))
    for ev in sorted(set(disagree) - set(adj.event)):
        problems.append(f"adjudicated.csv: {ev}: disagreement has no decision")
    for ev in sorted(set(adj.event) - set(disagree)):
        problems.append(f"adjudicated.csv: {ev}: not a disagreement, remove it")
    out = {}
    for _, r in adj.iterrows():
        ev = r.event
        d = norm_disruption(r.disruption)
        s = r.stop_type.strip().lower()
        if d is None:
            problems.append(f"adjudicated.csv: {ev}: disruption must be 1 or 0")
        if s not in VALUES["stop_type"] + ["self_initiated"]:
            problems.append(f"adjudicated.csv: {ev}: stop_type '{r.stop_type}' is not allowed")
        if r.cyber_status not in VALUES["cyber_status"]:
            problems.append(f"adjudicated.csv: {ev}: cyber_status '{r.cyber_status}' is not allowed")
        if d is not None and s and (d == 0) != (s in ("none",)):
            problems.append(f"adjudicated.csv: {ev}: disruption={d} but stop_type='{s}'")
        if not r.reason.strip():
            problems.append(f"adjudicated.csv: {ev}: reason is empty")
        out[ev] = dict(disruption=d, stop_type=STOP_NORM.get(s, s), cyber_status=r.cyber_status)
        for f in FIELDS:                             # the adjudicator settles disagreements only
            if ev in c1.index and str(c1.at[ev, f]) == str(c2.at[ev, f]) != str(out[ev][f]):
                problems.append(f"adjudicated.csv: {ev}: both coders agreed on {f}='{c1.at[ev, f]}', so it cannot be changed")
    return out


def self_initiated_share(df):
    """Share of self-initiated stops among disrupted events that are not noncyber, using the codes in df."""
    sub = df[(df.disruption == 1) & (df.cyber_status != "noncyber")]
    n = len(sub)
    return {"n": n, "self_initiated_pct": 100 * float((sub.stop_type == "self_initiated").mean()) if n else None}


def clean(o):
    """Make results JSON-safe: NaN -> null, numpy scalars -> Python numbers, floats rounded."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if math.isnan(o) else round(float(o), 4)
    return o


def score(outdir, results_dir):
    key = load_key(outdir)
    problems = []
    c1 = read_coder(os.path.join(outdir, "coder_1.xlsx"), key, "coder_1", problems)
    c2 = read_coder(os.path.join(outdir, "coder_2.xlsx"), key, "coder_2", problems)
    if not problems:
        if c1.attrs["name"] == c2.attrs["name"]:
            problems.append("both files carry the same coder name")
        cols = FIELDS + ["evidence"]
        if c1.loc[sorted(key), cols].equals(c2.loc[sorted(key), cols]):
            problems.append("both files hold identical codes and evidence (the same file twice?)")
    if problems:
        print(f"{len(problems)} problem(s). Nothing was scored; fix these and run score again:")
        print("\n".join("  " + p for p in problems))
        sys.exit(1)
    c1, c2 = c1.loc[sorted(key)], c2.loc[sorted(key)]

    dis = (c1[FIELDS].astype(str) != c2[FIELDS].astype(str)).any(axis=1)
    disagree = list(dis[dis].index)
    human = {f: summarise(c1[f].astype(str), c2[f].astype(str)) for f in FIELDS}
    both = (c1.disruption == 1) & (c2.disruption == 1)
    human["stop_type_if_both_disrupted"] = summarise(c1.stop_type[both], c2.stop_type[both])
    human_block = {"n_disagreements": len(disagree), "agreement": human}

    os.makedirs(results_dir, exist_ok=True)
    rpath = os.path.join(results_dir, "human_validation.json")
    adj_path = os.path.join(outdir, "adjudicated.csv")
    if not os.path.exists(adj_path):
        dpath = os.path.join(outdir, "disagreements.csv")
        if os.path.exists(dpath):
            old = pd.read_csv(dpath, dtype=str, keep_default_na=False, encoding="utf-8-sig", sep=None, engine="python")
            if (old[[*FIELDS, "reason"]] != "").any(axis=None):
                sys.exit("disagreements.csv already holds decisions. Save it as adjudicated.csv and run score again.")
        desc = tracker().description
        rows = []
        for ev in disagree:
            rows.append({"event": ev,
                         "disruption_coder_1": c1.at[ev, "disruption"], "stop_type_coder_1": c1.at[ev, "stop_raw"],
                         "cyber_status_coder_1": c1.at[ev, "cyber_status"],
                         "disruption_coder_2": c2.at[ev, "disruption"], "stop_type_coder_2": c2.at[ev, "stop_raw"],
                         "cyber_status_coder_2": c2.at[ev, "cyber_status"],
                         "disruption": "", "stop_type": "", "cyber_status": "", "reason": "",
                         "description": desc[key[ev]]})
        pd.DataFrame(rows, columns=["event", "disruption_coder_1", "stop_type_coder_1", "cyber_status_coder_1",
                                    "disruption_coder_2", "stop_type_coder_2", "cyber_status_coder_2",
                                    "disruption", "stop_type", "cyber_status", "reason", "description"]
                     ).to_csv(dpath, index=False, encoding="utf-8-sig")
        with open(rpath, "w", encoding="utf-8") as f:
            json.dump(clean({"stage": "human_agreement", **human_block}), f, indent=2)
        print(json.dumps(clean(human_block), indent=1))
        if human["stop_type"]["kappa"] < 0.6:
            print("Kappa for stop_type is below 0.6, the limit set in docs/preregistration.md.")
        print(f"\n{len(disagree)} disagreement(s) written to {os.path.join(outdir, 'disagreements.csv')}.")
        print("Adjudicate them into adjudicated.csv and run score again. Stopped before any comparison "
              "with the machine codes.")
        return

    adj = read_adjudication(adj_path, c1, c2, disagree, problems)
    if problems:
        print(f"{len(problems)} problem(s) in adjudicated.csv. Nothing was scored:")
        print("\n".join("  " + p for p in problems))
        sys.exit(1)
    final = c1[FIELDS].copy()
    for ev, vals in adj.items():
        final.loc[ev] = [vals[f] for f in FIELDS]
    final["disruption"] = final.disruption.astype(int)

    ev_df = pd.read_csv(os.path.join(D, "events_coded.csv"), dtype=str, keep_default_na=False).set_index("id")
    machine = pd.DataFrame({"disruption": [int(ev_df.at[key[e], "disruption"]) for e in final.index],
                            "stop_type": [ev_df.at[key[e], "stop_type"] for e in final.index],
                            "cyber_status": [ev_df.at[key[e], "cyber_status"] for e in final.index]},
                           index=final.index)
    vs = {f: summarise(final[f].astype(str), machine[f].astype(str)) for f in FIELDS}
    confusion = pd.crosstab(final.stop_type, machine.stop_type).reindex(
        index=STOP_LABELS, columns=STOP_LABELS, fill_value=0)
    out = {"stage": "final", **human_block,
           "human_final_vs_machine": vs,
           "stop_type_confusion_rows_human_cols_machine": confusion.to_dict("index"),
           "self_initiated_share_among_disrupted_not_noncyber": {
               "human_codes": self_initiated_share(final),
               "machine_codes": self_initiated_share(machine)},
           "adjudicated_events": len(adj)}
    with open(rpath, "w", encoding="utf-8") as f:
        json.dump(clean(out), f, indent=2)
    print(json.dumps(clean({k: out[k] for k in ("human_final_vs_machine",
                                                 "self_initiated_share_among_disrupted_not_noncyber")}), indent=1))
    print(f"\nWritten: {rpath}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="draw the sample and write key and coder workbooks")
    m.add_argument("--dir", default=VAL)
    m.add_argument("--force", action="store_true", help="overwrite existing files")
    s = sub.add_parser("score", help="score returned coder workbooks")
    s.add_argument("--dir", default=VAL)
    s.add_argument("--results", default=os.path.join(ROOT, "results"))
    a = ap.parse_args()
    if a.cmd == "make":
        make(a.dir, a.force)
    else:
        score(a.dir, a.results)


if __name__ == "__main__":
    main()
