#!/usr/bin/env python3
"""
Tier 1 verifier (exact over GF(2)) - PHYS-0001: CSS / qLDPC quantum error-correcting codes.

Checks exactly:
1. H_X and H_Z are binary matrices with the same number of columns n (physical qubits).
2. Stabilizers commute: H_X * H_Z^T == 0 (mod 2).
3. Exact GF(2) ranks -> logical qubits k = n - rank(H_X) - rank(H_Z) (must be >= 1).
4. Maximum generator weight (LDPC) <= max_weight_limit, qubit degree and rate k/n.
   The problem statement fixes the check weight at <= SPEC_MAX_CHECK_WEIGHT (6): a payload may
   ask for a STRICTER limit, but a larger max_weight_limit is rejected, so the LDPC constraint
   cannot be self-declared. The report also states whether the code meets the statement's
   rate target (k/n >= SPEC_MIN_RATE) in "meets_spec_targets". It does not certify the
   circuit-level threshold or the d >= O(sqrt(n)) family scaling: a single code cannot show either.
5. Code distance d = min(d_X, d_Z):
   - n <= EXACT_DISTANCE_MAX_N (20): computed EXACTLY by enumerating every logical
     operator class representative (distance_status = "exact").
   - larger n: exact distance is NP-hard in general. The verifier first finds a
     deterministic UPPER bound u from low-weight logical operators, then tries to certify it
     exactly by meet-in-the-middle: every nonzero x with check_rows . x = 0 and |x| < u is
     written x = a + b with |a| <= ceil((u-1)/2), |b| <= floor((u-1)/2) and equal syndromes,
     and each such x is tested against the stabilizer span. If none is a logical, d = u
     exactly (distance_status = "exact", distance_method = "meet_in_the_middle"). This runs
     only while the number of enumerated supports stays under MITM_MAX_SUPPORTS; otherwise
     the verifier reports distance_status = "upper_bound_only". Larger-code distance claims need a
     maintainer-checked proof or an external certified solver.
   If the payload includes "claimed_distance", it must not exceed the exact distance
   (or the upper bound). For large codes the claim is flagged claimed_distance_unverified.

Usage:
  python verifiers/phys-0001-qldpc/verify.py verifiers/phys-0001-qldpc/example_steane_7_1_3.json
"""
from __future__ import annotations

import json
import pathlib
import random
import sys
from typing import Any

EXACT_DISTANCE_MAX_N = 20
SPEC_MAX_CHECK_WEIGHT = 6  # "check weight <= 6" in the PHYS-0001 statement
SPEC_MIN_RATE = 0.15  # "encoding rate k/n >= 0.15" in the PHYS-0001 statement
UPPER_BOUND_SAMPLES = 4000
MITM_MAX_SUPPORTS = 400_000  # cap on enumerated supports per half, keeps CI runs short
MAX_N = 4096


def rows_to_ints(matrix: list[list[int]]) -> list[int]:
    return [sum(1 << i for i, v in enumerate(row) if v) for row in matrix]


def echelon(vectors: list[int]) -> dict[int, int]:
    """GF(2) row echelon basis keyed by leading bit."""
    basis: dict[int, int] = {}
    for v in vectors:
        while v:
            lead = v.bit_length() - 1
            if lead in basis:
                v ^= basis[lead]
            else:
                basis[lead] = v
                break
    return basis


def reduce(v: int, basis: dict[int, int]) -> int:
    while v:
        lead = v.bit_length() - 1
        if lead not in basis:
            return v
        v ^= basis[lead]
    return 0


def nullspace(rows: list[int], n: int) -> list[int]:
    """Basis of {x in GF(2)^n : <row, x> = 0 for all rows}."""
    piv_rows: list[tuple[int, int]] = []  # (pivot column, reduced row)
    for r in rows:
        for col, pr in piv_rows:
            if (r >> col) & 1:
                r ^= pr
        if r:
            col = (r & -r).bit_length() - 1
            piv_rows = [(c, pr ^ r if (pr >> col) & 1 else pr) for c, pr in piv_rows]
            piv_rows.append((col, r))
    pivots = {c for c, _ in piv_rows}
    basis = []
    for free in range(n):
        if free in pivots:
            continue
        x = 1 << free
        for col, pr in piv_rows:
            if (pr >> free) & 1:
                x |= 1 << col
        basis.append(x)
    return basis


