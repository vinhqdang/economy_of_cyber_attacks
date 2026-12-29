"""
02_monte_carlo.py -- what does the paper's NLS estimator report when the true cyber
effect is exactly zero?

Design
  Covariates (25 countries, 3 semesters, n = 75)
    L  : World Bank employment 2023 (thousand persons), from data/wb_employment_2023.csv
    K  : World Bank NE.GDI.FTOT.CD (gross fixed capital formation, current USD), 2023;
         latest available year used where 2023 is missing (year recorded); x12 as proxy level
    BB : World Bank IT.NET.USER.ZS (internet users, %), 2023 with the same fallback.
         Used as the broadband proxy.
    K, L, BB grow 1% per semester (t = 0, 1, 2).
    C  : Table 5 attack frequency x exp(N(0, 0.3)) noise per country-semester (assumption).
  DGP (true deltas = 0)
    log Y = -1.3793 + 0.78 log K + 0.125 log L + 0.36 log BB + e,  sd(e) = 0.24 in total.
    iid scenario:        e_it ~ N(0, 0.24^2)
    persistent scenario: e_it = eta_i + eps_it, var(eta) = 0.9 * 0.24^2, var(eps) = 0.1 * 0.24^2
  Estimator (NLS, 7 parameters in the full model)
    log Y = a + alpha log(K - dK C) + beta log(L - dL C) + gamma log(BB - dBB C) + e
    Each delta is parameterised as delta = b * u, with b = min_obs(X/C) (the feasibility
    bound that keeps every log argument positive) and u in [-20, 1 - 1e-6].
    Negative deltas are allowed. The test of delta = 0 is the test of u = 0 (scale-invariant).
    Multi-start: 5 starting values for u; a-gamma are the OLS given u0. Best converged SSR wins.
    Inference: HC1 robust SE from the analytic Jacobian; cluster-by-country SE (G/(G-1) and
    (n-1)/(n-p) corrections). Two-sided 5% tests use the normal critical value 1.96.
  Models per rep: full (dK, dL, dBB) and restricted (dL only).

Checks run before the Monte Carlo
  * Recovery: nonzero true dL (u = 0.3) with noise sd 1e-7 must be recovered; all three nonzero too.
  * Analytic Jacobian vs central finite differences.
  * Leave-one-out instrument: correlation of own C with mean C of the other 24 countries.
  * Power of the restricted test at u_L = 0.3 with the real noise (200 reps), for context.

Outputs: results/monte_carlo.json
Runtime: multiprocessing Pool(4); reps capped by --reps (default 1000).
"""

import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import pandas as pd
import requests
from scipy.optimize import least_squares

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
RES = os.path.join(ROOT, "results")
os.makedirs(RAW, exist_ok=True)
os.makedirs(RES, exist_ok=True)

TRUE_A, TRUE_ALPHA, TRUE_BETA, TRUE_GAMMA = -1.3793, 0.78, 0.125, 0.36
SD_E = 0.24
T = 3
GROWTH = 0.01
K_MULT = 12
SD_LOGC = 0.3
U_LO, U_HI = -20.0, 1.0 - 1e-6
STARTS = (0.0, 0.3, 0.8, -0.5, 0.95)
Z = 1.959963984540054
SEED = 20260101
ACTIVE_FULL = ("K", "L", "BB")
ACTIVE_L = ("L",)

N = 25
GLOBAL = {}       # covariates shared with workers (fork inherits them)


def fetch_wb(indicator, isos):
    """WB API, all years 2015-2024 in one call. Uses 2023 where present, else the latest year."""
    url = ("https://api.worldbank.org/v2/country/" + ";".join(isos) +
           f"/indicator/{indicator}?format=json&date=2015:2024&per_page=2000")
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    payload = r.json()
    with open(os.path.join(RAW, f"wb_{indicator}_2015_2024.json"), "w") as fh:
        json.dump(payload, fh)
    rows = payload[1] or []
    by = {}
    for row in rows:
        if row.get("value") is not None:
            by.setdefault(row["countryiso3code"], []).append((int(row["date"]), float(row["value"])))
    out = {}
    for iso in isos:
        vals = by.get(iso, [])
        if not vals:
            sys.exit(f"STOP: no {indicator} value for {iso} in 2015-2024; nothing invented.")
        vals_2023 = [v for v in vals if v[0] == 2023]
        year, val = vals_2023[0] if vals_2023 else max(vals)
        out[iso] = (year, val)
    return out


