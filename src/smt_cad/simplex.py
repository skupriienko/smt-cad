"""BWI-316 (Simplex-Fit): Exact rational Simplex & DPLL(T)-style inequality solver.

Provides certified SAT witnesses (exact ``fractions.Fraction`` values) or
minimal conflicting constraint sets (MUS) for parametric CSG clearances.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Literal

CompareOp = Literal["<=", ">=", "="]
NumberLike = int | float | str | Fraction


def to_fraction(val: NumberLike) -> Fraction:
    """Convert numeric or string input to an exact ``Fraction``."""
    if isinstance(val, Fraction):
        return val
    if isinstance(val, int):
        return Fraction(val)
    if isinstance(val, str):
        return Fraction(val.strip())
    if isinstance(val, float):
        return Fraction(str(val))
    raise TypeError(f"Unsupported numeric type: {type(val).__name__}")


@dataclass(frozen=True)
class LinearConstraint:
    """A named linear constraint ``sum(coeffs[v] * v) <op> rhs``."""

    cid: str
    coeffs: dict[str, NumberLike]
    op: CompareOp
    rhs: NumberLike

    def __post_init__(self) -> None:
        if self.op not in ("<=", ">=", "="):
            raise ValueError(f"Unsupported operator: {self.op!r}")
        if not self.cid:
            raise ValueError("Constraint cid must be non-empty")


@dataclass(frozen=True)
class SimplexResult:
    """Result of exact rational Simplex feasibility check."""

    sat: bool
    witness: dict[str, str] = field(default_factory=dict)
    unsat_core: list[str] = field(default_factory=list)
    iterations: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "sat": self.sat,
            "witness": dict(self.witness),
            "unsat_core": list(self.unsat_core),
            "iterations": self.iterations,
        }


def _check_feasibility(
    constraints: list[LinearConstraint],
) -> tuple[bool, dict[str, Fraction], int]:
    """Run exact rational Phase-I Simplex with Bland's rule."""
    if not constraints:
        return True, {}, 0

    var_names = sorted({v for c in constraints for v in c.coeffs})
    # Expand '=' into '<=' and '>=' and normalize so rhs >= 0 with '<=' or '>='.
    norm_rows: list[tuple[dict[str, Fraction], str, Fraction]] = []
    for c in constraints:
        f_coeffs = {v: to_fraction(k) for v, k in c.coeffs.items() if to_fraction(k) != 0}
        f_rhs = to_fraction(c.rhs)
        ops = ["<=", ">="] if c.op == "=" else [c.op]
        for op in ops:
            if f_rhs < 0:
                neg_coeffs = {v: -k for v, k in f_coeffs.items()}
                flipped_op = ">=" if op == "<=" else "<="
                norm_rows.append((neg_coeffs, flipped_op, -f_rhs))
            elif f_rhs == 0 and op == ">=":
                neg_coeffs = {v: -k for v, k in f_coeffs.items()}
                norm_rows.append((neg_coeffs, "<=", Fraction(0)))
            else:
                norm_rows.append((dict(f_coeffs), op, f_rhs))

    # Variables: for each var v -> (v_pos, v_neg); plus slacks, surpluses, artificials.
    num_orig = len(var_names)
    col_names: list[str] = []
    var_to_pos: dict[str, int] = {}
    var_to_neg: dict[str, int] = {}
    for v in var_names:
        var_to_pos[v] = len(col_names)
        col_names.append(f"{v}+")
        var_to_neg[v] = len(col_names)
        col_names.append(f"{v}-")

    slack_cols: list[int] = []
    surplus_cols: list[int] = []
    art_cols: list[int] = []

    row_specs: list[tuple[dict[int, Fraction], Fraction, int]] = []
    for idx, (coeffs, op, rhs) in enumerate(norm_rows):
        row_map: dict[int, Fraction] = {}
        for v, k in coeffs.items():
            row_map[var_to_pos[v]] = k
            row_map[var_to_neg[v]] = -k
        if op == "<=":
            s_col = len(col_names)
            col_names.append(f"_s{idx}")
            slack_cols.append(s_col)
            row_map[s_col] = Fraction(1)
            row_specs.append((row_map, rhs, s_col))
        else:
            # op == ">=" with rhs > 0
            u_col = len(col_names)
            col_names.append(f"_u{idx}")
            surplus_cols.append(u_col)
            row_map[u_col] = Fraction(-1)

            a_col = len(col_names)
            col_names.append(f"_a{idx}")
            art_cols.append(a_col)
            row_map[a_col] = Fraction(1)
            row_specs.append((row_map, rhs, a_col))

    if not art_cols:
        # All rows have rhs >= 0 and '<=', so x = 0 is immediately feasible!
        return True, {v: Fraction(0) for v in var_names}, 0

    n_cols = len(col_names)
    n_rows = len(row_specs)
    tableau: list[list[Fraction]] = [[Fraction(0)] * (n_cols + 1) for _ in range(n_rows + 1)]
    basis: list[int] = []

    for r_idx, (row_map, rhs, b_col) in enumerate(row_specs):
        for c_idx, val in row_map.items():
            tableau[r_idx][c_idx] = val
        tableau[r_idx][n_cols] = rhs
        basis.append(b_col)

    # Objective row (row n_rows): minimize sum(art_cols) => obj_val = -sum(art_cols)
    # Initial reduced costs: +1 on art_cols, then subtract rows with artificial basic vars.
    art_set = set(art_cols)
    for c_idx in art_cols:
        tableau[n_rows][c_idx] = Fraction(1)
    for r_idx, b_col in enumerate(basis):
        if b_col in art_set:
            for c_idx in range(n_cols + 1):
                tableau[n_rows][c_idx] -= tableau[r_idx][c_idx]

    iterations = 0
    max_iters = 2000 + 50 * (n_rows + n_cols)

    while iterations < max_iters:
        # Bland's rule: first column with reduced cost < 0
        enter_col = -1
        for c_idx in range(n_cols):
            if tableau[n_rows][c_idx] < 0:
                enter_col = c_idx
                break
        if enter_col == -1:
            break

        # Leaving row: minimum non-negative ratio rhs / pivot, tie-break by smallest basis var
        leave_row = -1
        best_ratio: Fraction | None = None
        for r_idx in range(n_rows):
            pivot_val = tableau[r_idx][enter_col]
            if pivot_val > 0:
                ratio = tableau[r_idx][n_cols] / pivot_val
                if (
                    best_ratio is None
                    or ratio < best_ratio
                    or (ratio == best_ratio and basis[r_idx] < basis[leave_row])
                ):
                    best_ratio = ratio
                    leave_row = r_idx

        if leave_row == -1:
            # Unbounded Phase I should not occur since sum(art) >= 0, treat as done
            break

        # Pivot on (leave_row, enter_col)
        piv = tableau[leave_row][enter_col]
        for c_idx in range(n_cols + 1):
            tableau[leave_row][c_idx] /= piv
        for r_idx in range(n_rows + 1):
            if r_idx == leave_row:
                continue
            factor = tableau[r_idx][enter_col]
            if factor != 0:
                for c_idx in range(n_cols + 1):
                    tableau[r_idx][c_idx] -= factor * tableau[leave_row][c_idx]
        basis[leave_row] = enter_col
        iterations += 1

    # Phase I optimal objective is -tableau[n_rows][n_cols]
    obj_val = -tableau[n_rows][n_cols]
    if obj_val > 0:
        return False, {}, iterations

    # Extract solution
    col_vals = [Fraction(0)] * n_cols
    for r_idx, b_col in enumerate(basis):
        col_vals[b_col] = tableau[r_idx][n_cols]

    witness: dict[str, Fraction] = {}
    for i, v in enumerate(var_names):
        pos_val = col_vals[2 * i]
        neg_val = col_vals[2 * i + 1]
        witness[v] = pos_val - neg_val
    _ = num_orig
    return True, witness, iterations


