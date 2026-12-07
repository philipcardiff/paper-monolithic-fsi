# 3-D tube field image (`figures/3dTube-field.pdf`, `fig:tube3d_field`)

Surface data at t = 4 ms of the level-1 quarter tube (16 000 fluid cells),
Robin-Neumann coupling, BDF2, Delta t = 2.5e-5 s, geometrically linear solid
(`linearGeometryTotalDisplacement`), OpenFOAM v2512, run with the verification
driver of the companion study (local case `~/claude-runs/gallery-data/tube_L1`,
reconstructed). The quasi-monolithic fields of the paper's level-1 run were not
kept; on this mesh the two couplings differ by at most 1.2 % in the monitored
quantities (Table `tab:tube3d_consistency`), which is not visible at the scale of
the image.

All files here are on the undeformed geometry (mm): fluid patches with `p`
(Pa, rho = 1000 kg/m^3 times the kinematic pressure) and `disp` (fluid mesh
motion), solid patches with `disp` (D) and `ur` (radial displacement).
Wall and fluid mesh are warped by the same factor (10), so the fluid follows
the wall.

Rebuild:

    PV=/Applications/ParaView-6.1.1.app/Contents/bin/pvbatch
    S=figures/scripts/paraview/tube3d
    $PV $S/extract.py CASE/case.foam INIT/case.foam paper-data/tube3d_field --time 0.004
    $PV $S/render.py paper-data/tube3d_field paper-data/tube3d_field/render.png --width 3600 --height 1400
    python3 figures/scripts/tube3d_field.py

`INIT` is a directory holding only links to the case's `constant/` and
`system/` and an empty `case.foam`, so that the reader returns the initial
fluid mesh. The scripts are those of the companion paper's perspective tube
figure (camera `camera.json`).
