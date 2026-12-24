# Two-dimensional results on solids4foam bceb6df05

Data behind the two-dimensional results of the paper, except Turek--Hron FSI3 and the solid-block study
(`../solid_block`, `../krylov_added_mass`).

- **Build:** solids4foam bceb6df05, OpenFOAM v2512, PETSc 3.22.2. Default (per-block) Newton test.
- **Machine:** Mac Studio (Apple M1 Ultra), serial runs, up to four at a time. The run times are not protocol timings and
  are not included.
- **Dates:** runs 18-22 December 2026; extraction 23 December 2026.
- **Interface pressure of the Dirichlet-Neumann couplings (`pressure_condition`):** `full` is `movingWallPressure` with its
  viscous term (wall acceleration plus viscous term, the condition used in the paper); `acceleration only` is the same with
  `viscousTerm no`; `zero gradient` is `zeroGradient`. `Robin` is `elasticWallPressure` with its viscous term.

## Files

| File | Used in | Content |
|---|---|---|
| `ring_studies.csv` | Table `tab:ring_cost`, Figs. `ring_accuracy`, `ring_pressure_condition`, `ring_nonconformal`, Sec. 3 (iterative error) | four periods; every wet run with its error of the wet/dry ratio and its loss against the dry run of the same mesh and step |
| `ring_map.csv` | Fig. `robustness_ring` | two periods, factor-2 mesh |
| `collapsible_launches.csv` | Sec. 4.1 (reproducibility), Sec. 5.2, Appendix E | one row per launch of the map and of the order study |
| `collapsible_cells.csv` | Fig. `robustness_collapsible`, Table `tab:ho_collapsible` | outcome class and ranges over the launches |
| `collapsible_reference.csv` | Sec. 5.2, Appendix E | first trough of the oomph-lib references, with their files |
| `ring_launches.csv` | Sec. 4.1 (reproducibility) | the launches of the IQN-ILS runs of `ring_studies.csv` |
| `collapsible_checks.csv` | Sec. 5.2 | fluid level 4 with a 320x8 wall; runs without the mesh-motion predictor |
| `womersley.csv`, `womersley_profiles.csv` | Table `tab:womersley_m`, Fig. `womersley_consistency`, Appendix G | first-harmonic errors (relative; phases in rad) and velocity profiles at mid-length, normalised by the exact peak |
| `half_cylinder.csv` | Table `tab:blob_mesh`, Fig. `blob_time` | time and mesh studies; `test`: coupling test on the smaller residual measure, or strict |
| `cavity.csv` | Table `tab:cavity_m` | steady values |
| `interface_flux.csv` | Appendix C | flux mismatch and leakage |

`scripts/summarise.py` prints every value quoted in the paper from these files.
Krylov iterations are those of the coupled solve only and include linear solves that stop at their iteration limit.

## Set-up notes

- IQN-ILS reuses the modes of ten earlier steps in `ring_studies.csv` and of none in every other file.
- Coupling test: strict (all residual measures), except where `test` in `half_cylinder.csv` says otherwise.
- The reduced-amplitude tube series is evaluated against `scripts/womersley_reference_amplitude_0p1.json`, the exact
  solution with every amplitude multiplied by 0.1.
- Cavity level 4 is serial.

- The oomph-lib references are those of solids4foam bceb6df05
  (`tutorials/fluidSolidInteraction/collapsibleChannel/verification/reference`), extrapolated in space (introduced in 91a2aaddc)
  and better than 0.05 % of the peak. The errors are computed here from the troughs of the runs and `collapsible_reference.csv`;
  those in the result files of the run directories, and in `../robustness` and `../high_order_solid.csv`, use the earlier,
  unextrapolated references and are 0.17-0.20 percentage points higher.

## Launches and outcome classes

- `campaign` is the first launch. `+1e-11` and `-1e-11` change the initial relaxation factor (partitioned) or the Young's
  modulus of the wall (quasi-monolithic) by that relative amount. `environment 64/200` change only the length of the
  process environment, and `rerun` repeats the campaign run. For Robin-Neumann, too, the Young's modulus is changed.
- A launch is listed only if its residual history differs from those of the launches listed before it, so every listed
  launch is a perturbed one.
- `wrong solution`: the run reaches the end time, but the wall-midpoint displacement departs from the quasi-monolithic run
  with the same mesh, time step and density ratio by more than 20 % of the largest displacement.
- `robust pass` / `robust fail`: every launch passes / fails. `marginal`: otherwise. Cells with one launch are marked so.
- The Robin-Neumann runs of the map and of the order study, the ring-map run that fails and the full-condition IQN-ILS runs of
  the ring studies have three launches; the other ring runs and the tube and cavity runs are single launches. The half-cylinder IQN-ILS runs have two (`+1e-11`).

## Run directories

Relative to the run archive `RUNS`: `f8-ringmap-*`, `f8-coll-*`, `f8-ho-coll-*`, `f8-b2-*`, `f8-nopred-*`, `ring/`, `wom/`,
`cav/`, `blob/` (quasi-monolithic and strict-test IQN-ILS), `blob-default/{r1,pert/r3}`, `full-cond/{ringmap,ring,cav}`,
`repeats/{r2,r3}`, `repeats-v2/bceb-{r3,r4}`, `repeats-rn/{r+,r-,ring+,ring-}`. `RERUNS`: `repro-ho-bceb`, `repro2-bceb`, `repro3-bceb`.

    python3 scripts/export_runs.py RUNS RERUNS SOLIDS4FOAM

## Files superseded by this directory

Kept for the record and no longer read by any figure script: `../ring_monolithic_{mesh,runs}.csv`,
`../ring_pressure_condition.csv`, `../ring_nonconformal.csv`, `../robustness/*.csv`, `../womersley_consistency.csv`,
`../womersley_0p1x_rows.csv`, `../womersley_profile_diag.{md,py}`, `../blob_time_{qm,iqn}.csv`, `../cavity-linear/`,
`../cavity_interp_vs_aitken.csv` and the collapsible-channel rows of `../high_order_solid.csv` (their elapsed times are
still quoted in Table `tab:ho_collapsible`, pending new timings).
