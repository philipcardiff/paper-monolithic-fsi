#!/usr/bin/env python3
"""Krylov iterations per Newton iteration of the quasi-monolithic coupling against the
solid-to-fluid density ratio: (a) ring added-mass problem, (b) collapsible channel.
Input: paper-data/krylov_added_mass/krylov_added_mass_runs.csv (scripts/extract_krylov.py there).
Style as figures/scripts/solid_block_iterations.py."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[2]
data = root / "paper-data/krylov_added_mass/krylov_added_mass_runs.csv"
if not data.exists():  # standalone use next to the CSV
    root = Path(__file__).resolve().parent
    data = root / "krylov_added_mass_runs.csv"
rows = [r for r in csv.DictReader(l for l in open(data) if not l.startswith("#"))]
f = lambda r, k: float(r[k])

plt.rcParams.update({"font.size": 8, "font.family": "serif"})
fig, ax = plt.subplots(1, 2, figsize=(5.90, 3.45), constrained_layout=True)

# (a) ring: rho_s fixed, rho_f varied
ring_map = [r for r in rows if r["case"] == "ring" and r["series"].startswith("ring-map")]
cols = {12: "tab:purple", 25: "tab:blue", 50: "tab:green", 100: "tab:orange", 200: "tab:red"}
for n, c in cols.items():
    pts = sorted((f(r, "rho_ratio"), f(r, "ksp_per_newton_mean"))
                 for r in ring_map if round(f(r, "steps_per_period")) == n)
    ax[0].plot(*zip(*pts), "o-", color=c, ms=2.5, lw=0.8, label=f"{n} steps/period")
fixed = sorted((f(r, "rho_ratio"), f(r, "ksp_per_newton_mean"), f(r, "ksp_per_newton_max"))
               for r in rows if r["run"].startswith("ring-fixeddt0.1-"))
ax[0].plot([p[0] for p in fixed], [p[1] for p in fixed], "s--", color="k", ms=3.5, lw=1.2,
           label=r"fixed $\Delta t = 0.1\,$s")
ax[0].set_xscale("log")
ax[0].set_xlabel(r"$\rho_s/\rho_f$")
ax[0].set_ylabel("Krylov it. per Newton it.")
ax[0].set_ylim(0, 40)
ax[0].set_title(r"(a) ring ($m^{*} = 100.8$ to $0.101$, left to right)", fontsize=8)
ax[0].legend(fontsize=8, frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.45, -0.18), columnspacing=0.8, handlelength=1.6)

# (b) collapsible channel: rho_f fixed, rho_s varied; massless wall at a separate position
X0 = 3e-3
pos = lambda r: f(r, "rho_ratio") or X0
cmap = {0.003125: "tab:blue", 0.00625: "tab:green", 0.0125: "tab:orange", 0.025: "tab:red"}
for dt, c in cmap.items():
    pts = sorted((pos(r), f(r, "ksp_per_newton_mean")) for r in rows
                 if r["case"] == "collapsible" and abs(f(r, "dt") - dt) < 1e-9)
    ax[1].plot(*zip(*pts), "o-", color=c, ms=2.5, lw=0.8, label=rf"level 2, $\Delta t = {dt:g}\,$s")
for case, sty, lab in (("collapsible-L1-compact", dict(marker="^", ls="--", color="0.45"), "level 1, compact"),
                       ("collapsible-L1-fd", dict(marker="s", ls="--", color="k"), "level 1, FD Jacobian")):
    pts = sorted((pos(r), f(r, "ksp_per_newton_mean")) for r in rows if r["case"] == case)
    ax[1].plot(*zip(*pts), ms=3.5, lw=1.2, label=lab, **sty)
ax[1].set_xscale("log")
ax[1].set_xticks([X0, 1e-2, 1e-1, 1, 10])
ax[1].set_xticklabels(["0", r"$10^{-2}$", r"$10^{-1}$", "1", "10"])
ax[1].minorticks_off()
ax[1].axvline(5.5e-3, color="0.7", lw=0.5, ls=":")
ax[1].set_xlabel(r"$\rho_s/\rho_f$ (0: massless wall)")
ax[1].set_ylim(0, 400)
ax[1].set_title("(b) collapsible channel", fontsize=8)
ax[1].legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.18), handlelength=1.6, labelspacing=0.3)
out = root / "figures/krylov-added-mass.pdf" if (root / "figures").is_dir() else root / "krylov-added-mass.pdf"
fig.savefig(out)
print("written", out)
