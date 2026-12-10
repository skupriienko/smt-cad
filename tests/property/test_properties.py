"""Property-based tests using Hypothesis."""

from __future__ import annotations

import math
from fractions import Fraction

from hypothesis import given, settings
from hypothesis import strategies as st

from smt_cad import (
    LinearConstraint,
    analyze_flexure,
    calibrate_channel,
    solve_linear_system,
    verify_witness,
)


@given(
    low=st.integers(min_value=-20, max_value=20),
    span=st.integers(min_value=0, max_value=20),
)
@settings(max_examples=25)
def test_property_simplex_witness_always_valid(low: int, span: int) -> None:
    constraints = [
        LinearConstraint("lo", {"x": 1}, ">=", low),
        LinearConstraint("hi", {"x": 1}, "<=", low + span),
    ]
    res = solve_linear_system(constraints)
    assert res.sat is True
    witness = {k: Fraction(v) for k, v in res.witness.items()}
    assert verify_witness(constraints, witness)


@given(
    length=st.floats(min_value=5.0, max_value=50.0, allow_nan=False, allow_infinity=False),
    thickness=st.floats(min_value=0.3, max_value=3.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=25)
def test_property_flexure_ratio_invariant(length: float, thickness: float) -> None:
    rep = analyze_flexure(2100.0, 45.0, length, 6.0, thickness, 0.2, use_rust=False)
    expected_ratio = 4.0 * (length / thickness) ** 2
    assert math.isclose(rep.axial_to_bending_ratio, expected_ratio, rel_tol=1e-9)


@given(
    obs=st.lists(
        st.floats(min_value=0.5, max_value=2.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=10,
    )
)
@settings(max_examples=25)
def test_property_kalman_variance_decreases(obs: list[float]) -> None:
    prior_var = 0.25
    rep = calibrate_channel(obs, prior_variance=prior_var, process_noise=0.0, use_rust=False)
    assert rep.posterior_variance < prior_var
    assert rep.ci95_low < rep.posterior_mean < rep.ci95_high
