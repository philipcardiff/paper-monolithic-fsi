"""ringAddedMass: (a) wet/dry frequency-ratio error against mesh factor at 100
steps per period, quasi-monolithic and IQN-ILS, both with the interface pressure
gradient from the normal momentum equation, and IQN-ILS with a zero gradient
(strong level); (b) amplitude loss per period against steps per period on the
factor-2 mesh, strong level, with the dry ring and Robin-Neumann.
Data: paper-data/bceb6df05/ring_studies.csv."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[2]
rows = [r for r in csv.DictReader(open(root / "paper-data/bceb6df05/ring_studies.csv"))
        if r["study"] in ("accuracy", "dry") and not r["solid_interface"]]
plt.rcParams.update({"font.size": 8, "font.family": "serif"})
fig, ax = plt.subplots(1, 2, figsize=(5.02, 3.35), constrained_layout=True,
                       gridspec_kw={"width_ratios": [1.35, 1]})


def series(key, x, **want):
    q = sorted((int(r[x]), abs(float(r[key])) * 100) for r in rows if all(r[k] == v for k, v in want.items()))
    return [a for a, _ in q], [b for _, b in q]


QM = dict(coupling="monolithic")
FULL = dict(coupling="iqnils", pressure_condition="full")
ZERO = dict(coupling="iqnils", pressure_condition="zero gradient")
for lvl, c in {"weak": "tab:green", "moderate": "tab:blue", "strong": "tab:red"}.items():
    for sel, name, kw in ((QM, "QM", dict(marker="o", ls="-")), (FULL, "IQN-ILS", dict(marker="s", ls="--", mfc="white"))):
        f, e = series("ratio_error", "factor", level=lvl, steps_per_period="100", **sel)
        ax[0].loglog(f, e, color=c, ms=4, lw=1, label=f"{name}, {lvl}", **kw)
f, e = series("ratio_error", "factor", level="strong", steps_per_period="100", **ZERO)
ax[0].loglog(f, e, color="0.45", marker="v", ls=":", lw=1.2, ms=4, mfc="white", label="IQN-ILS,\nzero grad., strong")
ax[0].loglog([1, 4], [4e-4, 4e-4 / 16], color="0.4", lw=0.7, ls=(0, (1, 3)))
ax[0].text(1.05, 8e-5, "slope 2", fontsize=8, color="0.3")
ax[0].set(xlabel="mesh refinement factor", ylabel="|ratio error| (%)", title="(a)")
ax[0].set_xticks([1, 2, 4]); ax[0].set_xticklabels(["1", "2", "4"]); ax[0].minorticks_off()
ax[0].legend(fontsize=8, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.45, -0.2),
             columnspacing=0.8, handlelength=1.8, labelspacing=0.3)

for sel, kw in ((dict(kind="dry"), dict(color="k", marker="x", ms=6, label="dry ring")),
                (dict(QM, level="strong"), dict(color="tab:red", marker="o", ms=4, mfc="none", label="QM")),
                (dict(FULL, level="strong"), dict(color="tab:blue", marker="s", ls="--", ms=5, mfc="none", label="IQN-ILS")),
                (dict(coupling="robin"), dict(color="tab:purple", marker="^", ls="-.", ms=6, mfc="none", label="Robin–Neumann")),
                (dict(ZERO, level="strong"), dict(color="0.45", marker="v", ls=":", ms=4, mfc="white", label="IQN-ILS, zero grad."))):
    s, l = series("loss_per_period", "steps_per_period", factor="2", **sel)
    ax[1].loglog(s, l, lw=1, **kw)
ax[1].set(xlabel="steps per period", ylabel="amplitude loss per period (%)", title="(b) strong level")
ax[1].set_xticks([25, 50, 100]); ax[1].set_xticklabels(["25", "50", "100"]); ax[1].minorticks_off()
ax[1].legend(fontsize=8, frameon=False, ncol=1, loc="upper center", bbox_to_anchor=(0.45, -0.2), handlelength=1.8,
             labelspacing=0.3)
fig.savefig(root / "figures/ringAddedMass-accuracy.pdf")
