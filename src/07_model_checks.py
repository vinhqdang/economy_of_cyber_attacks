"""Numerical checks of the shutdown model in paper/manuscript.tex. Parameters are illustrative, not estimates.

Gaussian alarm: s ~ N(0,1) if clean, N(mu,1) if compromised. Shutdown costs c, running while compromised costs l > c.
Each result is checked on random parameter draws (Proposition 6 for one functional form of p(a, A, d)); the optimal rule is also found by brute force.
Outputs: results/model_checks.json, results/fig_model.png. Runtime: a few seconds.
"""
import json
import os

import matplotlib
import numpy as np
from scipy.stats import norm

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))


def cutoff(p, mu, c, l):
    return mu / 2 + (np.log((1 - p) / p) + np.log(c / (l - c))) / mu


def stats(p, mu, c, l):
    s = cutoff(p, mu, c, l)
    clean, comp = norm.sf(s), norm.sf(s - mu)            # P(shut | clean), P(shut | compromised)
    total, false = p * comp + (1 - p) * clean, (1 - p) * clean
    loss = c * total + l * p * (1 - comp)
    return dict(s=s, clean=clean, comp=comp, total=total, false=false, false_share=false / np.maximum(total, 1e-300), loss=loss)


def check_limits_and_contagion(rng, n):
    """Proposition 4 (limits in alarm quality) and Corollary 1 (news raises shutdowns among clean firms)."""
    p4 = c1 = 0
    for _ in range(n):
        l = rng.uniform(0.5, 5)
        k = rng.uniform(0.05, 0.95)
        p = rng.uniform(0.02, 0.98)
        while abs(p - k) < 0.02:
            p = rng.uniform(0.02, 0.98)
        weak, sharp = stats(p, 0.005, k * l, l)["total"], stats(p, 40, k * l, l)["total"]
        p4 += bool(abs(weak - float(p > k)) < 1e-6 and abs(sharp - p) < 1e-6)
        lo, hi = np.sort(rng.uniform(0.01, 0.99, 2))
        pi = rng.uniform(0.05, 0.95)
        before = pi * hi + (1 - pi) * lo
        post = pi * hi / before
        after = post * hi + (1 - post) * lo
        mu = rng.uniform(0.5, 3)
        c1 += bool(stats(after, mu, k * l, l)["clean"] > stats(before, mu, k * l, l)["clean"])
    return p4, c1


def check_dividend(rng, n):
    """Proposition 6 with p = 1 - exp(-A (k + a) / (1 + d)), so p(0,0,0) = 0 and p -> 1 as A grows."""
    ok = 0
    a, d = np.meshgrid(np.linspace(0, 1, 41), np.linspace(0, 1, 41), indexing="ij")
    for _ in range(n):
        mu, l, k = rng.uniform(0.5, 3), rng.uniform(0.5, 5), rng.uniform(0.05, 1)
        c, m, g, ec, ex = l * rng.uniform(0.05, 0.95), rng.uniform(0, 1), rng.uniform(0.1, 3), *rng.uniform(0, 2, 2)

        def solve(cap):
            p = 1 - np.exp(-cap * (k + a) / (1 + d))
            with np.errstate(divide="ignore"):
                r = stats(p, mu, c, l)
            w = g * a - d - r["loss"] - m * p
            i = np.unravel_index(np.argmax(w), w.shape)
            return w[i], (ec * r["total"] + ex * p * (1 - r["comp"]))[i]
        w = [solve(cap) for cap in (0.01, 0.1, 0.5, 1, 2, 5, 10, 1e5)]        # W0 = 0 and no external cost without AI
        priv = np.array([x[0] for x in w])
        soc = w[-1][0] - w[-1][1]
        ok += bool((np.diff(priv) < 1e-12).all() and (priv >= g - c - m - 1e-9).all()
                   and abs(priv[-1] - (g - c - m)) < 1e-6 and abs(soc - (g - c - m - ec)) < 1e-6)
    return ok


