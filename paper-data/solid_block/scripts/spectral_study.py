#!/usr/bin/env python3
"""Spectral study of the solid block: consistent J_ss (from the explicit matrix-free operator) vs the paper's
compact block P0 = J~_ss, on step-1 dumps of the collapsible channel for several wall thicknesses / moduli.

For each dump: symmetry measures, eigenvalues of P0^{-1} J_ss, the range of the generalised Rayleigh quotient
of the symmetric part (a rigorous bound on Re of the field of values when P0 is symmetric definite), the
bending character of the slowest modes (fraction of u_y energy and through-thickness uniformity), and GMRES
iterations for the solid block alone (J_ss x = b_s, right preconditioning by exact LU of the candidate).
Candidates: P0 (paper), P2a = compact anisotropic block (normal stiffness 2mu+lambda, tangential mu,
built from P0 by rescaling the face coefficients on the Cartesian wall mesh), P1 = J_ss itself (FD block).
Usage: spectral_study.py OUT.json DUMPDIR:label:h:E:dt ...   (wall mesh 80 x 8, cell index = i + 80 j)
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, scipy.linalg as sla, scipy.sparse as sp, scipy.sparse.linalg as spla
sys.path.insert(0, "/opt/petsc/3.24/lib/petsc/bin"); import PetscBinaryIO
NX, NY, NF = 80, 8, 3200


def load(d):
    io = PetscBinaryIO.PetscBinaryIO()
    A = sp.csr_matrix(io.readBinaryFile(d + "/A.bin", mattype="scipy.sparse")[-1])
    P = sp.csr_matrix(io.readBinaryFile(d + "/P.bin", mattype="scipy.sparse")[-1])
    s = np.arange(3 * NF, 3 * NF + 2 * NX * NY)
    return A[s][:, s].toarray(), P[s][:, s].toarray()


def p2a_from_p0(P, nu):
    """Rescale the off-diagonal face coefficients of P0 (K I with K = 2mu+lambda) to mu I + (lambda+mu) n n:
    x-neighbours: (K, mu) for (u_x, u_y); y-neighbours: (mu, K). Diagonal adjusted to keep row sums of the
    stiffness part (mass part unchanged)."""
    Q = P.copy(); ratio = (1 - 2 * nu) / (2 * (1 - nu))  # mu / (2 mu + lambda)
    n = NX * NY
    for c in range(n):
        i, j = c % NX, c // NX
        for comp in (0, 1):
            r = 2 * c + comp
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ii, jj = i + di, j + dj
                if not (0 <= ii < NX and 0 <= jj < NY):
                    continue
                col = 2 * (ii + NX * jj) + comp
                tangential = (di != 0 and comp == 1) or (dj != 0 and comp == 0)
                if tangential:
                    old = Q[r, col]; Q[r, col] = old * ratio; Q[r, r] += old - old * ratio
    return Q


def gmres_iters(A, b, M, tol=1e-6, restart=200):
    """Right-preconditioned GMRES, true-residual test (scripts/analyse_jacobian.py)."""
    from analyse_jacobian import gmres_right
    lu = sla.lu_factor(M)
    it, _, _ = gmres_right(A, b, lambda x: sla.lu_solve(lu, x), tol, restart, 3000)
    return it


def bending_character(V):
    """For each eigenvector (columns): fraction of energy in u_y, and through-thickness variation of u_y."""
    out = []
    for k in range(V.shape[1]):
        v = np.real(V[:, k]); ux = v[0::2].reshape(NY, NX); uy = v[1::2].reshape(NY, NX)
        fy = np.sum(uy ** 2) / (np.sum(ux ** 2) + np.sum(uy ** 2))
        unif = np.linalg.norm(uy - uy.mean(axis=0)) / (np.linalg.norm(uy) + 1e-300)
        anti = np.linalg.norm(ux + ux[::-1, :]) / (np.linalg.norm(ux) + 1e-300)  # 0 if antisymmetric in y
        out.append((fy, unif, anti))
    return out


def main():
    res = {}
    for spec in sys.argv[2:]:
        d, lab, h, E, dt = spec.split(":"); h, E, dt = float(h), float(E), float(dt)
        J, P0 = load(d)
        sym_J = np.linalg.norm(J - J.T) / np.linalg.norm(J); sym_P = np.linalg.norm(P0 - P0.T) / np.linalg.norm(P0)
        # P0 is symmetric negative definite: use -P0
        ev, V = sla.eig(J, P0)
        order = np.argsort(np.abs(ev)); ev, V = ev[order], V[:, order]
        Js = 0.5 * (J + J.T)
        rq = sla.eigh(-Js, -P0, eigvals_only=True) if np.all(np.linalg.eigvalsh(-0.5 * (P0 + P0.T)) > 0) else None
        bc = bending_character(V[:, :20])
        nu = 0.3
        P2a = p2a_from_p0(P0, nu)
        b = np.random.default_rng(0).standard_normal(J.shape[0])
        its = {name: gmres_iters(J, b, M) for name, M in (("P0", P0), ("P2a", P2a), ("P1", J))}
        ev2 = sla.eigvals(J, P2a); ev2 = ev2[np.argsort(np.abs(ev2))]
        res[lab] = dict(h=h, L_over_h=10 / h, E=E, dt=dt, asym_J=sym_J, asym_P0=sym_P,
                        eig_min_abs=float(np.abs(ev[0])), eig_max_abs=float(np.abs(ev[-1])),
                        n_eig_below_0p1=int(np.sum(np.abs(ev) < 0.1)), n_eig_below_0p01=int(np.sum(np.abs(ev) < 0.01)),
                        max_imag_over_abs=float(np.max(np.abs(ev.imag) / np.abs(ev))),
                        rq_sym_min=float(rq[0]) if rq is not None else None, rq_sym_max=float(rq[-1]) if rq is not None else None,
                        slowest10_uy_fraction=[round(x[0], 4) for x in bc[:10]],
                        slowest10_uy_thickness_variation=[round(x[1], 4) for x in bc[:10]],
                        slowest10_ux_antisymmetry_residual=[round(x[2], 4) for x in bc[:10]],
                        eig_P2a_min_abs=float(np.abs(ev2[0])), gmres_solid_only=its)
        np.save(d + "/eig_J_P0.npy", ev); np.save(d + "/evec_slow20.npy", V[:, :20])
        print(lab, json.dumps(res[lab]))
    json.dump(res, open(sys.argv[1], "w"), indent=1)


if __name__ == "__main__":
    main()
