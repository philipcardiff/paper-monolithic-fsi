#!/usr/bin/env python3
"""Parse a solids4Foam quasi-monolithic log: per-step Newton and Krylov counts, failures.

Usage: parse_qm_log.py log.solids4Foam [--csv out.csv]
Counts only the coupled (UpU) SNES; the mesh-motion SNES (D) is separated by the
'Solving the fluid-solid' / time headers when present, otherwise by SNES residual scale.
"""
import re, sys, csv, statistics as st

def parse(path):
    steps, cur = [], None
    in_coupled = False
    for line in open(path, errors="replace"):
        m = re.match(r"^Time = ([0-9.eE+-]+)", line)
        if m:
            cur = {"t": float(m.group(1)), "newton": 0, "ksp": [], "snes_reason": None, "ksp_fail": 0}
            steps.append(cur); in_coupled = False; continue
        if "Solving the momentum equation for D" in line:
            in_coupled = False
        if cur is None:
            continue
        if "Linear solve did not converge" in line and in_coupled:
            cur["ksp_fail"] += 1
        m = re.search(r"Linear solve (?:converged|did not converge) due to \S+ iterations (\d+)", line)
        if m and in_coupled:
            cur["ksp"].append(int(m.group(1)))
        m = re.search(r"Nonlinear solve (converged|did not converge) due to (\S+) iterations (\d+)", line)
        if m and in_coupled:
            cur["snes_reason"] = m.group(2); cur["newton"] = int(m.group(3)); in_coupled = False
        if "Solving the monolithic momentum-continuity system" in line:
            in_coupled = True
    return steps

if __name__ == "__main__":
    steps = parse(sys.argv[1])
    done = [s for s in steps if s["snes_reason"]]
    ks = [k for s in done for k in s["ksp"]]
    nw = [s["newton"] for s in done]
    print(f"steps={len(done)} newton/step mean={st.mean(nw) if nw else 0:.3f} max={max(nw) if nw else 0} "
          f"krylov/newton mean={st.mean(ks) if ks else 0:.1f} median={st.median(ks) if ks else 0} max={max(ks) if ks else 0} "
          f"ksp_fail={sum(s['ksp_fail'] for s in done)} last_t={done[-1]['t'] if done else None} "
          f"reasons={sorted(set(s['snes_reason'] for s in done))}")
    if "--csv" in sys.argv:
        with open(sys.argv[sys.argv.index("--csv") + 1], "w", newline="") as f:
            w = csv.writer(f); w.writerow(["t", "newton", "krylov_per_newton", "snes_reason"])
            for s in done:
                w.writerow([s["t"], s["newton"], " ".join(map(str, s["ksp"])), s["snes_reason"]])