def main():
    rng = np.random.default_rng(1)
    n = 400
    p = np.linspace(0.002, 0.998, 1500)
    out = {k: 0 for k in ("P1_total_increasing", "P1_clean_rate_increasing", "P2_false_single_peak", "P2_peak_condition",
                          "P3_false_share_decreasing", "P5_loss_increasing_concave_capped", "P5_envelope",
                          "brute_force_matches_rule", "P6_social_cutoff_and_tax")}
    grid = np.linspace(-15, 25, 8001)
    for _ in range(n):
        mu, l = rng.uniform(0.5, 3), rng.uniform(0.5, 5)
        c = l * rng.uniform(0.05, 0.95)
        r = stats(p, mu, c, l)
        tol = 1e-12
        out["P1_total_increasing"] += bool((np.diff(r["total"]) > -tol).all())
        out["P1_clean_rate_increasing"] += bool((np.diff(r["clean"]) > -tol).all())
        sg = np.sign(np.where(np.abs(np.diff(r["false"])) < tol, 0, np.diff(r["false"])))
        sg = sg[sg != 0]
        out["P2_false_single_peak"] += bool(sg[0] > 0 and sg[-1] < 0 and (np.diff(sg) != 0).sum() == 1)
        k = int(np.argmax(r["false"]))
        hazard = norm.pdf(r["s"]) / norm.sf(r["s"])
        cross = int(np.argmax(hazard < mu * p))
        out["P2_peak_condition"] += bool(abs(k - cross) <= 2)
        ok = r["total"] > 1e-10                          # avoid 0/0 in the far tail
        out["P3_false_share_decreasing"] += bool((np.diff(r["false_share"][ok]) < 1e-9).all())
        d1 = np.diff(r["loss"])
        out["P5_loss_increasing_concave_capped"] += bool((d1 > -tol).all() and (np.diff(d1) < 1e-10).all()
                                                         and (r["loss"] <= np.minimum(c, p * l) + tol).all())
        slope = c * (r["comp"] - r["clean"]) + l * (1 - r["comp"])
        num = np.gradient(r["loss"], p)
        out["P5_envelope"] += bool(np.allclose(slope[5:-5], num[5:-5], atol=2e-3 * l))
        q = rng.uniform(0.02, 0.98)                      # brute force over all cutoffs
        cost = c * (q * norm.sf(grid - mu) + (1 - q) * norm.sf(grid)) + l * q * norm.cdf(grid - mu)
        out["brute_force_matches_rule"] += bool(abs(cost.min() - stats(q, mu, c, l)["loss"]) < 1e-5)
        ec, ex = rng.uniform(0, 3), rng.uniform(0, 3)
        ec = min(ec, 0.95 * (l + ex - c))                # keep the social cutoff inside (0, 1)
        social = (c + ec) / (l + ex)
        tax = (l * ec - c * ex) / (l + ex)
        out["P6_social_cutoff_and_tax"] += bool(np.isclose((c + tax) / l, social)
                                                and ((social > c / l) == (ec / c > ex / l)))
    out["P4_limits"], out["C1_contagion"] = check_limits_and_contagion(rng, n)
    out["P6_dividend"] = check_dividend(rng, n)
    out["P7_social_cutoff_and_tax"] = out.pop("P6_social_cutoff_and_tax")
    res = {"parameter_draws": n, "draws_passing": out}
    # Proposition 4: limits as the alarm becomes uninformative or perfect
    c, l = 0.2, 1.0
    res["P4_limits_c_over_l_0.2"] = {f"p={q}": {f"mu={m}": round(float(stats(q, m, c, l)["total"]), 4)
                                               for m in (0.01, 0.5, 1, 2, 4, 20)} for q in (0.1, 0.4)}
    json.dump(res, open(os.path.join(RES, "model_checks.json"), "w"), indent=2)
    print(json.dumps(res, indent=1))
    assert all(v == n for v in out.values()), "a proposition failed on the grid"

    r = stats(p, 1.5, c, l)
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    for k, lab, col, y in (("total", "All shutdowns", "#1f4e79", 0.62), ("false", "Shutdowns of\nclean firms", "#c0621a", 0.66)):
        ax[0].plot(p, r[k], color=col, lw=2)
        i = int(np.searchsorted(p, y))
        ax[0].annotate(lab, (p[i], r[k][i]), xytext=(-8, 8) if k == "total" else (6, 4), textcoords="offset points",
                       ha="right" if k == "total" else "left", color=col, fontsize=9)
    ax[0].set(xlabel="Probability of compromise", ylabel="Share of firms", ylim=(0, 1.02), xlim=(0, 1),
              title="Shutdowns rise; false ones rise, then fall")
    ax[1].plot(p, p * l, color="0.6", lw=1.5, ls="--")
    ax[1].plot(p, r["loss"], color="#1f4e79", lw=2)
    ax[1].axhline(c, color="#c0621a", lw=1)
    ax[1].text(0.98, c + 0.015, "Cost of a shutdown", ha="right", color="#c0621a", fontsize=9)
    ax[1].text(0.03, 0.5, "Without the option\nto shut down", ha="left", color="0.4", fontsize=9)
    ax[1].text(0.98, c - 0.05, "With the option", ha="right", color="#1f4e79", fontsize=9)
    ax[1].set(xlabel="Probability of compromise", ylabel="Expected avoidable loss", ylim=(0, 0.6), xlim=(0, 1),
              title="The option caps the avoidable loss")
    for x in ax:
        x.spines[["top", "right"]].set_visible(False)
        x.title.set_fontsize(10)
    fig.tight_layout()
    fig.savefig(os.path.join(RES, "fig_model.png"), dpi=300)


if __name__ == "__main__":
    main()
