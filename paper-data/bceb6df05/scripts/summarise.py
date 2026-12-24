#!/usr/bin/env python3
"""Print the two-dimensional values quoted in the paper from the CSV files of this directory (standard library only)."""
import csv, math
from pathlib import Path

D = Path(__file__).resolve().parents[1]
load = lambda n: list(csv.DictReader(open(D / n)))
F = lambda r, k: float(r[k]) if r.get(k) else math.nan
rng = lambda v, p=3: f"{min(v):.{p}f} to {max(v):.{p}f}"
o = lambda v: ", ".join(f"{math.log2(abs(a / b)):.2f}" for a, b in zip(v, v[1:]))
diff = lambda v: [b - a for a, b in zip(v, v[1:])]

print("== Ring studies")
R = load("ring_studies.csv")
S = {(r["study"], r["level"], int(r["factor"]), int(r["steps_per_period"]), r["coupling"], r["pressure_condition"], r["solid_interface"], r["transfer"]): r for r in R}
g = lambda lv, f, n, c, p, st="accuracy": S[st, lv, f, n, c, p, "", ""]
ARMS = [("QM", "monolithic", "normal momentum"), ("IQN full", "iqnils", "full"), ("IQN zero gradient", "iqnils", "zero gradient")]
for name, c, p in ARMS + [("RN", "robin", "Robin")]:
    for n in (25, 50, 100):
        r = g("strong", 2, n, c, p)
        print(f"  table {name:18s} n{n:<4d} iterations {F(r,'iterations_mean'):.3f}/{r['iterations_max']} ratio error {100*F(r,'ratio_error'):+.4f} % loss {100*F(r,'loss_per_period'):.4f} % Krylov/Newton {F(r,'krylov_per_newton'):.1f}")
for lv in ("weak", "moderate", "strong"):
    for name, c, p in ARMS:
        e = [100 * F(g(lv, f, 100, c, p), "ratio_error") for f in (1, 2, 4)]
        l = [100 * F(g(lv, f, n, c, p), "loss_minus_dry") for f, n in ((1, 100), (2, 25), (2, 50), (2, 100), (4, 100))]
        print(f"  {lv:9s}{name:18s} ratio error % {' '.join(f'{x:+.3e}' for x in e)} orders {o(e)} | loss minus dry % (m1 n100, m2 n25/50/100, m4 n100) {' '.join(f'{x:+.4f}' for x in l)}")
    q = [abs(F(g(lv, f, n, 'iqnils', 'zero gradient'), 'ratio_error') / F(g(lv, f, n, 'iqnils', 'full'), 'ratio_error')) for f, n in ((1, 100), (2, 100), (4, 100), (2, 25), (2, 50))]
    print(f"  {lv:9s}IQN zero-gradient/full ratio error (100 steps, m1/2/4) {' '.join(f'{x:.1f}' for x in q[:3])}; (m2, n25/50) {q[3]:.1f} {q[4]:.1f}; IQN full/QM at m4 {abs(F(g(lv,4,100,'iqnils','full'),'ratio_error')/F(g(lv,4,100,'monolithic','normal momentum'),'ratio_error')):.1f}")
for lv in ("moderate", "strong"):
    z = [g(lv, f, 100, "monolithic", "zero gradient", "zero-gradient QM") for f in (1, 2, 4)]
    e = [100 * F(r, "ratio_error") for r in z]; l = [100 * F(r, "loss_minus_dry") for r in z]
    i = [100 * F(g(lv, f, 100, "iqnils", "zero gradient"), "loss_minus_dry") for f in (1, 2, 4)]
    print(f"  QM zero gradient {lv}: ratio error % {e} orders {o(e)}; loss minus dry {l}; IQN/QM loss {[round(a/b,3) for a,b in zip(i,l)]}; ratio to normal momentum at m4 {e[2]/100/F(g(lv,4,100,'monolithic','normal momentum'),'ratio_error'):.0f}")
N = [r for r in R if r["study"] == "non-conformal"]
for t in ("cons", "interp", "direct map"):
    v = [F(r, "force_imbalance_max") for r in N if r["transfer"] == t]; print(f"  imbalance {t}: {min(v):.2e} to {max(v):.2e}")
p = {(r["level"], r["factor"], r["solid_interface"], r["transfer"]): F(r, "ratio_error") for r in N}
print("  largest interpolated minus conservative ratio", max(abs(p[k[:3] + ("interp",)] - v) for k, v in p.items() if k[3] == "cons"),
      "; m4 non-conformal ratio error max", max(abs(v) for k, v in p.items() if k[1] == "4" and k[2] != "conformal"))
