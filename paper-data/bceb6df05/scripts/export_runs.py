#!/usr/bin/env python3
"""Extract the two-dimensional results of the paper from the run directories.

  python3 export_runs.py RUNS RERUNS SOLIDS4FOAM

RUNS         run archive (the directories listed in ../README.md, "Run directories")
RERUNS       directory with the additional launches repro-ho-bceb, repro2-bceb and repro3-bceb
SOLIDS4FOAM  source tree whose verification drivers evaluate the quantities of interest
The run directories are only read. The CSV files are written to the directory above this script.

Krylov iterations are those of the coupled fluid-solid solve only; the mesh-motion solves are not counted.
"""
import csv, importlib.util, json, math, re, statistics as st, sys
from pathlib import Path

sys.dont_write_bytecode = True
RUNS, RERUNS, S4F = (Path(a).resolve() for a in sys.argv[1:4])
OUT = Path(__file__).resolve().parents[1]
TUT = S4F / "tutorials/fluidSolidInteraction"


def driver(case, script):
    s = importlib.util.spec_from_file_location(script, TUT / case / "verification/scripts" / f"{script}.py")
    m = importlib.util.module_from_spec(s); sys.modules[script] = m; s.loader.exec_module(m)
    return m


def write(name, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=keys, lineterminator="\n"); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(f"{name}: {len(rows)} rows")


COUPLED = re.compile(r"^Solving the monolithic momentum-continuity system.*?Nonlinear solve (\w+(?: not \w+)?) "
                     r"due to \w+ iterations (\d+)", re.M | re.S)
LINEAR = re.compile(r"Linear solve (?:converged|did not converge|diverged) due to \w+ iterations (\d+)")


TIME = re.compile(r"^Time = ([0-9.e+-]+)(?:, iteration: (\d+))?\s*$")


def residuals(d):
    """every solver and coupling residual line of the log, with its time and coupling iteration"""
    out = []; t = it = None; sol = ""
    for l in open(d / "log.solids4Foam", errors="replace"):
        m = TIME.match(l)
        if m: t, it = m.groups(); continue
        if l.startswith("Solving the m"): sol = "coupled" if "monolithic" in l else "D"; continue
        if "SNES Function norm" in l or ("esidual" in l and "=" in l) or l.startswith("FSI "):
            out.append((t, it, sol, l.strip()))
    return out


def differing(launches):
    """the launches whose residual history differs from those of all launches before them"""
    seen = []
    for name, d in launches:
        if d.is_dir() and (d / "log.solids4Foam").exists():
            r = residuals(d)
            if all(r != s for s in seen):
                seen.append(r); yield name, d


def newton_krylov(d):
    """Newton iterations per step and Krylov iterations per Newton iteration of the coupled solve"""
    n, k = [], []
    for m in COUPLED.finditer((d / "log.solids4Foam").read_text(errors="replace")):
        n.append(int(m.group(2))); k += [int(x) for x in LINEAR.findall(m.group(0))]
    if not n:
        return {}
    return dict(newton_mean=st.fmean(n), newton_max=max(n), newton_total=sum(n), krylov_total=sum(k),
                krylov_per_newton=sum(k) / max(sum(n), 1), krylov_max=max(k))


def wall_history(d, point="wallMid"):
    o = {}
    for l in open(d / f"postProcessing/0/solidPointDisplacement_{point}.dat"):
        q = re.sub("[()]", " ", l).split()
        try: o[round(float(q[0]), 9)] = float(q[2])
        except (ValueError, IndexError): pass
    return o


def result(d):
    return json.loads((d / "wp3_result.json").read_text())


