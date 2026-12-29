# Pre-registration: self-imposed shutdowns after cyber incidents

**Registered on OSF on 29 December 2026** (https://osf.io/7awyz), under embargo until 31 December 2027.
The OSF version is the binding one. This file is a copy of the text prepared for it and should not be changed; deviations are reported in the paper.

## 1. What has already been seen

- All 412 event descriptions from 1 October to 28 December 2026, and the resulting shares. H1 comes from these data, so they cannot be used to test it.
- Ransomware claims and SEC filing counts to 29 December 2026.
- Revenue data were used only to measure noise, for the third quarters of 2023 to 2025. No effect of attacks on revenue has been estimated.
- The H3 relation has not been estimated. Only the average rates of attacks and shutdowns were used, to compute power.

## 2. Hypotheses

- **H1.** More than half of the disruptions in the confirmatory sample are self-initiated.
- **H2.** Revenue growth of listed firms falls, relative to matched firms, after a cyber disruption.
- **H3.** In a sector and region, self-initiated stops without a confirmed breach are more frequent in the seven days after a confirmed attack on another organisation.

## 3. Sample

- **H1, H3:** incidents in the Cyber Attack Tracker that start from 1 January to 30 June 2027, downloaded on 31 July 2027. If the tracker closes or changes its rules, the sample ends on the last day before the change.
- **H2:** disruptions from 1 October 2026 to 30 June 2027 at listed firms, or subsidiaries of listed firms, with public quarterly revenue.
- Excluded: disruptions with a stated non-cyber cause, and duplicates of one incident at one organisation.
- Several organisations hit through the same supplier count separately, and as one event in a robustness check.

## 4. Coding

- `docs/codebook.md`, unchanged.
- Two human coders work independently and do not see each other's codes or any automated code. A third settles disagreements.
- Kappa is reported before disagreements are settled. If it is below 0.6 for the type of stop, H1 is reported as not testable.

## 5. Tests

| | Outcome | Test | Decision |
|---|---|---|---|
| H1 | Self-initiated events as a share of all disruptions. Mixed and unclear count against H1 | Exact binomial, one-sided, null share 0.5 | 5% |
| H2 | Year-on-year log growth in quarterly revenue, winsorised at 1% and 99% | Stacked event study, matched on industry and size, four quarters before and after, errors clustered by firm | 5%, two-sided, average of quarters 0 to 3 |
| H3 | Daily count of self-initiated stops without a confirmed breach, by sector and region | Poisson with cell and week effects. Regressor: log(1 + confirmed attacks in the same cell in the previous 7 days) | 5%, two-sided, by randomisation (circular shifts within cells) |

The three tests answer different questions, so p-values are not combined. All three are reported whatever the result.

**H2 checks fixed in advance:** effects in the four quarters before the event; results without winsorising; forced and self-initiated stops shown separately, as description only.

**H3 check fixed in advance:** the same model with attacks in the *next* seven days. An effect of similar size there points to common attacks or reporting, and not to alarm. Even a clean result shows clustering, not proof of cause.

## 6. Power

From `src/08_power.py`:

- **H1:** if the true share is 63%, 93 disruptions give 80% power; 60% needs 158; 55% needs 620.
- **H2:** only 5 of 209 events match a firm that reports revenue to the SEC (exact names, no subsidiaries). The smallest detectable fall in quarterly revenue is 24% with 5 firms, 7% with 50 and 5% with 100.
- **H3:** power is 25%, 60% and 97% if one attack raises the shutdown rate by 25%, 50% and 100%. This assumes that the rates of November and December 2026 continue and that attacks do not come in waves.

**Rule for H2:** confirmatory only if at least 100 firms are matched, after adding parents of subsidiaries and firms listed outside the United States. Otherwise it is reported as exploratory.

## 7. Deviations

Any change after registration is listed in the paper with its date and reason.