def load_inputs():
    t5 = pd.read_csv(os.path.join(DATA, "uguet_jung_table5.csv"))
    isos = t5["iso3"].tolist()
    emp = pd.read_csv(os.path.join(DATA, "wb_employment_2023.csv")).set_index("iso3")
    L0 = emp.loc[isos, "employment_persons"].values / 1000.0          # thousand persons
    gfcf = fetch_wb("NE.GDI.FTOT.CD", isos)
    bb = fetch_wb("IT.NET.USER.ZS", isos)
    K0 = np.array([gfcf[c][1] for c in isos]) * K_MULT
    BB0 = np.array([bb[c][1] for c in isos])
    years = {
        "gfcf_year_used": {c: gfcf[c][0] for c in isos},
        "internet_users_year_used": {c: bb[c][0] for c in isos},
    }
    return t5, isos, L0, K0, BB0, years


def build_panel(K0, L0, BB0):
    g = (1 + GROWTH) ** np.arange(T)
    K = (g[:, None] * K0[None, :]).ravel()          # obs k = t*N + i
    L = (g[:, None] * L0[None, :]).ravel()
    BB = (g[:, None] * BB0[None, :]).ravel()
    grp = np.tile(np.arange(N), T)                   # country index per obs
    return K, L, BB, grp


def design(theta, active, y, K, L, BB, C, b):
    """Residuals r = y - m and their Jacobian J = dr/dtheta (analytic)."""
    a, al, be, ga = theta[0], theta[1], theta[2], theta[3]
    d = {name: b[name] * theta[4 + j] for j, name in enumerate(active)}
    Kx = K - d.get("K", 0.0) * C
    Lx = L - d.get("L", 0.0) * C
    Bx = BB - d.get("BB", 0.0) * C
    m = a + al * np.log(Kx) + be * np.log(Lx) + ga * np.log(Bx)
    r = y - m
    n = y.shape[0]
    J = np.empty((n, 4 + len(active)))
    J[:, 0] = -1.0
    J[:, 1] = -np.log(Kx)
    J[:, 2] = -np.log(Lx)
    J[:, 3] = -np.log(Bx)
    for j, name in enumerate(active):
        if name == "K":
            J[:, 4 + j] = al * b["K"] * C / Kx
        elif name == "L":
            J[:, 4 + j] = be * b["L"] * C / Lx
        else:
            J[:, 4 + j] = ga * b["BB"] * C / Bx
    return r, J


def bounds_for(K, L, BB, C):
    return {"K": float(np.min(K / C)), "L": float(np.min(L / C)), "BB": float(np.min(BB / C))}


def start_linear(u0, y, K, L, BB, C, b, active):
    d = {name: b[name] * u0 for name in active}
    Kx = K - d.get("K", 0.0) * C
    Lx = L - d.get("L", 0.0) * C
    Bx = BB - d.get("BB", 0.0) * C
    X = np.column_stack([np.ones_like(y), np.log(Kx), np.log(Lx), np.log(Bx)])
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    return np.concatenate([coef, np.full(len(active), u0)])


