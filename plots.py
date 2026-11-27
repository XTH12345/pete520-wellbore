"""Matplotlib figures for the wellbore stability app. Every figure has a title, axis titles with units and a legend."""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

import engine

C = {"good": "#0aac23", "crit": "#dc3c3d", "warn": "#fbb315", "ink": "#17212b", "ink2": "#51606e", "grid": "#e6eaee",
     "accent": "#0f5e7d", "th": "#257de0", "z": "#f47230", "r": "#00b894"}
NAMES = {"th": ("σ′θ (tangential)", "-"), "z": ("σ′z (axial)", "--"), "r": ("σ′r (radial)", ":")}
SCEN = {"nodiff": "without mud diffusion", "diff": "with mud diffusion"}
plt.rcParams.update({"font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.edgecolor": "#b9c2cb",
                     "axes.grid": True, "grid.color": C["grid"], "axes.axisbelow": True, "figure.dpi": 110})


def _nice_ceil(x):
    step = engine.nice_step(x / 6)
    return math.ceil(x / step) * step


def window_figure(wb, u, x_max):
    """Mud-weight window bars with and without diffusion."""
    k, mwk = wb.k, u["mwk"]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    rows = [("nodiff", "Without mud diffusion"), ("diff", "With mud diffusion")]
    for i, (key, name) in enumerate(rows):
        y = 1 - i
        sc = wb.scen[key]
        for s in engine.window_segments(wb, key, x_max):
            color = C["good"] if s["stable"] else C["crit"] if s["shear"] else C["warn"]
            gap = 0.004 * x_max
            ax.barh(y, (s["m1"] - s["m0"] - gap) * mwk, left=(s["m0"] + gap / 2) * mwk, height=0.42, facecolor=color,
                    edgecolor=C["ink"] if s["tensile"] else color, linewidth=0, hatch="///" if s["tensile"] else None)
        marks = [(sc["frac"], "Max, tensile", 0.30)]
        if math.isfinite(sc["shearLower"]["p"]):
            marks.append((sc["shearLower"]["p"], "Min, shear (%s)" % sc["shearLower"]["cond"], -0.36))
        if math.isfinite(sc["shearUpper"]["p"]):
            marks.append((sc["shearUpper"]["p"], "Max, shear (%s)" % sc["shearUpper"]["cond"], -0.52))
        for p, lab, dy in marks:
            m = p * k
            if 0 < m < x_max:
                ax.plot([m * mwk] * 2, [y - 0.25, y + 0.25], color=C["ink"], lw=1.4)
                ax.text(m * mwk, y + dy, "%s %.2f" % (lab, m * mwk) if mwk == 1 else "%s %.3f" % (lab, m * mwk),
                        ha="center", va="center", fontsize=8.5, color=C["ink"])
        ax.text(0, y + 0.36, name + ("" if sc["hasWindow"] else " (no safe window)"), fontsize=9.5, fontweight="bold",
                va="center", color=C["ink"])
    pf_m = wb.inp["pf"] * k
    ax.axvline(pf_m * mwk, color=C["ink2"], ls="--", lw=1.2)
    ax.axvline(wb.inp["mwOp"] * mwk, color=C["accent"], lw=2)
    ax.set_xlim(0, _nice_ceil(x_max * mwk))
    ax.set_ylim(-0.75, 1.55)
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Equivalent mud weight (%s)" % u["mw"])
    ax.set_title("Mud-weight window at TVD = %s %s (%s)" % (
        f"{wb.inp['tvd'] * u['lk']:,.0f}", u["len"], "conditions A to F" if wb.inp["condSet"] == "all" else "conditions A and B"))
    ax.legend(handles=[Patch(color=C["good"], label="Stable"), Patch(color=C["crit"], label="Shear failure"),
                       Patch(facecolor=C["warn"], hatch="///", edgecolor=C["ink"], linewidth=0, label="Tensile fracture (lost circulation)"),
                       Line2D([], [], color=C["ink2"], ls="--", label="Pore pressure"),
                       Line2D([], [], color=C["accent"], lw=2, label="Operating mud weight")],
              loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=5, frameon=False, fontsize=8.5)
    fig.tight_layout()
    return fig


