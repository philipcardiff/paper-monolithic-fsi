#!/usr/bin/env python3
"""Recompute every number of the solid-block and residual-scaling text from the compact data in paper-data/solid_block.

Reads runs.csv, steps.csv.gz, block_norms.csv, histories.csv.gz, fd_jacobian.csv and timing.csv (written by
extract_from_runs.py and export_paper_data.py from the archived runs); writes claims.csv (one row per quoted number:
the value in the text, the recomputed value, its definition and the source runs) and prints it.

Usage:  summarise.py [DATADIR]      (default: the parent directory of this script)

Definitions used throughout:
  Newton/step     mean number of Newton iterations of the coupled (UpU) SNES per time step over the window
  Krylov/Newton   mean number of Krylov iterations per Newton iteration (per linear solve) over the window
  time            OpenFOAM ExecutionTime (CPU s of rank 0, including set-up) after the last step of the window
  history error   max over the common output times of |u(t) - u_ref(t)| for one displacement component at one
                  monitor point, in m ("abs") and divided by max_t |u_ref(t)| ("rel", relative to the peak)
"""
import csv, gzip, statistics as st, sys
from collections import defaultdict
from pathlib import Path

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]


def rcsv(name):
    op = gzip.open if name.endswith(".gz") else open
    with op(D / name, "rt") as f:
        return list(csv.DictReader(l for l in f if not l.startswith("#")))


def load(sub=""):
    """runs, per-step data, histories, per-block norms and FD-block data of one run set (sub = subdirectory of D)"""
    runs = {r["run"]: r for r in rcsv(f"{sub}runs.csv")}
    steps = defaultdict(list)
    for r in rcsv(f"{sub}steps.csv.gz"):
        steps[r["run"]].append(r)
    hist = defaultdict(dict)
    for r in rcsv(f"{sub}histories.csv.gz"):
        hist[(r["run"], r["monitor"])][round(float(r["t"]), 10)] = r
    bn = defaultdict(lambda: defaultdict(list))
    for r in rcsv(f"{sub}block_norms.csv"):
        bn[r["run"]][r["t"]].append(r)
    return runs, steps, hist, bn, rcsv(f"{sub}fd_jacobian.csv")


RUNS, STEPS, HIST, BN, FD = load()
CLAIMS = []


def claim(cid, where, quoted, computed, definition, sources):
    CLAIMS.append(dict(id=cid, tex=where, quoted=quoted, computed=computed, definition=definition, sources=sources))


def stats(run, t0=-1.0, t1=1e9):
    s = [x for x in STEPS[run] if t0 < float(x["t"]) <= t1 + 1e-12]
    ks = [int(k) for x in s for k in x["krylov_per_newton"].split()]
    return dict(steps=len(s), newton=st.mean(int(x["newton"]) for x in s), krylov=st.mean(ks),
                exec=float(s[-1]["exec_s"]), caps=sum(int(x["krylov_cap_hits"]) for x in s))


def hist_err(run, ref, mon, comp, t1=1e9):
    a, b = HIST[(run, mon)], HIST[(ref, mon)]
    ts = sorted(t for t in a if t in b and t <= t1 + 1e-12)
    d = [abs(float(a[t][comp]) - float(b[t][comp])) for t in ts]
    pk = max(abs(float(b[t][comp])) for t in ts)
    k = max(range(len(d)), key=d.__getitem__)
    return dict(abs=d[k], rel=d[k] / pk, peak=pk, t=ts[k], n=len(ts), value=b[ts[k]][comp])


def ulp8(value):
    """Unit in the last of 8 significant digits of a value written as %.8g."""
    from math import floor, log10
    return 10 ** (floor(log10(abs(float(value)))) - 7)


def trough(run, mon="wallMid", tmax=0.6):
    h = HIST[(run, mon)]
    ts = sorted(t for t in h if t <= tmax)
    k = min(range(len(ts)), key=lambda i: float(h[ts[i]]["Dy"]))
    y0, y1, y2 = (float(h[ts[k + j]]["Dy"]) for j in (-1, 0, 1))
    dt = ts[k + 1] - ts[k]
    x = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)          # vertex of the parabola through the three samples
    return ts[k], h[ts[k]]["Dy"], ts[k] + x * dt, y1 - 0.25 * (y0 - y2) * x