def fit(y, K, L, BB, C, active, grp):
    """Multi-start NLS. Returns the best converged solution (or best overall, flagged)."""
    b = bounds_for(K, L, BB, C)
    p = 4 + len(active)
    lb = np.r_[np.full(4, -np.inf), np.full(len(active), U_LO)]
    ub = np.r_[np.full(4, np.inf), np.full(len(active), U_HI)]
    fun = lambda th: design(th, active, y, K, L, BB, C, b)[0]
    jac = lambda th: design(th, active, y, K, L, BB, C, b)[1]
    cands = []
    for u0 in STARTS:
        th0 = start_linear(u0, y, K, L, BB, C, b, active)
        try:
            res = least_squares(fun, th0, jac=jac, bounds=(lb, ub), method="trf",
                                xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=1000)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError, ZeroDivisionError):
            continue
        if not np.all(np.isfinite(res.x)):
            continue
        cands.append((bool(res.success), float(2 * res.cost), res.x))
    n_conv = sum(c[0] for c in cands)
    if not cands:
        return {"failed": True}
    conv = [c for c in cands if c[0]]
    pool = conv if conv else cands
    _, ssr, th = min(pool, key=lambda c: c[1])
    r, J = design(th, active, y, K, L, BB, C, b)
    n = y.shape[0]
    XtX_inv = np.linalg.pinv(J.T @ J)
    meat = (J * (r ** 2)[:, None]).T @ J
    V_hc1 = XtX_inv @ meat @ XtX_inv * n / (n - p)
    G = int(np.unique(grp).size)
    S = np.zeros((G, p))
    np.add.at(S, grp, J * r[:, None])
    V_cl = XtX_inv @ (S.T @ S) @ XtX_inv * (G / (G - 1)) * ((n - 1) / (n - p))
    se_h = np.sqrt(np.where(np.diag(V_hc1) > 0, np.diag(V_hc1), np.nan))
    se_c = np.sqrt(np.where(np.diag(V_cl) > 0, np.diag(V_cl), np.nan))
    k = len(active)
    return {
        "failed": False,
        "converged": bool(conv),
        "n_starts_converged": int(n_conv),
        "n_starts": len(cands),
        "ssr": ssr,
        "u": [float(v) for v in th[4:]],
        "delta": [float(b[name] * th[4 + j]) for j, name in enumerate(active)],
        "b": [b[name] for name in active],
        "se_hc1_u": [float(v) for v in se_h[4:4 + k]],
        "se_cl_u": [float(v) for v in se_c[4:4 + k]],
        "params": {"a": float(th[0]), "alpha": float(th[1]), "beta": float(th[2]), "gamma": float(th[3])},
    }


def one_rep(job):
    rep, scen_idx = job
    G_ = GLOBAL
    rng = np.random.default_rng([SEED, rep, scen_idx])
    C = np.exp(G_["logfreq"][None, :] + rng.normal(0, SD_LOGC, (T, N))).ravel()
    if scen_idx == 0:
        e = rng.normal(0, SD_E, (T, N)).ravel()
    else:
        eta = rng.normal(0, SD_E * np.sqrt(0.9), N)
        eps = rng.normal(0, SD_E * np.sqrt(0.1), (T, N))
        e = (eps + eta[None, :]).ravel()
    K, L, BB, grp = G_["K"], G_["L"], G_["BB"], G_["grp"]
    y = (TRUE_A + TRUE_ALPHA * np.log(K) + TRUE_BETA * np.log(L) + TRUE_GAMMA * np.log(BB) + e)
    return {
        "rep": rep,
        "full": fit(y, K, L, BB, C, ACTIVE_FULL, grp),
        "dL_only": fit(y, K, L, BB, C, ACTIVE_L, grp),
    }


def summarise(recs, key, names, persistent):
    out = {}
    ok = [r[key] for r in recs if not r[key].get("failed")]
    out["n_reps"] = len(recs)
    out["n_failed_all_starts"] = len(recs) - len(ok)
    out["n_no_start_converged"] = sum(1 for r in ok if not r["converged"])
    out["n_any_se_nan"] = sum(1 for r in ok if np.any(np.isnan(r["se_hc1_u"])))
    for j, nm in enumerate(names):
        u = np.array([r["u"][j] for r in ok])
        d = np.array([r["delta"][j] for r in ok])
        bnd = np.array([r["b"][j] for r in ok])
        sh = np.array([r["se_hc1_u"][j] for r in ok])
        sc = np.array([r["se_cl_u"][j] for r in ok])
        th = u / sh
        tc = u / sc
        res = {
            "reject_rate_5pct_HC1": float(np.mean(np.abs(th) > Z)),
            "share_positive_and_significant_HC1": float(np.mean((u > 0) & (np.abs(th) > Z))),
            "share_u_within_1pct_of_upper_bound": float(np.mean(u >= 0.99)),
            "share_u_at_lower_limit": float(np.mean(u <= U_LO + 1e-6)),
            "median_abs_delta_absolute_units": float(np.median(np.abs(d))),
            "median_abs_u_bound_units": float(np.median(np.abs(u))),
            "median_feasibility_bound_absolute": float(np.median(bnd)),
            "se_nan_reps": int(np.sum(np.isnan(sh))),
        }
        if persistent:
            res["reject_rate_5pct_cluster_by_country"] = float(np.mean(np.abs(tc) > Z))
            res["share_positive_and_significant_cluster"] = float(np.mean((u > 0) & (np.abs(tc) > Z)))
        out[nm] = res
    return out