def min_logical_weight(check_rows: list[int], stab_rows: list[int], n: int, exact: bool) -> int | None:
    """Min weight of x with check_rows . x = 0 and x not in span(stab_rows)."""
    ker = nullspace(check_rows, n)
    stab = echelon(stab_rows)
    best: int | None = None
    if exact:
        x = 0
        for i in range(1, 1 << len(ker)):
            x ^= ker[(i & -i).bit_length() - 1]  # Gray code: one basis vector flips per step
            w = x.bit_count()
            if (best is None or w < best) and reduce(x, stab):
                best = w
        return best
    rng = random.Random(0xC0DE)  # deterministic
    candidates = list(ker)
    for _ in range(UPPER_BOUND_SAMPLES):
        x = 0
        for b in ker:
            if rng.random() < 0.15:
                x ^= b
        candidates.append(x)
    for x in candidates:
        if x and reduce(x, stab):
            w = x.bit_count()
            if best is None or w < best:
                best = w
    return best


def _n_supports(n: int, w: int) -> int:
    from math import comb
    return sum(comb(n, i) for i in range(w + 1))


def no_logical_below(check_rows: list[int], stab_rows: list[int], n: int, u: int) -> bool | None:
    """True if no logical x (check_rows . x = 0, x not in span(stab_rows)) has 0 < |x| < u.
    None if the meet-in-the-middle search would exceed MITM_MAX_SUPPORTS."""
    import itertools
    w = u - 1
    a, b = (w + 1) // 2, w // 2
    if _n_supports(n, a) > MITM_MAX_SUPPORTS:
        return None
    col = [sum(1 << r for r, row in enumerate(check_rows) if (row >> c) & 1) for c in range(n)]
    stab = echelon(stab_rows)
    table: dict[int, list[int]] = {}
    for k in range(a + 1):
        for support in itertools.combinations(range(n), k):
            syn = x = 0
            for c in support:
                syn ^= col[c]
                x |= 1 << c
            table.setdefault(syn, []).append(x)
    for k in range(b + 1):
        for support in itertools.combinations(range(n), k):
            syn = y = 0
            for c in support:
                syn ^= col[c]
                y |= 1 << c
            for x in table.get(syn, ()):
                z = x ^ y
                if z and z.bit_count() <= w and reduce(z, stab):
                    return False
    return True


def gf2_rank(matrix: list[list[int]]) -> int:
    return len(echelon(rows_to_ints(matrix)))