# ---------------------------------------------------------------- residual scaling (sectionNumericalModel)
# The System-scaling paragraph describes the scaled-norm Newton test (s4f_block_convergence false). On the paper build
# the default is the per-block test (#825), so S1-S7 are computed from the scaled-norm reruns in scaled_test/ when present
# (same run ids; per-block values of the same runs: newton_test_comparison.csv).
_DEFAULT = (RUNS, STEPS, HIST, BN, FD)
if (D / "scaled_test" / "runs.csv").exists():
    RUNS, STEPS, HIST, BN, FD = load("scaled_test/")
SC = "sectionNumericalModel.tex, System scaling"
P, B, BF, REF = "E14_scaling/orig_paper_left_bn", "E14_scaling/bal_paper_left", "E14_scaling/bal_fd_left", "E0_collapsible/L1_tightref"
sF, sS = float(RUNS[P]["fluidSystemScaleFactor"]), float(RUNS[P]["solidSystemScaleFactor"])
r0 = [float(it[0]["R_solid"]) / float(it[0]["R_fluid"]) for it in BN[P].values()]
rend = [float(it[-1]["R_solid"]) / float(it[-1]["R_fluid"]) for it in BN[P].values()]
claim("S1", SC, "solid rows 2e-14 to 4e-12 of the fluid rows in the scaled norm (scaled-norm test)",
      f"start of step (Newton it. 0): {min(r0):.1e} to {max(r0):.1e}; at the last Newton iteration: {min(rend):.1e} to {max(rend):.1e}",
      "||R_solid||/||R_fluid||, scaled 2-norms (s_F = 1e8, s_S = <1/(mu dt)>), 48 steps, t <= 0.3 s", P)
fN = [(float(it[0]["R_solid"]) / sS, float(it[0]["R_fluid"]) / sF) for it in BN[P].values()]
t02 = BN[P]["0.2"][0]
claim("S2", SC, "in force units the solid residual is the larger at the start of a step",
      f"solid > fluid in {sum(a > b for a, b in fN)}/{len(fN)} steps; solid {min(a for a, _ in fN):.3g}-{max(a for a, _ in fN):.3g} N, "
      f"fluid {min(b for _, b in fN):.3g}-{max(b for _, b in fN):.3g} N (t = 0.2 s: {float(t02['R_solid']) / sS:.3g} vs {float(t02['R_fluid']) / sF:.3g} N)",
      "unscaled norms at Newton iteration 0: solid ||R_s||/s_S (N); fluid ||R_f||/s_F x rho_F (rho_F = 1 kg/m^3; continuity rows included)", P)


def reductions(run):
    return [float(it[0]["R_solid"]) / float(it[-1]["R_solid"]) for it in BN[run].values()]


red = reductions(P)
claim("S3", SC, "solid residual reduced in a step by 3 to 4e3 (median 74) rather than 1e6",
      f"min {min(red):.3g}, median {st.median(red):.3g}, max {max(red):.3g} ({sum(x < 1e3 for x in red)} of {len(red)} steps below 1e3)",
      "per step: scaled solid norm at Newton iteration 0 / at the last Newton iteration", P)
mon = ["wallQuarter", "wallMid", "wallThreeQuarter"]
e = {m: hist_err(P, REF, m, "Dy") for m in mon}
ex = {m: hist_err(P, REF, m, "Dx") for m in mon}
claim("S4", SC, "vertical wall displacements agree with a tightly converged solution (Newton tolerance 1e-11) to 1e-7 of their peak (1e-8 m at the midpoint)",
      "vertical: " + "; ".join(f"{m} rel {e[m]['rel']:.2e} abs {e[m]['abs']:.2e} m (peak {e[m]['peak']:.4f} m)" for m in mon)
      + " | horizontal: " + "; ".join(f"{m} rel {ex[m]['rel']:.1e} abs {ex[m]['abs']:.1e} m (peak {ex[m]['peak']:.2e} m)" for m in mon),
      "history error over 48 steps (every output, t <= 0.3 s) against the tight reference; compact block, paper scaling",
      f"{P} vs {REF} (same values for E0_collapsible/L1_80x8_dt00625_base)")
