"""Wellbore Stability Mud Window - PET E 520, Assignment 4 (Streamlit web app).

Run locally:  streamlit run app.py
All engineering calculations are in engine.py; figures are drawn in plots.py.
"""
import csv
import io
import json
import math
from datetime import datetime

import matplotlib.pyplot as plt
import streamlit as st

import engine
import plots

st.set_page_config(page_title="Wellbore Stability Mud Window", layout="wide")

BASE = {"tvd": 10000.0, "E": 3e6, "nu": 0.25, "alphaT": 1.5e-5, "c": 300.0, "phi": 38.0, "sH": 8000.0, "sh": 7000.0,
        "sv": 10000.0, "pf": 5000.0, "dT": -30.0, "biot": 1.0, "toFrac": 0.1, "orient": "h_min", "condSet": "all",
        "mwOp": 13.5}
UNITS = {
    "Field (psi, ft, ppg)": {"key": "field", "p": "psi", "len": "ft", "mw": "ppg", "E": "×10⁶ psi",
                             "pk": 1.0, "lk": 1.0, "mwk": 1.0, "Ek": 1e-6},
    "SI (MPa, m, g/cm³)": {"key": "si", "p": "MPa", "len": "m", "mw": "g/cm³", "E": "GPa",
                           "pk": engine.PSI_TO_MPA, "lk": engine.FT_TO_M, "mwk": 1 / engine.PPG_PER_GCC,
                           "Ek": engine.PSI_TO_MPA / 1000},
}
# (key, group, label, kind or fixed unit, step)
FIELDS = [
    ("tvd", "Well", "True vertical depth, TVD", "len", 100.0),
    ("E", "Rock properties", "Young’s modulus, E", "E", 0.1),
    ("nu", "Rock properties", "Poisson’s ratio, ν", "dimensionless", 0.01),
    ("alphaT", "Rock properties", "Linear thermal expansion, αT", "×10⁻⁵ per °C", 0.1),
    ("c", "Rock properties", "Cohesion, c", "p", 10.0),
    ("phi", "Rock properties", "Internal friction angle, φ", "degrees", 1.0),
    ("toFrac", "Rock properties", "Tensile strength, To", "% of UCS", 1.0),
    ("biot", "Rock properties", "Biot coefficient, α", "dimensionless", 0.05),
    ("sH", "In-situ stresses and pore pressure", "Maximum horizontal stress, σH", "p", 100.0),
    ("sh", "In-situ stresses and pore pressure", "Minimum horizontal stress, σh", "p", 100.0),
    ("sv", "In-situ stresses and pore pressure", "Vertical stress, σv", "p", 100.0),
    ("pf", "In-situ stresses and pore pressure", "Formation pore pressure, pf", "p", 100.0),
    ("dT", "Drilling conditions", "Mud temperature relative to formation, Tw − To", "°C", 5.0),
]
FIXED_SCALE = {"×10⁻⁵ per °C": 1e5, "% of UCS": 100.0}
ORIENT = {"h_min": "Horizontal, drilled along σh", "h_max": "Horizontal, drilled along σH", "vertical": "Vertical"}
CONDSET = {"all": "All six permutations, A to F", "ab": "A and B only (σr is the minimum stress)"}


# ----------------------------------------------------------------------------- units and state
def U():
    return UNITS[st.session_state.unit]


def factor(kind):
    u = U()
    return {"p": u["pk"], "len": u["lk"], "E": u["Ek"], "mw": u["mwk"]}.get(kind, FIXED_SCALE.get(kind, 1.0))


def unit_label(kind):
    u = U()
    return {"p": u["p"], "len": u["len"], "E": u["E"]}.get(kind, kind)


def shown(v):
    return float(f"{v:.6g}")


