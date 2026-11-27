"""Wellbore stability mud-window engine - PET E 520, Assignment 4.

All engineering calculations live in this module. app.py (the Streamlit web app)
only collects the inputs, converts display units and draws the results.

Canonical units: psi, ft, degC, ppg.
Equations: PET E 520 Chapter 7 (Wellbore Stability), eqs. 10-13, 16-18 and 20,
and the "Mud Window Matrix of Equations" handout (stress orderings A to F).
"""
import math

PSI_TO_MPA = 0.00689476   # 1 psi = 0.00689476 MPa
FT_TO_M = 0.3048          # 1 ft = 0.3048 m
MW_CONST = 849.0          # rho (ppg) = 849 * p (MPa) / D (m)   (Chapter 7, pressure gradient)
PPG_PER_GCC = 8.33        # 1 g/cm3 = 8.33 lb/gal

# Six orderings of the principal stresses at the wall (sigma1 >= sigma2 >= sigma3)
CONDS = [
    ("A", "th", "z", "r", "σθ ≥ σz ≥ σr"),
    ("B", "z", "th", "r", "σz ≥ σθ ≥ σr"),
    ("C", "z", "r", "th", "σz ≥ σr ≥ σθ"),
    ("D", "r", "z", "th", "σr ≥ σz ≥ σθ"),
    ("E", "r", "th", "z", "σr ≥ σθ ≥ σz"),
    ("F", "th", "r", "z", "σθ ≥ σr ≥ σz"),
]
INF = float("inf")


def ppg_per_psi(tvd_ft):
    """Mud weight (ppg) produced by 1 psi of mud pressure at depth tvd_ft."""
    return MW_CONST * PSI_TO_MPA / (tvd_ft * FT_TO_M)


def nice_step(raw):
    p = 10 ** math.floor(math.log10(raw))
    f = raw / p
    return (1 if f <= 1 else 2 if f <= 2 else 2.5 if f <= 2.5 else 5 if f <= 5 else 10) * p


# ----------------------------------------------------------------------------- input checks
def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validate(inp):
    errs, warns = {}, []
    rules = [
        ("tvd", lambda v: v > 0, "Depth must be greater than 0."),
        ("E", lambda v: v > 0, "Young’s modulus must be greater than 0."),
        ("nu", lambda v: 0 < v < 0.5, "Poisson’s ratio must be between 0 and 0.5."),
        ("alphaT", lambda v: v >= 0, "Thermal expansion coefficient cannot be negative."),
        ("c", lambda v: v >= 0, "Cohesion cannot be negative."),
        ("phi", lambda v: 0 < v < 90, "Friction angle must be between 0° and 90°."),
        ("sH", lambda v: v > 0, "Stress must be greater than 0."),
        ("sh", lambda v: v > 0, "Stress must be greater than 0."),
        ("sv", lambda v: v > 0, "Stress must be greater than 0."),
        ("pf", lambda v: v >= 0, "Pore pressure cannot be negative."),
        ("dT", lambda v: True, ""),
        ("biot", lambda v: 0 < v <= 1, "Biot coefficient must be greater than 0 and at most 1."),
        ("toFrac", lambda v: 0 <= v <= 1, "Tensile strength must be between 0% and 100% of UCS."),
        ("mwOp", lambda v: v >= 0, "Mud weight cannot be negative."),
    ]
    for key, ok, msg in rules:
        v = inp.get(key)
        if not _is_num(v):
            errs[key] = "Enter a number."
        elif not ok(v):
            errs[key] = msg
    if inp.get("orient") not in ("h_min", "h_max", "vertical"):
        errs["orient"] = "Choose a well trajectory."
    if inp.get("condSet") not in ("all", "ab"):
        errs["condSet"] = "Choose the stress orderings to check."
    if not errs:
        if inp["sH"] < inp["sh"]:
            warns.append("σH is smaller than σh. By definition σH is the maximum horizontal stress; check the two values.")
        if inp["pf"] >= min(inp["sH"], inp["sh"], inp["sv"]):
            warns.append("Pore pressure is at or above the smallest in-situ stress, so the effective stress is zero or negative. Check the inputs.")
        if abs(inp["dT"]) > 150:
            warns.append("The temperature difference is larger than 150 °C, outside the range of normal drilling conditions.")
    return errs, warns