# ---------------------------------------------------------------- ring map
rows = []
for lv in ("weak", "moderate", "strong", "extended"):
    for n in (12, 25, 50, 100, 200):
        for c, cond, root in (("qm", "normal momentum", RUNS), ("aitken", "full", RUNS / "full-cond/ringmap"),
                              ("iqn", "full", RUNS / "full-cond/ringmap"), ("rn", "Robin", RUNS),
                              ("aitken", "zero gradient", RUNS), ("iqn", "zero gradient", RUNS)):
            d = root / f"f8-ringmap-{c}-{lv}-n{n}"; r = result(d)
            q = dict(level=lv, steps_per_period=n, coupling=c, pressure_condition=cond, status=r["status"],
                     t_reached=r["t_reached"], iterations_mean=r["iters_mean"], iterations_max=r["iters_max"],
                     frequency_error=r.get("omega_error"), loss_per_period=r.get("loss_per_period"))
            if c == "qm":
                q.update(newton_krylov(d))
            g = [result(p) for _, p in differing([("campaign", d), ("+1e-11", RUNS / "repeats-rn/r+" / d.name), ("-1e-11", RUNS / "repeats-rn/r-" / d.name)])] if c == "rn" else [r]
            q.update(launches=len(g), completed=sum(x["status"] == "pass" for x in g))
            assert len({(x["status"], x["t_reached"], x["iters_mean"]) for x in g}) == 1, d.name
            rows.append(q)
write("ring_map.csv", rows)

# ---------------------------------------------------------------- ring studies
ring = driver("ringAddedMass", "ring_added_mass_verification")
REF = json.loads(ring.REFERENCE_FILE.read_text())["exact"]


def ring_run(root, name, **spec):
    ring.WORK_ROOT = root
    om = REF["dry"]["omega"] if spec["kind"] == "dry" else REF["levels"][spec["level"]]["omega"]
    s = dict(solid="standard", periods=4, omega_exact=om, period=2 * math.pi / om, name=name, **spec)
    r = ring.analyse(s); r["completed"] = ring.solver_completed(root / name)
    return r


R0, RF = RUNS / "ring", RUNS / "full-cond/ring"
rows = []; dry = {}


def add(study, root, name, cond, transfer="", solid="", **spec):
    r = ring_run(root, name, **spec); d = root / name
    q = dict(study=study, kind=spec["kind"], level=spec["level"], factor=spec["factor"], steps_per_period=spec["steps"],
             coupling=spec["coupling"], pressure_condition=cond, solid_interface=solid, transfer=transfer,
             completed=r["completed"], omega=r["omega"], loss_per_period=r["loss_per_period"],
             iterations_mean=r.get("mean_iterations"), iterations_max=r.get("max_iterations"))
    key = (spec["factor"], spec["steps"], solid if solid != "conformal" else "")
    if spec["kind"] == "dry":
        dry[key] = r
    else:
        D = dry[key]
        q.update(frequency_error=r["error"], ratio_error=r["omega"] / D["omega"] / REF["levels"][spec["level"]]["ratio"] - 1,
                 loss_minus_dry=r["loss_per_period"] - D["loss_per_period"])
        if spec["coupling"] == "monolithic":
            q.update(newton_krylov(d))
        im = [float(x) for x in re.findall(r"rel_imbalance=([0-9.eE+-]+)", (d / "log.solids4Foam").read_text(errors="replace"))]
        if im:
            q.update(force_imbalance_max=max(im), force_imbalance_median=st.median(im))
    rows.append(q)


for f, n in ((2, 25), (2, 50), (2, 100), (1, 100), (4, 100)):
    add("dry", R0, f"f8-dry_standard_m{f}_n{n}_p4", "", kind="dry", level="", coupling="", factor=f, steps=n)
nc = {}
for d in sorted(R0.glob("f8-dry_standard_m*_n100_p4*")):
    s = json.loads((d / "f8_case.txt").read_text().splitlines()[0])
    if s.get("solidCells"):
        nc[s["factor"], s["solidCells"]] = "coarser" if s["solidCells"] < 48 * s["factor"] else "finer"
        add("dry", R0, d.name, "", solid=nc[s["factor"], s["solidCells"]], kind="dry", level="", coupling="",
            factor=s["factor"], steps=100, solidCells=s["solidCells"])
for lv in ("weak", "moderate", "strong"):
    for f, n in ((1, 100), (2, 25), (2, 50), (2, 100), (4, 100)):
        for c, cond, root in (("monolithic", "normal momentum", R0), ("iqnils", "full", RF), ("iqnils", "zero gradient", R0)):
            add("accuracy", root, f"f8-wet_{lv}_{c}_standard_m{f}_n{n}_p4", cond, kind="wet", level=lv, coupling=c,
                factor=f, steps=n)
