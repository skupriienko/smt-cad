"""Mutation-killing boundary tests across all 4 algorithmic modules."""

from __future__ import annotations

import math

from smt_cad import (
    EnvelopeConfig,
    LinearConstraint,
    analyze_flexure,
    calibrate_channel,
    solve_linear_system,
    verify_gcode,
)


def test_mutation_flexure_exact_sf_boundary() -> None:
    # For E=1000, L=10, h=1, d=0.2, cantilever => sigma_max = 1.5*1000*1*0.2/100 = 3.0 MPa
    # sigma_y = 4.5 => SF == 1.5 exactly -> passes; sigma_y = 4.499 -> fails
    pass_rep = analyze_flexure(1000.0, 4.5, 10.0, 5.0, 1.0, 0.2, min_sf=1.5, use_rust=False)
    fail_rep = analyze_flexure(1000.0, 4.499, 10.0, 5.0, 1.0, 0.2, min_sf=1.5, use_rust=False)
    assert pass_rep.passed_sf_gate is True
    assert fail_rep.passed_sf_gate is False


def test_mutation_gcode_incremental_vs_absolute() -> None:
    gcode = "G90\nG1 X100 Y100 F1000\nG91\nG1 X150 Y0\n"
    rep = verify_gcode(gcode, EnvelopeConfig(x_bounds=(0.0, 220.0)))
    assert rep.passed is False
    assert any(d.code == "GC-BOUNDS-X" and d.line == 4 for d in rep.diagnostics)


def test_mutation_simplex_minimal_core_exact_size() -> None:
    cs = [
        LinearConstraint("c1", {"x": 1}, ">=", 5),
        LinearConstraint("c2", {"x": 1}, "<=", 4),
        LinearConstraint("c3", {"y": 1}, ">=", 1),
    ]
    res = solve_linear_system(cs)
    assert res.sat is False
    assert res.unsat_core == ["c1", "c2"]


def test_mutation_kalman_innovation_sign() -> None:
    rep = calibrate_channel([1.2], prior_mean=1.0, use_rust=False)
    assert math.isclose(rep.innovations[0], 0.2, rel_tol=1e-9)
    assert rep.posterior_mean > 1.0
