#!/usr/bin/env python3
"""Block-replacement attribution of the quasi-monolithic preconditioner error.

Inputs (PETSc binary, serial dump from one Newton iteration of the coupled solve):
  A.bin  explicit Newton operator J  (-ksp_view_mat_explicit; FD of the residual, as used by JFNK)
  P.bin  approximate Jacobian J~     (-ksp_view_pmat; the preconditioning matrix)
  b.bin  right-hand side             (-ksp_view_rhs)
Layout (serial): [fluid cells x (u, v[, w], p)] then [solid cells x (u, v[, w])].

For each hybrid preconditioning matrix M (J~ with one or more blocks replaced by the exact
blocks of J) we run left-preconditioned restarted GMRES on J x = b with M^{-1} applied by an
exact sparse LU, and record the iterations to reduce the preconditioned residual by rtol
(the PETSc default test used by the solver). Exact LU of each M removes every field-split
approximation, so the counts measure only how well the *matrix* M models J.

Usage: analyse_jacobian.py DUMP_DIR --nf NF --ns NS [--dim 2] [--rtol 1e-4] [--eig]
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

sys.path.insert(0, "/opt/petsc/3.24/lib/petsc/bin")
import PetscBinaryIO  # noqa: E402


def load(path, kind):
    io = PetscBinaryIO.PetscBinaryIO()
    objs = io.readBinaryFile(str(path), mattype="scipy.sparse")
    obj = objs[-1]  # last solve if several were appended
    if kind == "mat":
        return sp.csr_matrix(obj)
    return np.asarray(obj, dtype=float)


def gmres_left(A, b, Minv, rtol=1e-4, restart=200, maxit=3000, right=False):
    """Restarted GMRES (MGS). left: minimise ||M^-1 r|| (PETSc default test);
    right: minimise the true residual ||r|| (test on the true residual)."""
    if right:
        return gmres_right(A, b, Minv, rtol, restart, maxit)
    n = b.size
    x = np.zeros(n)
    r = Minv(b - A @ x)
    beta0 = np.linalg.norm(r)
    hist, it = [1.0], 0
    while it < maxit:
        beta = np.linalg.norm(r)
        V = np.zeros((n, restart + 1)); H = np.zeros((restart + 1, restart))
        V[:, 0] = r / beta
        g = np.zeros(restart + 1); g[0] = beta
        cs = np.zeros(restart); sn = np.zeros(restart)
        for j in range(restart):
            w = Minv(A @ V[:, j])
            for i in range(j + 1):
                H[i, j] = w @ V[:, i]; w -= H[i, j] * V[:, i]
            H[j + 1, j] = np.linalg.norm(w)
            if H[j + 1, j] > 0:
                V[:, j + 1] = w / H[j + 1, j]
            for i in range(j):
                t = cs[i] * H[i, j] + sn[i] * H[i + 1, j]
                H[i + 1, j] = -sn[i] * H[i, j] + cs[i] * H[i + 1, j]; H[i, j] = t
            d = np.hypot(H[j, j], H[j + 1, j])
            cs[j], sn[j] = H[j, j] / d, H[j + 1, j] / d
            H[j, j] = d; H[j + 1, j] = 0.0
            g[j + 1] = -sn[j] * g[j]; g[j] = cs[j] * g[j]
            it += 1
            res = abs(g[j + 1]) / beta0
            hist.append(res)
            if res < rtol or it >= maxit:
                y = np.linalg.solve(H[:j + 1, :j + 1], g[:j + 1])
                x += V[:, :j + 1] @ y
                return it, hist, x
        y = np.linalg.solve(H[:restart, :restart], g[:restart])
        x += V[:, :restart] @ y
        r = Minv(b - A @ x)
    return it, hist, x


def gmres_right(A, b, Minv, rtol, restart, maxit):
    n = b.size; x = np.zeros(n); r = b.copy(); beta0 = np.linalg.norm(b); it = 0; hist = [1.0]
    while it < maxit:
        beta = np.linalg.norm(r)
        V = np.zeros((n, restart + 1)); Z = np.zeros((n, restart)); H = np.zeros((restart + 1, restart))
        V[:, 0] = r / beta; g = np.zeros(restart + 1); g[0] = beta
        cs = np.zeros(restart); sn = np.zeros(restart)
        for j in range(restart):
            Z[:, j] = Minv(V[:, j]); w = A @ Z[:, j]
            for i in range(j + 1):
                H[i, j] = w @ V[:, i]; w -= H[i, j] * V[:, i]
            H[j + 1, j] = np.linalg.norm(w)
            if H[j + 1, j] > 0:
                V[:, j + 1] = w / H[j + 1, j]
            for i in range(j):
                t = cs[i] * H[i, j] + sn[i] * H[i + 1, j]
                H[i + 1, j] = -sn[i] * H[i, j] + cs[i] * H[i + 1, j]; H[i, j] = t
            d = np.hypot(H[j, j], H[j + 1, j]); cs[j], sn[j] = H[j, j] / d, H[j + 1, j] / d
            H[j, j] = d; H[j + 1, j] = 0.0; g[j + 1] = -sn[j] * g[j]; g[j] = cs[j] * g[j]
            it += 1; res = abs(g[j + 1]) / beta0; hist.append(res)
            if res < rtol or it >= maxit or j == restart - 1:
                y = np.linalg.solve(H[:j + 1, :j + 1], g[:j + 1]); x += Z[:, :j + 1] @ y
                if res < rtol or it >= maxit:
                    return it, hist, x
                break
        r = b - A @ x
    return it, hist, x


def blocks(n_f, n_s):
    f = np.arange(n_f); s = np.arange(n_f, n_f + n_s)
    return f, s


def hybrid(P, A, f, s, replace):
    """Return P with the listed blocks ('ff','fs','sf','ss','mm','mp','pm','pp') taken from A."""
    M = P.tolil(copy=True)
    A = A.tocsr()
    idx = {"f": f, "s": s}
    for blk in replace:
        r, c = idx[blk[0]], idx[blk[1]]
        sub = A[r][:, c]
        M[np.ix_(r, c)] = sub
    return M.tocsc()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--nf", type=int, required=True, help="fluid cells")
    ap.add_argument("--ns", type=int, required=True, help="solid cells")
    ap.add_argument("--dim", type=int, default=2)
    ap.add_argument("--rtol", type=float, default=1e-4)
    ap.add_argument("--side", choices=["left", "right"], default="right")
    ap.add_argument("--eig", action="store_true", help="dense spectrum of J~_ss^-1 J_ss")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    d = Path(a.dump)
    A = load(d / "A.bin", "mat"); P = load(d / "P.bin", "mat"); b = load(d / "b.bin", "vec")
    nfd = a.nf * (a.dim + 1); nsd = a.ns * a.dim
    assert A.shape[0] == nfd + nsd == P.shape[0] == b.size, (A.shape, P.shape, b.size, nfd, nsd)
    f, s = blocks(nfd, nsd)
    out = {"n": int(A.shape[0]), "nnz_A": int(A.nnz), "nnz_P": int(P.nnz), "nf": a.nf, "ns": a.ns}
    # relative block errors ||J_blk - J~_blk||_F / ||J_blk||_F
    errs = {}
    for name, (r, c) in {"ff": (f, f), "fs": (f, s), "sf": (s, f), "ss": (s, s)}.items():
        Ab, Pb = A[r][:, c], P[r][:, c]
        na = spla.norm(Ab)
        errs[name] = float(spla.norm(Ab - Pb) / na) if na > 0 else None
    out["rel_block_error_F"] = errs
    cases = {
        "J~ (all approximate)": [],
        "exact ss": ["ss"],
        "exact ff": ["ff"],
        "exact coupling fs+sf": ["fs", "sf"],
        "exact ff+coupling": ["ff", "fs", "sf"],
        "exact ss+coupling": ["ss", "fs", "sf"],
        "exact ff+ss": ["ff", "ss"],
        "exact J": ["ff", "fs", "sf", "ss"],
    }
    res = {}
    for name, rep in cases.items():
        M = hybrid(P, A, f, s, rep)
        t0 = time.time()
        lu = spla.splu(M, permc_spec="COLAMD")
        it, hist, x = gmres_left(A, b, lu.solve, rtol=a.rtol, right=(a.side == "right"))
        true_rel = float(np.linalg.norm(b - A @ x) / np.linalg.norm(b))
        res[name] = {"iters": it, "true_rel_res": true_rel, "secs": round(time.time() - t0, 2)}
        print(f"{name:28s} iters={it:5d} true_rel_res={true_rel:.2e}", flush=True)
    out["gmres_exactLU"] = res
    if a.eig:
        Jss = A[s][:, s].toarray(); Pss = P[s][:, s].toarray()
        ev = np.linalg.eigvals(np.linalg.solve(Pss, Jss))
        out["eig_Pss_inv_Jss"] = {"min_abs": float(np.min(np.abs(ev))), "max_abs": float(np.max(np.abs(ev))),
                                  "min_re": float(ev.real.min()), "max_re": float(ev.real.max()),
                                  "ratio_abs": float(np.max(np.abs(ev)) / np.min(np.abs(ev)))}
        np.save(d / "eig_Pss_inv_Jss.npy", ev)
        print("eig(J~ss^-1 Jss):", out["eig_Pss_inv_Jss"])
    js = json.dumps(out, indent=1)
    (Path(a.out) if a.out else d / f"attribution_{a.side}.json").write_text(js)
    print(js)


if __name__ == "__main__":
    main()