for n in (25, 50, 100):
    add("accuracy", R0, f"f8-wet_strong_robin_standard_m2_n{n}_p4", "Robin", kind="wet", level="strong",
        coupling="robin", factor=2, steps=n)
for lv in ("moderate", "strong"):
    for f in (1, 2, 4):
        add("zero-gradient QM", R0, f"f8-wet_{lv}_monolithic_standard_m{f}_n100_p4_pzg", "zero gradient", kind="wet",
            level=lv, coupling="monolithic", factor=f, steps=100)
for d in sorted(R0.glob("f8-wet_*_monolithic_*")):
    s = json.loads((d / "f8_case.txt").read_text().splitlines()[0])
    k = dict(kind="wet", level=s["level"], coupling="monolithic", factor=s["factor"], steps=s["steps"])
    if d.name.endswith("_diag"):
        add("non-conformal", R0, d.name, "normal momentum", "direct map", "conformal", **k)
    elif d.name.endswith(("_cons", "_interp")):
        add("non-conformal", R0, d.name, "normal momentum", d.name.split("_")[-1], nc[s["factor"], s["solidCells"]],
            solidCells=s["solidCells"], **k)
    elif d.name.endswith(("_tight", "_defR")):
        add("Newton tolerance", R0, d.name, "normal momentum", "tight" if d.name.endswith("tight") else "default", **k)
write("ring_studies.csv", rows)
rows = []
for lv in ("weak", "moderate", "strong"):
    for f, n in ((1, 100), (2, 25), (2, 50), (2, 100), (4, 100)):
        name = f"f8-wet_{lv}_iqnils_standard_m{f}_n{n}_p4"
        for launch, d in differing([("campaign", RF / name), ("+1e-11", RUNS / "repeats-rn/ring+" / name), ("-1e-11", RUNS / "repeats-rn/ring-" / name)]):
            r = ring_run(d.parent, name, kind="wet", level=lv, coupling="iqnils", factor=f, steps=n)
            rows.append(dict(level=lv, factor=f, steps_per_period=n, coupling="iqnils", pressure_condition="full", launch=launch, completed=r["completed"],
                             iterations_mean=r["mean_iterations"], iterations_max=r["max_iterations"], loss_per_period=r["loss_per_period"],
                             ratio_error=r["omega"] / dry[f, n, ""]["omega"] / REF["levels"][lv]["ratio"] - 1))
write("ring_launches.csv", rows)

# ---------------------------------------------------------------- collapsible channel: launches and classes
WRONG = 0.2  # largest accepted deviation from the quasi-monolithic history, relative to its largest displacement


# oomph-lib references: first trough of the wall midpoint, found as in the runs (parabola through the lowest point)
coll = driver("collapsibleChannel", "collapsible_channel_verification")
REFDIR = TUT / "collapsibleChannel/verification/reference"


def reference(name):
    f = REFDIR / f"collapsibleChannel_oomph_{name}.csv"
    h = [(float(r["time"]), float(r["wallMid"])) for r in csv.DictReader(l for l in open(f) if not l.startswith("#"))]
    t, v = coll.trough(h, (0.2, 0.8))
    return dict(reference=name, file=str(f.relative_to(S4F)), trough_time=t, trough=v), h


REFS, HIST = {}, {}
for k, name in ((None, "reference"), (0.0, "massless_reference"), (0.025, "dt40"), (0.0125, "dt80"), (0.00625, "dt160"), (0.003125, "dt320")):
    REFS[k], HIST[k] = reference(name)
a, b = dict(HIST[None]), dict(HIST[0.0])
REFS[0.0]["largest_shift_from_reference_to_1p5s"] = max(abs(a[t] - b[t]) for t in a if t in b and t <= 1.5) / max(map(abs, a.values()))
write("collapsible_reference.csv", REFS.values())


def errors(r, dt, rho):
    """error of the first trough against the converged reference of this density ratio and against oomph-lib at the same step"""
    v = r.get("trough_value")
    if not v or rho not in (0, 1): return {}
    out = dict(trough_error=v / REFS[None if rho else 0.0]["trough"] - 1)
    if rho: out.update(trough_error_same_dt=v / REFS[dt]["trough"] - 1)
    return out