red = reductions(B)
claim("S5", SC, "forces in the norm: reduction 1e3 to 2e8 (median 1.5e5)",
      f"min {min(red):.3g}, median {st.median(red):.3g}, max {max(red):.3g}; "
      f"{sum(x['snes_reason'] == 'CONVERGED_SNORM_RELATIVE' for x in STEPS[B])} of 48 steps end on the step-norm test",
      "as S3, with s_F = s_S = 1 (forceBalanced; rho_F = 1 here, so fluid rows x rho_F = fluid rows x 1)", B)
eb = {m: hist_err(B, REF, m, "Dy") for m in mon}
w = eb["wallMid"]
claim("S6", SC, "agreement to the output precision, 1e-8",
      f"wallMid vertical: max |du| = {w['abs']:.1e} m = {w['rel']:.2e} of the peak {w['peak']:.4f} m; one unit in the 8th significant digit "
      f"of the compared value ({w['value']} m) is {ulp8(w['value']):.0e} m; all three points: rel "
      + ", ".join(f"{eb[m]['rel']:.2e}" for m in mon) + ", abs " + ", ".join(f"{eb[m]['abs']:.0e}" for m in mon) + " m",
      "history error as S4; monitors written with 8 significant digits (%.8g), so 1e-9 m is the resolution for |u_y| in [0.01, 0.1) m",
      f"{B} vs {REF} (same for E16_head/T6_fB, the committed forceBalanced option)")
sp, sb = stats(P), stats(B)
sfd1, sfdb = stats("E12_reuse/L1_fd_lag1000000"), stats(BF)
claim("S7", SC, "at the cost of 1-1.2 more Newton iterations per step",
      f"compact block {sp['newton']:.2f} -> {sb['newton']:.2f} (+{sb['newton'] - sp['newton']:.2f}); "
      f"FD block built once {sfd1['newton']:.2f} -> {sfdb['newton']:.2f} (+{sfdb['newton'] - sfd1['newton']:.2f}); "
      f"time {sp['exec']:.0f} -> {sb['exec']:.0f} s and {sfd1['exec']:.1f} -> {sfdb['exec']:.1f} s",
      "Newton/step, t <= 0.3 s, paper scaling -> forces", f"{P}, {B}, E12_reuse/L1_fd_lag1000000, {BF}")

RUNS, STEPS, HIST, BN, FD = _DEFAULT

# ---------------------------------------------------------------- per-block Newton test (sectionNumericalModel, last
# sentences of System scaling): the default runs of the same set-ups (Philip's decision 1 on PR #134)
SP = "sectionNumericalModel.tex, System scaling (per-block test)"
rp, rb, rf = reductions(P), reductions(B), reductions(BF)
claim("P1", SP, "reduces the solid residual in every step by at least 1e5 with either scaling",
      f"paper scaling, compact block: min {min(rp):.3g}, median {st.median(rp):.3g}; forces (forceBalanced), compact: min {min(rb):.3g}, "
      f"median {st.median(rb):.3g}; forces, FD block: min {min(rf):.3g} ({len(rp)}, {len(rb)}, {len(rf)} steps)",
      "per step: solid norm at Newton iteration 0 / at the last Newton iteration (per-block test, default of bceb6df05)", f"{P}, {B}, {BF}")
ep = {m: hist_err(P, REF, m, "Dy") for m in mon}
eq = {m: hist_err(B, REF, m, "Dy") for m in mon}
claim("P2", SP, "wall displacements agree with the tight reference to the written precision",
      "paper scaling: " + ", ".join(f"{m} abs {ep[m]['abs']:.0e} m (one unit in the 8th digit {ulp8(ep[m]['value']):.0e})" for m in mon)
      + "; forces: " + ", ".join(f"{m} abs {eq[m]['abs']:.0e} m" for m in mon),
      "history error as S4, vertical displacement, t <= 0.3 s, per-block test", f"{P}, {B} vs {REF}")
