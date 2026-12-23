#!/usr/bin/env python3
"""Fill-in rows of krylov_added_mass_runs.csv from the bceb6df05 reruns (PR #134, Philip's decision 3, 23 Dec 2026).

Reads fillin_bceb6df05/runs/<id>/log.solids4Foam.gz (and wp3_case.json) and replaces the rows of the series
fillin-6799cb75a-mac in krylov_added_mass_runs.csv by rows of the series fillin-bceb6df05-xenosim. Same parser and
statistics as extract_krylov.py (parse/summarise imported from it without running its main part). The superseded
6799cb75a rows are kept in krylov_added_mass_runs_fillin_6799cb75a.csv. The map rows (ring-map-*, coll-map-*) are
left as they are: the maps are rerun on bceb6df05 separately (Philip's robustness-map update).

Usage: extract_fillin_bceb6df05.py   (run from anywhere; writes next to the CSV)
"""
import ast, csv, gzip, json, re, shutil, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
CSV = TOP / "krylov_added_mass_runs.csv"
OLD = TOP / "krylov_added_mass_runs_fillin_6799cb75a.csv"
RUNS = TOP / "fillin_bceb6df05" / "runs"
SERIES_OLD, SERIES_NEW = "fillin-6799cb75a-mac", "fillin-bceb6df05-xenosim"

# parse() and summarise() of extract_krylov.py, taken from its source without executing the module body
src = (HERE / "extract_krylov.py").read_text()
tree = ast.parse(src)
keep = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) or
        (isinstance(n, ast.Assign) and any(getattr(t, "id", "").startswith("re_") for t in n.targets)) or
        (isinstance(n, ast.FunctionDef) and n.name in ("parse", "summarise"))]
ns = {}
exec(compile(ast.Module(body=keep, type_ignores=[]), "extract_krylov.py", "exec"), ns)

RING_RHO_F = {"weak": 14.0, "moderate": 140.0, "strong": 1400.0, "extended": 14000.0}
RING_RHO_S = 1000.0
RING_MSTAR = {"weak": 0.1008, "moderate": 1.008, "strong": 10.08, "extended": 100.8}

lines = CSV.read_text().splitlines(keepends=True)
head = [l for l in lines if l.startswith("#")]
old_rows = list(csv.DictReader(l for l in lines if not l.startswith("#")))
cols = list(old_rows[0].keys())

new = []
for d in sorted(RUNS.iterdir()):
    lg = d / "log.solids4Foam.gz"
    if not d.is_dir() or not lg.exists():
        continue
    meta = json.loads((d / "wp3_case.json").read_text())
    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as t:
        t.write(gzip.open(lg, "rt", errors="replace").read())
    steps, ex, lf = ns["parse"](t.name)
    Path(t.name).unlink()
    m = re.fullmatch(r"ring-(fixeddt0\.1|n25)-(\w+)", d.name)
    if m:
        level = m.group(2)
        r = {"case": "ring", "run": d.name, "level": level,
             "steps_per_period": round(2 * 3.141592653589793 / meta["omega_exact"] / meta["deltaT"], 2),
             "dt": meta["deltaT"], "rho_s": RING_RHO_S, "rho_f": RING_RHO_F[level],
             "rho_ratio": RING_RHO_S / RING_RHO_F[level], "m_star": RING_MSTAR[level], "exec_s": ex, "linear_failures": lf}
    else:
        m = re.fullmatch(r"coll-L1-(fd|compact)-rho([0-9.]+)", d.name)
        if not m:
            continue
        rho = float(m.group(2))
        r = {"case": "collapsible-L1-" + m.group(1), "run": d.name, "level": "", "steps_per_period": "",
             "dt": meta.get("deltaT", 0.00625), "rho_s": rho, "rho_f": 1.0, "rho_ratio": rho, "m_star": "",
             "exec_s": ex, "linear_failures": lf}
    r.update(ns["summarise"](steps))
    r["series"] = SERIES_NEW
    new.append(r)

superseded = [r for r in old_rows if r["series"] == SERIES_OLD]
if superseded:   # first run: keep the 6799cb75a rows in their own file
    with open(OLD, "w", newline="") as f:
        f.write("# Superseded fill-in rows (solids4foam 6799cb75a, Mac Studio, scaled-norm Newton test), kept for the record;\n"
                "# replaced in krylov_added_mass_runs.csv by the bceb6df05 reruns (series fillin-bceb6df05-xenosim, PR #134).\n")
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(superseded)
rows = [r for r in old_rows if r["series"] not in (SERIES_OLD, SERIES_NEW)] + new
head = [l for l in head if "fill-in (series" not in l] + [
    "# fill-in (series fillin-bceb6df05-xenosim): solids4foam bceb6df05 (paper build, per-block Newton test), Xenosim, serial, 1 core per run;"
    " set-up of the 6 Dec fill-in (wp3_setup.py, 6799cb75a tutorials) with solidJacobian explicit and momentumBalanceWallPressure yes"
    " (fillin_bceb6df05/README.md); ring factor-2 at fixed dt 0.1 s and at 25 steps/period; collapsible level 1, 80x8 wall, dt 0.00625 s,"
    " t <= 0.3 s, initial Poiseuille flow, compact and coloured FD solid blocks. Earlier 6799cb75a fill-in rows: krylov_added_mass_runs_fillin_6799cb75a.csv.\n"]
with open(CSV, "w", newline="") as f:
    f.writelines(head)
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})
print(f"{len(new)} bceb6df05 fill-in rows, {len(superseded)} 6799cb75a rows moved, {len(rows)} rows -> {CSV}")
