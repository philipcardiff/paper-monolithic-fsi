# Author notes: check before submission

Items for the authors, kept up to date with the manuscript. Each line says where
the item lives. Last updated 7 December 2026.

## Placeholders still in the manuscript

- **solids4foam release** (`sectionVerificationExact.tex`, Implementation: `\tbd{release tag}`;
  `article.tex`, Code availability, two `\todo`s): replace the development branch and
  the versions recorded with the data with the release tag and its Zenodo DOI (Philip, 1 Nov: tag and DOI
  just before submission).
- **Paper repository URL and data DOI** (`sectionVerificationExact.tex`, `\tbd{public ...}`;
  `article.tex`, Data availability).
- **Supplementary animations** (`article.tex`, `\todo`): upload the files as journal
  supplementary material; web versions are in `claude-runs/animations/out`.
- **CRediT statement** (`article.tex`): to be confirmed by each author; Ivan's entry
  carries `\tbd{confirm}` and stays last.
- **Declaration of generative AI** (`article.tex`): wording `\tbd{...}` to be decided.
- **Acknowledgements** (`article.tex`): commented line for Ivan/Zeljko to add funding.
- **Companion paper citation** (`bibliography.bib`, `CardiffFSIVerification2026`): an
  `@unpublished` preprint without an identifier; add the arXiv id or DOI when available.

## Figures

- All matplotlib figures (`figures/scripts/*.py`) are drawn at their included width with
  text of at least 8 pt (body text 10 pt). Rule for any new figure: `fontsize x
  (included width / figsize width) >= 8 pt`.
- ParaView field images: the colour bars of the FSI3, blob, cavity, collapsible-channel,
  pulsatile-tube and two Hessenthaler images were replaced by
  `figures/scripts/paraview/field_colorbars.py`, which takes the image written by each
  figure's own script and re-draws its colour bars at >= 8 pt. Regenerating one of these
  images therefore needs both steps (see the header of `field_colorbars.py`).
- Ring field image (`ringAddedMass-field.png`): re-rendered from the reconstructed run
  (MeluXina `p201136/philip-ma/runs/mafinal4-ram-qm-strong-m2-n100`) with
  `ring_field.py`, included at `0.75\textwidth`.
- 3-D tube field image (`3dTube-field.pdf`): perspective view with wall and fluid mesh
  both displaced x10, from the Robin--Neumann level-1 run (the quasi-monolithic fields at
  t = 4 ms were not kept); the caption says so. Re-render from a quasi-monolithic run if
  preferred: `paper-data/tube3d_field/README.md`.
- `fsi_problem_*.pdf` (Keynote sketch, not script-generated): now included at
  `\textwidth`; the subscripts remain somewhat below 8 pt. Re-export from Keynote with
  larger symbols if the journal requires it.

## Open technical points

- Interface pressure of the partitioned (PIMPLE) fluid: the two-dimensional cases except FSI3 use the full gradient
  (`movingWallPressure` with its viscous term). FSI3 uses the acceleration term only and the Hessenthaler flap a zero
  gradient; `sectionConsistency.tex` says so and must change if those are rerun.
- Timings marked `% TIMING PENDING (January, bceb6df05)` in the sources are from earlier runs; replace them, and restore the
  cost ratios quoted in those comments with new values, when the timing protocol has been repeated.
- Section 3.5.2 was shortened on 7 Dec 2026 (Philip's comments); the spectrum,
  colouring and frozen/rebuilt details are now in Appendix `app:solid_block`.