T = {(r["level"], r["steps_per_period"], r["transfer"]): F(r, "omega") for r in R if r["study"] == "Newton tolerance"}
print("  frequency, default against tight Newton tolerance:", {k[:2]: f"{abs(v / T[k[:2] + ('tight',)] - 1):.1e}" for k, v in T.items() if k[2] == "default"})

print("== Ring map")
M = load("ring_map.csv")
for c, p in (("qm", "normal momentum"), ("aitken", "full"), ("iqn", "full"), ("rn", "Robin"), ("aitken", "zero gradient"), ("iqn", "zero gradient")):
    q = [r for r in M if (r["coupling"], r["pressure_condition"]) == (c, p)]; ok = [r for r in q if r["status"] == "pass"]
    print(f"  {c} {p}: {len(ok)}/{len(q)}; mean iterations {rng([F(r,'iterations_mean') for r in ok],2)}; max {max(int(r['iterations_max']) for r in ok)}", [(r["level"], r["steps_per_period"], r["t_reached"]) for r in q if r["status"] != "pass"])
main = [r for r in M if r["pressure_condition"] != "zero gradient" and r["status"] == "pass"]
cell = {}
for r in main: cell.setdefault((r["level"], int(r["steps_per_period"])), {})[r["coupling"]] = r
print("  spread of the frequencies in a cell, % :", max(100 * (max(F(r, "frequency_error") for r in v.values()) - min(F(r, "frequency_error") for r in v.values())) for v in cell.values()),
      "; frequency error %", rng([100 * F(r, "frequency_error") for r in main], 2),
      "; spread of the loss, points, n >= 25:", max(100 * (max(F(r, "loss_per_period") for r in v.values()) - min(F(r, "loss_per_period") for r in v.values())) for k, v in cell.items() if k[1] > 12),
      "; n = 12:", max(100 * (max(F(r, "loss_per_period") for r in v.values()) - min(F(r, "loss_per_period") for r in v.values())) for k, v in cell.items() if k[1] == 12))
Q = {k: v["qm"] for k, v in cell.items()}
print("  QM Newton mean by steps/period:", {n: rng([F(Q[l, n], "newton_mean") for l in ("weak", "moderate", "strong", "extended")]) for n in (12, 25, 50, 100, 200)},
      "Krylov/Newton", rng([F(r, "krylov_per_newton") for r in Q.values()], 1), "weak to extended:", {n: f"{100*(F(Q['extended',n],'krylov_per_newton')/F(Q['weak',n],'krylov_per_newton')-1):+.1f} %" for n in (12, 25, 50, 100, 200)})

print("== Collapsible channel")
C = load("collapsible_cells.csv"); L = load("collapsible_launches.csv")
for st in ("map", "order study"):
    for c, p in (("qm", "normal momentum"), ("aitken", "full"), ("iqn", "full"), ("iqn", "acceleration only"), ("rn", "Robin")):
        q = [r for r in C if (r["study"], r["coupling"], r["pressure_condition"]) == (st, c, p)]
        if q: print(f"  {st} {c} {p}:", {k: sum(r["outcome"] == k for r in q) for k in sorted({r["outcome"] for r in q})}, "launches", rng([int(r["launches"]) for r in q], 0))
q = [r for r in C if r["study"] == "map" and r["coupling"] == "qm"]
print("  QM map Newton", rng([F(r, k) for r in q for k in ("newton_mean_min", "newton_mean_max")]), "max", max(r["newton_max_max"] for r in q), "Krylov/Newton", rng([F(r, k) for r in q for k in ("krylov_per_newton_min", "krylov_per_newton_max")], 1))
for dt in ("0.025", "0.0125", "0.00625", "0.003125"):
    s = [r for r in q if r["dt"] == dt]; print(f"    dt {dt}: Newton", rng([F(r, k) for r in s for k in ("newton_mean_min", "newton_mean_max")]), "Krylov/Newton", rng([F(r, k) for r in s for k in ("krylov_per_newton_min", "krylov_per_newton_max")], 1))
for st in ("map", "order study"):
    s = [r for r in C if r["study"] == st and r["coupling"] == "qm" and r["outcome"] == "robust pass"]
    print(f"  {st}: QM spread per cell, Newton mean {100*max(F(r,'newton_mean_max')/F(r,'newton_mean_min')-1 for r in s):.1f} %, Krylov total {100*max(F(r,'krylov_total_max')/F(r,'krylov_total_min')-1 for r in s):.1f} %, trough {max(abs(F(r,'trough_max')-F(r,'trough_min')) for r in s):.1e}")
