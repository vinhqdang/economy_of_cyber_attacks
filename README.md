# Economy of cyber attacks

Work in progress: audit of Uguet & Jung (2027), "The economic impact of cyberattacks"
(Journal of Digital Economy 6, 69-79, https://doi.org/10.1016/j.jdec.2026.07.001), and data for a follow-up study.

| Script | Purpose |
|---|---|
| `src/01_audit_published.py` | What the published coefficients imply (workers lost, sign of the broadband channel) |
| `src/02_monte_carlo.py` | How the nonlinear estimator behaves when the true effect is zero |
| `src/03_attack_data.py` | Monthly ransomware claims to 29 Dec 2026, and an outcome-only power check |

Run: `pip install -r requirements.txt`, then each script from the repository root. Outputs go to `data/` and `results/`.

## Limits to keep in mind

- The simulation uses 25 countries (n = 75) and proxies for capital and broadband, not the authors' 59-country sample (n = 141).
  It shows the estimator can give false positives, not that the published estimate is one.
- With country-persistent errors, a plain linear regression with HC1 errors also over-rejects,
  so that part is not specific to the nonlinear model.
- The hours-per-attack ratio assumes 900 working hours per semester; the 40.3 h benchmark covers IT staff only.
- Ransomware counts are unverified claims by criminal groups. Country is missing for most records before 2024,
  and December 2026 is partial. They do not measure outages.
