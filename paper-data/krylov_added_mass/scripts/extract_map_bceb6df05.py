#!/usr/bin/env python3
"""Map rows of krylov_added_mass_runs.csv and krylov_added_mass_summary.csv from the quasi-monolithic runs of the two
robustness maps on solids4foam bceb6df05 (Mac Studio, serial, first launch of each cell).

Usage: extract_map_bceb6df05.py RUNS   (RUNS: the run archive of ../../bceb6df05/README.md)
The parser and the statistics are those of extract_krylov.py; the fill-in rows are left as they are. The map rows of the
earlier builds are kept in krylov_added_mass_runs_maps_earlier_builds.csv.
"""
import ast, csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = HERE.parent
CSV, OLD = TOP / "krylov_added_mass_runs.csv", TOP / "krylov_added_mass_runs_maps_earlier_builds.csv"
SUMMARY = TOP / "krylov_added_mass_summary.csv"
RUNS = Path(sys.argv[1])
SERIES = {"ring": "ring-map-bceb6df05-mac", "collapsible": "coll-map-bceb6df05-mac"}

tree = ast.parse((HERE / "extract_krylov.py").read_text())
keep = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) or
        (isinstance(n, ast.Assign) and any(getattr(t, "id", "").startswith(("re_", "RING_")) for t in n.targets)
         and not any(getattr(t, "id", "") == "RING" for t in n.targets)) or
        (isinstance(n, ast.FunctionDef) and n.name in ("parse", "summarise"))]
ns = {}
exec(compile(ast.Module(body=keep, type_ignores=[]), "extract_krylov.py", "exec"), ns)

lines = CSV.read_text().splitlines(keepends=True)
head = [l for l in lines if l.startswith("#")]
rows = list(csv.DictReader(l for l in lines if not l.startswith("#")))
cols = list(rows[0])

new = []
for d in sorted(RUNS.glob("f8-ringmap-qm-*")) + sorted(RUNS.glob("f8-coll-qm-*")):
    if not d.is_dir():
        continue
    dt = json.loads((d / "wp3_case.json").read_text())["deltaT"]
    steps, ex, lf = ns["parse"](d / "log.solids4Foam")
    r = {"run": d.name[3:], "exec_s": ex, "linear_failures": lf, "dt": dt}
    m = re.fullmatch(r"f8-ringmap-qm-(\w+)-n(\d+)", d.name)
    if m:
        lv, rf = m.group(1), ns["RING_RHO_F"][m.group(1)]
        r.update(case="ring", level=lv, steps_per_period=int(m.group(2)), rho_s=ns["RING_RHO_S"], rho_f=rf,
                 rho_ratio=ns["RING_RHO_S"] / rf, m_star=ns["RING_MSTAR"][lv])
    else:
        rho = float(d.name.split("rho")[1])
        r.update(case="collapsible", rho_s=rho, rho_f=1.0, rho_ratio=rho)
    r.update(ns["summarise"](steps)); r["series"] = SERIES[r["case"]]
    new.append({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})

old = [r for r in rows if re.match("(ring|coll)-map-(?!bceb6df05)", r["series"])]
if old:
    with open(OLD, "w", newline="") as f:
        f.writelines(l for l in head if l.startswith(("# Krylov", "# ring:", "# collapsible:")))
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(old)
rows = new + [r for r in rows if "-map-" not in r["series"]]
with open(CSV, "w", newline="") as f:
    f.write(head[0])
    f.write("# ring and collapsible map (series *-map-bceb6df05-mac): solids4foam bceb6df05 (per-block Newton test), Mac Studio, serial, first launch"
            " of each cell; ring factor-2 mesh, 2 periods; collapsible fluid level 2, 640x8 wall via AMI, t <= 0.75 s, initial Poiseuille flow.\n")
    f.writelines(l for l in head if l.startswith("# fill-in"))
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)

S = list(csv.DictReader(open(SUMMARY)))
out = []
for s in S:
    if s["case"] not in SERIES:
        out.append(s); continue
    m = [r for r in new if r["case"] == s["case"] and (
        (s["case"] == "ring" and str(r["steps_per_period"]) == s["setting"].split()[0] and r["m_star"] == s["m_star"]) or
        (s["case"] == "collapsible" and float(r["dt"]) == float(s["dt"]) and float(r["rho_ratio"]) == float(s["rho_s/rho_f"])))]
    if s["setting"].startswith("fixed") or not m:
        out.append(s); continue
    out.append(dict(s, **{k: m[0][k] for k in s if k in m[0] and k != "dt"}))
with open(SUMMARY, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(S[0]), lineterminator="\n"); w.writeheader(); w.writerows(out)
print(len(new), "map rows,", len(old), "earlier rows moved,", len(rows), "rows")
