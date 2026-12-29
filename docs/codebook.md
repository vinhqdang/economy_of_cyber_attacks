# Codebook: disruption events, 1 Oct - 28 Dec 2026

Unit: one incident at one organisation. Code only what the text says. Do not use outside knowledge.

| Field | Values | Rule |
|---|---|---|
| `disruption` | 1 / 0 | 1 if any service, production, sale or internal operation was unavailable or degraded. Data theft alone is 0. |
| `stop_type` | `precautionary`, `forced`, `mixed`, `unclear`, `none` | See below. `none` if and only if `disruption` = 0. |
| `cyber_status` | `confirmed`, `suspected`, `unknown`, `noncyber` | `confirmed`: the organisation or an authority says it was a cyberattack, intrusion or unauthorised access. `suspected`: reporting points to it without confirmation. `unknown`: cause not disclosed and no such pointer. `noncyber`: a technical, accidental or other cause is given. |
| `restored` | `full`, `partial`, `no`, `unknown`, `na` | Status at the last date in the text. `na` if `disruption` = 0. |
| `sector` | `finance`, `health`, `education`, `public`, `manufacturing`, `retail`, `transport`, `energy_utilities`, `ict_media`, `other` | Main activity of the organisation. |
| `loss_stated` | 1 / 0 | 1 if the organisation itself reports a financial or sales effect, even without an amount. |
| `evidence` | text | Up to 25 consecutive words copied exactly from the description that support `stop_type` (or, for 0, `disruption`). |

`stop_type`:
- `precautionary`: the organisation itself chose to take working systems offline (words such as "as a precaution", "took offline", "shut down", "disconnected", "suspended" with the organisation as the actor).
- `forced`: the attack or fault itself made systems unavailable (encryption, denial of service, deletion, technical failure).
- `mixed`: the text states both.
- `unclear`: systems were down but the text does not say which.

"Precautionary" describes who switched the system off. It does not mean that the decision was unnecessary.

## How the codes were produced

- Two independent automated coding passes read all 413 descriptions (`data/coding/pass_a.csv`, `pass_b.csv`).
- Agreement on `stop_type`: 90%, Cohen's kappa 0.85. If both passes say there was a disruption: 87%, kappa 0.76.
- The 42 disagreements on `disruption` or `stop_type` were decided one by one (`adjudicated.csv`, with reasons). Where the text uses the passive voice and names no actor ("was taken offline"), the decision is `unclear`.
- The same rule was then applied to rows where both passes agreed, which moved 8 of them to `unclear` (`consistency_fixes.csv`). "As a precaution" counts as a deliberate shutdown even without a named actor. The search for such rows used a text pattern, so a few may remain.
- `evidence` is always the pass B quote, also where the final code differs from pass B.
- Other fields come from pass B; `other_fields_agreed` shows where the passes match on `cyber_status` and `sector`.
- **No human has validated the codes yet.** Before publication, a researcher should code a random sample of at least 100 events blind and report agreement.
- One duplicate (Jennings County Schools, 7 December) is removed, which leaves 412 events.
- In `data/events_coded.csv`, `precautionary` is renamed `self_initiated`, because the label also covers shutdowns made to contain a confirmed attack.
- `loss_stated` is not used: the passes counted stolen funds and response costs, which the rule did not intend.
