"""Quickstart demonstration for `smt-cad` (PROTO-V49-02)."""

from __future__ import annotations

from smt_cad import (
    analyze_flexure,
    calibrate_twin,
    solve_csg_clearances,
    verify_gcode,
)


def main() -> None:
    csg = solve_csg_clearances(
        min_clearance_mm=1.5, max_envelope_mm=45.0, part_a_width_mm=12.0, part_b_width_mm=15.0
    )
    print("Simplex-Fit SAT:", csg.sat, "Witness:", csg.witness)

    flex = analyze_flexure(
        e_mpa=2100.0,
        sigma_y_mpa=45.0,
        length_mm=20.0,
        width_mm=6.0,
        thickness_mm=1.0,
        deflection_mm=0.5,
    )
    print("Flexure-N1 SF:", round(flex.safety_factor, 2), "Gate:", flex.passed_sf_gate)

    gcode = "G90\nM82\nM104 S210\nG1 X40 Y40 Z0.2 F1800 E2.4\n"
    fence = verify_gcode(gcode)
    print("GCode-Fence passed:", fence.passed, "Motions:", fence.motion_commands)

    twin = calibrate_twin([1.12, 1.10, 1.11], [0.98, 0.99, 0.97])
    print("Kalman-Twin stiffness:", round(twin.stiffness.posterior_mean, 4))


if __name__ == "__main__":
    main()
