"""
Plotting helpers adapted from PyStatlas by Thierry Warin.

    PyStatlas: A Python gallery of statistical graphics for the social sciences
    https://github.com/warint/pystatlas  ·  https://warin.ca/pystatlas/
    Code taken from commit b0bdda2e244ef0c5b101fe83012220c1bcc9b2df (2 Dec 2026).

Each gallery chart is a standalone script on simulated data. I've turned the ones I use into
functions that take my own data, and removed the simulated data and chart-specific titles. The
plotting logic, layout and styling are Thierry Warin's. Each function names the gallery chart it
was adapted from.

PyStatlas is released under the MIT License, reproduced here as it requires:

    MIT License

    Copyright (c) 2026 Thierry Warin

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

Usage:
    import pystatlas as psa
    psa.use_style()                      # optional: the PyStatlas look
    psa.forest_plot(...)
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter
from matplotlib.transforms import blended_transform_factory
from scipy import stats
from statsmodels.stats.meta_analysis import combine_effects
from statsmodels.stats.proportion import proportion_confint

BLUE, ORANGE, GREY, LIGHT, INK, MUTED = "#007AFF", "#FF9500", "#8E8E93", "#C7C7CC", "#3A3A3C", "#6E6E73"


def _subtitle(ax, text):
    """The small grey line of statistics under each PyStatlas title."""
    ax.text(0, 1.02, text, transform=ax.transAxes, fontsize=9.5, color=MUTED)


# ------------------------------------------------------------------------------------------ style
def use_style():
    """Apply the PyStatlas Matplotlib style (from `pystatlas.mplstyle` in the PyStatlas repo)."""
    plt.rcParams.update({
        "figure.figsize": (8, 5), "figure.dpi": 110, "figure.facecolor": "white",
        "figure.titlesize": 15, "figure.titleweight": "semibold",
        "font.family": "sans-serif",
        "font.sans-serif": ["SF Pro Display", "SF Pro Text", "Helvetica Neue", "Helvetica", "Inter",
                            "Arial", "DejaVu Sans"],
        "font.size": 11, "text.color": "#1d1d1f", "axes.labelcolor": "#1d1d1f",
        "axes.edgecolor": "#c7c7cc", "axes.linewidth": 0.8, "axes.facecolor": "white",
        "axes.titlesize": 13, "axes.titleweight": "semibold", "axes.titlelocation": "left",
        "axes.titlepad": 12, "axes.labelsize": 11, "axes.labelpad": 6,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
        "axes.prop_cycle": plt.cycler(color=["#007AFF", "#FF9500", "#34C759", "#FF3B30", "#AF52DE",
                                             "#5AC8FA", "#FF2D55", "#5856D6", "#A2845E", "#8E8E93"]),
        "grid.color": "#e5e5ea", "grid.linewidth": 0.8, "grid.linestyle": "-",
        "xtick.color": "#6e6e73", "ytick.color": "#6e6e73",
        "xtick.labelsize": 10, "ytick.labelsize": 10,
    })


# ------------------------------------------------------------------------------------------ forest
def pool_correlations(r, n, labels=None, spearman=True):
    """Random-effects (DerSimonian–Laird) pooling of correlations via Fisher's z.

    Not from PyStatlas: a small helper so per-series correlations can go into `forest_plot`.
    Var(z) = 1/(n-3) for Pearson, 1.06/(n-3) for Spearman (Fieller, Hartley & Pearson, 1957).
    With very small n (e.g. 5 contestants) these intervals are rough approximations.
    Returns (per-group table on the correlation scale, pooled row, statsmodels results).
    """
    r = np.clip(np.asarray(r, float), -0.999, 0.999)
    n = np.broadcast_to(np.asarray(n, float), r.shape)
    z, v = np.arctanh(r), (1.06 if spearman else 1.0) / (n - 3)
    res = combine_effects(z, v, method_re="dl", row_names=labels)
    tab = res.summary_frame()
    tab[["eff", "ci_low", "ci_upp"]] = np.tanh(tab[["eff", "ci_low", "ci_upp"]])
    return tab.iloc[:len(r)], tab.loc["random effect"], res


def forest_plot(est, low, high, labels, weights=None, pooled=None, het=None, ref=0.0,
                xlabel="Estimate (95% CI)", title=None, est_fmt="{:.2f}", ax=None):
    """Forest plot: one row per group (square sized by weight, 95% CI whisker), optional pooled
    diamond, and an estimate [CI] / weight table on the right.

    Adapted from PyStatlas `gallery/10-inference-uncertainty/05-meta-analysis-forest`.
    pooled: (estimate, low, high) for the diamond, e.g. from `pool_correlations`.
    het: statsmodels CombineResults (adds Q, p, I², tau² to the subtitle).
    """
    est, low, high = map(np.asarray, (est, low, high))
    k = len(est)
    w = np.full(k, 1 / k) if weights is None else np.asarray(weights) / np.sum(weights)
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 0.36 * k + 2.4))
    y = np.arange(k, 0, -1) + 1.0
    ax.hlines(y, low, high, color=INK, lw=1.2)
    ax.scatter(est, y, marker="s", s=900 * w, color=BLUE, zorder=3)

    tr = blended_transform_factory(ax.transAxes, ax.transData)
    fmt = lambda e, a, b: (est_fmt.format(e) + f" [{est_fmt.format(a)}, {est_fmt.format(b)}]").replace("-", "−")
    for x, head in [(1.04, "Estimate [95% CI]"), (1.40, "Weight")]:
        ax.text(x, k + 2, head, transform=tr, fontsize=9.5, fontweight="semibold", va="center")
    for yi, e, a, b, wi in zip(y, est, low, high, w):
        ax.text(1.04, yi, fmt(e, a, b), transform=tr, fontsize=9, va="center", color=INK)
        ax.text(1.40, yi, f"{100 * wi:.1f}%", transform=tr, fontsize=9, va="center", color=INK)

    ticks, ticklabels = list(y), list(labels)
    if pooled is not None:
        lo, mid, hi = pooled
        ax.fill([lo, mid, hi, mid], [0.5, 0.85, 0.5, 0.15], color=ORANGE, zorder=3)
        ax.vlines(mid, -0.2, k + 1.5, color=ORANGE, lw=1, ls="--", zorder=1)
        ax.text(1.04, 0.5, fmt(mid, lo, hi), transform=tr, fontsize=9, va="center", fontweight="semibold")
        ax.text(1.40, 0.5, "100%", transform=tr, fontsize=9, va="center", fontweight="semibold")
        ticks.append(0.5); ticklabels.append("Random effects (DL)")
    if ref is not None:
        ax.vlines(ref, -0.2, k + 1.5, color=GREY, lw=1)

    ax.set_yticks(ticks, ticklabels)
    if pooled is not None:
        ax.get_yticklabels()[-1].set_fontweight("semibold")
    ax.set_ylim(-0.2, k + 2.6)
    ax.grid(False); ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", labelcolor="#1D1D1F")
    ax.set_xlabel(xlabel)
    if title:
        ax.set_title(title, pad=26)
    if het is not None:
        q_p = stats.chi2.sf(het.q, het.df_resid)
        i2, tau2 = max(0.0, het.i2), max(0.0, het.tau2)   # statsmodels leaves these untruncated; both are floored at 0
        _subtitle(ax, f"Q({het.df_resid:.0f}) = {het.q:.1f}, p = {q_p:.3f} · I² = {100 * i2:.0f}% · "
                      f"τ² = {tau2:.3f} · k = {k}")
    return ax


# ------------------------------------------------------------------------------- proportions + CI
def proportions_plot(k, n, labels, ref=None, ref_label="chance", xlabel="Proportion (Wilson 95% CI)",
                     title=None, subtitle=None, sort=False, ax=None):
    """Dot plot of proportions with Wilson 95% CIs and k / n labels on the right.

    Adapted from PyStatlas `gallery/03-proportions-surveys/04-proportions-with-ci`.
    ref: a reference proportion drawn as a dashed line (e.g. 0.2 for 1-in-5 chance).
    """
    g = pd.DataFrame({"k": np.asarray(k, float), "n": np.asarray(n, float)}, index=list(labels))
    g["p"] = g.k / g.n
    g["low"], g["high"] = proportion_confint(g.k, g.n, alpha=0.05, method="wilson")
    if sort:
        g = g.sort_values("p")
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 0.45 * len(g) + 1.6))
    y = np.arange(len(g))
    if ref is not None:
        ax.axvline(ref, color=GREY, lw=1, ls="--", zorder=1)
        ax.text(ref, len(g) - 0.45, f" {ref_label} {ref:.0%}", fontsize=9, color=MUTED, va="bottom")
    ax.hlines(y, g.low, g.high, color=BLUE, lw=2.5, alpha=0.45, zorder=2)
    ax.scatter(g.p, y, s=80, color=BLUE, edgecolor="white", lw=1.5, zorder=3)
    for yi, (_, row) in zip(y, g.iterrows()):
        ax.text(1.04, yi, f"{row.p:.0%}", va="center", fontsize=10, fontweight="semibold", color=BLUE)
        ax.text(1.12, yi, f"{row.k:.0f} / {row.n:.0f}", va="center", fontsize=9.5, color=MUTED)
    ax.set_yticks(y, g.index)
    ax.set_ylim(-0.6, len(g) - 0.2)
    ax.set_xlim(0, 1.26)
    ax.set_xticks(np.arange(0, 1.01, 0.2))
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    if title:
        ax.set_title(title, pad=26)
    if subtitle:
        _subtitle(ax, subtitle)
    return g, ax


# ------------------------------------------------------------------------------------- bootstrap
def bootstrap_plot(dist, observed, intervals, xlabel="Bootstrap estimate", title=None, subtitle=None,
                   highlight="BCa", ax=None):
    """Histogram of a bootstrap distribution, the highlighted interval shaded, and each interval
    drawn as a bar above the histogram.

    Adapted from PyStatlas `gallery/10-inference-uncertainty/01-bootstrap-distribution`.
    intervals: dict {name: (low, high)}, e.g. {"Percentile": (..), "BCa": (..)}.
    highlight: which interval to shade in the histogram (falls back to the first one).
    """
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 5))
    names = list(intervals)
    lo, hi = intervals.get(highlight, intervals[names[0]])
    counts, edges, bars = ax.hist(dist, bins=60, color=LIGHT, edgecolor="white", lw=0.4)
    half = (edges[1] - edges[0]) / 2
    for b, left in zip(bars, edges[:-1]):
        if lo <= left + half <= hi:
            b.set_facecolor(BLUE); b.set_alpha(0.75)
    top = counts.max()
    for i, name in enumerate(names):
        a, b = intervals[name]
        c = BLUE if name == highlight else GREY
        yy = top * (1.12 + 0.12 * i)
        ax.plot([a, b], [yy, yy], color=c, lw=3, solid_capstyle="butt")
        ax.vlines([a, b], yy - top * 0.03, yy + top * 0.03, color=c, lw=2)
        ax.text(b + 0.015 * (edges[-1] - edges[0]), yy, f"{name} 95% CI  [{a:.2f}, {b:.2f}]",
                ha="left", va="center", fontsize=9.5, color=c, fontweight="semibold")
    ax.vlines(observed, 0, top * (1.1 + 0.12 * len(names)), color=ORANGE, lw=2, zorder=3)
    ax.text(observed, top * (1.12 + 0.12 * len(names)), f"observed = {observed:.2f}", ha="center",
            va="bottom", fontsize=9.5, color=ORANGE, fontweight="semibold")
    ax.set_ylim(0, top * (1.24 + 0.12 * len(names)))
    ax.set_xlabel(xlabel); ax.set_ylabel("Resamples")
    if title:
        ax.set_title(title, pad=26)
    if subtitle:
        _subtitle(ax, subtitle)
    return ax


# ----------------------------------------------------------------------------------- coefficients
def coef_plot(coefs, labels=None, xlabel="Estimate (95% CI)", title=None, subtitle=None, ax=None):
    """Coefficient plot: one row per term, 95% CI, significant terms (p < .05) in colour, stars.

    Adapted from PyStatlas `gallery/05-regression-models/01-coefficient-plot`.
    coefs: DataFrame indexed by term with columns estimate, low, high and (optionally) p.
           For a statsmodels result: tidy_coefs(model).
    """
    coefs = coefs.sort_values("estimate")
    p = coefs["p"] if "p" in coefs else pd.Series(0.0, index=coefs.index)
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 0.5 * len(coefs) + 1.6))
    y = np.arange(len(coefs))
    colors = np.where(p < 0.05, BLUE, "#AEAEB2")
    ax.axvline(0, color=GREY, lw=1, ls="--", zorder=1)
    ax.hlines(y, coefs["low"], coefs["high"], color=colors, lw=2.5, zorder=2)
    ax.scatter(coefs["estimate"], y, s=80, color=colors, edgecolor="white", lw=1.5, zorder=3)
    for yi, (term, row) in zip(y, coefs.iterrows()):
        pv = p[term]
        stars = "***" if pv < .001 else "**" if pv < .01 else "*" if pv < .05 else ""
        ax.annotate(f"{row.estimate:+.2f}{stars if 'p' in coefs else ''}", (row.high, yi), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=10, color=INK)
    ax.set_yticks(y, [labels.get(t, t) for t in coefs.index] if labels else coefs.index)
    ax.grid(axis="x"); ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    ax.margins(x=0.15)
    if title:
        ax.set_title(title, pad=26)
    if subtitle:
        _subtitle(ax, subtitle)
    return ax


def tidy_coefs(model, drop=("Intercept",)):
    """estimate / low / high / p table from a fitted statsmodels result (for `coef_plot`)."""
    ci = model.conf_int().drop(list(drop), errors="ignore")
    return (ci.assign(estimate=model.params, p=model.pvalues)
              .rename(columns={0: "low", 1: "high"}).dropna())


# ------------------------------------------------------------------------------------ calibration
def calibration_plot(y_true, predictions, n_bins=10, title=None, subtitle=None):
    """Reliability diagram: mean predicted vs observed rate per quantile bin of predicted risk,
    with Wilson 95% CIs, Brier scores and a histogram of predictions underneath.

    Adapted from PyStatlas `gallery/06-model-diagnostics/04-calibration-plot`.
    predictions: dict {model name: array of predicted probabilities}.
    """
    y_true = np.asarray(y_true)
    fig, (ax, axh) = plt.subplots(2, 1, figsize=(7, 7.4), sharex=True,
                                  gridspec_kw=dict(height_ratios=[4, 1.1], hspace=0.05))
    ax.plot([0, 1], [0, 1], color="#AEAEB2", lw=1, ls="--", label="Perfect calibration")
    bins = np.linspace(0, 1, 41)
    markers, colours = "osD^v", [BLUE, ORANGE, "#34C759", "#FF3B30", "#AF52DE"]
    for i, (name, p) in enumerate(predictions.items()):
        p = np.asarray(p)
        tab = (pd.DataFrame({"p": p, "y": y_true})
                 .assign(bin=lambda d: pd.qcut(d.p, n_bins, labels=False, duplicates="drop"))
                 .groupby("bin").agg(pred=("p", "mean"), obs=("y", "mean"), k=("y", "sum"), n=("y", "size")))
        lo, hi = proportion_confint(tab.k, tab.n, method="wilson")
        brier = np.mean((p - y_true) ** 2)
        c = colours[i % len(colours)]
        ax.errorbar(tab.pred, tab.obs, yerr=[tab.obs - lo, hi - tab.obs], fmt=markers[i % 5] + "-", color=c,
                    ms=7, mec="white", mew=1.2, lw=1.6, capsize=0, elinewidth=1.4,
                    label=f"{name} · Brier = {brier:.3f}")
        axh.hist(p, bins=bins, color=c, alpha=0.15, lw=0)
        axh.hist(p, bins=bins, color=c, histtype="step", lw=1.4)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.grid(axis="x")
    ax.set_ylabel("Observed rate")
    ax.legend(loc="upper left", alignment="left", title=f"Quantile bins of predicted risk, 95% Wilson CI")
    axh.set_xlabel("Predicted probability"); axh.set_ylabel("Count", fontsize=10)
    axh.grid(axis="x")
    if title:
        ax.set_title(title, pad=26)
    if subtitle:
        _subtitle(ax, subtitle)
    return fig, (ax, axh)
