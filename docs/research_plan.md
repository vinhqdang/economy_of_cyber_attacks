# Research plan: the net dividend of AI under cyber attack

Draft, 29 December 2026. The confirmatory tests were registered on OSF the same day (https://osf.io/7awyz). The model, tests and power are now set out in `paper/manuscript.pdf` and `docs/preregistration.md`; where they differ from this plan, they replace it.

## 1. Question

AI raises productivity. It also makes attacks cheaper, forces more spending on defence, and leads organisations to switch their own systems off when they suspect an intrusion. **How much of the AI productivity gain survives these three costs, and which cost matters most?**

    Net dividend = productivity gain - attack losses - extra defence spending - shutdown cost

Only costs that *change because of AI* belong in this sum. Cyber crime that would have happened anyway does not.

## 2. What is new

| Work | What it does | What is missing |
|---|---|---|
| Uguet & Jung (2027) | Country-level production function with DDoS counts | No AI, defence or shutdown; see `results/` for the identification problems |
| Crosignani, Macchiavelli & Silva (2023) | NotPetya losses spread to customers, about four times the direct hit | One event in 2017 |
| Mutallimov, Etgar Itzhaki & Moore (2026) | Firm-level event study, 338 US incidents, 2014-2025 | Does not separate forced from voluntary downtime |
| Choi (2026) | Firm chooses AI deployment and security together; better AI can mean less deployment | Theory only; a firm may stop using AI, but does not choose whether to stop its systems after an alarm |
| Mosk (2026) | Early access to frontier AI helped defenders find and fix flaws | Vulnerabilities, not output |
| OECD Economic Outlook 2026/2 (read 30 December 2026; Box 2.6, pp. 87-88, 98-99) | Projects 0.18-0.65 percentage points a year of productivity growth from AI, and quotes Eling (2026): USD 11-85 billion per severe AI disruption in the United States, by scenario. Says that cyber threats may slow AI adoption | Gains and losses are never set against each other. The losses are scenarios, not likelihoods. The victim's choice to switch systems off is mentioned once, for the PHP flaw, and not studied |
| Khurana et al. (2026), preprint, doi:10.20944/preprints202611.0480.v1 (full text read 30 December 2026) | Register of 46 cases taken offline or restricted after the PHP flaws; scenario costs for assumed populations of 300 to 3,000 services; stopping rule p > cost of stop / loss from compromise; partial isolation compared with a full stop | No alarm or signal, so no split of true and false stops; no spillovers; no link to AI gains; only one case has a reported duration. **None of its 46 cases is in the tracker, so the tracker misses this wave of precautionary stops** |
| Eling (2026), North American Actuarial Journal 30(4), doi:10.1080/10920277.2026.2638235 (full text read 30 December 2026) | Input-output cost of seven severe AI disruptions in the United States: means of USD 11-85 billion; AI-enabled attack on infrastructure USD 85 billion (23-181) | Scenarios without probabilities; no behavioural responses or defensive spending |

Our contribution is the **shutdown margin**: downtime that the victim chooses. LG Energy Solution stopped all 15 battery plants on 6 December 2026 and said it had "preemptively shut down our systems to prevent further damage".

## 3. Model

A firm produces `Y(a) = 1 + g(a)` with AI use `a`. It spends `d` on defence. A compromise happens with probability `p(a, A, d)`, which rises with the firm's AI use `a` and the attacker's AI capability `A`, and falls with `d`.

The firm sees a noisy alarm and forms a belief `q` that it is compromised. It can:
- **shut down**, at a certain cost `c`, or
- **keep running**, and lose `l > c` if it is in fact compromised.

It shuts down when `q * l > c`, that is, when **`q > c / l`**. (This assumes that shutting down avoids the whole loss `l`.)

What this suggests, with the assumption each point needs:
1. **More capable attackers can cause more shutdowns.** A higher `A` raises the prior, so the same alarm gives a higher `q`. This holds if alarms stay as informative as before. If AI also makes attacks harder to detect, `q` can fall. Whether *false* shutdowns rise is ambiguous: more alarms cross the threshold, but more of them are true.
2. **Shutdowns may cluster by sector and country.** This needs an extension in which similar firms face correlated risk, so that one firm's attack is news for the others.
3. **The private choice need not be the social one, and the sign is unclear.** This needs two externalities that are not yet in the model: a shutdown hurts customers (too many shutdowns), and running while infected exposes others (too few).

The manuscript proves these points with an explicit alarm distribution and both externalities.

## 4. Data

| Term | Source | Status |
|---|---|---|
| Shutdown and attack events | `data/tracker_incidents_2026-12-28.csv` (Cyber Attack Tracker, CC BY 4.0), coded with `docs/codebook.md` | Collected and coded |
| Asia and Africa events | `data/events_supplement_asia_africa.csv` | 7 events, a convenience list, not a sample |
| Stable cross-check on frequency | `data/sec_8k_cyber_filings.csv` | Collected |
| Ransomware claims | `data/ransomware_month.csv` | Collected |
| Output | Eurostat monthly production; quarterly firm accounts | Nov-Dec 2026 not yet published |
| Productivity gain, defence spending | Published estimates, `src/05_balance_sheet.py` | First pass |

## 5. Tests

**H1. Voluntary shutdowns are a large part of downtime.** Measure their share of events, and of downtime hours once end dates are collected. Report bounds that assign every `unclear` case first to one side, then to the other.

**H2. Shutdowns cost output beyond the attacked firm.** Stacked event study of listed firms, their customers and matched controls, four quarters either side. Forced and precautionary events are estimated separately. Firms that shut down differ from those that do not, so this comparison is descriptive unless a source of outside variation is found (for example, a shared supplier that goes offline).

Update, 30 December 2026: `src/12_h2_power.py` shows that even 100 firms can detect only a fall of 7.5% in yearly revenue, while a five-day stop costs about 0.7%. H2 will be run as registered, but the cost of short stops needs daily or weekly data.

**H3. Alarm spreads.** Test whether a disclosed attack raises the shutdown rate among same-sector, same-country firms in the next 7 days, against 7 days before. A common attack on many firms would look the same, so compare firms that later confirm an intrusion with firms that report none.

**H4. Net dividend.** Combine the terms by simulation over the published ranges. Report the probability that the net dividend is negative, and which input drives it.

A country-level regression is **not** planned. The power check shows that it could detect only an average effect of about 0.16% of a country's monthly manufacturing output per claimed victim.

## 6. First look at the balance

Break-even arithmetic from `src/05_balance_sheet.py`, not an estimate:

- The yearly AI gain runs from 0.07% to 1.3% of output, depending on the study. That equals **0.26 to 4.75 days of output**.
- The 2026 increase in security spending is about 0.025% of world GDP, if the secondary report of Gartner's forecast is right. Not all of it is due to AI.
- UK motor vehicle production, hit hardest by the Jaguar Land Rover (JLR) stoppage, took 0.17 points off GDP in one month. We use it as a proxy for JLR. That is about 0.014% of a year's UK GDP, or USD 570 million, if nothing was made up later.
- **One economy:** after the security increase, about **3 shocks a year** as large relative to that economy as JLR was to the UK would cancel the lowest estimate of the gain. The highest estimate would take about 90.
- **Whole world:** the same comparison in dollars needs about **90 JLR-size events a year** at the low end and about 2,700 at the high end.

The required number of shocks varies about 28-fold with the productivity estimate alone, so that input matters a great deal. Actual attack and shutdown losses are not estimated here; that is the job of H2. The comparison also covers one year only. AI gains accumulate, so over a longer horizon costs would have to grow too.

## 7. First look at shutdowns

From `src/06_events.py`, events starting 1 October to 28 December 2026, mostly US and Europe:

- 412 incidents, of which 254 disrupted a service or production, and 223 of those were not put down to a technical or other non-cyber cause.
- **141 of the 223 (63%) were shutdowns chosen by the organisation itself.** In 27 (12%) the attack or fault stopped the system; 8 were mixed and 47 unclear. Counting every mixed and unclear case as self-initiated gives an upper bound of 88%.
- Among confirmed attacks only, the share is 65%. The 223 include 14 outages with no disclosed cause.

This is a share of reported events, not of lost output. Forced outages may be longer or costlier. Organisations also prefer to say that they acted themselves, which pushes the share up. Durations are not reported because end dates are often missing.

**Exploratory addition, 30 December 2026 (not registered).** `src/13_php_shutdowns.py` looks at 753 services listed as taken offline after the PHP flaws of 21 October 2026. The list gives a median of 27 hours, but only for services with clock times for both the stop and the return. Counting those still down gives 96 hours; without assumptions about them, the list only limits the median to 36 to 129 hours. Japan drives this (104 hours, against 24 elsewhere). 179 organisations said that nothing had been found, 5 reported an intrusion or attack, and 547 have no statement, so the share of false shutdowns still cannot be measured. The list was built by searching for shutdowns and is 77% Japanese. It is not added to the event data and does not change H1.

## 8. Did attacks really surge in Q4 2026?

The sources disagree, and the paper has to say so.

| Source | Q4 2025 | Q4 2026 | Reading |
|---|---|---|---|
| Ransomware claims, 1 Oct - 29 Dec | 2,267 | 3,883 | +71%, all from groups less than a year old |
| SEC 8-K filings with "cybersecurity incident", 1 Oct - 29 Dec | 101 | 104 | Flat |
| SEC item 1.05 (material incidents), same window | 4 | 3 | Flat, tiny numbers |
| Cyber Attack Tracker, by month | - | 24, 115, 274 | Cannot separate more attacks from better coverage |

Possible explanations: attacks shifted to smaller or non-US organisations, firms file late, many claims are false, or attention rose faster than attacks. H1 to H3 do not need a surge to be informative.

## 9. Pre-registration

Eurostat data end in October 2026. Hypotheses, codebook and code should be registered (for example on OSF) **before** the November figures come out. Event descriptions have already been read, so H1 is descriptive and cannot be called pre-registered. H2 outcomes have not been examined.

Note, 30 December 2026: searches made to trace listed owners displayed, unasked, a few company results and share prices from before the events (for example Sony for July to September 2026 and Amazon for 2025). None from the last quarter of 2026 or later was looked up, and none was recorded or used.

## 10. Main threats

- **Selection.** Trackers record what the press reports. Large, English-language and US or European cases are over-represented.
- **Wording.** "As a precaution" is also public relations. The label records what the organisation said, not the technical truth.
- **Open cases.** Many December events have not ended, so durations are cut short, and some closed cases lack an end date. Fix the dates, then use survival methods.
- **Attribution to AI.** Few events have evidence of AI use. The link from AI to attack frequency must come from outside this dataset.
- **Double counting.** One supplier outage can appear as many events.

## References

- Aghion, P., & Bunel, S. (2024). AI and growth: Where do we stand? https://www.frbsf.org/wp-content/uploads/AI-and-Growth-Aghion-Bunel.pdf
- Choi, S. (2026). The security cost of intelligence: AI capability, cyber risk, and deployment paradox. arXiv:2604.23058.
- Crosignani, M., Macchiavelli, M., & Silva, A. F. (2023). Pirates without borders: The propagation of cyberattacks through firms' supply chains. Journal of Financial Economics, 147(2), 432-448.
- IMF (2025). The global impact of AI: Mind the gap. Working Paper 25/76.
- Mosk, T. (2026). Does frontier AI strengthen cyber defense? Evidence from Project Glasswing. arXiv:2611.06629.
- Mutallimov, T., Etgar Itzhaki, D., & Moore, T. (2026). How do cyber attacks impact corporate balance sheets and income statements? WEIS 2026.
- OECD (2026). OECD Economic Outlook, Volume 2026 Issue 2. doi:10.1787/7d1b78b8-en
- OECD (2024). Miracle or myth? Assessing the macroeconomic productivity gains from artificial intelligence.
- Uguet, C., & Jung, J. (2027). The economic impact of cyberattacks. Journal of Digital Economy, 6, 69-79.
- Jaguar Land Rover figure: ONS, reported by RTE, https://www.rte.ie/news/business/2025/1113/1543704-uk-gdp-figures
- LG Energy Solution quote: https://www.techtarget.com/news/lg-cyberattack-shows-how-uncertainty-can-drive-plant-shutdowns/877149/

## Human coding: rules fixed before agreement was computed

Written on 1 January 2027, after the sheets of coders 3 and 4 were checked for completeness and their answers counted, and before any agreement or comparison with the automated codes was computed.

- The registration names two coders. Two more sheets (coders 3 and 4) were issued later, with the same 100 events and instructions. If the sheets of coders 1 and 2 are completed, that pair decides whether H1 is testable and coders 3 and 4 are an additional check. If they are not completed, coders 3 and 4 replace them and the reason is reported. The agreement of coders 3 and 4 is reported in every case.
- Coder 3 returned the sheet twice. In the first version 26 rows broke the rule that `stop_type` is `none` only if `disruption` is 0, and 3 rows were empty. In the second, all 26 were changed to `none` with `disruption` left at 0. The second version is used; agreement with the first version is not used to choose between them.
- Event E009 still breaks the rule in the second version. It is left out of the main figure, and both possible corrections (0 with `none`, 1 with `unclear`) are reported.
- For event E074 one sentence of the description was missing from coder 3's sheet. The code is used as returned.

**Correction, added after agreement was computed.** The first rule above says that this coding decides whether H1 is testable. That is wrong. The registration applies the 0.6 limit to the human coding of the confirmatory sample (January to June 2027). The 100 events here are from October to December 2026 and test the instructions and the automated codes. The other rules are unchanged.

**Result, coders 3 and 4, 99 events.** Kappa is 0.72 for `disruption`, 0.39 for `stop_type` (95% interval 0.27 to 0.51) and 0.25 for `cyber_status`. Where both saw a disruption (42 events), kappa for `stop_type` is 0.11. At least one field differs in 63 events. With E009 included, kappa for `stop_type` is 0.40 or 0.38, depending on the correction. Disagreements have not been settled, and nothing has been compared with the automated codes.
