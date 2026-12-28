"""Unit tests for simplex, flexure, gcode_fence, and kalman_twin."""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from smt_cad import (
    CAPABILITY_LINEAGE,
    EnvelopeConfig,
    LinearConstraint,
    analyze_flexure,
    calibrate_channel,
    calibrate_twin,
    solve_csg_clearances,
    solve_linear_system,
    synthesize_flexure,
    verify_gcode,
    verify_witness,
)


def test_capability_lineage_keys() -> None:
    assert CAPABILITY_LINEAGE["prototype"]["id"] == "PROTO-V49-02"
    for key in ("CAP-316", "CAP-317", "CAP-318", "CAP-319"):
        assert key in CAPABILITY_LINEAGE
        assert CAPABILITY_LINEAGE[key]["prototype"] == "PROTO-V49-02"


def test_simplex_sat_rational_witness() -> None:
    constraints = [
        LinearConstraint("c1", {"x": 2, "y": 1}, ">=", 3),
        LinearConstraint("c2", {"x": 1}, "<=", "3/2"),
        LinearConstraint("c3", {"y": 1}, ">=", 0),
    ]
    res = solve_linear_system(constraints)
    assert res.sat is True
    assert res.unsat_core == []
    frac_witness = {k: Fraction(v) for k, v in res.witness.items()}
    assert verify_witness(constraints, frac_witness)


def test_simplex_unsat_minimal_core() -> None:
    constraints = [
        LinearConstraint("redundant_ok", {"z": 1}, ">=", 0),
        LinearConstraint("lower_x", {"x": 1}, ">=", 10),
        LinearConstraint("upper_x", {"x": 1}, "<=", 5),
    ]
    res = solve_linear_system(constraints)
    assert res.sat is False
    assert res.witness == {}
    assert set(res.unsat_core) == {"lower_x", "upper_x"}


def test_simplex_csg_clearances() -> None:
    sat_res = solve_csg_clearances(1.5, 40.0, 12.0, 15.0)
    assert sat_res.sat is True
    unsat_res = solve_csg_clearances(5.0, 20.0, 10.0, 10.0)
    assert unsat_res.sat is False
    assert len(unsat_res.unsat_core) >= 2


def test_flexure_rust_and_python_parity() -> None:
    rust_rep = analyze_flexure(2100.0, 45.0, 20.0, 6.0, 1.0, 0.5, use_rust=True)
    py_rep = analyze_flexure(2100.0, 45.0, 20.0, 6.0, 1.0, 0.5, use_rust=False)
    assert rust_rep.passed_sf_gate is True
    assert py_rep.passed_sf_gate is True
    assert math.isclose(
        rust_rep.bending_stiffness_n_per_mm, py_rep.bending_stiffness_n_per_mm, rel_tol=1e-9
    )
    assert math.isclose(
        rust_rep.axial_to_bending_ratio, py_rep.axial_to_bending_ratio, rel_tol=1e-9
    )
    assert math.isclose(rust_rep.safety_factor, py_rep.safety_factor, rel_tol=1e-9)


def test_flexure_synthesize_selects_valid_thickness() -> None:
    synth = synthesize_flexure(2100.0, 45.0, 18.0, 6.0, 0.8, min_sf=1.5)
    assert synth is not None
    thickness, rep = synth
    assert thickness > 0.0
    assert rep.passed_sf_gate is True
    assert rep.safety_factor >= 1.5


def test_gcode_fence_valid_program() -> None:
    gcode = (
        "G90 ; absolute XYZ\n"
        "M82 ; absolute E\n"
        "M104 S210\n"
        "G1 X10 Y10 Z0.2 F1800 E1.0\n"
        "G1 X50 Y20 E3.5\n"
        "G91 ; incremental\n"
        "G0 X5 Y-5 Z1.0 F3000\n"
    )
    rep = verify_gcode(gcode)
    assert rep.passed is True
    assert rep.motion_commands == 3
    assert math.isclose(rep.final_position["X"], 55.0)
    assert math.isclose(rep.final_position["Y"], 15.0)
    assert math.isclose(rep.final_position["Z"], 1.2)


def test_gcode_fence_diagnostics_with_line_numbers() -> None:
    gcode = "G90\nM104 S320\nG1 X250 Y10 F12000 E2.0\nG1 X10 E1.0\n"
    cfg = EnvelopeConfig(max_hotend_c=285.0, max_feedrate_mm_min=9000.0, max_retract_mm=0.0)
    rep = verify_gcode(gcode, cfg)
    assert rep.passed is False
    codes_by_line = {(d.line, d.code) for d in rep.diagnostics}
    assert (2, "GC-THERMAL-HOTEND") in codes_by_line
    assert (3, "GC-FEEDRATE") in codes_by_line
    assert (3, "GC-BOUNDS-X") in codes_by_line
    assert (4, "GC-EXTRUSION-NONMONOTONIC") in codes_by_line


def test_kalman_twin_rust_python_parity() -> None:
    samples = [1.12, 1.10, 1.11, 1.09]
    r_rep = calibrate_channel(samples, use_rust=True)
    p_rep = calibrate_channel(samples, use_rust=False)
    assert math.isclose(r_rep.posterior_mean, p_rep.posterior_mean, rel_tol=1e-9)
    assert math.isclose(r_rep.posterior_variance, p_rep.posterior_variance, rel_tol=1e-9)
    assert r_rep.ci95_low < r_rep.posterior_mean < r_rep.ci95_high

    twin = calibrate_twin(samples, [0.98, 0.99, 0.97])
    assert twin.stiffness.posterior_mean > 1.05
    assert twin.thermal.posterior_mean < 1.0


def test_flexure_invalid_raises() -> None:
    with pytest.raises(ValueError):
        analyze_flexure(2100.0, 45.0, 0.0, 6.0, 1.0, 0.5, use_rust=False)