def verify_css_code(payload: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    try:
        HX = [[int(v) % 2 for v in row] for row in payload["H_X"]]
        HZ = [[int(v) % 2 for v in row] for row in payload["H_Z"]]
        max_weight_limit = int(payload.get("max_weight_limit", SPEC_MAX_CHECK_WEIGHT))
        claimed = payload.get("claimed_distance")
        claimed = None if claimed is None else int(claimed)
    except (KeyError, TypeError, ValueError) as exc:
        return False, {"problem_id": "PHYS-0001", "error": f"malformed payload: {exc}", "verified": False}

    if max_weight_limit > SPEC_MAX_CHECK_WEIGHT:
        return False, {"problem_id": "PHYS-0001", "error": f"max_weight_limit {max_weight_limit} is above the problem's check-weight bound {SPEC_MAX_CHECK_WEIGHT}", "verified": False}
    if not HX or not HZ:
        return False, {"problem_id": "PHYS-0001", "error": "H_X and H_Z must be non-empty", "verified": False}
    n = len(HX[0])
    if n == 0 or n > MAX_N or any(len(r) != n for r in HX) or any(len(r) != n for r in HZ):
        return False, {"problem_id": "PHYS-0001", "error": f"all rows of H_X and H_Z must have the same length n (1..{MAX_N})", "verified": False}

    hx, hz = rows_to_ints(HX), rows_to_ints(HZ)
    commutation_violations = sum(1 for a in hx for b in hz if (a & b).bit_count() % 2)
    rx_rank, rz_rank = len(echelon(hx)), len(echelon(hz))
    k = n - rx_rank - rz_rank
    max_row_weight = max(max(sum(r) for r in HX), max(sum(r) for r in HZ))
    max_col_weight = max(
        max(sum(HX[r][c] for r in range(len(HX))) for c in range(n)),
        max(sum(HZ[r][c] for r in range(len(HZ))) for c in range(n)),
    )

    distance = d_x = d_z = None
    distance_status = "not_computed"
    if commutation_violations == 0 and k >= 1:
        exact = n <= EXACT_DISTANCE_MAX_N
        d_x = min_logical_weight(hz, hx, n, exact)  # X logicals: commute with Z checks
        d_z = min_logical_weight(hx, hz, n, exact)  # Z logicals: commute with X checks
        vals = [d for d in (d_x, d_z) if d is not None]
        distance = min(vals) if vals else None
        distance_status = "exact" if exact else "upper_bound_only"
        distance_method = "full_enumeration" if exact else "sampled_upper_bound"
        if not exact and distance is not None:
            ok_x = no_logical_below(hz, hx, n, distance)
            ok_z = no_logical_below(hx, hz, n, distance) if ok_x else None
            if ok_x and ok_z:
                distance_status, distance_method = "exact", "meet_in_the_middle"

    claim_ok = True
    claim_unverified = False
    if claimed is not None:
        if distance is not None and claimed > distance:
            claim_ok = False
        elif distance_status != "exact":
            claim_unverified = True

    ok = commutation_violations == 0 and k >= 1 and max_row_weight <= max_weight_limit and claim_ok
    meets_rate = k >= 1 and k / n >= SPEC_MIN_RATE
    report = {
        "problem_id": "PHYS-0001",
        "adapter": "exact_numeric_verifier",
        "claim_type": "single_code_instance",
        "code_name": payload.get("name", "unnamed"),
        "n_physical_qubits": n,
        "k_logical_qubits": k,
        "rate_k_over_n": round(k / n, 4),
        "rank_HX": rx_rank,
        "rank_HZ": rz_rank,
        "commutation_violations": commutation_violations,
        "max_generator_weight": max_row_weight,
        "max_qubit_degree": max_col_weight,
        "max_weight_limit": max_weight_limit,
        "distance_status": distance_status,
        "distance_method": distance_method if commutation_violations == 0 and k >= 1 else None,
        "distance": distance if distance_status == "exact" else None,
        "distance_upper_bound": distance,
        "d_X": d_x,
        "d_Z": d_z,
        "exact_distance_max_n": EXACT_DISTANCE_MAX_N,
        "claimed_distance": claimed,
        "claimed_distance_consistent": claim_ok,
        "claimed_distance_unverified": claim_unverified,
        "spec_min_rate": SPEC_MIN_RATE,
        "meets_spec_targets": bool(ok and meets_rate),
        "spec_targets_not_checked": ["circuit-level depolarizing threshold (Stim)", "d >= O(sqrt(n)) family scaling"],
        "verified": ok,
    }
    if distance_status == "exact" and distance is not None:
        report["code_parameters"] = f"[[{n},{k},{distance}]]"
    return ok, report


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python verify.py <submission.json>")
        return 2
    try:
        payload = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"problem_id": "PHYS-0001", "error": f"cannot read submission: {exc}"}))
        return 1
    if not isinstance(payload, dict):
        print(json.dumps({"problem_id": "PHYS-0001", "error": "payload must be a JSON object"}))
        return 1
    ok, report = verify_css_code(payload)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