def verify_witness(constraints: Iterable[LinearConstraint], witness: dict[str, Fraction]) -> bool:
    """Verify an exact rational witness against all constraints."""
    for c in constraints:
        lhs = Fraction(0)
        for v, k in c.coeffs.items():
            lhs += to_fraction(k) * witness.get(v, Fraction(0))
        rhs = to_fraction(c.rhs)
        if c.op == "<=" and not (lhs <= rhs):
            return False
        if c.op == ">=" and not (lhs >= rhs):
            return False
        if c.op == "=" and lhs != rhs:
            return False
    return True


def solve_linear_system(constraints: Iterable[LinearConstraint]) -> SimplexResult:
    """Solve a linear inequality system exactly, returning SAT witness or MUS unsat_core."""
    c_list = list(constraints)
    sat, witness, iters = _check_feasibility(c_list)
    if sat:
        return SimplexResult(
            sat=True,
            witness={k: str(v) for k, v in witness.items()},
            unsat_core=[],
            iterations=iters,
        )

    # Deterministic deletion-based MUS extraction over constraint IDs
    active = list(c_list)
    for c in c_list:
        candidate = [item for item in active if item is not c]
        sub_sat, _, sub_iters = _check_feasibility(candidate)
        iters += sub_iters
        if not sub_sat:
            active = candidate

    core_ids: list[str] = []
    seen: set[str] = set()
    for c in active:
        if c.cid not in seen:
            seen.add(c.cid)
            core_ids.append(c.cid)
    return SimplexResult(sat=False, witness={}, unsat_core=core_ids, iterations=iters)


def solve_csg_clearances(
    min_clearance_mm: NumberLike,
    max_envelope_mm: NumberLike,
    part_a_width_mm: NumberLike,
    part_b_width_mm: NumberLike,
) -> SimplexResult:
    """Verify 1D parametric CSG clearance & envelope constraints."""
    constraints = [
        LinearConstraint("part_a_min", {"x_a": 1}, ">=", 0),
        LinearConstraint("part_a_width", {"w_a": 1}, "=", part_a_width_mm),
        LinearConstraint("part_b_width", {"w_b": 1}, "=", part_b_width_mm),
        LinearConstraint(
            "clearance_gap",
            {"x_b": 1, "x_a": -1, "w_a": -1},
            ">=",
            min_clearance_mm,
        ),
        LinearConstraint(
            "envelope_bound",
            {"x_b": 1, "w_b": 1},
            "<=",
            max_envelope_mm,
        ),
    ]
    return solve_linear_system(constraints)