def refresh_widgets():
    """Write the stored (field-unit) inputs into the widgets in the current display units."""
    inp = st.session_state.inp
    for key, _g, _l, kind, _s in FIELDS:
        st.session_state["w_" + key] = shown(inp[key] * factor(kind))
    st.session_state.w_mwOp = shown(inp["mwOp"] * U()["mwk"])
    st.session_state.w_orient = inp["orient"]
    st.session_state.w_condSet = inp["condSet"]


def sync(key, kind):
    v = st.session_state["w_" + key]
    st.session_state.inp[key] = v / factor(kind) if v is not None else float("nan")


def sync_choice(key):
    st.session_state.inp[key] = st.session_state["w_" + key]


def reset_baseline():
    st.session_state.inp = dict(BASE)
    refresh_widgets()


if "inp" not in st.session_state:
    st.session_state.inp = dict(BASE)
    st.session_state.unit = "Field (psi, ft, ppg)"
    st.session_state.view = "Without mud diffusion"
    st.session_state.loaded_sig = None
    refresh_widgets()


# ----------------------------------------------------------------------------- helpers
def nf(x, d):
    return f"{x:,.{d}f}" if isinstance(x, (int, float)) and math.isfinite(x) else "—"


def fp(psi, d=None):
    u = U()
    return nf(psi * u["pk"], (2 if u["key"] == "field" else 3) if d is None else d)


def fmw(ppg, d=3):
    return nf(ppg * U()["mwk"], d)


