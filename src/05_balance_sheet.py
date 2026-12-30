"""How large would cyber costs have to be to cancel the productivity gain from AI?

Break-even arithmetic, not an estimate. All inputs are published figures with their source.
Gains are extra annual TFP growth in the first year and are treated as extra output of the same size.
Output: results/balance_sheet.csv, results/balance_sheet.json
"""
import json
import os

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WORLD_GDP_2025 = 118.618878739e12     # World Bank NY.GDP.MKTP.CD, world, 2025 (2026 not yet published)
GAINS = {                             # percentage points per year
    "Acemoglu (2025), as reported in IMF WP/25/76": 0.07,
    "OECD (2026), low": 0.18,             # Economic Outlook 2026/2, p. 88
    "OECD (2024), low": 0.25,
    "OECD (2024), high": 0.60,
    "OECD (2026), high": 0.65,
    "Aghion and Bunel (2024), median": 0.68,
    "Aghion and Bunel (2024), comparison with electricity": 1.30,
}
SECURITY_2026 = 247.5e9               # Gartner 3Q26 forecast, seen in secondary coverage only
SECURITY_GROWTH = 0.136               # same source, current USD
JLR_MONTHLY_HIT = 0.17                # ONS: motor vehicles took 0.17 pp off UK GDP in September 2025
JLR_ANNUAL = JLR_MONTHLY_HIT / 12     # % of one year's UK GDP; assumes one month only and no catch-up
UK_GDP_2025 = 4.008819486937e12       # World Bank, same series
JLR_USD = JLR_ANNUAL / 100 * UK_GDP_2025
CMC_USD = 2.5e9                       # Cyber Monitoring Centre: GBP 1.9bn for the same event, incl. suppliers and dealers
CMC_ANNUAL = 100 * CMC_USD / UK_GDP_2025


def main():
    total = 100 * SECURITY_2026 / WORLD_GDP_2025
    increment = 100 * (SECURITY_2026 - SECURITY_2026 / (1 + SECURITY_GROWTH)) / WORLD_GDP_2025
    rows = []
    for k, g in GAINS.items():
        left = g - increment
        rows.append(dict(source=k, gain_pct_gdp=g,
                         gain_in_days_of_output=round(g / 100 * 365, 2),
                         left_after_security_increase=round(left, 3),
                         # one economy: shocks as large, relative to that economy, as JLR was to the UK
                         same_relative_size_shocks_in_one_economy=round(left / JLR_ANNUAL, 1),
                         # whole world: events with the same dollar loss as JLR
                         jlr_dollar_size_events_worldwide=round(left / 100 * WORLD_GDP_2025 / JLR_USD),
                         one_economy_cmc_size=round(left / CMC_ANNUAL, 1),
                         worldwide_cmc_size=round(left / 100 * WORLD_GDP_2025 / CMC_USD)))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(ROOT, "results", "balance_sheet.csv"), index=False)
    s = dict(security_spending_pct_world_gdp=round(total, 3), security_increase_2026_pct_world_gdp=round(increment, 3),
             jlr_pct_annual_uk_gdp=round(JLR_ANNUAL, 4), jlr_loss_usd_m=round(JLR_USD / 1e6))
    json.dump(s, open(os.path.join(ROOT, "results", "balance_sheet.json"), "w"), indent=2)
    print(s)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