def validation(base):
    """Recovery checks with known truth; Jacobian check; power of the restricted test."""
    K, L, BB, grp = base["K"], base["L"], base["BB"], base["grp"]
    rng = np.random.default_rng(SEED + 7)
    C = np.exp(base["logfreq"][None, :] + rng.normal(0, SD_LOGC, (T, N))).ravel()
    b = bounds_for(K, L, BB, C)
    out = {}

    def gen(u_true, sd):
        d = {nm: b[nm] * uu for nm, uu in u_true.items()}
        Kx = K - d.get("K", 0) * C
        Lx = L - d.get("L", 0) * C
        Bx = BB - d.get("BB", 0) * C
        e = rng.normal(0, sd, K.shape[0])
        return TRUE_A + TRUE_ALPHA * np.log(Kx) + TRUE_BETA * np.log(Lx) + TRUE_GAMMA * np.log(Bx) + e

    # 1) dL only, tiny noise
    y1 = gen({"L": 0.3}, 1e-7)
    f1 = fit(y1, K, L, BB, C, ACTIVE_L, grp)
    out["recovery_dL_only_u0.3_sd1e-7"] = {"true_u": 0.3, "est_u": f1["u"][0], "abs_error": abs(f1["u"][0] - 0.3),
                                           "pass_1e-5": bool(abs(f1["u"][0] - 0.3) < 1e-5)}
    # 2) all three nonzero, tiny noise, full model
    truth = {"K": 0.2, "L": 0.3, "BB": -0.4}
    y2 = gen(truth, 1e-7)
    f2 = fit(y2, K, L, BB, C, ACTIVE_FULL, grp)
    errs = [abs(f2["u"][j] - truth[nm]) for j, nm in enumerate(ACTIVE_FULL)]
    out["recovery_full_u_0.2_0.3_-0.4_sd1e-7"] = {"true_u": truth, "est_u": dict(zip(ACTIVE_FULL, f2["u"])),
                                                 "max_abs_error": max(errs), "pass_1e-5": bool(max(errs) < 1e-5)}
    # 3) Jacobian vs central finite differences at a random interior point
    th = np.array([0.1, 0.8, 0.1, 0.3, 0.2, 0.3, -0.2])
    _, Ja = design(th, ACTIVE_FULL, y2, K, L, BB, C, b)
    Jn = np.zeros_like(Ja)
    for j in range(th.size):
        h = 1e-6 * max(1.0, abs(th[j]))
        tp, tm = th.copy(), th.copy()
        tp[j] += h
        tm[j] -= h
        Jn[:, j] = (design(tp, ACTIVE_FULL, y2, K, L, BB, C, b)[0] - design(tm, ACTIVE_FULL, y2, K, L, BB, C, b)[0]) / (2 * h)
    rel = np.max(np.abs(Ja - Jn) / np.maximum(1.0, np.abs(Jn)))
    out["jacobian_max_rel_error_vs_finite_diff"] = float(rel)
    # 4) power of the restricted dL test at u = 0.3, real noise, 200 reps (context only)
    rej = 0
    for k in range(200):
        r2 = np.random.default_rng([SEED, 999, k])
        Ck = np.exp(base["logfreq"][None, :] + r2.normal(0, SD_LOGC, (T, N))).ravel()
        bk = bounds_for(K, L, BB, Ck)
        dk = bk["L"] * 0.3 * Ck
        Lx = L - dk
        yk = TRUE_A + TRUE_ALPHA * np.log(K) + TRUE_BETA * np.log(Lx) + TRUE_GAMMA * np.log(BB) + r2.normal(0, SD_E, K.shape[0])
        fk = fit(yk, K, L, BB, Ck, ACTIVE_L, grp)
        if not fk.get("failed") and abs(fk["u"][0] / fk["se_hc1_u"][0]) > Z:
            rej += 1
    out["power_dL_u0.3_restricted_HC1_200reps"] = rej / 200
    return out