s = [r for r in C if r["coupling"] in ("aitken", "iqn") and r["pressure_condition"] == "full" and r["outcome"] == "robust pass"]
print(f"  partitioned robust passes: largest trough spread {max(abs(F(r,'trough_max')/F(r,'trough_min')-1) for r in s):.1e}")
for c in ("qm", "aitken", "iqn", "rn"):
    print(f"  trough error %, density ratio 1, {c}:", {r["dt"]: f"{100*F(r,'trough_error_min'):.3f}..{100*F(r,'trough_error_max'):.3f} ({r['completed']}/{r['launches']})" for r in C if r["study"] == "map" and r["coupling"] == c and r["density_ratio"] == "1" and r["pressure_condition"] != "acceleration only"})
print("  trough error % at the same step, density ratio 1, QM:", {r["dt"]: f"{100*F(r,'trough_error_same_dt_min'):.3f}" for r in C if r["study"] == "map" and r["coupling"] == "qm" and r["density_ratio"] == "1"})
for r in load("collapsible_checks.csv"): print(f"  {r['run']}: {r['status']} t {r['t_reached']} trough error {100*F(r,'trough_error'):.3f} %")
for r in load("collapsible_reference.csv"): print(f"  oomph-lib {r['reference']}: trough {F(r,'trough'):.7f} at t = {F(r,'trough_time'):.4f}", f"largest shift from the density-ratio-1 reference {100*F(r,'largest_shift_from_reference_to_1p5s'):.3f} %" if r["largest_shift_from_reference_to_1p5s"] else "")
print("  trough error %, massless, QM:", {r["dt"]: f"{100*F(r,'trough_error_min'):.3f}" for r in C if r["study"] == "map" and r["coupling"] == "qm" and r["density_ratio"] == "0"})
for r in C:
    if r["study"] == "order study": print(f"  order {r['solid_order']} {r['wall_mesh']:8s} {r['coupling']:4s} {r['outcome']} {r['completed']}/{r['launches']} trough error {100*F(r,'trough_error_min'):.3f}..{100*F(r,'trough_error_max'):.3f} same dt {100*F(r,'trough_error_same_dt_min'):.3f}..{100*F(r,'trough_error_same_dt_max'):.3f} iterations {F(r,'iterations_mean_min'):.2f}..{F(r,'iterations_mean_max'):.2f} Krylov/Newton {F(r,'krylov_per_newton_min'):.0f}..{F(r,'krylov_per_newton_max'):.0f} {r['failures']}")
v = sorted(((F(r, "deviation_from_qm"), r["study"], r["wall_mesh"], r["solid_order"], r["coupling"]) for r in L if r.get("deviation_from_qm")), reverse=True); print("  largest deviations from QM:", v[:5])

print("== Ring launches (IQN-ILS, full condition)")
g = {}
for r in load("ring_launches.csv"): g.setdefault((r["level"], r["factor"], r["steps_per_period"]), []).append(r)
print("  launches", {len(v) for v in g.values()}, "completed", all(r["completed"] == "True" for v in g.values() for r in v), "iterations equal", all(len({r["iterations_mean"] for r in v}) == 1 for v in g.values()),
      "largest spread, ratio error %", max(100 * (max(F(r, "ratio_error") for r in v) - min(F(r, "ratio_error") for r in v)) for v in g.values()), "loss %", max(100 * (max(F(r, "loss_per_period") for r in v) - min(F(r, "loss_per_period") for r in v)) for v in g.values()))

print("== Pulsatile tube")
W = {(r["series"], r["coupling"], r["pressure_condition"], int(r["factor"]), int(r["steps_per_period"])): r for r in load("womersley.csv")}
QOI = ("profile", "flow_amp", "flow_phase", "wallMid_amp", "wallMid_phase", "speed", "attenuation", "pressure")
for s in ("full amplitude", "amplitude 0.1"):
    w = lambda f, n, k: F(W[s, "qm", "normal momentum", f, n], k)
    for k in QOI:
        t = [w(2, n, k) for n in (50, 100, 200, 400)]; d = diff(t); m = diff([w(f, 200, k) for f in (1, 2, 4)])
        print(f"  {s:15s}{k:14s} order space {o(m)} time {o(d)} changes in time {' '.join(f'{x:.1e}' for x in d)} errors m1/2/4 {' '.join(f'{w(f,200,k):+.3e}' for f in (1,2,4))} time-extrapolated m2 {t[3]+(t[3]-t[2])/3:+.3e}")