def csv_bytes(header, rows, title=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    if title:
        w.writerow([title])
    w.writerow(header)
    w.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def table_block(title, header, rows, file_name, key, caption=None):
    st.markdown(f"**{title}**")
    if caption:
        st.caption(caption)
    st.dataframe([dict(zip(header, r)) for r in rows], hide_index=True)
    st.download_button("Export table (CSV)", csv_bytes(header, rows, title), file_name=file_name, mime="text/csv", key=key)


def figure_block(fig, file_name, key):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    st.pyplot(fig)
    plt.close(fig)
    st.download_button("Export plot (PNG)", buf.getvalue(), file_name=file_name, mime="image/png", key=key)


def session_json():
    return json.dumps({"app": "wellbore-stability-mud-window", "version": 1, "savedAt": datetime.now().isoformat(timespec="seconds"),
                       "unitSystem": U()["key"], "inputUnits": "psi, ft, degC, ppg (stored in field units whatever the display units)",
                       "inputs": st.session_state.inp}, indent=2)


# ----------------------------------------------------------------------------- sidebar: inputs
with st.sidebar:
    st.header("Inputs")
    st.radio("Unit system", list(UNITS), key="unit", on_change=refresh_widgets, horizontal=True)

    with st.expander("Save or load a session", expanded=False):
        st.download_button("Save session (.json)", session_json(), file_name="wellbore-stability-session.json",
                           mime="application/json", key="dl_session")
        up = st.file_uploader("Load session (.json)", type=["json"], key="loader")
        if up is not None:
            sig = (up.name, up.size)
            if sig != st.session_state.loaded_sig:
                try:
                    data = json.loads(up.getvalue().decode("utf-8"))
                    if data.get("app") != "wellbore-stability-mud-window" or "inputs" not in data:
                        raise ValueError
                    new = dict(BASE)
                    for k, v in data["inputs"].items():
                        if k in BASE and isinstance(BASE[k], float) and isinstance(v, (int, float)) and math.isfinite(v):
                            new[k] = float(v)
                        elif k in ("orient", "condSet") and v in (ORIENT if k == "orient" else CONDSET):
                            new[k] = v
                    st.session_state.inp = new
                    st.session_state.loaded_sig = sig
                    refresh_widgets()
                    st.success(f"Session loaded: {up.name}")
                except (ValueError, UnicodeDecodeError, AttributeError):
                    st.error("That file is not a session saved by this app.")

    group = None
    for key, g, label, kind, step in FIELDS:
        if g != group:
            st.subheader(g)
            group = g
            if g == "Well":
                st.selectbox("Well trajectory", list(ORIENT), format_func=ORIENT.get, key="w_orient",
                             on_change=sync_choice, args=("orient",))
        st.number_input(f"{label} ({unit_label(kind)})", key="w_" + key, step=step, format="%g",
                        on_change=sync, args=(key, kind))
    st.subheader("Shear-failure conditions")
    st.selectbox("Stress orderings checked", list(CONDSET), format_func=CONDSET.get, key="w_condSet",
                 on_change=sync_choice, args=("condSet",),
                 help="A and B are the two cases derived in Chapter 7 and used in the Assignment 3 hand calculation.")
    c1, c2 = st.columns(2)
    c1.button("Calculate", type="primary", use_container_width=True)
    c2.button("Reset to baseline", on_click=reset_baseline, use_container_width=True)
    st.caption("Results also update automatically whenever an input changes.")


# ----------------------------------------------------------------------------- main page
st.title("Wellbore Stability Mud Window")
st.caption("Linear elastic stresses at the borehole wall with thermal effects, Mohr–Coulomb shear failure and tensile "
           "fracturing, with and without mud-pressure diffusion. PET E 520, Assignment 4. Built in Python with Streamlit.")

inp = st.session_state.inp
errs, warns = engine.validate(inp)
labels = {k: l for k, _g, l, _kd, _s in FIELDS}
labels["mwOp"] = "Operating mud weight"
if errs:
    for k, msg in errs.items():
        st.error(f"Invalid input – {labels.get(k, k)}: {msg}")
    st.stop()

u = U()
wb = engine.Wellbore(dict(inp))
k = wb.k
x_max = plots._nice_ceil(engine.plot_range(wb) * u["mwk"]) / u["mwk"]
nd, df = wb.scen["nodiff"], wb.scen["diff"]
op_pw = inp["mwOp"] / k

for w in warns:
    st.warning(f"Check input: {w}")


def why_no_window(sc):
    if sc["always"]:
        return f"condition {sc['always']} is violated at every mud weight"
    if sc["shearUpper"]["p"] <= 0:
        return f"shear condition {sc['shearUpper']['cond']} is violated at every mud weight"
    if sc["shearUpper"]["p"] <= sc["shearLower"]["p"]:
        return (f"the shear limits overlap: the lower limit ({sc['shearLower']['cond']}) is above the upper limit "
                f"({sc['shearUpper']['cond']})")
    gap = (sc["winLower"] - sc["winUpper"]) * k
    return f"the shear minimum is {fmw(gap, 2)} {u['mw']} above the " + ("tensile-fracture" if sc["upperBy"] == "tensile" else "shear") + " maximum"


if inp["condSet"] == "all" and nd["shearLower"]["cond"] not in (None, "A", "B"):
    a = nd["conds"][0]
    g = [c for c in nd["conds"] if c["id"] == nd["shearLower"]["cond"]][0]
    st.info(f"**Condition {g['id']} governs.** Without diffusion the minimum mud weight is set by ordering {g['order']}. "
            f"Condition A alone gives {fmw(a['p'] * k)} {u['mw']} ({fp(a['p'])} {u['p']}), which is the Assignment 3 "
            f"hand-calculation result, but at that pressure σr is not the minimum principal stress.")

# Result cards
cols = st.columns(2)
for col, (key, name, sub) in zip(cols, [("nodiff", "Without mud diffusion", "Exercise 1 · impermeable wall, t = 0"),
                                        ("diff", "With mud diffusion", "Exercise 2 · permeable wall, steady state")]):
    sc = wb.scen[key]
    with col.container(border=True):
        st.subheader(name)
        st.caption(sub)
        m1, m2, m3 = st.columns(3)
        if math.isfinite(sc["shearLower"]["p"]):
            m1.metric("Min MW, shear", f"{fmw(sc['shearLower']['p'] * k, 2)} {u['mw']}",
                      help=f"{fp(sc['shearLower']['p'], 1)} {u['p']}, condition {sc['shearLower']['cond']}")
        else:
            m1.metric("Min MW, shear", "none")
        if inp["condSet"] == "ab":
            m2.metric("Max MW, shear", "not evaluated", help="A and B give lower limits only")
        elif sc["always"] or sc["shearUpper"]["p"] <= 0:
            m2.metric("Max MW, shear", "fails at all MW", help=f"Condition {sc['always'] or sc['shearUpper']['cond']}")
        elif math.isfinite(sc["shearUpper"]["p"]):
            m2.metric("Max MW, shear", f"{fmw(sc['shearUpper']['p'] * k, 2)} {u['mw']}",
                      help=f"{fp(sc['shearUpper']['p'], 1)} {u['p']}, condition {sc['shearUpper']['cond']}")
        else:
            m2.metric("Max MW, shear", "none")
        m3.metric("Max MW, tensile", f"{fmw(sc['frac'] * k, 2)} {u['mw']}", help=f"{fp(sc['frac'], 1)} {u['p']}")
        if sc["hasWindow"]:
            st.success(f"✓ Safe mud-weight window: {fmw(max(sc['winLower'], 0) * k, 2)} to {fmw(sc['winUpper'] * k, 2)} "
                       f"{u['mw']} (width {fmw(sc['width'] * k, 2)} {u['mw']}, {fp(sc['width'], 1)} {u['p']})")
        else:
            st.error(f"✕ No safe mud-weight window: {why_no_window(sc)}. Stable drilling is not possible at these conditions.")

# Mud-weight window plot
with st.container(border=True):
    st.subheader("Mud-weight window")
    figure_block(plots.window_figure(wb, u, x_max), "mud-weight-window.png", "png_window")

# Operating mud weight
with st.container(border=True):
    st.subheader("Operating mud weight")
    c1, c2 = st.columns([1, 2])
    c1.number_input(f"Operating mud weight ({u['mw']})", key="w_mwOp", step=0.1 if u["key"] == "field" else 0.01,
                    format="%g", on_change=sync, args=("mwOp", "mw"))
    s_nd, s_df = wb.state("nodiff", op_pw), wb.state("diff", op_pw)

    def word(s):
        return "Stable" if s["stable"] else "Shear failure and tensile fracture" if s["shear"] and s["tensile"] else \
            "Shear failure" if s["shear"] else "Tensile fracture"

    with c2:
        st.write(f"Mud pressure at TVD: **{fp(op_pw)} {u['p']}**. This value sets the stress state in the plots and table below.")
        for nm, s in (("Without diffusion", s_nd), ("With diffusion", s_df)):
            (st.success if s["stable"] else st.error)(f"{nm}: {word(s)}")

# Detail plots
view = st.radio("Scenario shown in the stress plots", ["Without mud diffusion", "With mud diffusion"], key="view", horizontal=True)
vkey = "nodiff" if view == "Without mud diffusion" else "diff"
c1, c2 = st.columns(2)
with c1.container(border=True):
    st.subheader("Failure condition")
    figure_block(plots.mohr_figure(wb, u, op_pw), "mohr-circles.png", "png_mohr")
with c2.container(border=True):
    st.subheader("Wall stresses against mud weight")
    figure_block(plots.stress_vs_mw_figure(wb, u, vkey, x_max), f"wall-stresses-vs-mud-weight-{vkey}.png", "png_mw")
with st.container(border=True):
    st.subheader("Stress distribution around the borehole wall")
    figure_block(plots.stress_around_wall_figure(wb, u, vkey, op_pw), f"stress-around-wall-{vkey}.png", "png_wall")

# Tables
P, M = f"({u['p']})", f"({u['mw']})"
with st.container(border=True):
    def pair(p):
        return [fp(p), fmw(p * k)] if math.isfinite(p) else ["—", "—"]

    def sup(sc):
        if inp["condSet"] != "all":
            return ["not evaluated", "—"]
        if sc["always"] or sc["shearUpper"]["p"] <= 0:
            return ["fails at every MW", "—"]
        return pair(sc["shearUpper"]["p"])

    nan = float("nan")
    rows = [
        ["Minimum, shear failure (condition %s / %s)" % (nd["shearLower"]["cond"] or "—", df["shearLower"]["cond"] or "—")]
        + pair(nd["shearLower"]["p"]) + pair(df["shearLower"]["p"]),
        ["Maximum, shear failure (condition %s / %s)" % (nd["shearUpper"]["cond"] or "—", df["shearUpper"]["cond"] or "—")]
        + sup(nd) + sup(df),
        ["Maximum, tensile fracture"] + pair(nd["frac"]) + pair(df["frac"]),
        ["Safe window, lower bound"] + pair(max(nd["winLower"], 0) if nd["hasWindow"] else nan) + pair(max(df["winLower"], 0) if df["hasWindow"] else nan),
        ["Safe window, upper bound"] + pair(nd["winUpper"] if nd["hasWindow"] else nan) + pair(df["winUpper"] if df["hasWindow"] else nan),
        ["Safe window, width"] + pair(nd["width"] if nd["hasWindow"] else nan) + pair(df["width"] if df["hasWindow"] else nan),
        ["Result", "Safe window exists" if nd["hasWindow"] else "No safe window", "", "Safe window exists" if df["hasWindow"] else "No safe window", ""],
    ]
    table_block("Mud-weight limits", ["Quantity", f"No diffusion: pressure {P}", f"No diffusion: mud weight {M}",
                                      f"Diffusion: pressure {P}", f"Diffusion: mud weight {M}"],
                rows, "table-limits.csv", "csv_limits",
                f"All limits at TVD = {nf(inp['tvd'] * u['lk'], 0 if u['key'] == 'field' else 1)} {u['len']}.")

with st.container(border=True):
    def cond_cells(sc, c):
        if c["na"]:
            return ["N/A (σ′r = 0)", "—", "—", "—"]
        used = c["id"] in sc["used"]
        gov = used and ((c["type"] == "lower" and sc["shearLower"]["cond"] == c["id"]) or
                        (c["type"] == "upper" and sc["shearUpper"]["cond"] == c["id"]))
        typ = {"lower": "Lower", "upper": "Upper", "always": "Violated at any pw", "never": "Never violated"}[c["type"]]
        typ += " · governs" if gov else ("" if used else " · not checked")
        return [typ] + pair(c["p"]) + ["Yes" if c["valid"] else "No"]

    rows = [[c["id"], c["order"]] + cond_cells(nd, c) + cond_cells(df, df["conds"][i]) for i, c in enumerate(nd["conds"])]
    hdr = ["Condition", "Stress order (σ1 ≥ σ2 ≥ σ3)"]
    for s in ("No diffusion", "Diffusion"):
        hdr += [f"{s}: limit", f"{s}: pw {P}", f"{s}: MW {M}", f"{s}: order holds"]
    table_block("Shear-failure condition matrix", hdr, rows, "table-condition-matrix.csv", "csv_matrix",
                "Limit on mud pressure from the Mohr–Coulomb criterion for each ordering of the principal stresses at θ = 90°. "
                "“Order holds” reports whether the assumed ordering is true at the calculated pressure.")

c1, c2 = st.columns(2)
with c1.container(border=True):
    rows = [["σ′r", fp(s_nd["eff"]["r"]), fp(s_df["eff"]["r"])],
            ["σ′θ at θ = 90°", fp(s_nd["eff"]["th"]), fp(s_df["eff"]["th"])],
            ["σ′z at θ = 90°", fp(s_nd["eff"]["z"]), fp(s_df["eff"]["z"])],
            ["σ′θ at θ = 0°", fp(s_nd["thMin"]), fp(s_df["thMin"])],
            ["Critical condition", s_nd["crit"]["id"], s_df["crit"]["id"]],
            ["State", word(s_nd), word(s_df)]]
    table_block("Stress state at operating mud weight", [f"Quantity {P}", "Without diffusion", "With diffusion"], rows,
                "table-stress-state.csv", "csv_state",
                f"Effective stresses at mud weight {fmw(inp['mwOp'])} {u['mw']} (pw = {fp(op_pw)} {u['p']}).")
with c2.container(border=True):
    rows = [["Failure angle, β = 45° + φ/2", nf(wb.beta, 2), "degrees"], ["tan²β", nf(wb.t, 4), "dimensionless"],
            ["UCS, Co = 2c tanβ", fp(wb.Co), u["p"]], ["Tensile strength, To", fp(wb.To), u["p"]],
            ["Thermal stress, σT", fp(wb.sT), u["p"]], ["Poroelastic coefficient, η", nf(wb.eta, 4), "dimensionless"],
            [f"Cross-section maximum stress, {wb.cmax_name}", fp(wb.cmax), u["p"]],
            [f"Cross-section minimum stress, {wb.cmin_name}", fp(wb.cmin), u["p"]],
            [f"Axial stress, {wb.ax_name}", fp(wb.ax), u["p"]]]
    table_block("Derived parameters", ["Parameter", "Value", "Unit"], rows, "table-derived.csv", "csv_derived")

with st.expander("Governing equations and assumptions"):
    st.markdown("**Stresses at the wall** (Chapter 7, eq. 10), θ measured from the σmax direction of the cross-section:")
    st.latex(r"\sigma_r = p_w")
    st.latex(r"\sigma_\theta = \sigma_{max}+\sigma_{min}-2(\sigma_{max}-\sigma_{min})\cos2\theta-p_w+\sigma_T")
    st.latex(r"\sigma_z = \sigma_{axial}-2\nu(\sigma_{max}-\sigma_{min})\cos2\theta+\sigma_T,\quad \sigma_T=\frac{E}{1-\nu}\alpha_T(T_w-T_0)")
    st.markdown("**Effective stresses.** No diffusion: σ′ = σ − pf. With diffusion (steady state, eq. 16–17):")
    st.latex(r"\sigma'_r=0,\quad \sigma'_{\theta,z}=\sigma_{\theta,z}-2\eta p_f-(1-2\eta)p_w,\quad \eta=\alpha\frac{1-2\nu}{2(1-\nu)}")
    st.markdown("**Mohr–Coulomb:**")
    st.latex(r"\sigma'_1=\sigma'_3\tan^2\beta+C_o,\quad \beta=45^\circ+\phi/2,\quad C_o=2c\tan\beta")
    st.markdown("Each stress ordering A–F gives one limit on pw (A, B, F lower; C, D, E upper). The minimum mud pressure is the "
                "largest lower limit. **Tensile fracture** at θ = 0° (eq. 13 and 20):")
    st.latex(r"p_{w,max}=3\sigma_{min}-\sigma_{max}-p_f+T_o+\sigma_T,\qquad p_{w,max}^{diff}=\frac{3\sigma_{min}-\sigma_{max}-2\eta p_f+T_o+\sigma_T}{2-2\eta}")
    st.markdown("**Mud weight:** ρ (ppg) = 849 · p (MPa) / D (m); 1 g/cm³ = 8.33 ppg.")
    st.markdown("**Assumptions:** linear elastic, isotropic, homogeneous rock; well axis along a principal stress; no diffusion = perfect "
                "mud cake (pore pressure at the wall stays pf); diffusion = steady state (pore pressure at the wall equals pw); "
                "static mud weight (no ECD, surge or swab).")

with st.expander("Python source code"):
    for fname in ("engine.py", "plots.py", "app.py"):
        with open(fname, encoding="utf-8") as fh:
            src = fh.read()
        st.download_button(f"Download {fname}", src, file_name=fname, mime="text/x-python", key="src_" + fname)
        st.code(src, language="python")

st.caption("Internal calculations run in psi and ft. SI values are converted with 1 psi = 0.00689476 MPa and 1 ft = 0.3048 m.")
