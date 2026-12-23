#!/usr/bin/env python3
"""Extract the compact intermediate data of the solid-block study from the archived run directories.

This is the only script that reads raw solver output (log.solids4Foam, postProcessing monitors, PROVENANCE.txt,
log.blockMesh.*); the run archive is not part of this repository (it is kept by the author, about 20 GB).
`summarise.py` recomputes every quoted number from the files written here.

Usage:  extract_from_runs.py RUNS_ROOT [OUTDIR]      (OUTDIR defaults to paper-data/solid_block)

Files written (OUTDIR):
  runs.csv          one row per run: case, meshes, time step, window, solver commit, settings, PETSc option
                    overrides, scale factors, and the per-run summary (steps, Newton/step, Krylov/Newton, time)
  steps.csv.gz      one row per time step: Newton iterations of the coupled (UpU) SNES, Krylov iterations of each
                    Newton iteration, SNES reason, Krylov cap hits, OpenFOAM ExecutionTime after the step
  block_norms.csv   residual-scaling runs: per Newton iteration, the scaled norm of the coupled residual and of
                    its fluid and solid parts (diagnostic -s4f_block_norms, solver commit 1912265c)
  histories.csv.gz  solid point-displacement monitors, values copied verbatim from the .dat files (as written by
                    the solver, 8 significant digits), for the runs whose histories are compared in the text
  fd_jacobian.csv   coloured finite-difference solid block: colours, non-zeros, directional check, builds, per run
"""
import csv, glob, gzip, re, sys
from pathlib import Path

RUNS = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[1]

