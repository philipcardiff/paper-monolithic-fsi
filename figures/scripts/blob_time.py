"""blobInTreacle temporal self-convergence at t = 1 s, factor-1 mesh: successive
change in u_x(A) and in the l2 norm of the interface position against the time
step, quasi-monolithic (Newton tolerance 1e-8, Krylov 1e-6) and IQN-ILS (1e-6 on
the smaller residual measure, interface pressure gradient from the normal
momentum equation). Data: paper-data/bceb6df05/half_cylinder.csv."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[2]
data = [r for r in csv.DictReader(open(root / "paper-data/bceb6df05/half_cylinder.csv"))
        if r["study"] == "time" and r["ux_change"] and r["tolerance"] != "1e-7"]
plt.rcParams.update({"font.size": 8, "font.family": "serif"})
fig, ax = plt.subplots(1, 2, figsize=(5.31, 2.48), constrained_layout=True)
for cond, name, kw in (("normal momentum", "quasi-monolithic", dict(marker="o", ls="-", color="tab:blue")),
                       ("full", "IQN-ILS", dict(marker="s", ls="--", mfc="white", color="tab:red"))):
    rows = [r for r in data if r["pressure_condition"] == cond]
    dt = [float(r["case"][2:]) for r in rows]
    for a, key in zip(ax, ("ux_change", "interface_change")):
        a.loglog(dt, [float(r[key]) for r in rows], ms=4, lw=1, label=name, **kw)
for a, lab in zip(ax, (r"change in $u_x$(A) (m)", r"change in interface position (m)")):
    x = [0.03125, 0.125]
    y0 = 3e-6 if lab.startswith("change in $u") else 1.5e-5
    a.loglog(x, [y0, y0 * 16], color="0.4", lw=0.8)
    a.text(0.05, y0 * 5, "2", fontsize=8, color="0.4")
    a.set_xlabel(r"$\Delta t$ (s)")
    a.set_xticks([0.015625, 0.03125, 0.0625, 0.125])
    a.set_xticklabels(["1/64", "1/32", "1/16", "1/8"])
    a.minorticks_off()
    a.set_ylabel(lab)
ax[0].legend(frameon=False)
ax[0].set_title("(a)", loc="left", fontsize=8)
ax[1].set_title("(b)", loc="left", fontsize=8)
fig.savefig(root / "figures/blobInTreacle-time.pdf")
