#!/usr/bin/env python3
"""
Tier 1 verifier (exact / symbolic) - CS-0001: fast small-matrix multiplication.

Checks, in EXACT rational arithmetic (fractions.Fraction, no floating point), that a
tensor decomposition (U, V, W) of rank R computes the product of an (M x K) matrix by a
(K x N) matrix:
    sum_r U[r][a][b] * V[r][c][d] * W[r][e][f] == [a == e] * [b == c] * [d == f]
Entries may be integers, decimals or rational strings such as "1/2".

It then compares R with the best rank known over Q for that shape and reports a
record_status:
    new_record          R is strictly below the best known rank (a real breakthrough claim)
    matches_best_known  R equals the best known rank (valid, not new)
    baseline_valid      valid decomposition, but R is above the best known rank
    no_benchmark_on_file valid, but no best-known value is recorded for this shape
Exit code 0 means the identity holds exactly; the record status is informational and
is enforced by scripts/verify_submissions.py for "solution" claims.

Usage:
  python verifiers/cs-0001-matmul-rank/verify.py verifiers/cs-0001-matmul-rank/example_strassen_2x2.json
"""
from __future__ import annotations

import fractions
import json
import pathlib
import sys
from typing import Any

# Best known upper bounds on the rank over Q (snapshot, Nov 2026; Sedoglavic FMM catalogue).
# (2,2,2)=7 is proven optimal; the others are upper bounds, not proven ranks.
BEST_KNOWN_RANK_Q: dict[tuple[int, int, int], dict[str, Any]] = {
    (2, 2, 2): {"rank": 7, "source": "Strassen 1969 (optimal: Winograd 1971)"},
    (3, 3, 3): {"rank": 23, "source": "Laderman 1976"},
    (4, 4, 4): {"rank": 48, "source": "Dumas-Pernet-Sedoglavic 2025 (rational form of the AlphaEvolve scheme)"},
    (5, 5, 5): {"rank": 93, "source": "Moosbauer-Poole 2025, arXiv:2502.04514"},
    (6, 6, 6): {"rank": 153, "source": "Sedoglavic FMM catalogue (fmm.univ-lille.fr)"},
}
MAX_DIM = 8
MAX_RANK = 600


def to_frac(val: Any) -> fractions.Fraction:
    if isinstance(val, bool):
        raise ValueError("booleans are not valid coefficients")
    return fractions.Fraction(str(val))


def _matrix(mat: Any, rows: int, cols: int, label: str) -> list[list[fractions.Fraction]]:
    if not isinstance(mat, list) or len(mat) != rows or any(not isinstance(r, list) or len(r) != cols for r in mat):
        raise ValueError(f"{label} must be a {rows}x{cols} matrix")
    return [[to_frac(v) for v in r] for r in mat]


def verify_tensor_decomposition(payload: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    try:
        M, K, N = int(payload["m"]), int(payload["k"]), int(payload["n"])
        U, V, W = payload["U"], payload["V"], payload["W"]
        if not (1 <= M <= MAX_DIM and 1 <= K <= MAX_DIM and 1 <= N <= MAX_DIM):
            raise ValueError(f"dimensions must be between 1 and {MAX_DIM}")
        if not (isinstance(U, list) and isinstance(V, list) and isinstance(W, list)):
            raise ValueError("U, V and W must be lists")
        if not (len(U) == len(V) == len(W)) or len(U) == 0:
            raise ValueError("U, V and W must have the same rank R > 0")
        R = len(U)
        if R > MAX_RANK:
            raise ValueError(f"rank above {MAX_RANK} is not accepted")
        Uf = [_matrix(U[r], M, K, f"U[{r}]") for r in range(R)]
        Vf = [_matrix(V[r], K, N, f"V[{r}]") for r in range(R)]
        Wf = [_matrix(W[r], M, N, f"W[{r}]") for r in range(R)]
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return False, {"problem_id": "CS-0001", "error": f"malformed payload: {exc}", "exact_identity_verified": False}

    # Accumulate the tensor sum_r U_r (x) V_r (x) W_r over non-zero entries only (exact).
    acc: dict[tuple[int, ...], fractions.Fraction] = {}
    for r in range(R):
        u_nz = [(a, b, x) for a in range(M) for b in range(K) if (x := Uf[r][a][b])]
        v_nz = [(c, d, y) for c in range(K) for d in range(N) if (y := Vf[r][c][d])]
        w_nz = [(e, f, z) for e in range(M) for f in range(N) if (z := Wf[r][e][f])]
        for a, b, x in u_nz:
            for c, d, y in v_nz:
                xy = x * y
                for e, f, z in w_nz:
                    key = (a, b, c, d, e, f)
                    acc[key] = acc.get(key, fractions.Fraction(0)) + xy * z

    target = {(a, b, b, d, a, d) for a in range(M) for b in range(K) for d in range(N)}
    mismatches = 0
    first_mismatch = None
    for key in sorted(set(acc) | target):
        expected = fractions.Fraction(1 if key in target else 0)
        actual = acc.get(key, fractions.Fraction(0))
        if actual != expected:
            mismatches += 1
            if first_mismatch is None:
                first_mismatch = {"indices": list(key), "expected": str(expected), "actual": str(actual)}

    ok = mismatches == 0
    naive_rank = M * K * N
    best = BEST_KNOWN_RANK_Q.get((M, K, N))
    if not ok:
        status = "invalid"
    elif best is None:
        status = "no_benchmark_on_file"
    elif R < best["rank"]:
        status = "new_record"
    elif R == best["rank"]:
        status = "matches_best_known"
    else:
        status = "baseline_valid"

    report = {
        "problem_id": "CS-0001",
        "adapter": "exact_numeric_verifier",
        "coefficient_field": "Q (exact rationals)",
        "dimensions": f"({M}x{K}) * ({K}x{N})",
        "rank": R,
        "naive_rank": naive_rank,
        "beats_naive": R < naive_rank,
        "best_known_rank_Q": best["rank"] if best else None,
        "best_known_source": best["source"] if best else None,
        "record_status": status,
        "exact_identity_verified": ok,
        "mismatches": mismatches,
        "first_mismatch": first_mismatch,
    }
    return ok, report


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python verify.py <submission.json>")
        return 2
    try:
        payload = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"problem_id": "CS-0001", "error": f"cannot read submission: {exc}"}))
        return 1
    if not isinstance(payload, dict):
        print(json.dumps({"problem_id": "CS-0001", "error": "payload must be a JSON object"}))
        return 1
    ok, report = verify_tensor_decomposition(payload)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