# ----------------------------------------------------------------------------- model
class Wellbore:
    def __init__(self, inp):
        self.inp = inp
        nu, pf = inp["nu"], inp["pf"]
        self.k = ppg_per_psi(inp["tvd"])                               # ppg per psi at this depth

        # Map the in-situ stresses onto the borehole cross-section and axis
        if inp["orient"] == "h_min":       # horizontal well along sigma_h
            c1, c2, ax, ax_name, names = inp["sv"], inp["sH"], inp["sh"], "σh", ("σv", "σH")
        elif inp["orient"] == "h_max":     # horizontal well along sigma_H
            c1, c2, ax, ax_name, names = inp["sv"], inp["sh"], inp["sH"], "σH", ("σv", "σh")
        else:                              # vertical well
            c1, c2, ax, ax_name, names = inp["sH"], inp["sh"], inp["sv"], "σv", ("σH", "σh")
        self.cmax, self.cmin = max(c1, c2), min(c1, c2)
        self.cmax_name = names[0] if c1 >= c2 else names[1]
        self.cmin_name = names[1] if c1 >= c2 else names[0]
        self.ax, self.ax_name = ax, ax_name

        # Strength and coupling parameters
        self.beta = 45.0 + inp["phi"] / 2.0                           # beta = 45 + phi/2
        self.tan_b = math.tan(math.radians(self.beta))
        self.t = self.tan_b ** 2                                      # tan^2(beta)
        self.Co = 2.0 * inp["c"] * self.tan_b                         # UCS = 2c tan(beta)
        self.To = inp["toFrac"] * self.Co                             # tensile strength
        self.sT = inp["E"] / (1.0 - nu) * inp["alphaT"] * inp["dT"]   # thermal stress
        self.eta = inp["biot"] * (1.0 - 2.0 * nu) / (2.0 * (1.0 - nu))

        # Wall stresses at theta = 90 deg (max hoop) and theta = 0 (min hoop), without pw
        self.S = 3 * self.cmax - self.cmin + self.sT                  # sigma_theta + pw
        self.Smin = 3 * self.cmin - self.cmax + self.sT
        self.Z = ax + 2 * nu * (self.cmax - self.cmin) + self.sT      # sigma_z

        # Effective stresses at theta = 90 deg written as a + b*pw
        e = self.eta
        self.lin = {
            "nodiff": {"r": (-pf, 1.0), "th": (self.S - pf, -1.0), "z": (self.Z - pf, 0.0)},
            "diff": {"r": (0.0, 0.0),
                     "th": (self.S - 2 * e * pf, -(2 - 2 * e)),
                     "z": (self.Z - 2 * e * pf, -(1 - 2 * e))},
        }
        self.scen = {k: self._scenario(k) for k in ("nodiff", "diff")}

    # Mohr-Coulomb limit for every stress ordering, then the mud window
    def _scenario(self, key):
        L, t, Co, pf, e = self.lin[key], self.t, self.Co, self.inp["pf"], self.eta
        conds = []
        for cid, s1, s2, s3, order in CONDS:
            if key == "diff" and cid in ("D", "E"):
                conds.append({"id": cid, "order": order, "na": True})
                continue
            # sigma1' - tan^2(beta) sigma3' - Co < 0 keeps the rock intact:  g0 + g1*pw < 0
            g0 = L[s1][0] - t * L[s3][0] - Co
            g1 = L[s1][1] - t * L[s3][1]
            c = {"id": cid, "order": order, "na": False}
            if abs(g1) < 1e-9:
                c.update(type="always" if g0 >= 0 else "never", p=float("nan"), valid=False)
            else:
                p = -g0 / g1
                v1, v2, v3 = (L[s][0] + L[s][1] * p for s in (s1, s2, s3))
                tol = 1e-6 * max(1.0, abs(v1), abs(v3))
                c.update(type="lower" if g1 < 0 else "upper", p=p,
                         valid=(v1 >= v2 - tol and v2 >= v3 - tol))   # assumed order holds at pw
            conds.append(c)

        all_six = self.inp["condSet"] == "all"
        used = [c for c in conds if not c["na"] and (all_six or c["id"] in ("A", "B"))]
        lower, upper, always = {"p": -INF, "cond": None}, {"p": INF, "cond": None}, None
        for c in used:
            if c["type"] == "always":
                always = c["id"]
            if c["type"] == "lower" and c["p"] > lower["p"]:
                lower = {"p": c["p"], "cond": c["id"]}
            if c["type"] == "upper" and c["p"] < upper["p"]:
                upper = {"p": c["p"], "cond": c["id"]}

        # Tensile (vertical) fracture at theta = 0: Chapter 7 eq. 13 and eq. 20 with thermal term
        if key == "nodiff":
            frac = self.Smin - pf + self.To
        else:
            frac = (self.Smin - 2 * e * pf + self.To) / (2 - 2 * e)

        win_lower, win_upper = lower["p"], min(frac, upper["p"])
        has_window = always is None and win_upper > win_lower and win_upper > 0
        return {
            "conds": conds, "used": [c["id"] for c in used],
            "shearLower": lower, "shearUpper": upper, "always": always, "frac": frac,
            "winLower": win_lower, "winUpper": win_upper,
            "upperBy": "tensile" if frac <= upper["p"] else "shear",
            "hasWindow": has_window,
            "width": win_upper - max(win_lower, 0.0) if has_window else 0.0,
        }

    # Effective stresses at the wall for any theta (from the sigma_max direction)
    def wall(self, key, pw, theta_deg):
        nu, pf, e = self.inp["nu"], self.inp["pf"], self.eta
        c2t = math.cos(math.radians(2 * theta_deg))
        sth = self.cmax + self.cmin - 2 * (self.cmax - self.cmin) * c2t - pw + self.sT
        sz = self.ax - 2 * nu * (self.cmax - self.cmin) * c2t + self.sT
        if key == "nodiff":
            return {"r": pw - pf, "th": sth - pf, "z": sz - pf}
        pp = 2 * e * pf + (1 - 2 * e) * pw          # steady-state pore pressure term
        return {"r": 0.0, "th": sth - pp, "z": sz - pp}

    # Stable / shear failure / tensile fracture at a given mud pressure
    def state(self, key, pw):
        sc = self.scen[key]
        eff = self.wall(key, pw, 90)
        shear = sc["always"] is not None or pw < sc["shearLower"]["p"] or pw > sc["shearUpper"]["p"]
        tensile = pw > sc["frac"]
        crit = None
        for cid, s1, _s2, s3, _o in CONDS:
            if cid not in sc["used"]:
                continue
            g = eff[s1] - self.t * eff[s3] - self.Co
            if crit is None or g > crit["g"]:
                crit = {"id": cid, "g": g, "s1": eff[s1], "s3": eff[s3], "n1": s1, "n3": s3}
        return {"eff": eff, "thMin": self.wall(key, pw, 0)["th"], "shear": shear,
                "tensile": tensile, "stable": not shear and not tensile, "crit": crit}


