#!/usr/bin/env python3
"""Export the compact evidence (issue #133: paper-build reruns) for the solid-block contribution into the manuscript's paper-data/solid_block/
(small CSV files only; the run directories stay on Xenosim).

Files written:
  spectrum.csv      eigenvalues of P0^{-1} J_ss (compact block vs consistent solid Jacobian), coarse collapsible
                    wall (80x8), step-1 states, for the thickness/modulus/time-step variants (runs/E13_spectra)
  slow_mode.csv     slowest eigenvector of the paper case (h = 0.05 m) on the wall cells, with cell centres
  slenderness.csv   Krylov/Newton and Newton/step vs L/h and vs E (runs/E3_slenderness, runs/E0_collapsible)
  timing.csv        sequential timing protocol, paper configuration (E17_timing_head: compact / FD / automatic x 3)
  cost_pairs.csv    tube / FSI3 compact vs FD block run back to back (timing/tube_seq, timing/fsi3_seq)
  anisotropic_block.csv  solid-only GMRES counts and smallest eigenvalues, compact / anisotropic compact / Jacobian
Usage: export_paper_data.py RUNS TIMING SPECTRA_JSON OUTDIR
  RUNS          rerun tree (run ids as in runs.csv; the author's archive)
  TIMING        directory holding E17_timing_head/, tube_seq/, fsi3_seq/ (the back-to-back timing allocations)
  SPECTRA_JSON  output of spectral_study.py on the step-1 matrices of RUNS/E13_spectra/*
"""
import csv, re, sys, statistics as st
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); from parse_qm_log import parse

RUNS, TIMING, SPECJSON = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
BUILD = "solids4foam development bceb6df0 (paper build, unmodified)"
OUT = Path(sys.argv[4]); OUT.mkdir(parents=True, exist_ok=True)
NX, NY = 80, 8


def stats(run, tmax=None):
    s = [x for x in parse(run / "log.solids4Foam") if x["snes_reason"] and (tmax is None or x["t"] <= tmax + 1e-12)]
    ks = [k for x in s for k in x["ksp"]]
    return len(s), st.mean(x["newton"] for x in s), st.mean(ks)


def exec_time(run):
    t = None
    for line in open(run / "log.solids4Foam", errors="replace"):
        if line.startswith("ExecutionTime"):
            t = float(line.split()[2])
    return t


# 1. spectra
spec = [("h0.2", 0.2, 1, 0.00625), ("h0.1", 0.1, 1, 0.00625), ("h0.05", 0.05, 1, 0.00625),
        ("h0.025", 0.025, 1, 0.00625), ("h0.05_E8", 0.05, 8, 0.00625), ("h0.05_dt4", 0.05, 1, 0.025)]
with open(OUT / "spectrum.csv", "w", newline="") as f:
    w = csv.writer(f)
    f.write("# eigenvalues of P0^-1 J_ss, coarse collapsible wall 80x8, step-1 state; E_factor multiplies E h^3 = const;\n")
    f.write("# source: runs/E13_spectra/<case>/eig_J_P0.npy (scripts/spectral_study.py)\n")
    w.writerow(["case", "h_m", "L_over_h", "E_factor", "dt_s", "k", "re", "im"])
    for name, h, ef, dt in spec:
        ev = np.load(RUNS / "E13_spectra" / name / "eig_J_P0.npy")
        ev = ev[np.argsort(ev.real)]
        for k, e in enumerate(ev):
            w.writerow([name, h, round(10 / h), ef, dt, k, f"{e.real:.8e}", f"{e.imag:.3e}"])

# 1b. anisotropic compact block and solid-only GMRES counts (issue #133), from the spectral_study.py output
import json
sj = json.load(open(SPECJSON))
with open(OUT / "anisotropic_block.csv", "w", newline="") as f:
    f.write("# solid block alone, J_ss x = b (random b, seed 0): right-preconditioned GMRES(200) iterations to a true relative residual\n")
    f.write("# of 1e-6 with an exact LU of P0 (compact block), P2a (compact anisotropic block) or J_ss itself; step-1 matrices,\n")
    f.write(f"# 80x8 wall; lambda_min = smallest |eigenvalue| of P0^-1 J_ss and of P2a^-1 J_ss; {BUILD}; scripts/spectral_study.py\n")
    w = csv.writer(f); w.writerow(["case", "h_m", "L_over_h", "E_factor", "dt_s", "krylov_P0", "krylov_P2a", "krylov_J", "lambda_min_P0", "lambda_min_P2a"])
    for name, h, ef, dt in spec:
        v = sj[name]; g = v["gmres_solid_only"]
        w.writerow([name, h, round(10 / h), ef, dt, g["P0"], g["P2a"], g["P1"], f"{v['eig_min_abs']:.4e}", f"{v['eig_P2a_min_abs']:.4e}"])

# 2. slowest mode of the paper case
V = np.load(RUNS / "E13_spectra" / "h0.05" / "evec_slow20.npy")
ev = np.load(RUNS / "E13_spectra" / "h0.05" / "eig_J_P0.npy")
v = np.real(V[:, 0]); v /= np.max(np.abs(v))
with open(OUT / "slow_mode.csv", "w", newline="") as f:
    f.write(f"# slowest eigenvector (lambda = {ev[0].real:.4e}) of P0^-1 J_ss, h = 0.05 m wall 80x8, cell i + 80 j;\n")
    f.write("# x, y: cell centres (m); ux, uy normalised by max |component|\n")
    w = csv.writer(f); w.writerow(["i", "j", "x", "y", "ux", "uy"])
    for c in range(NX * NY):
        i, j = c % NX, c // NX
        w.writerow([i, j, f"{5 + (i + 0.5) * 10 / NX:.5f}", f"{1 + (j + 0.5) * 0.05 / NY:.6f}", f"{v[2*c]:.6e}", f"{v[2*c+1]:.6e}"])

