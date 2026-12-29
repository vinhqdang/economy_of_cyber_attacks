"""Quarterly SEC 8-K filings that mention "cybersecurity incident" (EDGAR full-text search).

A cross-check on trackers and leak sites: the source and the search rule are the same in every quarter.
Limits: US-listed firms only; the phrase also appears in boilerplate; firms can file late.
Outputs: data/sec_8k_cyber_filings.csv, results/sec_quarterly.csv. Runtime: about 1 minute.
"""
import json
import os
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
QUARTERS = [(f"{y}Q{i + 1}", f"{y}-{a}", f"{y}-{b}") for y in (2024, 2025, 2026)
            for i, (a, b) in enumerate([("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30"), ("10-01", "12-29")])]
# Q4 is cut at 29 December in every year so that the windows match.


def get(url):
    err = None
    for _ in range(10):                      # the endpoint returns occasional HTTP 500
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception as e:
            err = e
            time.sleep(1.2)
    raise err


def quarter(args):
    q, start, end = args
    rows = {}
    for extra, query in (("", '"cybersecurity incident"'), ("&items=1.05", "cybersecurity")):
        seen = 0
        while True:
            js = get("https://efts.sec.gov/LATEST/search-index?q=" + urllib.parse.quote(query) +
                     f"&forms=8-K{extra}&startdt={start}&enddt={end}&from={seen}")
            hits = js["hits"]["hits"]
            for h in hits:
                s = h["_source"]
                r = rows.setdefault(s["adsh"], dict(quarter=q, accession=s["adsh"], filed=s["file_date"], form=s["form"],
                                                    company=s["display_names"][0], items="|".join(s.get("items") or []),
                                                    phrase_match=0))
                r["phrase_match"] |= int(not extra)
            seen += len(hits)
            if not hits or seen >= js["hits"]["total"]["value"]:
                break
            time.sleep(0.2)
    return list(rows.values())


def main():
    with ThreadPoolExecutor(3) as ex:
        d = pd.DataFrame([r for part in ex.map(quarter, QUARTERS) for r in part])
    d = d.sort_values(["filed", "accession"])
    d.to_csv(os.path.join(ROOT, "data", "sec_8k_cyber_filings.csv"), index=False)
    o = d[d.form == "8-K"].copy()            # originals only, no amendments
    has = lambda s: o["items"].str.contains(s, regex=False)
    o["item_1_05"] = has("1.05")
    o["other_event"] = (has("8.01") | has("7.01")) & ~has("1.05") & ~has("2.02") & ~has("1.01") & (o.phrase_match == 1)
    t = o.groupby("quarter").agg(filings_with_phrase=("phrase_match", "sum"), item_1_05=("item_1_05", "sum"),
                                 item_7_01_or_8_01_only=("other_event", "sum"))
    t.to_csv(os.path.join(ROOT, "results", "sec_quarterly.csv"))
    print(t)


if __name__ == "__main__":
    main()
