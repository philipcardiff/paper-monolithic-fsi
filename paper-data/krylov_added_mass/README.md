# Krylov iterations of the quasi-monolithic coupling against the added-mass ratio

Map analysis from existing logs plus 18 fill-in runs, rerun on the paper build solids4foam bceb6df05 (per-block Newton
test) on Xenosim, 23 Dec 2026 (`fillin_bceb6df05/`, PR #134). They replace the 17 fill-in runs of 6 Dec on the Mac Studio
(6799cb75a, `fillin/`), whose rows are kept in `krylov_added_mass_runs_fillin_6799cb75a.csv`. The map rows
(`ring-map-bceb6df05-mac`, `coll-map-bceb6df05-mac`) are those of the robustness maps on the same build (`../bceb6df05`,
Mac Studio); those of the earlier builds are kept in `krylov_added_mass_runs_maps_earlier_builds.csv`.

## Files
- `extract_krylov.py`: parses the solids4Foam logs (gzipped logs accepted). Only the coupled Up solve is counted; the mesh-motion pseudo-solid SNES solves are excluded. Output: `krylov_added_mass_runs.csv` (58 runs; column `series` gives the provenance: `ring-map-4ae081609-xenosim`, `coll-map-9e6d1bfb2-mac`, `fillin-6799cb75a-mac`).
- `scripts/extract_map_bceb6df05.py`: rewrites only the map rows from the run archive of `../bceb6df05` (same parser).
- `krylov_added_mass_summary.csv`: compact table (ring at 25 and 100 steps/period; collapsible at Δt = 0.003125, 0.00625 and 0.025 s).
- `plot_krylov_added_mass.py` → `krylov-added-mass.pdf/.png`, in the paper's figure style.
- `logs/ring/`: copies of the ring QM logs and settings from xenosim `~/OpenFOAM/philipc-v2512-qm618/runs/wp3/wp3-ram-qm-*-r618`.

- `scripts/extract_fillin_bceb6df05.py`: rewrites only the fill-in rows of `krylov_added_mass_runs.csv` from `fillin_bceb6df05/runs/*/log.solids4Foam.gz` (same parser), for use where the map logs are not available.
- `fillin_bceb6df05/`: `run_one.sh` (Xenosim port of `fillin/run_one.sh`), `array.sbatch`, `tasks.txt` (the 17 tasks of 6 Dec plus `coll-L1-fd-rho1`, which was in the CSV but not in the task list), and per run `log.solids4Foam.gz`, `wp3_case.json`, `PROVENANCE.txt` (commit, library hash, CPU, rc).
  - Set-up: `wp3_setup.py` of manuscript commit e7c022f (sha256 9e5b403f…6387) applied to the collapsibleChannel and ringAddedMass tutorials of 6799cb75a (`git archive`, as in the 6 Dec runs). The only changes are those bceb6df05 requires or that keep the solid block as intended:
    - `momentumBalanceWallPressure yes` replaces `forceImplicitFlux` / `fluidFluxExtrapolationAlgorithm1`;
    - `solidJacobian compact` or `colouredFiniteDifference` is set explicitly, because the bceb6df05 tutorial defaults to the FD block.
  - Interface transfer (directMap), scaling (s_F = 1e8) and all PETSc options are those of 6 Dec.
  - Newton test: the bceb6df05 default, i.e. the per-block test.
  - All 18 rc = 0, reaching the 6 Dec end times; no linear-solve failure.
  - Check: FD ρs/ρf = 0 and 10 give 23.59 and 25.47, identical to `paper-data/solid_block` E16_head/reg_rho0_fd and reg_rho10_fd (claim R1) on the same build.
- `fillin/` (6 Dec, superseded): `run_one.sh` (wraps `wp3_setup.py` of prerun671; `DT=` sets a physical Δt and two periods, `FD=yes` adds `solidJacobian colouredFiniteDifference;`), `tasks.txt`, `queue.log` (all 17 rc = 0). Build: solids4foam 6799cb75a (in qm-paper-2026-11 a67de7f04), OpenFOAM v2512, serial.

Validation: the mean Krylov iterations per Newton iteration reproduce `ksp_per_newton_mean` in `paper-data/robustness/{ring_qm_runs,collapsible_runs}.csv` exactly for all 40 map runs of the earlier builds; the four fill-in ring reruns at 25 steps/period (6799cb75a, Mac) reproduce the xenosim map within 0.03 (23.30/25.36/27.80/29.13 against 23.27/25.36/27.80/29.16).

## Sources and settings
| | ring (paper 5.1) | collapsible channel (paper 5.2) |
|---|---|---|
| runs | 20: 4 levels × 12/25/50/100/200 steps per period, 2 periods | 20: ρs/ρf ∈ {0, 0.01, 0.1, 1, 10} × Δt ∈ {0.003125, 0.00625, 0.0125, 0.025} s, t ≤ 0.75 s |
| added mass varied by | ρf (14 … 14 000), ρs = 1000 fixed | ρs (0 … 10), ρf = 1 fixed |
| build, machine | 4ae081609 + #617 (qm618), xenosim shared node, serial | 9e6d1bfb2, Mac Studio, serial, initial Poiseuille flow |
| mesh, transfer | factor-2 mesh, directMap | fluid level 2, 640×8 wall, AMI, conservative transfer |
| Newton / Krylov tolerances | SNES rtol = stol = 1e-6, KSP rtol 1e-4, LGMRES(200), `-snes_mf_operator` | identical |
| preconditioner | field split: solid compact block with redundant LU; fluid Schur (upper, selfp), velocity bjacobi/ILU(0), Schur 1 BoomerAMG V-cycle | identical |
| options identical across the density ratios? | yes (diffed) | yes (diffed; the same file at every Δt) |

Fill-in runs (same options and tolerances as the maps; now on bceb6df05):
- ring, factor-2 mesh, all four levels at one physical Δt = 0.1 s for two periods (25.8, 34.8, 81.7 and 247.7 steps per period, weak → extended), plus the four levels at 25 steps per period as reproduction checks;
- collapsible channel, fluid level 1, 80×8 wall, Δt = 0.00625 s, t ≤ 0.3 s (48 steps), initial Poiseuille flow applied, ρs/ρf ∈ {0, 0.01, 0.1, 1, 10}, with the coloured finite-difference (FD) solid block and with the compact block. These replace the earlier FD reference points of `paper-data/solid_block/runs.csv` (E6_regimes, E16_head; 19.8–21.0 at ρs/ρf = 0, 1, 10), which they agree with.

## Findings
Fill-in, bceb6df05 (per-block test), 23 Dec:
- **Collapsible, FD solid block** (level 1, Δt = 0.00625 s, t ≤ 0.3 s): **23.6–25.5 Krylov per Newton iteration at all five ratios, including the massless wall** (max 30–31), 3.00 Newton per step.
- **Compact block**, same runs: 251–268 (max 660–855), 3.90–4.00 Newton per step. That is about 10.5 times the FD count; CPU 276–424 s against 30–40 s.
- **Ring at one physical Δt = 0.1 s** (weak → extended, m* 0.10 → 101): 28.0 / 28.5 / 25.7 / 21.7 (max 45/51/39/31), 2.35 / 2.17 / 2.00 / 1.99 Newton per step. No growth with m* over three decades.
- **Ring at 25 steps/period** (reproduction points of the map): 28.6 / 33.7 / 30.2 / 31.1 at 2.44 / 2.66 / 2.02 / 2.00 Newton per step. The 4ae081609 map rows give 23.3 / 25.4 / 27.8 / 29.2 at 2.00. The difference is the build and the Newton test.
- **Newton counts against the added mass:** independent of it in the collapsible fill-in (FD 3.00 at every ratio; compact 3.90–4.00). On the ring they vary by level (1.99–2.66), without a trend in m*.

Fill-in, 6799cb75a (scaled-norm test), 6 Dec, superseded: FD 20.2–20.9 (max 27–29) at 2.00 Newton per step; compact 240–263 at 2.46–2.56; ring at Δt = 0.1 s 23.4 / 24.5 / 24.2 / 20.7.

Maps, bceb6df05 (per-block test):
- **Ring** (m* 0.10 → 101): 20.0–33.7 Krylov per Newton iteration on average; from the weak to the extended level −2 % at 12 steps per period and +9 to +13 % at 25 to 200. But Δt grows with the period there.
- **Collapsible, compact block, map** (level 2, ρs/ρf 10 → 0): 207–357, growing with Δt; at a fixed Δt within 3 % over ρs/ρf = 0–1 and 3–14 % lower at 10.

**Conclusion:**
- The field-split preconditioner is insensitive to the added mass in both problems, from m* ≈ 0.1 to 100 and down to a massless wall.
- The level of the Krylov count is set by the solid-block approximation and by Δt. On the paper build it is also set by the Newton test, which adds Newton iterations, with more Krylov iterations in the later ones.

## Confounders (remaining)
1. **Different variable.** The ring varies ρf (fluid operator and Schur complement); the collapsible channel varies ρs (the ρs/Δt term of the solid block). They test different parts of the preconditioner; both are flat.
2. **Ring at fixed Δt**: the steps per period then differ (26–248), so the response per step differs; the extended level, with the most steps per period, is lowest.
3. **Machines** differ between the maps (Mac Studio) and the fill-in (Xenosim); the build and the Newton test are the same. The ring at 25 steps per period agrees (28.5/33.7/30.2/31.1 against 28.6/33.7/30.2/31.1).
4. **The first Newton iteration of a step** needs far fewer Krylov iterations than the later ones, so the means mix the two.

## Not covered
- FD solid block on the level-2 map or at Δt other than 0.00625 s across ρ; ring with FD block (the ring solid block is not the bottleneck); protocol timings.