def launches(i):
    yield from differing((("campaign", RUNS / i), ("+1e-11", RUNS / "repeats-v2/bceb-r3" / i), ("-1e-11", RUNS / "repeats-v2/bceb-r4" / i),
                    ("environment 64", RUNS / "repeats/r2" / i), ("environment 200", RUNS / "repeats/r3" / i),
                    ("rerun", RERUNS / "repro-ho-bceb" / i), ("rerun", RERUNS / "repro2-bceb" / i), ("rerun", RERUNS / "repro3-bceb" / i),
                    ("+1e-11", RUNS / "repeats-rn/r+" / i), ("-1e-11", RUNS / "repeats-rn/r-" / i)))


COND = {"qm": "normal momentum", "rn": "Robin", "aitken": "full", "iqn": "full", "iqn-acc": "acceleration only"}
L, M = [], []
for d in sorted(RUNS.glob("f8-coll-*")) + sorted(RUNS.glob("f8-ho-coll-*")):
    m = re.fullmatch(r"f8-(ho-)?coll-(qm|rn|aitken|iqn)-(?:dt([0-9.]+)-rho([0-9.]+)|(\d+x\d+)-o(\d))(-acc)?", d.name)
    if not m or not d.is_dir() or (m.group(2) == "rn" and m.group(7)):
        continue
    ho, c, dt, rho, mesh, order, acc = m.groups()
    key = dict(study="order study" if ho else "map", coupling=c, pressure_condition=COND[c + (acc or "")],
               dt=float(dt or 0.00625), density_ratio=float(rho or 1), wall_mesh=mesh or "640x8", solid_order=int(order or 1))
    ref = wall_history(RUNS / re.sub("aitken|iqn|rn", "qm", d.name).replace("-acc", "")); peak = max(map(abs, ref.values()))
    g = []
    for name, p in launches(d.name):
        r = result(p); q = dict(key, launch=name, status=r["status"], t_reached=r["t_reached"], iterations_mean=r["iters_mean"],
                                iterations_max=r["iters_max"], trough=r.get("trough_value"),
                                **errors(r, key["dt"], key["density_ratio"]))
        if c == "qm":
            q.update(newton_krylov(p))
        elif r["status"] == "pass":
            h = wall_history(p); q["deviation_from_qm"] = max(abs(h[t] - ref[t]) for t in h if t in ref) / peak
            if q["deviation_from_qm"] > WRONG: q["status"] = "wrong solution"
        g.append(q)
    L += g
    ok = [q for q in g if q["status"] == "pass"]
    k = dict(key, launches=len(g), completed=len(ok),
             outcome="single launch: " + ("pass" if ok else "fail") if len(g) == 1 else "robust pass" if len(ok) == len(g) else "marginal" if ok else "robust fail")
    for a in ("iterations_mean", "trough", "trough_error", "trough_error_same_dt", "newton_mean", "newton_max", "krylov_per_newton", "krylov_total"):
        v = [q[a] for q in ok if q.get(a) is not None]
        if v: k[a + "_min"], k[a + "_max"] = min(v), max(v)
    f = [q for q in g if q["status"] != "pass"]
    k["failures"] = "; ".join(f"{q['status']} at t = {q['t_reached']:g}" for q in f)
    M.append(k)
write("collapsible_launches.csv", L); write("collapsible_cells.csv", M)

rows = []
for d in [RUNS / "f8-b2-coll-L4-320x8-dt0.00625-rho1"] + sorted(p for p in RUNS.glob("f8-nopred-*") if p.is_dir()):
    r = result(d); rows.append(dict(run=d.name[3:], status=r["status"], t_reached=r["t_reached"], trough=r.get("trough_value"),
                                    **errors(r, float(re.search(r"dt([0-9.]+)", d.name).group(1)), float(re.search(r"rho([0-9.]+)", d.name).group(1))), **newton_krylov(d)))
write("collapsible_checks.csv", rows)

