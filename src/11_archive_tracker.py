"""Save a dated copy of the incident list that the confirmatory tests will use (see docs/preregistration.md).

The tracker changes and may remove entries, so copies are kept as evidence of what was public on each date.
Nothing is coded, counted by type or analysed here. A copy is stored only if the content has changed.
Outputs: data/archive/tracker_<date>.csv.gz, data/archive/manifest.csv
"""
import csv
import datetime
import gzip
import hashlib
import io
import os
import sys
import time

import requests

URL = "https://cyberattacktracker.com/dataset/incidents.csv"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "archive")
NEEDED = {"id", "organisation", "description", "start", "region", "updated"}


def download(tries=4):
    for k in range(tries):
        try:
            r = requests.get(URL, headers={"User-Agent": "research-client/1.0"}, timeout=60)
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:
            err = e
            time.sleep(5 * 2 ** k)
    sys.exit(f"Download failed: {err}")


def main():
    os.makedirs(OUT, exist_ok=True)
    raw = download()
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    if not rows or not NEEDED <= set(rows[0]):
        sys.exit("The file is empty or its columns have changed. Nothing saved; check the source.")
    digest = hashlib.sha256(raw).hexdigest()
    path = os.path.join(OUT, "manifest.csv")
    log = list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []
    now = datetime.datetime.now(datetime.timezone.utc)
    same = [x["file"] for x in log if x["sha256"] == digest]
    name = same[0] if same else f"tracker_{now:%Y-%m-%d_%H%M}.csv.gz"
    if not same:
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(gzip.compress(raw, mtime=0))
    new = not log
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(["checked_utc", "file", "rows", "sha256"])
        w.writerow([f"{now:%Y-%m-%dT%H:%MZ}", name, len(rows), digest])
    print(name, len(rows), "rows", "(unchanged)" if same else "(new copy)")
    if log and len(rows) < 0.9 * int(log[-1]["rows"]):
        print("::warning::The list shrank by more than 10% since the last check")


if __name__ == "__main__":
    main()
