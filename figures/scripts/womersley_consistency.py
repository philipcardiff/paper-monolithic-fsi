"""Pulsatile tube: quasi-monolithic minus Robin-Neumann (coloured) and IQN-ILS minus
Robin-Neumann (grey, the largest of the four quantities) against mesh factor (200 steps
per period) and steps per period (factor-2 mesh).
Data: paper-data/bceb6df05/womersley.csv."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[2]
val = {(r["coupling"], int(r["factor"]), int(r["steps_per_period"])): r
       for r in csv.DictReader(open(root / "paper-data/bceb6df05/womersley.csv"))
       if r["series"] == "full amplitude" and r["pressure_condition"] != "acceleration only"}
qoi = {"wallMid_amp": ("wall amplitude", "o", "-", "tab:red"),
       "wallMid_phase": ("wall phase (rad)", "s", "--", "tab:blue"),
       "flow_amp": ("flow-rate amplitude", "^", "-.", "tab:green"),
       "attenuation": ("attenuation", "D", ":", "tab:purple")}
panels = [("mesh refinement factor", [(1, 1, 200), (2, 2, 200), (4, 4, 200)]),
          ("steps per period", [(n, 2, n) for n in (50, 100, 200, 400)])]


def diff(a, q, c):
    return abs(float(val[(a,) + c][q]) - float(val[("rn",) + c][q]))


plt.rcParams.update({"font.size": 8, "font.family": "serif"})
fig, ax = plt.subplots(1, 2, figsize=(5.02, 2.70), constrained_layout=True, sharey=True)
for a, (xlabel, cells) in zip(ax, panels):
    x = [c[0] for c in cells]
    a.fill_between(x, 1e-7, [max(diff("iqn", q, c[1:]) for q in qoi) for c in cells], color="0.88", lw=0,
                   label="|IQN-ILS $-$ Robin–Neumann| (largest)")
    for q, (lab, m, ls, col) in qoi.items():
        a.loglog(x, [diff("qm", q, c[1:]) for c in cells], color=col, marker=m, ls=ls, lw=1, ms=4, label=lab)
    a.set_xticks(x); a.set_xticklabels([str(v) for v in x]); a.minorticks_off()
    a.set(xlabel=xlabel, ylim=(3e-5, 1.5e-3))
ax[0].set(ylabel="|QM $-$ Robin–Neumann|", title="(a) 200 steps per period")
ax[1].set(title="(b) factor-2 mesh")
h, lab = ax[1].get_legend_handles_labels()
order = [i for i, s in enumerate(lab) if "IQN" not in s] + [i for i, s in enumerate(lab) if "IQN" in s]
fig.legend([h[i] for i in order], [lab[i] for i in order], fontsize=8, frameon=False, loc="outside lower center", ncol=2)
fig.savefig(root / "figures/womersleyTube-consistency.pdf")
