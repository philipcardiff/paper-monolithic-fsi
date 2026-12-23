#!/usr/bin/env python3
"""Krylov iterations of the quasi-monolithic Newton solves against the added-mass ratio.

Parses solids4Foam logs (PETSc -snes_monitor / -ksp_converged_reason output) of the
quasi-monolithic runs of the two robustness maps of the solver paper:

  ring added-mass map (paper Section 5.1): xenosim ~/OpenFOAM/philipc-v2512-qm618/runs/wp3/
      wp3-ram-qm-<level>-n<N>-r618 (logs copied to logs/ring/)
  collapsible-channel map (paper Section 5.2): claude-runs/prerun671/runs/p671-coll-qm-dt<dt>-rho<r>

Only the coupled solve ("Solving the monolithic momentum-continuity system for Up") is
counted; the mesh-motion pseudo-solid SNES solves ("momentum equation for D") are excluded.
A Krylov count is read from each "Linear solve converged/diverged due to ... iterations N"
line inside a coupled solve; Newton counts from "Nonlinear solve ... iterations n".
Nothing is inferred from Newton counts.

Usage: extract_krylov.py [OUTDIR]   (writes krylov_added_mass_runs.csv)
"""
import csv, gzip, re, statistics as st, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
RING = HERE / "logs" / "ring"
COLL = Path("/Volumes/OpenFOAM/philipc-v2512/claude-runs/prerun671/runs")

RING_RHO_F = {"weak": 14.0, "moderate": 140.0, "strong": 1400.0, "extended": 14000.0}
RING_RHO_S = 1000.0
RING_MSTAR = {"weak": 0.1008, "moderate": 1.008, "strong": 10.08, "extended": 100.8}

re_time = re.compile(r"^Time = ([0-9.eE+-]+)\s*$")
re_lin = re.compile(r"Linear solve (converged|did not converge|diverged) due to (\S+) iterations (\d+)")
re_nl = re.compile(r"Nonlinear solve (converged|did not converge|diverged) due to (\S+) iterations (\d+)")
re_exec = re.compile(r"^ExecutionTime = ([0-9.]+) s")


def parse(log):
    steps = []          # per step: dict(newton, krylov list)
    cur = None
    in_up = False
    exec_s = None
    lin_fail = 0
    for line in (gzip.open(log, "rt", errors="replace") if str(log).endswith(".gz") else open(log, errors="replace")):
        m = re_time.match(line)
        if m:
            cur = {"t": float(m.group(1)), "newton": None, "ksp": []}
            steps.append(cur)
            in_up = False
            continue
        if "Solving the monolithic momentum-continuity system for Up" in line:
            in_up = True
            continue
        if line.lstrip().startswith("Solving ") and "for Up" not in line:
            in_up = False
            continue
        if in_up and cur is not None:
            m = re_lin.search(line)
            if m:
                cur["ksp"].append(int(m.group(3)))
                if m.group(1) != "converged":
                    lin_fail += 1
                continue
            m = re_nl.search(line)
            if m:
                cur["newton"] = int(m.group(3))
                in_up = False
        m = re_exec.match(line)
        if m:
            exec_s = float(m.group(1))
    steps = [s for s in steps if s["newton"] is not None]
    return steps, exec_s, lin_fail


def summarise(steps):
    ksp = [k for s in steps for k in s["ksp"]]
    per_step = [sum(s["ksp"]) for s in steps]
    newton = [s["newton"] for s in steps]
    return {
        "n_steps": len(steps),
        "newton_per_step_mean": st.fmean(newton) if newton else float("nan"),
        "newton_per_step_max": max(newton) if newton else "",
        "n_linear_solves": len(ksp),
        "ksp_per_newton_mean": st.fmean(ksp) if ksp else float("nan"),
        "ksp_per_newton_median": st.median(ksp) if ksp else float("nan"),
        "ksp_per_newton_max": max(ksp) if ksp else "",
        "ksp_per_step_mean": st.fmean(per_step) if per_step else float("nan"),
        "ksp_per_step_max": max(per_step) if per_step else "",
        # first vs later Newton iterations, to separate the predictor-corrected first solve
        "ksp_first_newton_mean": st.fmean([s["ksp"][0] for s in steps if s["ksp"]]) if steps else float("nan"),
        "ksp_later_newton_mean": st.fmean([k for s in steps for k in s["ksp"][1:]]) if any(len(s["ksp"]) > 1 for s in steps) else float("nan"),
    }