# Registry: run id (path relative to the run archive) -> study, case family, description.
# Physical settings of each family are documented in README.md; per-run overrides come from PROVENANCE.txt.
REG = [
    # residual scaling and accuracy, collapsible channel, fluid level 1, 80x8 wall, dt 0.00625 s, t <= 0.3 s
    ("E0_collapsible/L1_tightref", "scaling", "coll_L1", "tight reference: Newton rtol 1e-11, stol 1e-14, Krylov 1e-8, right PC, true-residual Krylov test"),
    ("E0_collapsible/L1_80x8_dt00625_base", "scaling", "coll_L1", "paper settings, compact block (production build)"),
    ("E14_scaling/orig_paper_left_bn", "scaling", "coll_L1", "paper settings, compact block, residual block norms printed (-s4f_petsc_report_block_residuals)"),
    ("E14_scaling/bal_paper_left", "scaling", "coll_L1", "fluid and solid scale factors 1 (= rho_F, forces), compact block"),
    ("E14_scaling/bal_fd_left", "scaling", "coll_L1", "fluid and solid scale factors 1 (= rho_F, forces), FD block built at steps 1-2 (deltaTChange)"),
    ("E16_head/T6_fB", "scaling", "coll_L1", "systemScaling forceBalanced (committed option), compact block"),
    ("E16_head/L1_fd", "scaling", "coll_L1", "paper settings, FD block (committed code, rebuilt at steps 1-2)"),
    # reuse of the FD block, same configuration
    ("E12_reuse/L1_fd_lag1000000", "reuse", "coll_L1", "FD block built at steps 1-2 only (solidJacobianRebuild deltaTChange; prototype: computed once)"),
    # (the prototype lags 8 and 64 have no committed equivalent and were not rerun on the paper build)
    ("E0_collapsible/L1_fdss_left", "reuse", "coll_L1", "FD block recomputed at every Jacobian build (solidJacobianRebuild always; prototype lag 1)"),
    # exact factorisation of the fluid block
    ("E0_collapsible/L1_80x8_dt00625_V2_fluidLU", "fluid_lu", "coll_L1", "fluid block exact LU (MUMPS), left PC (paper test); cancelled at t = 0.056 s"),
    ("E0_collapsible/L1r_V0_base", "fluid_lu", "coll_L1", "paper field split, right PC, unpreconditioned (true-residual) Krylov test"),
    ("E0_collapsible/L1r_V2_fluidLU", "fluid_lu", "coll_L1", "fluid block exact LU (MUMPS), right PC, unpreconditioned Krylov test"),
    # other densities and time steps
    ("E6_regimes/rho0_dt00625_base", "regimes", "coll_L1", "rho_s/rho_f = 0, compact block"),
    ("E6_regimes/rho0_dt00625_fdss", "regimes", "coll_L1", "rho_s/rho_f = 0, FD block rebuilt at every Jacobian build (always; prototype lag 1)"),
    ("E6_regimes/rho10_dt00625_base", "regimes", "coll_L1", "rho_s/rho_f = 10, compact block"),
    ("E6_regimes/rho10_dt00625_fdss", "regimes", "coll_L1", "rho_s/rho_f = 10, FD block rebuilt at every Jacobian build (always; prototype lag 1)"),
    ("E6_regimes/rho1_dt003125_base", "regimes", "coll_L1", "dt = 0.003125 s, compact block"),
    ("E6_regimes/rho1_dt003125_fdss", "regimes", "coll_L1", "dt = 0.003125 s, FD block rebuilt at every Jacobian build (always; prototype lag 1)"),
    ("E16_head/reg_rho0_fd", "regimes", "coll_L1", "rho_s/rho_f = 0, FD block (committed code)"),
    ("E16_head/reg_rho10_fd", "regimes", "coll_L1", "rho_s/rho_f = 10, FD block (committed code)"),
    ("E16_head/reg_rho1_dt003125_fd", "regimes", "coll_L1", "dt = 0.003125 s, FD block (committed code)"),
    # configuration of the robustness map over 0.75 s
    ("E7_reproduction/L2_base_t0p75", "map075", "coll_L2", "paper settings, compact block"),
    ("E16_head/L2_fd_adaptive_t0p75", "map075", "coll_L2", "FD block, adaptive rebuild (committed default)"),
    ("E16_head/L2_fd_t0p75", "map075", "coll_L2", "FD block built at steps 1 and 2 only (frozen afterwards)"),
    ("E7_reproduction/L2_fdss_t0p75", "map075", "coll_L2", "FD block rebuilt at every Jacobian build (always; prototype lag 1)"),
    # other cases
    ("E10_fsi3/screen_base", "fsi3", "fsi3", "compact block"),
    ("E16_head/fsi3_fd", "fsi3", "fsi3", "FD block (committed code)"),
    ("E11_hessenthaler/swing_paper", "hessenthaler", "hess", "compact block"),
    ("E11_hessenthaler/swing_fd", "hessenthaler", "hess", "FD block built at steps 1 and 2 only (run alongside swing_paper)"),
    ("E11_hessenthaler/swing_fd_adaptive", "hessenthaler", "hess", "FD block, adaptive rebuild (separate run)"),
    ("E16_head/tube_off", "tube", "tube_L1", "compact block, solid BoomerAMG"),
    ("E16_head/tube_fd", "tube", "tube_L1", "FD block, solid BoomerAMG"),
    ("E16_head/tube_auto", "tube", "tube_L1", "automatic selection"),
]
HIST = {  # runs whose monitor histories are compared in the text
    "E0_collapsible/L1_tightref", "E0_collapsible/L1_80x8_dt00625_base", "E14_scaling/orig_paper_left_bn",
    "E14_scaling/bal_paper_left", "E14_scaling/bal_fd_left", "E16_head/T6_fB", "E16_head/L1_fd",
    "E12_reuse/L1_fd_lag1000000", "E0_collapsible/L1_fdss_left",
    "E7_reproduction/L2_base_t0p75", "E16_head/L2_fd_adaptive_t0p75", "E16_head/L2_fd_t0p75",
    "E11_hessenthaler/swing_paper", "E11_hessenthaler/swing_fd", "E11_hessenthaler/swing_fd_adaptive",
}
BLOCKS = ["E14_scaling/orig_paper_left_bn", "E14_scaling/bal_paper_left", "E14_scaling/bal_fd_left"]