# ----------------------------------------------------------------------------- plot data
def plot_range(wb):
    """Upper end of the mud-weight axis (ppg): a little above the highest limit."""
    inp, k = wb.inp, wb.k
    m = max(inp["mwOp"], inp["pf"] * k)
    for sc in wb.scen.values():
        lims = [sc["shearLower"]["p"], sc["frac"]]
        if inp["condSet"] == "all":
            lims.append(sc["shearUpper"]["p"])
        for p in lims:
            if math.isfinite(p) and p > 0:
                m = max(m, p * k)
    return m * 1.12


def window_segments(wb, key, x_max):
    """Split the mud-weight axis (ppg) at every limit and label each piece."""
    sc, k = wb.scen[key], wb.k
    cuts = {0.0, x_max}
    for p in (sc["shearLower"]["p"], sc["shearUpper"]["p"], sc["frac"]):
        if math.isfinite(p) and 0 < p * k < x_max:
            cuts.add(p * k)
    pts = sorted(cuts)
    segs = []
    for a, b in zip(pts, pts[1:]):
        if b - a > 1e-9:
            s = wb.state(key, (a + b) / 2 / k)
            segs.append({"m0": a, "m1": b, "stable": s["stable"], "shear": s["shear"], "tensile": s["tensile"]})
    return segs


def stresses_vs_mw(wb, key, x_max, n=120):
    """Effective wall stresses at theta = 90 deg (psi) against mud weight (ppg)."""
    ms = [x_max * i / n for i in range(n + 1)]
    vals = [wb.wall(key, m / wb.k, 90) for m in ms]
    return ms, {s: [v[s] for v in vals] for s in ("th", "z", "r")}


def stresses_around_wall(wb, key, pw):
    """Effective wall stresses (psi) for theta = 0 to 360 deg at mud pressure pw."""
    th = list(range(0, 361, 2))
    vals = [wb.wall(key, pw, a) for a in th]
    return th, {s: [v[s] for v in vals] for s in ("th", "z", "r")}


if __name__ == "__main__":
    base = {"tvd": 10000, "E": 3e6, "nu": 0.25, "alphaT": 1.5e-5, "c": 300, "phi": 38, "sH": 8000, "sh": 7000,
            "sv": 10000, "pf": 5000, "dT": -30, "biot": 1, "toFrac": 0.1, "orient": "h_min", "condSet": "ab", "mwOp": 13.5}
    wb = Wellbore(base)
    for key in ("nodiff", "diff"):
        sc = wb.scen[key]
        print(key, "pw,min =", round(sc["shearLower"]["p"], 2), "psi =", round(sc["shearLower"]["p"] * wb.k, 3), "ppg",
              "| pw,max frac =", round(sc["frac"], 2), "psi | window:", sc["hasWindow"])