rows = []
for d in sorted(RING.glob("wp3-ram-qm-*-r618")):
    m = re.match(r"wp3-ram-qm-(\w+)-n(\d+)-r618", d.name)
    level, n = m.group(1), int(m.group(2))
    steps, ex, lf = parse(d / "log.solids4Foam")
    r = {"case": "ring", "run": d.name, "level": level, "steps_per_period": n, "dt": "",
         "rho_s": RING_RHO_S, "rho_f": RING_RHO_F[level], "rho_ratio": RING_RHO_S / RING_RHO_F[level],
         "m_star": RING_MSTAR[level], "exec_s": ex, "linear_failures": lf}
    r.update(summarise(steps))
    rows.append(r)

for d in sorted(COLL.glob("p671-coll-qm-dt*-rho*")):
    m = re.fullmatch(r"p671-coll-qm-dt([0-9.]+)-rho([0-9.]+)", d.name)
    if not m or not (d / "log.solids4Foam").exists():
        continue
    dt, rho = float(m.group(1)), float(m.group(2))
    steps, ex, lf = parse(d / "log.solids4Foam")
    r = {"case": "collapsible", "run": d.name, "level": "", "steps_per_period": "", "dt": dt,
         "rho_s": rho, "rho_f": 1.0, "rho_ratio": rho, "m_star": "", "exec_s": ex, "linear_failures": lf}
    r.update(summarise(steps))
    rows.append(r)

# Fill-in runs: bceb6df05 reruns (23 Dec 2026, Xenosim, serial; PR #134) of the 6 Dec Mac fill-in (6799cb75a, whose rows are
# kept in krylov_added_mass_runs_fillin_6799cb75a.csv); logs gzipped in ../fillin_bceb6df05/runs/<id>/
FILL = HERE.parent / "fillin_bceb6df05" / "runs"
import json
for d in sorted(FILL.glob("*")):
    lg = d / "log.solids4Foam.gz"
    if not d.is_dir() or not lg.exists():
        continue
    meta = json.loads((d / "wp3_case.json").read_text()) if (d / "wp3_case.json").exists() else {}
    steps, ex, lf = parse(lg)
    m = re.fullmatch(r"ring-(fixeddt0\.1|n25)-(\w+)", d.name)
    if m:
        level = m.group(2)
        r = {"case": "ring", "run": d.name, "level": level,
             "steps_per_period": round(2 * 3.141592653589793 / meta["omega_exact"] / meta["deltaT"], 2),
             "dt": meta["deltaT"], "rho_s": RING_RHO_S, "rho_f": RING_RHO_F[level],
             "rho_ratio": RING_RHO_S / RING_RHO_F[level], "m_star": RING_MSTAR[level],
             "exec_s": ex, "linear_failures": lf}
    else:
        m = re.fullmatch(r"coll-L1-(fd|compact)-rho([0-9.]+)", d.name)
        if not m:
            continue
        rho = float(m.group(2))
        r = {"case": "collapsible-L1-" + m.group(1), "run": d.name, "level": "", "steps_per_period": "",
             "dt": meta.get("deltaT", 0.00625), "rho_s": rho, "rho_f": 1.0, "rho_ratio": rho, "m_star": "",
             "exec_s": ex, "linear_failures": lf}
    r.update(summarise(steps))
    r["series"] = "fillin-bceb6df05-xenosim"
    rows.append(r)
for r in rows:
    r.setdefault("series", "ring-map-4ae081609-xenosim" if r["case"] == "ring" else "coll-map-9e6d1bfb2-mac")
cols = list(dict.fromkeys(k for r in rows for k in r))

OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "krylov_added_mass_runs.csv", "w", newline="") as f:
    f.write("# Krylov iterations per Newton iteration of the quasi-monolithic coupled solve (Up), from solids4Foam logs.\n")
    f.write("# ring: wp3-ram-qm-*-r618 (xenosim qm618 build 4ae081609 + #617, factor-2 mesh, 2 periods, serial, shared node);\n")
    f.write("# collapsible: prerun671 p671-coll-qm-* (9e6d1bfb2, fluid level 2, 640x8 wall via AMI, t <= 0.75 s, initial Poiseuille flow, serial).\n")
    f.write("# fill-in (series fillin-bceb6df05-xenosim): solids4foam bceb6df05 (paper build, per-block Newton test), Xenosim, serial, 1 core per run; set-up of the 6 Dec fill-in (wp3_setup.py, 6799cb75a tutorials) with solidJacobian explicit and momentumBalanceWallPressure yes (fillin_bceb6df05/README.md); ring factor-2 at fixed dt 0.1 s and at 25 steps/period; collapsible level 1, 80x8 wall, dt 0.00625 s, t <= 0.3 s, initial Poiseuille flow, compact and coloured FD solid blocks. Earlier 6799cb75a fill-in rows: krylov_added_mass_runs_fillin_6799cb75a.csv.\n")
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})
print(f"{len(rows)} runs -> {OUT / 'krylov_added_mass_runs.csv'}")