# 3. slenderness and stiffness
E3, E0 = RUNS / "E3_slenderness", RUNS / "E0_collapsible"
rows = []
for h in (0.2, 0.1, 0.05, 0.025):
    for series in ("A", "B"):
        for cfg in ("compact", "colouredFD"):
            # compact: production build (unchanged code path); colouredFD: committed PR build (E16_head)
            run = E3 / f"{series}_h{h}_left" if cfg == "compact" else RUNS / "E16_head" / f"{series}_h{h}_fd"
            if h == 0.05:
                run = E0 / "L1_80x8_dt00625_base" if cfg == "compact" else RUNS / "E16_head" / "L1_fd"
            if (run / "log.solids4Foam").exists():
                n, nw, k = stats(run, 0.15)
                rows.append(["slenderness", series, h, round(10 / h), 1, cfg, n, f"{nw:.3f}", f"{k:.1f}", str(run.relative_to(RUNS))])
for ef, tag in ((0.125, "C_E0.125"), (8, "C_E8")):
    for cfg in ("compact", "colouredFD"):
        run = E3 / f"{tag}_left" if cfg == "compact" else RUNS / "E16_head" / f"{tag}_fd"
        n, nw, k = stats(run, 0.15)
        rows.append(["stiffness", "B", 0.05, 200, ef, cfg, n, f"{nw:.3f}", f"{k:.1f}", str(run.relative_to(RUNS))])
for cfg, run in (("compact", E0 / "L1_80x8_dt00625_base"), ("colouredFD", RUNS / "E16_head" / "L1_fd")):
    n, nw, k = stats(run, 0.15)
    rows.append(["stiffness", "B", 0.05, 200, 1, cfg, n, f"{nw:.3f}", f"{k:.1f}", str(run.relative_to(RUNS))])
with open(OUT / "slenderness.csv", "w", newline="") as f:
    f.write("# collapsible channel, fluid level 1, dt 0.00625 s, t <= 0.15 s; series A: cell aspect fixed (nx ~ 1/h, AMI);\n")
    f.write("# series B: 80x8 wall; E h^3 fixed in the slenderness sweep; E_factor at fixed h; paper solver settings otherwise\n")
    w = csv.writer(f); w.writerow(["study", "series", "h_m", "L_over_h", "E_factor", "solid_block", "steps", "newton_per_step", "krylov_per_newton", "run"]); w.writerows(rows)

# 4. timing protocol (committed PR build, runs/E17_timing_head)
with open(OUT / "timing.csv", "w", newline="") as f:
    f.write("# paper configuration (fluid level 2, 640x8 wall via AMI, conservative transfer), dt 0.00625 s, t in [0, 0.15] s;\n")
    f.write("# variants run back to back in one Slurm allocation (1 core, AMD EPYC 9684X), interleaved, 3 repeats;\n")
    f.write(f"# {BUILD}; time = OpenFOAM ExecutionTime at t = 0.15 s (incl. set-up)\n")
    w = csv.writer(f); w.writerow(["solid_block", "repeat", "time_s", "steps", "newton_per_step", "krylov_per_newton"])
    for line in open(TIMING / "E17_timing_head" / "timings.txt"):
        m = re.match(r"(\w+) rep(\d) ExecutionTime = ([\d.]+)", line)
        if m:
            v, r, t = m.groups(); n, nw, k = stats(TIMING / "E17_timing_head" / f"{v}_rep{r}")
            w.writerow([{"fd": "colouredFiniteDifference"}.get(v, v), r, t, n, f"{nw:.3f}", f"{k:.1f}"])
# 5. cost pairs run back to back (tube level 1 and FSI3: the cost statements of sectionScaling / sectionAccuracyCost)
with open(OUT / "cost_pairs.csv", "w", newline="") as f:
    f.write("# compact vs coloured-FD solid block (and automatic for the tube), run one after another in one 1-core Slurm\n")
    f.write(f"# allocation each (tube: 2 interleaved repeats, 60 steps; FSI3: 1 repeat, t <= 6 s); {BUILD}\n")
    f.write("# time = OpenFOAM ExecutionTime at the end; Krylov/Newton over all Newton solves of the run\n")
    w = csv.writer(f); w.writerow(["case", "solid_block", "repeat", "time_s", "steps", "newton_per_step", "krylov_per_newton"])
    for case, sub, pre in (("tube", "tube_seq", "tube_"), ("fsi3", "fsi3_seq", "fsi3_")):
        for line in open(TIMING / sub / "timings.txt"):
            m = re.match(r"(\w+) rep(\d) ExecutionTime = ([\d.]+)", line)
            if m:
                v, r, t = m.groups(); n, nw, k = stats(TIMING / sub / f"{pre}{v}_rep{r}")
                w.writerow([case, {"fd": "colouredFiniteDifference", "off": "compact"}.get(v, v), r, t, n, f"{nw:.3f}", f"{k:.2f}"])
print("written", sorted(p.name for p in OUT.iterdir()))
