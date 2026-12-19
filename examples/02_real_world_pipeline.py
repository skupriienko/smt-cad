#!/usr/bin/env python3
"""Real-world CAD + G-code verification pipeline for smt-cad."""
from __future__ import annotations

from smt_cad import analyze_flexure, calibrate_twin, solve_csg_clearances, verify_gcode


def main() -> None:
    csg = solve_csg_clearances(min_clearance_mm=2.0, max_envelope_mm=60.0, part_a_width_mm=15.0, part_b_width_mm=18.0)
    assert csg.sat
    flex = analyze_flexure(e_mpa=2100.0, sigma_y_mpa=45.0, length_mm=25.0, width_mm=8.0, thickness_mm=1.2, deflection_mm=0.4)
    fence = verify_gcode("G90\nM82\nG1 X10 Y10 Z0.2 F1200 E1.0\n")
    twin = calibrate_twin([1.05, 1.07, 1.06], [1.00, 0.99, 1.01])
    print("CSG SAT:", csg.sat, "SF:", round(flex.safety_factor, 2), "GCode:", fence.passed, "Kalman:", round(twin.stiffness.posterior_mean, 4))


if __name__ == "__main__":
    main()