def parse_steps(log):
    """Per-step Newton/Krylov counts of the coupled SNES (as scripts/parse_qm_log.py of the author's workspace)."""
    steps, cur, coupled = [], None, False
    for line in open(log, errors="replace"):
        m = re.match(r"^Time = ([0-9.eE+-]+)", line)
        if m:
            cur = {"t": m.group(1), "newton": None, "ksp": [], "reason": "", "cap": 0, "exec": ""}
            steps.append(cur); coupled = False; continue
        if cur is None:
            continue
        if "Solving the momentum equation for D" in line:
            coupled = False
        if "Solving the monolithic momentum-continuity system" in line:
            coupled = True
        m = re.search(r"Linear solve (converged|did not converge) due to \S+ iterations (\d+)", line)
        if m and coupled:
            cur["ksp"].append(int(m.group(2))); cur["cap"] += m.group(1) != "converged"
        m = re.search(r"Nonlinear solve (?:converged|did not converge) due to (\S+) iterations (\d+)", line)
        if m and coupled:
            cur["reason"], cur["newton"], coupled = m.group(1), int(m.group(2)), False
        if line.startswith("ExecutionTime"):
            cur["exec"] = line.split()[2]
    return [s for s in steps if s["newton"] is not None]


def provenance(run):
    p = RUNS / run / "PROVENANCE.txt"
    txt = p.read_text(errors="replace") if p.exists() else ""
    commit = re.search(r"s4f_commit: (\w+)", txt)
    setup = re.search(r"setup: (.*)", txt)
    cpus = re.search(r"(?:cpus|ntasks): (\d+)", txt)
    if not cpus:  # serial OpenFOAM logs print no nProcs line
        cpus = re.search(r"^nProcs\s*:\s*(\d+)", (RUNS / run / "log.solids4Foam").read_text(errors="replace"), re.M) or "1"
    s = setup.group(1) if setup else ""
    ed = RUNS / run / "REPLAY_EDITS.txt"
    if ed.exists():  # replay on the paper build: list the changed lines instead of the original set-up string
        dl = [l for l in ed.read_text().splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")]
        s = "; ".join(f"{k}: " + " ".join(l[1:].strip() for l in dl if l[0] == c) for k, c in (("added", "+"), ("removed", "-"))
                      if any(l[0] == c for l in dl))
        return (commit.group(1)[:8] if commit else ""), s, (cpus if isinstance(cpus, str) else cpus.group(1))
    opts = " ".join(re.findall(r"--(?:opt|rmopt|fsi|rho|dt|end|fluid|solid) [^ ]+(?: \d+)?", s))
    return (commit.group(1)[:8] if commit else ""), opts or s, (cpus if isinstance(cpus, str) else cpus.group(1))


def log_value(run, key):
    for line in open(RUNS / run / "log.solids4Foam", errors="replace"):
        if line.startswith(key + " = "):
            return line.split("=")[1].strip()
    return ""


def solid_block(run, opts):
    """Solid block actually used: committed keyword in constant/fsiProperties, or the prototype PETSc option."""
    f = RUNS / run / "constant" / "fsiProperties"
    m = re.search(r"^\s*solidJacobian\s+(\w+);", f.read_text(errors="replace"), re.M) if f.exists() else None
    if m:
        return m.group(1)
    return "colouredFiniteDifference (prototype option)" if "qm_solid_fd_jacobian" in opts else "compact"


def ncells(run, region):
    f = RUNS / run / f"log.blockMesh.{region}"
    if f.exists():
        m = re.findall(r"nCells: (\d+)", f.read_text(errors="replace"))
        return m[-1] if m else ""
    return ""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with gzip.open(OUT / "steps.csv.gz", "wt", newline="") as fz:
        w = csv.writer(fz); w.writerow(["run", "t", "newton", "krylov_per_newton", "snes_reason", "krylov_cap_hits", "exec_s"])
        for run, study, fam, desc in REG:
            st = parse_steps(RUNS / run / "log.solids4Foam")
            for s in st:
                w.writerow([run, s["t"], s["newton"], " ".join(map(str, s["ksp"])), s["reason"], s["cap"], s["exec"]])
            commit, opts, cpus = provenance(run)
            ks = [k for s in st for k in s["ksp"]]
            rows.append(dict(run=run, study=study, family=fam, description=desc, solver_commit=commit, cores=cpus,
                             solid_block=solid_block(run, opts),
                             fluid_cells_blockMesh=ncells(run, "fluid"), solid_cells=ncells(run, "solid"),
                             fluidSystemScaleFactor=log_value(run, "fluidSystemScaleFactor"),
                             solidSystemScaleFactor=log_value(run, "solidSystemScaleFactor"),
                             t_first=st[0]["t"], t_last=st[-1]["t"], steps=len(st),
                             newton_per_step=f"{sum(s['newton'] for s in st) / len(st):.3f}",
                             krylov_per_newton=f"{sum(ks) / len(ks):.2f}", krylov_cap_hits=sum(s["cap"] for s in st),
                             exec_s_last=st[-1]["exec"], setup_overrides=opts))
    with open(OUT / "runs.csv", "w", newline="") as f:
        f.write("# one row per run; run = directory in the author's run archive; settings per family in README.md\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    with open(OUT / "block_norms.csv", "w", newline="") as f:
        f.write("# scaled residual norms per Newton iteration (-s4f_petsc_report_block_residuals: last evaluation before the SNES monitor line)\n")
        f.write("# fluid = the fluid index set (u_x, u_y, p), solid = the solid index set; divide by the run's scale factor for unscaled norms\n")
        w = csv.writer(f); w.writerow(["run", "t", "it", "fnorm", "R_fluid", "R_solid"])
        for run in BLOCKS:
            t = None
            last, coupled = None, False
            for line in open(RUNS / run / "log.solids4Foam", errors="replace"):
                m = re.match(r"^Time = (\S+)", line)
                if m:
                    t, coupled = m.group(1), False
                if "Solving the monolithic momentum-continuity system" in line:
                    coupled = True
                m = re.search(r"Per-block residual norms: fluid\(scaled\)=(\S+) solid\(scaled\)=(\S+)", line)
                if m and coupled:
                    last = m.groups()   # every residual evaluation prints; keep the last before the monitor line
                m = re.match(r"\s*(\d+) SNES Function norm (\S+)", line)
                if m and coupled and last:
                    w.writerow([run, t, m.group(1), m.group(2), last[0], last[1]])
                if "Nonlinear solve" in line:
                    coupled = False

    with gzip.open(OUT / "histories.csv.gz", "wt", newline="") as fz:
        w = csv.writer(fz); w.writerow(["run", "monitor", "t", "Dx", "Dy", "Dz"])
        for run in [r for r, *_ in REG if r in HIST]:
            for dat in sorted(glob.glob(str(RUNS / run / "postProcessing" / "*" / "solidPointDisplacement_*.dat"))):
                mon = Path(dat).stem.replace("solidPointDisplacement_", "")
                for line in open(dat):
                    if line.startswith("#") or not line.strip():
                        continue
                    v = line.split()
                    w.writerow([run, mon] + v[:4])

    with open(OUT / "fd_jacobian.csv", "w", newline="") as f:
        f.write("# coloured finite-difference solid block, from the log of every archived run of the committed option\n")
        f.write("# (the runs of runs.csv with the committed option); check = |J v - D_h R v|/|D_h R v|\n")
        w = csv.writer(f); w.writerow(["run", "solver_commit", "cores", "colours", "nonzeros", "directional_check", "builds"])
        logs = sorted(str(RUNS / r / "log.solids4Foam") for r, *_ in REG if (RUNS / r / "log.solids4Foam").exists())
        for lg in logs:
            txt = Path(lg).read_text(errors="replace")
            m = re.search(r"coloured finite-difference Jacobian with (\d+) colours and (\d+) non-zeros", txt)
            if not m:
                continue
            run = str(Path(lg).parent.relative_to(RUNS))
            chk = re.search(r"directional check \|J v - D_h R v\|/\|D_h R v\| = (\S+)", txt)
            builds = len(re.findall(r"finite-difference Jacobian built", txt))
            commit, _, cpus = provenance(run)
            w.writerow([run, commit, cpus, m.group(1), m.group(2), chk.group(1) if chk else "", builds])
    print("written:", ", ".join(sorted(p.name for p in OUT.iterdir() if p.is_file())))


if __name__ == "__main__":
    main()