NT = {r["run"]: r for r in rcsv("newton_test_comparison.csv")}
fdr = [r for r in NT.values() if r["solid_block"] == "colouredFiniteDifference" and not r["run"].startswith("E14_scaling/bal")]
cpr = [r for r in NT.values() if r["solid_block"] == "compact" and not r["run"].startswith("E14_scaling/bal") and "fluidLU" not in r["run"] and r["run"] != "E16_head/T6_fB"]
dif = lambda rs: [float(r["blk_newton_per_step"]) - float(r["scl_newton_per_step"]) for r in rs]
claim("P3", SP, "one more Newton iteration per step with the FD block and two more with the compact block (than the scaled-norm test with s_F = 1e8)",
      f"FD block: +{min(dif(fdr)):.2f} to +{max(dif(fdr)):.2f} ({len(fdr)} runs); compact: +{min(dif(cpr)):.2f} to +{max(dif(cpr)):.2f} ({len(cpr)} runs)",
      "Newton/step per-block minus scaled-norm test, same set-up, paper scaling (newton_test_comparison.csv; forceBalanced runs (E14_scaling/bal_*, E16_head/T6_fB) and fluid-LU runs excluded)",
      ", ".join(r["run"] for r in fdr + cpr))

# ---------------------------------------------------------------- robustness map configuration (sectionRobustness)
RB = "sectionRobustness.tex, Outcome"
C75, F75, O75 = "E7_reproduction/L2_base_t0p75", "E16_head/L2_fd_adaptive_t0p75", "E16_head/L2_fd_t0p75"
a, b = stats(C75), stats(F75)
claim("M1", RB, "302 Krylov/Newton over 0.75 s (compact), 39 (FD); Newton/step 3.98 -> 3.01",
      f"compact {a['krylov']:.1f} Krylov/Newton, {a['newton']:.3f} Newton/step; FD adaptive {b['krylov']:.1f}, {b['newton']:.3f} "
      f"({a['steps']} steps; times {a['exec']:.0f} and {b['exec']:.0f} s, not timed under the protocol)",
      "t in (0, 0.75] s, fluid level 2, 640x8 wall via AMI, dt 0.00625 s, rho_s/rho_f = 1", f"{C75}, {F75}")
tm = {}
for r in rcsv("timing.csv"):
    tm.setdefault(r["solid_block"], []).append(r)
med = {k: st.median(float(x["time_s"]) for x in v) for k, v in tm.items()}
claim("M2", RB, "0.15 s: 347 -> 33 Krylov/Newton, 3.96 -> 3.00 Newton/step, 589 vs 57 s (x10.3)",
      f"compact {tm['compact'][0]['krylov_per_newton']} / {tm['compact'][0]['newton_per_step']}; FD {tm['colouredFiniteDifference'][0]['krylov_per_newton']} / "
      f"{tm['colouredFiniteDifference'][0]['newton_per_step']}; medians {med['compact']:.1f} / {med['colouredFiniteDifference']:.2f} s = x{med['compact'] / med['colouredFiniteDifference']:.2f}",
      "timing protocol, already in timing.csv (PR #121)", "timing.csv (runs E17_timing_head)")
e75 = {m: hist_err(F75, C75, m, "Dy") for m in mon}
tc, yc, tci, yci = trough(C75)
tf, yf, tfi, yfi = trough(F75)
claim("M3", RB, "wall-midpoint histories agree to 1e-12 of their peak; first trough -0.2148774 m with both",
      f"wallMid vertical rel {e75['wallMid']['rel']:.2e} (abs {e75['wallMid']['abs']:.1e} m, peak {e75['wallMid']['peak']:.5f} m); "
      f"quarter/three-quarter points {e75['wallQuarter']['rel']:.1e}/{e75['wallThreeQuarter']['rel']:.1e}; "
      f"trough (parabola through the 3 samples at the minimum) FD {yfi:.7f} m at {tfi:.5f} s, compact {yci:.7f} m at {tci:.5f} s; "
      f"sampled minimum FD {yf} / compact {yc} m at t = {tf:.5f} s",
      "history error as S4 over 120 outputs, t <= 0.75 s; trough interpolated as for the map (paper-data/robustness)", f"{F75} vs {C75}")
win = lambda run: [stats(run, 0.1 * i, 0.1 * (i + 1))["krylov"] for i in range(7)]
wo, wa = win(O75), win(F75)
claim("B2", "sectionNumericalModel.tex, Solid block", "frozen block: Krylov/Newton rise from about 34 to 49 around the first trough",
      "per 0.1 s window, block built at steps 1-2 only: " + " ".join(f"{x:.1f}" for x in wo)
      + f" (mean of the first three windows {st.mean(wo[:3]):.1f}, of windows 0.3-0.6 s {st.mean(wo[3:6]):.1f}); adaptive rebuild: "
      + " ".join(f"{x:.1f}" for x in wa),
      "Krylov/Newton per window (0.1 i, 0.1 (i+1)] s", f"{O75}, {F75}")
