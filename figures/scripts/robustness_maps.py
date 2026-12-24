#!/usr/bin/env python3
"""Robustness maps of the ring and of the collapsible channel (figures/robustness-{ring,collapsible}-map.pdf).

Each cell of the grid (ring: steps per period x added-mass level; collapsible channel: time step x density ratio)
holds the four couplings side by side, in a fixed order and shape: Aitken (square), IQN-ILS (triangle),
Robin-Neumann (diamond) open, quasi-monolithic (circle) filled.
The outcome is given by the drawing of the marker and by its label, so it can be read without colour:
  completed in every launch: plain marker, labelled with the mean iterations per step (middle of the launches);
  marginal:                  half-filled marker, labelled "completed launches/launches";
  failed in every launch:    crossed marker, labelled "0/launches".
Data: paper-data/bceb6df05/ring_map.csv and collapsible_cells.csv.
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
FAILED, MARGINAL, NOT_APPLICABLE = "#d03b3b", "#1c5cab", "#a3a29c"
COUPLINGS = [("aitken", "Aitken", "s"), ("iqn", "IQN-ILS", "^"), ("rn", "Robin–Neumann", "D"),
             ("qm", "Quasi-monolithic", "o")]
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "paper-data/bceb6df05"


def read_ring():
    """{(coupling, steps per period, level): (launches, completed launches, mean iterations)}"""
    out = {}
    for r in csv.DictReader(open(DATA / "ring_map.csv")):
        if r["pressure_condition"] != "zero gradient":
            out[r["coupling"], int(r["steps_per_period"]), r["level"]] = \
                (int(r["launches"]), int(r["completed"]), float(r["iterations_mean"]))
    return out


def read_collapsible():
    out = {}
    for r in csv.DictReader(open(DATA / "collapsible_cells.csv")):
        if r["study"] == "map" and r["pressure_condition"] != "acceleration only":
            mean = 0.5 * (float(r["iterations_mean_min"]) + float(r["iterations_mean_max"])) if r["iterations_mean_min"] else None
            out[r["coupling"], float(r["dt"]), float(r["density_ratio"])] = (int(r["launches"]), int(r["completed"]), mean)
    return out


def marker(ax, x, y, shape, kind, filled, size=8):
    col = {"pass": INK, "marginal": MARGINAL, "failed": FAILED, "n/a": NOT_APPLICABLE}[kind]
    if kind == "marginal":
        ax.plot([x], [y], marker=shape, ms=size, mew=1.3, linestyle="none", zorder=3, fillstyle="bottom",
                color=col, markerfacecoloralt="white")
    else:
        ax.plot([x], [y], marker=shape, ms=size, mew=1.3, linestyle="none", zorder=3, color=col,
                mfc=col if filled else "none")
    if kind == "failed":
        ax.plot([x], [y], marker="x", ms=size + 2, mew=1.1, color=col, linestyle="none", zorder=4)


def draw(data, xs, ys, xtick, ylab, xlabel, ylabel, out, missing):
    fig, ax = plt.subplots(figsize=(5.9, 0.62 * len(ys) + 1.6))
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            for k, (c, _, shape) in enumerate(COUPLINGS):
                px = i + (-0.345, -0.115, 0.115, 0.345)[k]
                if (c, x, y) not in data:
                    kind, label = "n/a", "–"
                else:
                    n, ok, mean = data[c, x, y]
                    kind = "pass" if ok == n else "marginal" if ok else "failed"
                    label = (f"{mean:.1f}" if c == "qm" else f"{mean:.0f}") if ok == n else f"{ok}/{n}"
                marker(ax, px, j, shape, kind, c == "qm")
                ax.text(px, j - 0.3, label, ha="center", va="top", fontsize=8,
                        color={"failed": FAILED, "marginal": MARGINAL}.get(kind, MUTED))
    ax.set_xticks(range(len(xs)), xtick)
    ax.set_yticks(range(len(ys)), ylab)
    ax.set_xlim(-0.55, len(xs) - 0.45)
    ax.set_ylim(-0.75, len(ys) - 0.4)
    for i in range(len(xs) - 1):
        ax.axvline(i + 0.5, color=GRID, lw=0.8, zorder=0)
    for j in range(len(ys) - 1):
        ax.axhline(j + 0.35, color=GRID, lw=0.8, zorder=0)
    ax.tick_params(length=0, labelsize=8, colors=INK)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel(xlabel, fontsize=9, color=INK)
    ax.set_ylabel(ylabel, fontsize=9, color=INK)
    height = fig.get_figheight()
    fig.tight_layout(rect=(0, 0.55 / height, 1, 1))

    # Legend in two rows: couplings, then outcomes
    leg = fig.add_axes([0, 0, 1, 0.55 / height])
    leg.axis("off")
    leg.set_xlim(0, 5.9)
    leg.set_ylim(0, 0.55)

    def entry(x, y, shape, kind, filled, text):
        marker(leg, x, y, shape, kind, filled, 7)
        leg.text(x + 0.12, y, text, fontsize=8, va="center", color=INK)

    for x, (c, name, shape) in zip((0.95, 1.85, 2.85, 4.15), COUPLINGS):
        entry(x, 0.41, shape, "pass", c == "qm", name)
    row = [("failed", "failed in every launch")]
    if any(0 < ok < n for n, ok, _ in data.values()):
        row.insert(0, ("marginal", "marginal (completed/launches)"))
    if missing:
        row.append(("n/a", "not applicable"))
    x = 0.55 if len(row) == 3 else 2.5
    for kind, text in row:
        entry(x, 0.14, "D" if kind == "n/a" else "s", kind, False,
              text if len(row) == 3 else "failed (completed/launches)")
        x += 0.42 + 0.063 * len(text)
    fig.savefig(ROOT / "figures" / out)
    print("written", out)


levels = ["weak", "moderate", "strong", "extended"]
steps = [12, 25, 50, 100, 200]
draw(read_ring(), steps, levels, [str(s) for s in steps],
     [f"{lv}\n$m^{{*}} = {m}$" for lv, m in zip(levels, ("0.1", "1", "10", "100"))],
     "Time steps per period", "Added-mass level", "robustness-ring-map.pdf", missing=False)
dts, ratios = [0.025, 0.0125, 0.00625, 0.003125], [10.0, 1.0, 0.1, 0.01, 0.0]
draw(read_collapsible(), dts, ratios, [f"{x:g}" for x in dts], [f"{y:g}" for y in ratios],
     r"$\Delta t$ (s)", r"$\rho_s/\rho_f$", "robustness-collapsible-map.pdf", missing=True)
