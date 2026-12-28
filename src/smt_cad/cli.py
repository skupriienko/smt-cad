"""Command-line interface for `smt-cad`."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import CAPABILITY_LINEAGE, __version__
from .flexure import analyze_flexure
from .gcode_fence import EnvelopeConfig, verify_gcode
from .kalman_twin import calibrate_channel
from .rust_core import worker_ping
from .simplex import LinearConstraint, solve_csg_clearances, solve_linear_system


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        return
    for key, val in payload.items():
        sys.stdout.write(f"{key}: {val}\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smt-cad",
        description="Deterministic SMT parametric geometry, flexure, G-code, and Kalman verifier.",
    )
    parser.add_argument("--version", action="version", version=f"smt-cad {__version__}")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("lineage", help="Show CAP-316..319 -> PROTO-V49-02 lineage mapping.")
    sub.add_parser("doctor", help="Check Rust worker and Python runtime readiness.")

    p_simplex = sub.add_parser(
        "simplex", help="Solve parametric CSG clearances or JSON constraints."
    )
    p_simplex.add_argument("--constraints-json", type=Path, help="Path to JSON constraint list.")
    p_simplex.add_argument("--min-clearance", type=float, default=1.0)
    p_simplex.add_argument("--max-envelope", type=float, default=50.0)
    p_simplex.add_argument("--part-a-width", type=float, default=12.0)
    p_simplex.add_argument("--part-b-width", type=float, default=15.0)

    p_flex = sub.add_parser("flexure", help="Evaluate monolithic N=1 compliant flexure beam.")
    p_flex.add_argument("--e-mpa", type=float, default=2100.0)
    p_flex.add_argument("--sigma-y-mpa", type=float, default=45.0)
    p_flex.add_argument("--length-mm", type=float, default=20.0)
    p_flex.add_argument("--width-mm", type=float, default=6.0)
    p_flex.add_argument("--thickness-mm", type=float, default=1.0)
    p_flex.add_argument("--deflection-mm", type=float, default=0.5)
    p_flex.add_argument("--min-sf", type=float, default=1.5)
    p_flex.add_argument("--guided", action="store_true")

    p_gcode = sub.add_parser("gcode-fence", help="Verify ISO-6983/Marlin G-code file.")
    p_gcode.add_argument("path", type=Path, help="Path to .gcode file.")
    p_gcode.add_argument("--max-feedrate", type=float, default=9000.0)
    p_gcode.add_argument("--max-x", type=float, default=220.0)
    p_gcode.add_argument("--max-y", type=float, default=220.0)
    p_gcode.add_argument("--max-z", type=float, default=250.0)

    p_kalman = sub.add_parser("kalman-twin", help="Run 1D recursive Kalman residual calibration.")
    p_kalman.add_argument(
        "--samples",
        required=True,
        help="Comma-separated float observations, e.g. 1.08,1.11,1.09",
    )
    p_kalman.add_argument("--prior-mean", type=float, default=1.0)
    p_kalman.add_argument("--prior-variance", type=float, default=0.25)
    p_kalman.add_argument("--process-noise", type=float, default=0.0)
    p_kalman.add_argument("--measurement-noise", type=float, default=0.01)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    as_json = bool(args.json)

    if args.command == "lineage":
        _emit({"lineage": CAPABILITY_LINEAGE}, as_json)
        return 0

    if args.command == "doctor":
        ping = worker_ping()
        _emit({**ping, "version": __version__}, as_json)
        return 0

    if args.command == "simplex":
        if args.constraints_json is not None:
            raw = json.loads(args.constraints_json.read_text(encoding="utf-8"))
            constraints = [
                LinearConstraint(
                    cid=str(item["cid"]),
                    coeffs=dict(item["coeffs"]),
                    op=item["op"],
                    rhs=item["rhs"],
                )
                for item in raw
            ]
            res = solve_linear_system(constraints)
        else:
            res = solve_csg_clearances(
                min_clearance_mm=args.min_clearance,
                max_envelope_mm=args.max_envelope,
                part_a_width_mm=args.part_a_width,
                part_b_width_mm=args.part_b_width,
            )
        _emit(res.to_dict(), as_json)
        return 0 if res.sat else 1

    if args.command == "flexure":
        flex_rep = analyze_flexure(
            e_mpa=args.e_mpa,
            sigma_y_mpa=args.sigma_y_mpa,
            length_mm=args.length_mm,
            width_mm=args.width_mm,
            thickness_mm=args.thickness_mm,
            deflection_mm=args.deflection_mm,
            min_sf=args.min_sf,
            guided=args.guided,
        )
        _emit(flex_rep.to_dict(), as_json)
        return 0 if flex_rep.passed_sf_gate else 1

    if args.command == "gcode-fence":
        text = args.path.read_text(encoding="utf-8")
        cfg = EnvelopeConfig(
            x_bounds=(0.0, args.max_x),
            y_bounds=(0.0, args.max_y),
            z_bounds=(0.0, args.max_z),
            max_feedrate_mm_min=args.max_feedrate,
        )
        gcode_rep = verify_gcode(text, cfg)
        _emit(gcode_rep.to_dict(), as_json)
        return 0 if gcode_rep.passed else 1

    if args.command == "kalman-twin":
        obs = [float(tok.strip()) for tok in str(args.samples).split(",") if tok.strip()]
        kalman_rep = calibrate_channel(
            obs,
            prior_mean=args.prior_mean,
            prior_variance=args.prior_variance,
            process_noise=args.process_noise,
            measurement_noise=args.measurement_noise,
        )
        _emit(kalman_rep.to_dict(), as_json)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
