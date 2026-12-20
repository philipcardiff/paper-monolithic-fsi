#!/usr/bin/env python3
"""Per-block (paper-build default, #825) against scaled-norm Newton test (s4f_block_convergence false), same set-ups.
Reads runs.csv (default-test reruns) and scaled_test/runs.csv (scaled-norm reruns; only the rows whose set-up adds
s4f_block_convergence "false"), writes newton_test_comparison.csv.  Usage: newton_test_comparison.py [DATADIR]
"""
import csv, sys
from pathlib import Path

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
rd = lambda p: {r["run"]: r for r in csv.DictReader(l for l in open(p) if not l.startswith("#"))}
blk, scl = rd(D / "runs.csv"), rd(D / "scaled_test" / "runs.csv")
keys = ("steps", "newton_per_step", "krylov_per_newton", "krylov_cap_hits", "exec_s_last")
with open(D / "newton_test_comparison.csv", "w", newline="") as f:
    f.write("# same archived set-up rerun on the paper build with the default per-block Newton test (blk_*) and with the\n"
            "# scaled-norm test of the text (scl_*); times are from shared-node runs (not the timing protocol)\n")
    w = csv.writer(f)
    w.writerow(["run", "solid_block"] + [f"{p}_{k}" for k in keys for p in ("blk", "scl")])
    for run in sorted(scl):
        if 's4f_block_convergence "false"' not in scl[run]["setup_overrides"] or run not in blk:
            continue
        if 's4f_block_convergence "false"' in blk[run]["setup_overrides"]:
            continue  # the run uses the scaled-norm test in both sets (e.g. the tight reference)
        w.writerow([run, blk[run]["solid_block"]] + [r[k] for k in keys for r in (blk[run], scl[run])])
print("written", D / "newton_test_comparison.csv")