claim("B1", "sectionNumericalModel.tex, Solid block", "block built at the first two steps and then kept: 25.2 vs 24.7 rebuilt at every Jacobian evaluation (t <= 0.3 s)",
      "; ".join(f"{r.split('/')[-1]} {stats(r)['krylov']:.2f}" for r in
                ("E12_reuse/L1_fd_lag1000000", "E0_collapsible/L1_fdss_left")),
      "Krylov/Newton, fluid level 1, 80x8 wall, t <= 0.3 s; L1_fd_lag1000000: solidJacobianRebuild deltaTChange (built at steps 1-2); "
      "L1_fdss_left: always (every Jacobian build)",
      "E12_reuse/*, E0_collapsible/L1_fdss_left")
rg = ["E16_head/reg_rho0_fd", "E16_head/reg_rho10_fd", "E16_head/reg_rho1_dt003125_fd"]
rgp = ["E6_regimes/rho0_dt00625_fdss", "E6_regimes/rho10_dt00625_fdss", "E6_regimes/rho1_dt003125_fdss"]
rgc = ["E6_regimes/rho0_dt00625_base", "E6_regimes/rho10_dt00625_base", "E6_regimes/rho1_dt003125_base"]
claim("R1", RB, "23-25 Krylov/Newton, three Newton/step (L/h 50-400, E x64); similar counts for dt = 0.003125 s (and rho_s/rho_f = 0, 10: the map sentence uses other data)",
      "FD (committed code) " + ", ".join(f"{stats(r)['krylov']:.1f}" for r in rg) + "; FD rebuilt at every Jacobian build " + ", ".join(f"{stats(r)['krylov']:.1f}" for r in rgp)
      + "; compact " + ", ".join(f"{stats(r)['krylov']:.0f}" for r in rgc) + "; Newton/step FD " + ", ".join(f"{stats(r)['newton']:.2f}" for r in rg),
      "Krylov/Newton for rho_s/rho_f = 0, 10 (dt 0.00625 s) and rho 1 with dt 0.003125 s; fluid level 1, 80x8 wall, t <= 0.3 s",
      ", ".join(rg + rgp + rgc))
V2, V0r, V2r, BASE = "E0_collapsible/L1_80x8_dt00625_V2_fluidLU", "E0_collapsible/L1r_V0_base", "E0_collapsible/L1r_V2_fluidLU", "E0_collapsible/L1_80x8_dt00625_base"
l, lb = stats(V2), stats(BASE, -1, float(RUNS[V2]["t_last"]))
r0_, r2_ = stats(V0r), stats(V2r)
claim("F1", RB, "exact fluid factorisation barely changes the count: 101 against 115 (right PC, true-residual test)",
      f"paper (left, preconditioned-norm) test: field split {lb['krylov']:.0f}, exact fluid LU {l['krylov']:.0f} Krylov/Newton over the first {l['steps']} steps "
      f"({l['caps']} solves at the 1000-iteration cap, {l['newton']:.2f} Newton/step; run cancelled at t = {RUNS[V2]['t_last']} s); "
      f"true-residual (right PC) test, t <= 0.3 s: field split {r0_['krylov']:.1f}, exact fluid LU {r2_['krylov']:.1f} Krylov/Newton, Newton/step {r0_['newton']:.2f} / {r2_['newton']:.2f}",
      "fluid level 1, 80x8 wall, dt 0.00625 s, compact solid block; MUMPS LU of the whole fluid (u, p) block in place of the Schur field split",
      f"{V2}, {BASE}, {V0r}, {V2r}")

# ---------------------------------------------------------------- FD block: colours and directional check
two_d = lambda r: not any(k in r for k in ("tube", "hessenthaler"))
col = defaultdict(set)
for r in FD:
    col[(r["colours"], r["nonzeros"])].add(r["run"])