e = [F(W["amplitude 0.1", "qm", "normal momentum", f, n], "profile") for f, n in ((1, 200), (2, 200), (4, 200), (8, 400))]
print("  profile error, amplitude 0.1, m1/2/4 n200 and m8 n400:", e, "orders from the errors", o(e), "RN", [F(W["amplitude 0.1", "rn", "Robin", f, n], "profile") for f, n in ((1, 200), (2, 200), (4, 200), (8, 400))])
for c in ("qm", "iqn", "rn"):
    q = [r for k, r in W.items() if k[0] == "full amplitude" and k[1] == c and k[2] != "acceleration only"]
    print(f"  {c} iterations {rng([F(r,'iterations_mean') for r in q],2)}", "Krylov/Newton " + rng([F(r, "krylov_per_newton") for r in q], 1) if c == "qm" else "")
for s in ("full amplitude", "amplitude 0.1"):
    for a, b, n1 in (("qm", "rn", "QM-RN"), ("iqn", "rn", "IQN-RN")):
        for f, n in ((1, 200), (2, 50), (2, 100), (2, 200), (2, 400), (4, 200), (8, 400)):
            x = next((r for k, r in W.items() if k[0] == s and k[1] == a and k[3:] == (f, n) and k[2] != "acceleration only"), None); y = W.get((s, b, "Robin", f, n))
            if x and y: print(f"  {s} {n1} m{f} n{n}:", " ".join(f"{k} {F(x,k)-F(y,k):+.1e}" for k in QOI))
P = {}
for r in load("womersley_profiles.csv"): P.setdefault((r["series"], r["coupling"], int(r["factor"]), int(r["steps_per_period"])), []).append(r)
for k, q in P.items():
    for c in (("rn", "iqn") if k[1] == "qm" else ()):
        if (k[0], c) + k[2:] in P:
            d = [abs(complex(F(a, "u_re") - F(b, "u_re"), F(a, "u_im") - F(b, "u_im"))) for a, b in zip(q, P[(k[0], c) + k[2:]])]; j = d.index(max(d))
            print(f"  velocity profile QM-{c} {k[0]} m{k[2]} n{k[3]}: {max(d):.1e} of the peak at r/R {F(q[j],'r_over_R'):.2f}; wall cell {d[-1]:.1e}, axis {d[0]:.1e}")
    if k[1] == "iqn":
        d = [abs(complex(F(a, "u_re") - F(b, "u_re"), F(a, "u_im") - F(b, "u_im"))) for a, b in zip(q, P[(k[0], "rn") + k[2:]])]; print(f"  velocity profile IQN-RN m{k[2]} n{k[3]}: {max(d):.1e}")

print("== Half-cylinder")
H = load("half_cylinder.csv"); H1 = [r for r in H if r["launch"] == "campaign" and r["test"] != "strict"]
for c, p, tol in (("qm", "normal momentum", "1e-8"), ("iqn", "full", "1e-6"), ("iqn", "zero gradient", "1e-6"), ("iqn", "zero gradient", "1e-7")):
    q = [r for r in H1 if (r["study"], r["coupling"], r["pressure_condition"], r["tolerance"]) == ("time", c, p, tol)]
    a, b = [F(r, "ux_change") for r in q if r["ux_change"]], [F(r, "interface_change") for r in q if r["interface_change"]]
    print(f"  time {c} {p} {tol}: u_x(A) {[round(F(r,'ux_A'),7) for r in q]} changes {['%.2e'%x for x in a]} orders {o(a)}; interface {['%.2e'%x for x in b]} orders {o(b)}; iterations", rng([F(r, "newton_mean" if c == "qm" else "iterations_mean") for r in q], 2), "max", max(int(r["newton_max" if c == "qm" else "iterations_max"]) for r in q), "total", sum(int(r["newton_total" if c == "qm" else "iterations_total"]) for r in q))
