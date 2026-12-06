# Krylov iterations of the quasi-monolithic coupling against the added-mass ratio

Map analysis from existing logs plus 17 fill-in runs on the Mac Studio (`fillin/`), 6 Dec 2026.

## Files
- `extract_krylov.py`: parses the solids4Foam logs. Only the coupled Up solve is counted; the mesh-motion pseudo-solid SNES solves are excluded. Output: `krylov_added_mass_runs.csv` (58 runs; column `series` gives the provenance: `ring-map-4ae081609-xenosim`, `coll-map-9e6d1bfb2-mac`, `fillin-6799cb75a-mac`).
- `krylov_added_mass_summary.csv`: compact table (ring at 25 and 100 steps/period; collapsible at Δt = 0.003125, 0.00625 and 0.025 s).
- `plot_krylov_added_mass.py` → `krylov-added-mass.pdf/.png`, in the paper's figure style.
- `logs/ring/`: copies of the ring QM logs and settings from xenosim `~/OpenFOAM/philipc-v2512-qm618/runs/wp3/wp3-ram-qm-*-r618`.

- `fillin/`: `run_one.sh` (wraps `wp3_setup.py` of prerun671; `DT=` sets a physical Δt and two periods, `FD=yes` adds `solidJacobian colouredFiniteDifference;`), `tasks.txt`, `queue.log` (all 17 rc = 0). Build: solids4foam 6799cb75a (in qm-paper-2026-11 a67de7f04), OpenFOAM v2512, serial.

Validation: the mean Krylov iterations per Newton iteration reproduce `ksp_per_newton_mean` in `paper-data/robustness/{ring_qm_runs,collapsible_runs}.csv` exactly for all 40 map runs; the four fill-in ring reruns at 25 steps/period (6799cb75a, Mac) reproduce the xenosim map within 0.03 (23.30/25.36/27.80/29.13 against 23.27/25.36/27.80/29.16).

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

Fill-in runs (6799cb75a, Mac, same options and tolerances as the maps):
- ring, factor-2 mesh, all four levels at one physical Δt = 0.1 s for two periods (25.8, 34.8, 81.7 and 247.7 steps per period, weak → extended), plus the four levels at 25 steps per period as reproduction checks;
- collapsible channel, fluid level 1, 80×8 wall, Δt = 0.00625 s, t ≤ 0.3 s (48 steps), initial Poiseuille flow applied, ρs/ρf ∈ {0, 0.01, 0.1, 1, 10}, with the coloured finite-difference (FD) solid block and with the compact block. These replace the earlier FD reference points of `paper-data/solid_block/runs.csv` (E6_regimes, E16_head; 19.8–21.0 at ρs/ρf = 0, 1, 10), which they agree with.

## Findings
- **Newton counts:** independent of the added mass everywhere (ring 2.00 in every run; collapsible map 2.04–3.13 per step, varying with Δt only; fill-in FD 2.00, compact 2.46–2.56).
- **Ring** (ρs/ρf 71 → 0.071, m* 0.10 → 101): Krylov per Newton iteration 18–29 on average over the map (max 23–45).
  - At a fixed number of steps per period it rises by 13–25 % from m* = 0.1 to 101, but Δt grows with the period there.
  - **At one physical Δt = 0.1 s**: 23.4 / 24.5 / 24.2 / 20.7 (max 33/40/36/29), weak → extended; Krylov per step 46.8/49.0/48.4/41.4. No growth with m* over three decades; the rise in the map is a time-step effect.
- **Collapsible, compact block, map** (level 2, ρs/ρf 10 → 0): varies by ≤ 4 % over ρs/ρf = 0–1 at fixed Δt, 9–11 % lower at 10 for Δt ≤ 0.00625 s; 178–258 overall, growing with Δt. Level 1 fill-in: 240–263 (one linear solve at ρs/ρf = 0.1 hit the cap of 1000; the run completed).
- **Collapsible, FD solid block** (level 1, Δt = 0.00625 s, t ≤ 0.3 s): **20.2–20.9 at all five ratios, including the massless wall** (max 27–29); about 12 times fewer than the compact block on the same runs. CPU time ≈ 10 s per run against 90–115 s.
- **Conclusion:** the field-split preconditioner is insensitive to the added mass in both problems, from m* ≈ 0.1 to 100 and down to a massless wall; the level of the Krylov count is set by the solid-block approximation and by Δt.

## Confounders (remaining)
1. **Different variable.** The ring varies ρf (fluid operator and Schur complement); the collapsible channel varies ρs (the ρs/Δt term of the solid block). They test different parts of the preconditioner; both are flat.
2. **Ring at fixed Δt**: the steps per period then differ (26–248), so the response per step differs; the extended level, with the most steps per period, is lowest.
3. **Builds and machines** differ between the maps and the fill-in; the n25 reruns show that this does not change the counts.
4. **The first Newton iteration of a step** needs far fewer Krylov iterations than the later ones, so the means mix the two.

## Not covered
- FD solid block on the level-2 map or at Δt other than 0.00625 s across ρ; ring with FD block (the ring solid block is not the bottleneck); protocol timings.