chk2 = [float(r["directional_check"]) for r in FD if r["directional_check"] and two_d(r["run"])]
chkc = [float(r["directional_check"]) for r in FD if r["directional_check"] and two_d(r["run"]) and r["nonzeros"] in ("29776", "240336")]
chk3 = [float(r["directional_check"]) for r in FD if r["directional_check"] and not two_d(r["run"])]
claim("C1", "sectionNumericalModel.tex, Solid block", "43-44 colours on the 80x8 / 640x8 walls (33-43 on other 2-D solids: earlier build, pattern only) and 126 on the tube",
      "; ".join(f"{c} colours / {n} nnz: {len(rs)} runs, e.g. {sorted(rs)[0]}" for (c, n), rs in sorted(col.items(), key=lambda x: int(x[0][0]))),
      "PETSc distance-2 greedy colouring of the two-ring pattern; nnz 29776 = 80x8 wall, 240336 = 640x8 wall, 1191744 = tube level 1 "
      "(6400 solid cells), 1231164 = Hessenthaler flap; other 2-D solids: series-A walls, blob, FSI3 flag (6416), ring (7920)", "fd_jacobian.csv")
claim("C2", "sectionNumericalModel.tex, Solid block", "directional check: relative difference below 1e-7 in every run",
      f"collapsible walls {min(chkc):.1e}-{max(chkc):.1e}; all 2-D runs {min(chk2):.1e}-{max(chk2):.1e} (ring {min(chk2):.1e}); "
      f"3-D runs {min(chk3):.1e}-{max(chk3):.1e}", "|J v - D_h R v| / |D_h R v| after the first build, as logged", "fd_jacobian.csv")

# ---------------------------------------------------------------- other cases
HS = "sectionHessenthaler.tex"
hp, hf, ha = "E11_hessenthaler/swing_paper", "E11_hessenthaler/swing_fd", "E11_hessenthaler/swing_fd_adaptive"
T = 0.68  # paper build: all Hessenthaler runs stop at t = 0.686-0.690 s (SNES divergence, reports/34 s4d); common window
sp_, sf_, sa_ = stats(hp, -1, T), stats(hf, -1, T), stats(ha, -1, T)
claim("H1", HS, "t <= 0.68 s: Krylov/Newton 63 -> 37 at three Newton iterations per step; run time about a quarter less; block not rebuilt in this window",
      f"compact {sp_['krylov']:.1f}, FD built at steps 1-2 {sf_['krylov']:.1f}, FD adaptive {sa_['krylov']:.1f}; Newton/step {sp_['newton']:.3f}/{sf_['newton']:.3f}/{sa_['newton']:.3f}; "
      f"time at t = {T} s {sp_['exec']:.0f}/{sf_['exec']:.0f}/{sa_['exec']:.0f} s = {100 * (1 - sf_['exec'] / sp_['exec']):.1f} % and {100 * (1 - sa_['exec'] / sp_['exec']):.1f} % less "
      f"(shared node, not the timing protocol)",
      f"t in (0, {T}] s ({sp_['steps']} steps of 0.002 s), 6 processes; every run stops at t = {RUNS[hp]['t_last']}/{RUNS[hf]['t_last']}/{RUNS[ha]['t_last']} s on this build (originals: 0.78 s); FD builds: " + ", ".join(f"{r['run'].split('/')[-1]} {r['builds']}" for r in FD if "swing" in r["run"]),
      f"{hp}, {hf}, {ha}")
he = {(r, c): hist_err(r, hp, "flapTip", c, T) for r in (hf, ha) for c in ("Dx", "Dy", "Dz")}
pk = max((sum(float(v[c]) ** 2 for c in ("Dx", "Dy", "Dz")) ** 0.5, t) for t, v in HIST[(hp, "flapTip")].items() if t <= T + 1e-12)
claim("H2", HS, "tip displacements within 1e-10 m of the compact block; tip deflection 9 mm at t = 0.68 s",
      "; ".join(f"{r.split('/')[-1]} {c}: abs {he[(r, c)]['abs']:.1e} m, rel {he[(r, c)]['rel']:.1e} (peak {he[(r, c)]['peak']:.2e} m)" for r in (hf, ha) for c in ("Dx", "Dy", "Dz"))
      + f"; peak |u| {pk[0] * 1e3:.1f} mm at t = {pk[1]} s",
      f"history error as S4, flap tip, t <= {T} s", f"{hf}, {ha} vs {hp}")
CP = defaultdict(list)  # back-to-back cost pairs (cost_pairs.csv), if exported
if (D / "cost_pairs.csv").exists():
    for r in rcsv("cost_pairs.csv"):
        CP[(r["case"], r["solid_block"])].append(float(r["time_s"]))