mq = {}
for c, p in (("qm", "normal momentum"), ("iqn", "full"), ("iqn", "zero gradient")):
    q = [r for r in H1 if (r["study"], r["coupling"], r["pressure_condition"]) == ("mesh", c, p)]; x = [F(r, "ux_A") for r in q]; d = diff(x); k = math.log2(d[0] / d[1]); x.append(x[2] + d[1] / (2**k - 1)); mq[c, p] = x
    print(f"  mesh {c} {p}: {[round(y,6) for y in x]} order {k:.2f}; iterations", [f"{F(r,'newton_mean' if c=='qm' else 'iterations_mean'):.2f}/{r['newton_max' if c=='qm' else 'iterations_max']}" for r in q], [f"Krylov/Newton {F(r,'krylov_per_newton'):.0f}" if c == "qm" else f"one measure only {r['steps_passing_one_measure']}/{r['steps']}" for r in q], "spread", max(F(r, "spread_last_0p5s") for r in q))
A = mq["qm", "normal momentum"]
for p in ("full", "zero gradient"): print(f"  mesh (QM-IQN)/IQN, {p}, %:", [round(100 * (a / b - 1), 3) for a, b in zip(A, mq["iqn", p])])
print("  mesh full against zero gradient, %:", [round(100 * (a / b - 1), 3) for a, b in zip(mq["iqn", "full"], mq["iqn", "zero gradient"])])
t = {(r["coupling"], r["pressure_condition"]): F(r, "ux_A") for r in H1 if r["study"] == "time" and r["case"] == "dt0.015625" and r["tolerance"] != "1e-7"}
print("  smallest step, (QM-IQN)/IQN %:", {k[1]: round(100 * (t["qm", "normal momentum"] / v - 1), 3) for k, v in t.items() if k[0] == "iqn"}, "full against zero", round(100 * (t["iqn", "full"] / t["iqn", "zero gradient"] - 1), 3))
print("  not completed:", [(r["study"], r["pressure_condition"], r["tolerance"], r["case"], r["test"], r["launch"], r["t_reached"], r["iterations_max"]) for r in H if r["completed"] != "True"])
b = {}
for r in H:
    if r["test"] == "smaller measure": b.setdefault((r["study"], r["pressure_condition"], r["tolerance"], r["case"]), []).append(F(r, "ux_A"))
print("  largest change of u_x(A) between the two launches:", max(abs(v[0] / v[1] - 1) for v in b.values()))

print("== Cavity")
V = {(r["coupling"], r["pressure_condition"], int(r["level"])): r for r in load("cavity.csv")}
for k, r in V.items(): print(f"  {k}: completed {r['completed']} t {r['t_reached']} u_y {F(r,'uy_A'):.6f} F_y {F(r,'Fy'):.5f} steady {r['t_steady']} Newton {F(r,'newton_mean'):.2f} Krylov/Newton {F(r,'krylov_per_newton'):.0f} iterations {F(r,'iterations_mean'):.2f}/{r['iterations_max']}")
for p in ("full", "zero gradient"):
    print(f"  (QM-Aitken)/|Aitken| {p} %:", [tuple(round(100 * (F(V['qm', 'normal momentum', l], k) - F(V['aitken', p, l], k)) / abs(F(V['aitken', p, l], k)), 4) for k in ('uy_A', 'Fy')) for l in (1, 2, 3)])
print("  Aitken full against zero gradient %:", [round(100 * abs(F(V['aitken', 'full', l], 'uy_A') / F(V['aitken', 'zero gradient', l], 'uy_A') - 1), 4) for l in (1, 2, 3)])
print("  QM skewness-corrected against Aitken full %:", [round(100 * (F(V['qm, skewness-corrected flux', 'normal momentum', l], 'uy_A') - F(V['aitken', 'full', l], 'uy_A')) / abs(F(V['aitken', 'full', l], 'uy_A')), 3) for l in (1, 2, 3)])
for c, p, lv in (("qm", "normal momentum", (1, 2, 3)), ("aitken", "full", (1, 2, 3)), ("qm", "normal momentum", (2, 3, 4))):
    for k in ("uy_A", "Fy"):
        d = diff([F(V[c, p, l], k) for l in lv]); print(f"  {c} levels {lv} {k}: ratio {d[0]/d[1]:.2f} order {math.log2(d[0]/d[1]):.2f} extrapolated (p = 2) {F(V[c,p,lv[-1]],k)+d[1]/3:.6f}")

print("== Interface flux")
for r in load("interface_flux.csv"): print(f"  {r['run']}: mismatch {F(r,'relative_mismatch_median'):.2e}; leakage at the end {F(r,'leakage_end_over_swept'):+.2e}, largest {F(r,'leakage_max_over_swept'):.2e} of the swept volume")