def loo_check(base):
    rng = np.random.default_rng(SEED + 11)
    C = np.exp(base["logfreq"][None, :] + rng.normal(0, SD_LOGC, (T, N)))   # T x N
    M = (C.sum(axis=1, keepdims=True) - C) / (N - 1)                       # leave-one-out mean
    raw0 = float(np.corrcoef(C[0], M[0])[0, 1])
    raw_pool = float(np.corrcoef(C.ravel(), M.ravel())[0, 1])
    Cd = C - C.mean(axis=1, keepdims=True)
    Md = M - M.mean(axis=1, keepdims=True)
    dm0 = float(np.corrcoef(Cd[0], Md[0])[0, 1])
    dm_pool = float(np.corrcoef(Cd.ravel(), Md.ravel())[0, 1])
    f = base["freq"].astype(float)
    real = float(np.corrcoef(f, (f.sum() - f) / (N - 1))[0, 1])
    return {
        "corr_own_C_vs_LOO_mean_one_period_raw": raw0,
        "corr_own_C_vs_LOO_mean_pooled_periods_raw": raw_pool,
        "corr_after_removing_period_means_one_period": dm0,
        "corr_after_removing_period_means_pooled": dm_pool,
        "corr_real_table5_frequencies_vs_LOO_mean": real,
        "note": "Within one period the LOO mean is (S - C_i)/(N-1) with S the period total, a constant, "
                "so the correlation is -1 by construction. Pooled over periods the period totals differ, "
                "so the pooled raw correlation is not -1; removing period means restores -1.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1000)
    args = ap.parse_args()
    t0 = time.time()

    t5, isos, L0, K0, BB0, years = load_inputs()
    K, L, BB, grp = build_panel(K0, L0, BB0)
    logfreq = np.log(t5["frequency"].values.astype(float))
    base = {"K": K, "L": L, "BB": BB, "grp": grp, "logfreq": logfreq, "freq": t5["frequency"].values}
    GLOBAL.update(base)

    print("Covariate summary (n = %d obs):" % K.size)
    print("  L thousand persons min/max: %.1f / %.1f" % (L.min(), L.max()))
    print("  K (USD, x12) min/max: %.3e / %.3e" % (K.min(), K.max()))
    print("  BB %% min/max: %.2f / %.2f ; obs with BB > 100 after growth: %d" % (BB.min(), BB.max(), int(np.sum(BB > 100))))

    print("\nValidation ...")
    val = validation(base)
    for k, v in val.items():
        print("  ", k, v)

    loo = loo_check(base)
    print("\nLeave-one-out:", json.dumps(loo, indent=1))

    jobs = [(rep, s) for s in (0, 1) for rep in range(args.reps)]
    ctx = mp.get_context("fork")
    with ctx.Pool(4) as pool:
        results = pool.map(one_rep, jobs, chunksize=8)
    by_scen = {"iid": [], "persistent": []}
    for (rep, s), rec in zip(jobs, results):
        by_scen["iid" if s == 0 else "persistent"].append(rec)

    summary = {}
    for scen, recs in by_scen.items():
        pers = scen == "persistent"
        summary[scen] = {
            "full_model_dK_dL_dBB": summarise(recs, "full", ["dK", "dL", "dBB"], pers),
            "restricted_dL_only": summarise(recs, "dL_only", ["dL"], pers),
        }
    print("\nResults (reps per scenario = %d)" % args.reps)
    print(json.dumps(summary, indent=1))

    out = {
        "settings": {
            "reps_per_scenario": args.reps, "T": T, "N": N, "n_obs": int(K.size),
            "true_params": {"a": TRUE_A, "alpha": TRUE_ALPHA, "beta": TRUE_BETA, "gamma": TRUE_GAMMA,
                            "deltas": 0.0, "sd_e_total": SD_E},
            "persistent_share_country_variance": 0.9,
            "logC_noise_sd": SD_LOGC, "growth_per_semester": GROWTH, "K_multiplier": K_MULT,
            "starts_u": list(STARTS), "u_range": [U_LO, U_HI],
            "critical_value": Z, "seed": SEED,
            "wb_years_used": years,
            "assumptions": ["C = Table 5 frequency times lognormal noise (sd 0.3 on log)",
                            "K = GFCF x 12 proxy", "BB = internet users % proxy",
                            "employment used for L"],
        },
        "validation": val,
        "leave_one_out": loo,
        "monte_carlo": summary,
        "runtime_seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(RES, "monte_carlo.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print("\nRuntime %.1f s. Wrote %s" % (time.time() - t0, os.path.join(RES, "monte_carlo.json")))


if __name__ == "__main__":
    main()