f3c, f3f = stats("E10_fsi3/screen_base"), stats("E16_head/fsi3_fd")
claim("T1", "sectionAccuracyCost.tex, Cost", "FSI3 tutorial mesh: 22.5 -> 21.7 Krylov/Newton, 1878 against 1764 s",
      f"compact {f3c['krylov']:.2f}, FD {f3f['krylov']:.2f} Krylov/Newton; Newton/step {f3c['newton']:.2f}/{f3f['newton']:.2f}; "
      + (f"time back to back {CP[('fsi3', 'compact')][0]:.0f} / {CP[('fsi3', 'colouredFiniteDifference')][0]:.0f} s (cost_pairs.csv)" if CP else f"time {f3c['exec']:.2f} / {f3f['exec']:.2f} s")
      + f" ({f3c['steps']} coupled steps)",
      "coupled steps t in (2, 6] s, dt 1e-3 s, serial; time includes the uncoupled solid phase t <= 2 s", "E10_fsi3/screen_base, E16_head/fsi3_fd")
tu = {k: stats(f"E16_head/tube_{k}") for k in ("off", "fd", "auto")}
nnz_c = 9 * (6400 + 2 * 17200)  # 3x3 blocks on the face-neighbour pattern: 6400 solid cells, 17200 internal faces (log.blockMesh.solid)
nnz_f = int(next(r["nonzeros"] for r in FD if r["run"] == "E16_head/tube_fd"))
claim("U1", "sectionScaling.tex, tube solver settings", "tube level 1, serial, 60 steps: 16.0 against 16.3 Krylov/Newton, about 30 % more cost (two pairs back to back), three times the non-zeros",
      f"FD {tu['fd']['krylov']:.2f}, compact {tu['off']['krylov']:.2f}, automatic {tu['auto']['krylov']:.2f} Krylov/Newton; "
      + ("time back to back (cost_pairs.csv) " + ", ".join(f"rep {i + 1}: {f:.1f} vs {c:.1f} s (+{100 * (f / c - 1):.1f} %)" for i, (f, c) in enumerate(zip(CP[('tube', 'colouredFiniteDifference')], CP[('tube', 'compact')])))
         + f", automatic {', '.join(f'{a:.1f}' for a in CP[('tube', 'auto')])} s" if CP else
         f"time {tu['fd']['exec']:.1f} vs {tu['off']['exec']:.1f} s (+{100 * (tu['fd']['exec'] / tu['off']['exec'] - 1):.1f} %), automatic {tu['auto']['exec']:.1f} s")
      + f"; non-zeros FD {nnz_f} vs compact {nnz_c} (3x3 block pattern) = x{nnz_f / nnz_c:.2f}",
      "60 steps of 2.5e-5 s, run one after another in one job; solid block one BoomerAMG V-cycle; Newton tolerance 1e-4 (tutorial)",
      "E16_head/tube_off, tube_fd, tube_auto")

# ---------------------------------------------------------------- anisotropic compact block (appendix, issue #133)
if (D / "anisotropic_block.csv").exists():
    an = rcsv("anisotropic_block.csv")
    claim("A1", "appendix, solid block (anisotropic variant)", "roughly halves the Krylov iterations at L/h >= 200 but keeps their growth",
          "; ".join(f"{r['case']} (L/h {float(r['L_over_h']):.0f}): P0 {r['krylov_P0']}, anisotropic {r['krylov_P2a']}, J_ss {r['krylov_J']}"
                    f" (ratio {int(r['krylov_P2a']) / int(r['krylov_P0']):.2f})" for r in an),
          "GMRES iterations for the solid block alone (J_ss x = b, right preconditioning by an exact LU of the candidate, "
          "true residual 1e-6, restart 200), step-1 matrices of the 80x8 wall (scripts/spectral_study.py)", "anisotropic_block.csv")

with open(D / "claims.csv", "w", newline="") as f:
    f.write("# every quoted number of the solid-block / residual-scaling text, recomputed by scripts/summarise.py\n")
    wr = csv.DictWriter(f, fieldnames=list(CLAIMS[0])); wr.writeheader(); wr.writerows(CLAIMS)
for c in CLAIMS:
    print(f"[{c['id']}] {c['quoted']}\n     -> {c['computed']}")