def mohr_figure(wb, u, pw):
    """Mohr circles at theta = 90 deg against the Mohr-Coulomb envelope."""
    pk = u["pk"]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    c, phi = wb.inp["c"], math.radians(wb.inp["phi"])
    hi, lo, rmax = wb.Co * 0.5, min(-wb.To * 1.6, 0), wb.Co * 0.3
    styles = [("nodiff", C["th"], "-"), ("diff", C["z"], "--")]
    states = {}
    for key, col, ls in styles:
        s = wb.state(key, pw)
        states[key] = s
        cr = s["crit"]
        cx, r = (cr["s1"] + cr["s3"]) / 2, (cr["s1"] - cr["s3"]) / 2
        a = [math.pi * i / 180 for i in range(181)]
        ax.plot([(cx + r * math.cos(t)) * pk for t in a], [r * math.sin(t) * pk for t in a], color=col, ls=ls, lw=2,
                label="%s: %s" % (SCEN[key].capitalize(), "shear failure" if s["shear"] else "no shear failure"))
        ax.plot([cr["s3"] * pk, cr["s1"] * pk], [0, 0], "o", color=col, ms=5)
        hi, lo, rmax = max(hi, cr["s1"]), min(lo, cr["s3"]), max(rmax, r)
    span = hi - lo
    x0, x1 = lo - 0.08 * span, hi + 0.08 * span
    s_start = max(-wb.To, -c / math.tan(phi))
    ax.plot([s_start * pk, x1 * pk], [(c + s_start * math.tan(phi)) * pk, (c + x1 * math.tan(phi)) * pk],
            color=C["ink"], lw=2, label="Mohr–Coulomb envelope")
    ax.axvline(-wb.To * pk, color=C["ink2"], ls=":", lw=1.5, label="Tensile strength −To")
    ax.axhline(0, color="#b9c2cb", lw=1)
    ax.set_xlim(x0 * pk, x1 * pk)
    ax.set_ylim(0, rmax * 1.3 * pk)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Effective normal stress, σ′ (%s)" % u["p"])
    ax.set_ylabel("Shear stress, τ (%s)" % u["p"])
    ax.set_title("Mohr circles at the wall, θ = 90°")
    ax.legend(loc="upper left", fontsize=8, frameon=True)
    fig.tight_layout()
    return fig


def stress_vs_mw_figure(wb, u, key, x_max):
    ms, ys = engine.stresses_vs_mw(wb, key, x_max)
    sc, mwk, pk = wb.scen[key], u["mwk"], u["pk"]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    if sc["always"] is None and sc["shearUpper"]["p"] > sc["shearLower"]["p"] and sc["shearUpper"]["p"] > 0:
        lo = max(sc["shearLower"]["p"], 0) * wb.k * mwk
        hi = (sc["shearUpper"]["p"] * wb.k if math.isfinite(sc["shearUpper"]["p"]) else x_max) * mwk
        ax.axvspan(lo, min(hi, x_max * mwk), color=C["good"], alpha=0.15, label="No shear failure")
    for s in ("th", "z", "r"):
        ax.plot([m * mwk for m in ms], [v * pk for v in ys[s]], color=C[s], ls=NAMES[s][1], lw=2, label=NAMES[s][0])
    ax.axvline(wb.inp["mwOp"] * mwk, color=C["accent"], lw=2, label="Operating mud weight")
    ax.axhline(0, color="#b9c2cb", lw=1)
    ax.set_xlim(0, x_max * mwk)
    ax.set_xlabel("Equivalent mud weight (%s)" % u["mw"])
    ax.set_ylabel("Effective stress (%s)" % u["p"])
    ax.set_title("Effective wall stresses (θ = 90°) %s" % SCEN[key])
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    return fig


def stress_around_wall_figure(wb, u, key, pw):
    th, ys = engine.stresses_around_wall(wb, key, pw)
    pk = u["pk"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for s in ("th", "z", "r"):
        ax.plot(th, [v * pk for v in ys[s]], color=C[s], ls=NAMES[s][1], lw=2, label=NAMES[s][0])
    ax.axhline(-wb.To * pk, color=C["ink2"], ls=":", lw=1.5, label="Tensile strength −To")
    ax.axhline(0, color="#b9c2cb", lw=1)
    ax.set_xlim(0, 360)
    ax.set_xticks(range(0, 361, 45))
    ax.set_xlabel("Angle around the borehole, θ (degrees from the %s direction)" % wb.cmax_name)
    ax.set_ylabel("Effective stress (%s)" % u["p"])
    ax.set_title("Effective stresses around the borehole wall %s, mud weight %.3g %s" % (SCEN[key], wb.inp["mwOp"] * u["mwk"], u["mw"]))
    ax.legend(fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4, frameon=False)
    fig.tight_layout()
    return fig