# ---------------------------------------------------------------- interface flux
def value(k, s): return float(re.search(k + r"=([-0-9.eE+]+)", s).group(1))


rows = []
for d in sorted(RUNS.glob("f8-coll-qm-dt*-rho1")) + sorted(RUNS.glob("f8-ringmap-qm-strong-n*")):
    if not d.is_dir(): continue
    s = []
    for l in open(d / "log.solids4Foam", errors="replace"):
        if re.match(r"^Time = [0-9.eE+-]+\s*$", l): s.append(None)
        elif s and l.startswith("Interface pressure flux defect"):
            s[-1] = [value(k, l) for k in ("rel_g", "accumulated_leakage", "sum_abs_Phi_g")]
    s = [x for x in s if x]; dt = json.loads((d / "wp3_case.json").read_text())["deltaT"]; swept = sum(x[2] for x in s) * dt
    rows.append(dict(run=d.name[3:], dt=dt, steps=len(s), relative_mismatch_median=st.median(x[0] for x in s[max(3, len(s) // 10):]),
                     leakage_end_over_swept=s[-1][1] / swept, leakage_max_over_swept=max(abs(x[1]) for x in s) / swept))
write("interface_flux.csv", rows)

# ---------------------------------------------------------------- pulsatile tube
wom = driver("womersleyTube", "womersley_tube_verification"); wref = json.loads(wom.REFERENCE_FILE.read_text())
wom.WORK_ROOT = RUNS / "wom"
# reference of the series with all amplitudes multiplied by 0.1 (same exact solution, scaled)
wref01 = json.loads((Path(__file__).parent / "womersley_reference_amplitude_0p1.json").read_text())
rows, prof = [], []
for d in sorted(wom.WORK_ROOT.glob("f8-wom-*")):
    a, c, f, n, tail = re.fullmatch(r"f8-wom-(\w+)-(qm|iqn|rn)-m(\d)-n(\d+)(-\w+)?", d.name).groups()
    if tail == "-f7": continue
    ref = wref01 if a == "wom01" else wref
    r = wom.analyse(dict(coupling={"qm": "monolithic", "iqn": "iqnils", "rn": "robin"}[c], factor=int(f), steps=int(n), name=d.name), ref)
    q = dict(series={"std": "full amplitude", "wom01": "amplitude 0.1", "stiff": "stiff wall"}[a], coupling=c, factor=int(f), steps_per_period=int(n),
             pressure_condition={"qm": "normal momentum", "iqn": "full", "rn": "Robin"}[c] if tail != "-acc" else "acceleration only")
    rows.append(dict(q, **{k: r[k] for k in ("profile", "flow_amp", "flow_phase", "wallMid_amp", "wallMid_phase", "speed", "attenuation", "pressure")},
                     iterations_mean=r["mean_iterations"], iterations_max=r["max_iterations"], **(newton_krylov(d) if c == "qm" else {})))
    if tail != "-acc":
        m = wom.mesh_divisions(int(f), ref); e = wom.Exact(ref); x = 0.5 * e.L * (1 + 1 / m["axial"]); N = m["fluidRadial"]
        rad = [math.cos(math.radians(0.5)) * 2 / 3 * ((j + 1)**3 - j**3) / N / ((j + 1)**2 - j**2) for j in range(N)]
        ue = [e.velocity(z * e.R, x) for z in rad]; s = max(map(abs, ue))
        for j, (z, u, v) in enumerate(zip(rad, r["_profile"], ue)):
            prof.append(dict(q, cell=j, r_over_R=z, u_re=u.real, u_im=u.imag, exact_re=v.real / s, exact_im=v.imag / s))
write("womersley.csv", rows); write("womersley_profiles.csv", prof)

# ---------------------------------------------------------------- half-cylinder
blob = driver("blobInTreacle", "blob_in_treacle_verification")
rows = []; prev = {}
for study in ("blobT", "blobM"):
    for c, tag, cond in (("qm", "qm", "normal momentum"), ("iqn", "iqn-mwp", "full"), ("iqn", "iqn", "zero gradient")):
        cases = [f"dt{x}" for x in ("0.25", "0.125", "0.0625", "0.03125", "0.015625")] if study == "blobT" else ["f1", "f2", "f4"]
        for tol in ([""] if study == "blobM" or c == "qm" else ["", "-tol1e-7", "-tol1e-8"]):
            last = None
            for x in cases:
                name = f"f8-{study}-{tag}-{x}" + ("-f9" if study == "blobT" and c == "qm" else tol)
                roots = [("campaign", "per block", RUNS / "blob")] if c == "qm" else [
                    ("campaign", "smaller measure", RUNS / "blob-default/r1"), ("+1e-11", "smaller measure", RUNS / "blob-default/pert/r3"),
                    ("campaign", "strict", RUNS / "blob")]
                for launch, test, root in roots:
                    d = root / name
                    if not d.exists(): continue
                    log = (d / "log.solids4Foam").read_text(errors="replace"); h = blob.displacement_history(d); end = 1.0 if study == "blobT" else 3.0
                    done = abs(h[-1][0] - end) < 1e-9 and re.search("^End", log, re.M) is not None
                    q = dict(study="time" if study == "blobT" else "mesh", coupling=c, pressure_condition=cond, tolerance={"": "1e-6", "-tol1e-7": "1e-7", "-tol1e-8": "1e-8"}[tol] if c == "iqn" else "1e-8" if study == "blobT" else "1e-6",
                             case=x, test=test, launch=launch, completed=done, t_reached=h[-1][0], ux_A=h[-1][1], uy_A=h[-1][2])
                    if study == "blobM" and done: q["spread_last_0p5s"] = blob.steady_spread(h, 0.5)
                    if c == "qm": q.update(newton_krylov(d))
                    else:
                        its = {}
                        for l in open(d / "postProcessing/fsiResiduals.dat"):
                            w = l.split()
                            try: its[float(w[0])] = int(w[1])
                            except (ValueError, IndexError): pass
                        v = list(its.values())
                        q.update(iterations_mean=st.fmean(v), iterations_max=max(v), iterations_total=sum(v), steps=len(v),
                                 steps_passing_one_measure=log.count("passed by residual1 only") + log.count("passed by residual2 only"))
                    if study == "blobT" and launch == "campaign" and test != "strict" and done:
                        pts = [w[2:] for w in blob.interface_vertices(d, end)]
                        if last: q.update(ux_change=abs(h[-1][1] - last[0]), interface_change=math.sqrt(sum((a - b)**2 for p, o in zip(pts, last[1]) for a, b in zip(p, o))))
                        last = (h[-1][1], pts)
                    rows.append(q)
write("half_cylinder.csv", rows)

# ---------------------------------------------------------------- cavity
cav = driver("cavityFlexibleBottom", "cavity_flexible_bottom_verification")
rows = []
for c, cond, root, tag in (("qm", "normal momentum", RUNS / "cav", "qm"), ("qm, skewness-corrected flux", "normal momentum", RUNS / "cav", "qmskew"),
                           ("aitken", "full", RUNS / "full-cond/cav", "aitken"), ("aitken", "zero gradient", RUNS / "cav", "aitken")):
    for lv in (1, 2, 3, 4):
        d = root / f"f8-cav-{tag}-L{lv}"
        if not d.exists(): continue
        h, f = cav.read_displacement_history(d), cav.read_force_history(d); log = (d / "log.solids4Foam").read_text(errors="replace")
        done = re.search("^End", log, re.M) is not None
        q = dict(coupling=c, pressure_condition=cond, level=lv, completed=done, t_reached=max(float(x) for x in re.findall(r"^Time = ([0-9.eE+-]+)", log, re.M)))
        if done:
            u = h[-1][1]; q.update(uy_A=u, Fy=f[-1][1], t_steady=max([t for t, v in h if abs(v - u) > 1e-4 * abs(u)], default=h[0][0]))
        if tag == "aitken":
            s = {t: int(i) for t, i in re.findall(r"^Time = ([0-9.eE+-]+), iteration: (\d+)", log, re.M)}
            q.update(iterations_mean=st.fmean(s.values()), iterations_max=max(s.values()))
        else: q.update(newton_krylov(d))
        rows.append(q)
write("cavity.csv", rows)
