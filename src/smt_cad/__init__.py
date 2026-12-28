"""smt-cad: Deterministic SMT parametric geometry, flexure, G-code, and Kalman verifier."""

from __future__ import annotations

from .flexure import FlexureReport, analyze_flexure, synthesize_flexure
from .gcode_fence import EnvelopeConfig, GCodeDiagnostic, GCodeReport, verify_gcode
from .kalman_twin import (
    KalmanChannelReport,
    TwinCalibrationReport,
    calibrate_channel,
    calibrate_twin,
)
from .simplex import (
    LinearConstraint,
    SimplexResult,
    solve_csg_clearances,
    solve_linear_system,
    verify_witness,
)

__version__ = "0.1.2"

CAPABILITY_LINEAGE: dict[str, dict[str, str]] = {
    "prototype": {
        "id": "PROTO-V49-02",
        "name": "smt-cad",
        "version": __version__,
    },
    "CAP-316": {
        "name": "Simplex-Fit",
        "tier": "GREEN Top-5 ROI #2",
        "module": "smt_cad.simplex",
        "prototype": "PROTO-V49-02",
    },
    "CAP-317": {
        "name": "Flexure-N1",
        "tier": "BLUE",
        "module": "smt_cad.flexure",
        "prototype": "PROTO-V49-02",
    },
    "CAP-318": {
        "name": "GCode-Fence",
        "tier": "BLUE",
        "module": "smt_cad.gcode_fence",
        "prototype": "PROTO-V49-02",
    },
    "CAP-319": {
        "name": "Kalman-Twin",
        "tier": "BLUE",
        "module": "smt_cad.kalman_twin",
        "prototype": "PROTO-V49-02",
    },
}

__all__ = [
    "CAPABILITY_LINEAGE",
    "EnvelopeConfig",
    "FlexureReport",
    "GCodeDiagnostic",
    "GCodeReport",
    "KalmanChannelReport",
    "LinearConstraint",
    "SimplexResult",
    "TwinCalibrationReport",
    "__version__",
    "analyze_flexure",
    "calibrate_channel",
    "calibrate_twin",
    "solve_csg_clearances",
    "solve_linear_system",
    "synthesize_flexure",
    "verify_gcode",
    "verify_witness",
]
