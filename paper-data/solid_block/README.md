# Solid block and residual scaling: data behind the quoted numbers

Data for Section 3.5 (System scaling; Solid block for slender solids), the collapsible-channel outcome
(Section 5.2), and the solid-block tests on the Turek–Hron FSI3, Hessenthaler and three-dimensional tube cases.
**Paper build (issue #133).** Every run was rerun on solids4foam `development` at
`bceb6df0542c67a1bec074f05e28d67d0985309f`, unmodified, on one workstation (Xenosim, AMD EPYC 9684X, OpenFOAM v2512,
PETSc 3.24 with hypre and MUMPS, g++ 11.4), from the archived set-up of each original run. The only changes to those
set-ups (listed per run in `runs.csv`, column `setup_overrides`):
- required by this build: `momentumBalanceWallPressure yes` in `newtonIcoFluidCoeffs` (the coupling stops without it)
  and removal of `forceImplicitFlux` / `fluidFluxExtrapolationAlgorithm1` (no longer read; the implicit flux they
  selected is now the only one);
- the prototype option `-qm_solid_fd_jacobian` replaced by the committed keywords: `solidJacobian
  colouredFiniteDifference` with `solidJacobianRebuild always` (prototype lag 1) or `deltaTChange` (block built once:
  at the first two steps, then kept at a constant time step); runs of the commits before the adaptive rebuild existed
  use `deltaTChange`, as they then behaved; the prototype lags 8 and 64 have no committed equivalent and were not
  rerun;
- the diagnostic `-s4f_block_norms` replaced by the committed `-s4f_petsc_report_block_residuals` (print only:
  histories identical with and without it);
- FSI3 to t = 6 s and Hessenthaler to t = 0.78 s, as in the original logs. On this build the three Hessenthaler runs
  stop at t = 0.686-0.690 s (Newton diverges at the swing's largest transient, with either Newton test and either
  solid block); their numbers are quoted for t <= 0.68 s.
The Newton test is the default of this build: the per-block test of the unscaled fluid momentum, continuity and solid
residuals (solids4foam#825), except for the tight reference, which keeps its own tolerances with the test on the
scaled norm (`s4f_block_convergence false`; a per-block test at 10^-11 would be capped by its 10^-7 floor).
The collapsible-channel runs were also rerun with the scaled-norm test (`scaled_test/`, same run ids and file
formats); `newton_test_comparison.csv` (scripts/newton_test_comparison.py) sets the two side by side, and the
System-scaling claims S1-S7, which describe that test, are computed from `scaled_test/`. The values of the earlier
builds are in the git history of this directory, so the effect of the build and of the test can be told apart.
The run directories are kept by the author (run ids as before, under the paper-build rerun tree); the data of the
earlier builds are in the git history of this directory.

## Files

| file | content |
|---|---|
| `runs.csv` | one row per run: study, case family, solver commit, cores, cells, solid block actually used (read from the case), scale factors (from the log), time window, steps, Newton/step, Krylov/Newton, Krylov cap hits, ExecutionTime, and the set-up overrides (PETSc options etc.) |
| `steps.csv.gz` | per time step: Newton iterations of the coupled SNES, the Krylov iterations of each Newton iteration, SNES reason, cap hits, ExecutionTime |
| `block_norms.csv` | three residual-scaling runs: per Newton iteration, scaled norms of the coupled residual and of its fluid and solid parts |
| `histories.csv.gz` | solid point-displacement monitors (m), copied verbatim from the solver output (8 significant digits) |
| `fd_jacobian.csv` | coloured finite-difference block: colours, non-zeros, directional check and number of builds, for every archived run of the committed option |
| `scaled_test/` | the collapsible-channel reruns with the scaled-norm Newton test (`s4f_block_convergence false`), same files as above |
| `newton_test_comparison.csv` | per run: steps, Newton/step, Krylov/Newton, cap hits and time with the per-block (default) and the scaled-norm test |
| `claims.csv` | every quoted number with its recomputed value, definition and source runs (written by `scripts/summarise.py`) |
| `scripts/extract_from_runs.py` | raw run directories → the files above (needs the archive) |
| `scripts/summarise.py` | the files above → `claims.csv` (runs anywhere, standard library only) |

`timing.csv`, `cost_pairs.csv` (tube and FSI3 cost pairs run back to back), `slenderness.csv`, `spectrum.csv`,
`slow_mode.csv` and the new `anisotropic_block.csv` are written by
`scripts/export_paper_data.py` from the same reruns (spectra: `scripts/spectral_study.py` on step-1 matrices);
`fenicsx/` (PR #121) is independent of the solids4foam build and unchanged.

## Case families (settings common to the runs of a family; per-run changes in `runs.csv`)

- **coll_L1** — collapsible channel of Section 5.2, fluid level 1 (3 200 cells), conformal 80×8 wall (L = 10 m,
  h = 0.05 m), ρ_F = ρ_S = 1 kg/m³ unless stated, Δt = 0.00625 s, t ≤ 0.3 s (48 steps), serial. Paper solver
  settings: Newton rtol = stol = 10⁻⁶, LGMRES(200) with left preconditioning, Krylov rtol 10⁻⁴ (cap 1000),
  upper Schur field split of the fluid block (selfp; velocity block-Jacobi ILU(0), Schur BoomerAMG), solid block
  replicated LU, Jacobian and preconditioner rebuilt every Newton
  iteration, s_F = 10⁸, s_S = ⟨1/(μ_S Δt)⟩ = 9.14×10⁻⁷ (Pa s)⁻¹. Monitors `wallQuarter`, `wallMid`,
  `wallThreeQuarter` at (x, y) = (7.5, 1), (10, 1), (12.5, 1) m, written every step.
  The tight reference `E0_collapsible/L1_tightref` uses Newton rtol 10⁻¹¹, stol 10⁻¹⁴, Krylov rtol 10⁻⁸ with right
  preconditioning and the unpreconditioned (true-residual) norm.
- **coll_L2** — the configuration of the robustness map: fluid level 2 (12 800 cells), 640×8 wall through AMI,
  Δt = 0.00625 s, ρ_S/ρ_F = 1, t ≤ 0.75 s (120 steps), serial, paper settings.
- **fsi3** — solids4foam TurekHron2006 tutorial (the recorded set-up option `--end 2.3` was overridden by the
  tutorial's Allrun, which sets endTime = 6 for this case; the logs run to t = 6 s) (fluid 1 859 cells, solid 150), solid alone to t = 2 s, coupled
  t = 2–6 s (4 000 steps), Δt = 10⁻³ s, serial, Newton 10⁻⁶ / Krylov 10⁻⁴.
- **hess** — Hessenthaler flap with the coarse cfMesh fluid mesh of the solids4foam tutorial (231 034 cells), flap
  12×8×65 (6 240 cells), Δt = 0.002 s, 6 MPI processes, settings of Table B2 (Newton 10⁻⁶, Krylov 10⁻⁴, full Schur,
  solid replicated LU, lag 8), zero-gradient outlet velocity; both set-ups stop at t = 0.782 s on a negative
  Rhie–Chow coefficient (the adaptive run was set to end at 0.78 s), so the comparisons use t ≤ 0.78 s (390 steps). Monitor `flapTip` at (0, 0, 0.065) m.
- **tube_L1** — 3dTube tutorial, level 1 (fluid 16 000, solid 6 400 cells), Δt = 2.5×10⁻⁵ s, 60 steps, serial,
  default settings of the tube solver study (Table `tab:tube3d_pc`: full Schur, lag 8, Krylov 10⁻⁴) except the Newton tolerance of the tutorial (10⁻⁴); solid block one BoomerAMG V-cycle;
  the three runs were made one after another in one job.

## Definitions

- Newton/step, Krylov/Newton: means over the steps / Newton iterations of the window (coupled `UpU` SNES only).
- Time: OpenFOAM ExecutionTime (CPU seconds of rank 0, including set-up) after the last step of the window.
- History error: max over the common output times of |u(t) − u_ref(t)| for one component at one monitor, in metres
  ("abs"), and divided by max_t |u_ref(t)| over the same window ("rel", "of the peak").
- Solid-residual reduction of a step: scaled solid norm at Newton iteration 0 divided by that at the last iteration
  (from `block_norms.csv`; the split is at row 9 600 = 3 200 fluid cells × (u_x, u_y, p)). Force units: solid
  norm / s_S (N); fluid norm / s_F × ρ_F (ρ_F = 1 kg/m³; momentum rows in N, continuity rows in kg/s).
- First trough: vertex of the parabola through the three samples around the minimum of the wall-midpoint u_y,
  as in `paper-data/robustness/collapsible_runs.csv`; the sampled minimum is given as well.

## The "output precision, 10⁻⁸" (residual-scaling paragraph)

The monitors are written with `writePrecision 8` (8 significant digits, e.g. `-0.029237008`). With the forces in
the norm (run `E14_scaling/bal_paper_left`, compact block; identically `E16_head/T6_fB` with the committed
`systemScaling forceBalanced`), the largest difference from the tight reference over t ≤ 0.3 s in the vertical
wall-midpoint displacement is 1.0×10⁻⁹ m, one unit in the last written digit of the compared values
(|u_y| between 0.01 and 0.1 m), which is 1.02×10⁻⁸ of the peak |u_y| = 0.0977 m (1.0×10⁻⁹ m and 1.7×10⁻⁸ of their
peaks at the quarter points). The number in the text was this relative value (max |Δu_y| / max |u_y,ref|),
not an absolute one; the agreement is at the resolution of the output and cannot be resolved further from these
files. With the paper's scale factors the same measure is 4.4×10⁻⁶ (4.3×10⁻⁷ m) at the midpoint and 3.1–3.6×10⁻⁶ at
the quarter points; the horizontal components, which peak at 2×10⁻⁵–9×10⁻⁴ m, differ by at most 9.4×10⁻⁹ m.

## Reproduce

    python3 scripts/summarise.py                  # recompute claims.csv from the files here
    python3 scripts/extract_from_runs.py RUNS     # regenerate the files from the run archive (author)
