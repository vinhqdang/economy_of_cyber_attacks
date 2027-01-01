# Economy of cyber attacks

Work in progress: **how much of the productivity gain from AI survives attack losses, extra defence spending and self-imposed shutdowns?**

- Manuscript: `paper/manuscript.pdf` (source `paper/manuscript.tex`)
- Pre-registration (OSF, 29 December 2026, https://osf.io/7awyz, embargoed until 31 December 2027): `docs/preregistration.md`
- Research plan: `docs/research_plan.md`

The repository also holds an audit of Uguet & Jung (2027), "The economic impact of cyberattacks"
(Journal of Digital Economy 6, 69-79, https://doi.org/10.1016/j.jdec.2026.07.001), which motivated the study.

| Script | Purpose |
|---|---|
| `src/01_audit_published.py` | What the published coefficients imply (workers lost, sign of the broadband channel) |
| `src/02_monte_carlo.py` | How the nonlinear estimator behaves when the true effect is zero |
| `src/03_attack_data.py` | Monthly ransomware claims to 29 Dec 2026, and an outcome-only power check |
| `src/04_sec_filings.py` | Quarterly SEC filings that mention a cybersecurity incident |
| `src/05_balance_sheet.py` | Break-even arithmetic: AI gains against cyber costs |
| `src/06_events.py` | Disruption events, Oct-Dec 2026: agreement between coding passes and who stopped the system |
| `src/07_model_checks.py` | Numerical checks of the propositions in the manuscript, and the model figure |
| `src/08_power.py` | Power of the planned tests (downloads SEC revenue data, no effects estimated) |
| `src/09_paper_figures.py` | Sector figure and robustness numbers for the manuscript |
| `src/12_h2_power.py` | Smallest revenue fall the registered H2 test could detect, by simulation |
| `src/13_php_shutdowns.py` | Exploratory, not registered: how long services stayed offline after the October 2026 PHP flaws, and what they said they found |
| `src/10_human_validation.py` | Blind coding sheets for two people, and scoring (`make`, `score`); run `make` only once |

Run: `pip install -r requirements.txt`, then each script from the repository root. Outputs go to `data/` and `results/`.
Paper: in `paper/`, run `pdflatex manuscript`, `bibtex manuscript`, then `pdflatex manuscript` twice.

## PHP shutdowns, October 2026 (exploratory)

`data/php_shutdowns.csv` holds facts and source links for 753 entries of the public archive at https://phpvulnerabilities.app/outages/ (last updated 30 October 2026). The text of the archive is not copied. Being listed does not mean that a service was breached. The list was built by searching for shutdowns, so it cannot show how common they were. These cases are kept apart from `data/events_coded.csv`.

## Data collected for the registered tests

- `data/archive/`: weekly copies of the public incident list, saved by `src/11_archive_tracker.py` through GitHub Actions. They are not analysed before 31 July 2027.
- `data/listed_parents.csv`: listed owners of the 131 organisations outside government and education with a disruption not put down to a non-cyber cause (120 after a confirmed or suspected attack, 11 with no disclosed cause), for H2. 47 listed firms with quarterly revenue were found for October to December 2026, not counting one minority stake and one supplier-only link. Five rows with `checked` = `no` could not be verified. `unit_size` is an estimate. No results from the last quarter of 2026 or later were looked up.

## Blind human coding

1. Send `data/validation/coder_1.xlsx` to one coder and `coder_2.xlsx` to another. Send nothing else: this repository contains the automated codes.
2. Put the returned files back under the same names and run `python3 src/10_human_validation.py score`. It reports agreement between the two people and writes `disagreements.csv`.
3. A third person fills in the empty columns, using only that file and the guide, and saves it as `adjudicated.csv`. Fields on which the coders agreed must stay as they are.
4. Run `score` again. Only now are the human codes compared with the automated ones (`results/human_validation.json`).

## Limits to keep in mind

- The simulation uses 25 countries (n = 75) and proxies for capital and broadband, not the authors' 59-country sample (n = 141).
  It shows the estimator can give false positives, not that the published estimate is one.
- With country-persistent errors, a plain linear regression with HC1 errors also over-rejects,
  so that part is not specific to the nonlinear model.
- The hours-per-attack ratio assumes 900 working hours per semester; the 40.3 h benchmark covers IT staff only.
- Ransomware counts are unverified claims by criminal groups. Country is missing for most records before 2024,
  and December 2026 is partial. They do not measure outages.
- Event codes come from two automated passes and have not been validated by a human (`docs/codebook.md`). In a first blind test, two people agreed poorly on the type of stop (kappa 0.39; see the end of `docs/research_plan.md`).

## Data credits

- Cyber Attack Tracker, "Incident dataset", https://cyberattacktracker.com/dataset/, accessed 29 December 2026, CC BY 4.0.
  `data/events_coded.csv` adds our own codes to a selection of its columns.
- ransomware.live, SEC EDGAR, Eurostat and World Bank.
