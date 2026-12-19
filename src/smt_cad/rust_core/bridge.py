"""Subprocess JSON-over-stdio bridge to `smt-cad-worker` with pure-Python fallback."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

_DEFAULT_TIMEOUT_SEC = 5.0


def find_worker_binary() -> Path | None:
    """Locate the compiled `smt-cad-worker` binary if present."""
    env_bin = os.environ.get("SMT_CAD_WORKER_BIN")
    if env_bin:
        candidate = Path(env_bin)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate

    pkg_root = Path(__file__).resolve().parents[3]
    for rel in (
        Path("rust/target/release/smt-cad-worker"),
        Path("rust/target/debug/smt-cad-worker"),
    ):
        candidate = pkg_root / rel
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate

    which_bin = shutil.which("smt-cad-worker")
    if which_bin:
        return Path(which_bin)
    return None


def _call_worker(
    payload: dict[str, Any], timeout: float = _DEFAULT_TIMEOUT_SEC
) -> dict[str, Any] | None:
    """Invoke `smt-cad-worker` via `subprocess.run(..., shell=False)`."""
    binary = find_worker_binary()
    if binary is None:
        return None
    try:
        proc = subprocess.run(
            [str(binary)],
            input=json.dumps(payload) + "\n",
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    line = proc.stdout.strip().splitlines()
    if not line:
        return None
    try:
        parsed = json.loads(line[0])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict) or not parsed.get("ok"):
        return None
    return parsed


def worker_ping() -> dict[str, Any]:
    """Ping the Rust worker, returning backend status."""
    resp = _call_worker({"cmd": "ping"})
    if resp is not None:
        return {
            "backend": str(resp.get("backend", "rust")),
            "worker_available": True,
            "worker_path": str(find_worker_binary() or ""),
            "version": str(resp.get("version", "0.1.2")),
        }
    return {
        "backend": "python-fallback",
        "worker_available": False,
        "worker_path": "",
        "version": "0.1.2",
    }


def _py_eval_flexure(
    e_mpa: float,
    sigma_y_mpa: float,
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    deflection_mm: float,
    min_sf: float,
    guided: bool,
) -> dict[str, Any]:
    if (
        e_mpa <= 0.0
        or sigma_y_mpa <= 0.0
        or length_mm <= 0.0
        or width_mm <= 0.0
        or thickness_mm <= 0.0
        or min_sf <= 0.0
    ):
        raise ValueError("material and geometric parameters must be strictly positive")
    if deflection_mm < 0.0:
        raise ValueError("deflection_mm must be non-negative")

    h3 = thickness_mm**3
    l3 = length_mm**3
    bending_k = (e_mpa * width_mm * h3) / (l3 if guided else 4.0 * l3)
    axial_k = (e_mpa * width_mm * thickness_mm) / length_mm
    ratio = axial_k / bending_k
    if deflection_mm == 0.0:
        max_stress = 0.0
        sf = math.inf
    else:
        coeff = 3.0 if guided else 1.5
        max_stress = (coeff * e_mpa * thickness_mm * deflection_mm) / (length_mm * length_mm)
        sf = sigma_y_mpa / max_stress
    return {
        "bending_stiffness_n_per_mm": bending_k,
        "axial_stiffness_n_per_mm": axial_k,
        "axial_to_bending_ratio": ratio,
        "max_stress_mpa": max_stress,
        "safety_factor": sf,
        "passed_sf_gate": sf >= min_sf,
        "backend": "python-fallback",
    }


def eval_flexure(
    e_mpa: float,
    sigma_y_mpa: float,
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    deflection_mm: float,
    min_sf: float = 1.5,
    guided: bool = False,
    *,
    use_rust: bool = True,
) -> dict[str, Any]:
    """Evaluate monolithic N=1 flexure beam via Rust worker or Python fallback."""
    if use_rust:
        resp = _call_worker(
            {
                "cmd": "flexure",
                "e_mpa": float(e_mpa),
                "sigma_y_mpa": float(sigma_y_mpa),
                "length_mm": float(length_mm),
                "width_mm": float(width_mm),
                "thickness_mm": float(thickness_mm),
                "deflection_mm": float(deflection_mm),
                "min_sf": float(min_sf),
                "guided": bool(guided),
            }
        )
        if resp is not None:
            resp["backend"] = "rust"
            return resp
    return _py_eval_flexure(
        e_mpa, sigma_y_mpa, length_mm, width_mm, thickness_mm, deflection_mm, min_sf, guided
    )


def _py_kalman_calibrate(
    prior_mean: float,
    prior_variance: float,
    process_noise: float,
    measurement_noise: float,
    observations: list[float],
) -> dict[str, Any]:
    if prior_variance <= 0.0 or process_noise < 0.0 or measurement_noise <= 0.0:
        raise ValueError("invalid Kalman noise/variance parameters")
    x = float(prior_mean)
    p = float(prior_variance)
    innovations: list[float] = []
    for z in observations:
        if not math.isfinite(z):
            raise ValueError("observation must be finite")
        p_pred = p + process_noise
        y = z - x
        s = p_pred + measurement_noise
        k = p_pred / s
        x += k * y
        p = (1.0 - k) * p_pred
        innovations.append(y)
    margin = 1.959963984540054 * math.sqrt(p)
    return {
        "posterior_mean": x,
        "posterior_variance": p,
        "ci95_low": x - margin,
        "ci95_high": x + margin,
        "innovations": innovations,
        "backend": "python-fallback",
    }


def kalman_calibrate(
    prior_mean: float,
    prior_variance: float,
    process_noise: float,
    measurement_noise: float,
    observations: list[float],
    *,
    use_rust: bool = True,
) -> dict[str, Any]:
    """Run 1D recursive Kalman calibration via Rust worker or Python fallback."""
    if use_rust:
        resp = _call_worker(
            {
                "cmd": "kalman",
                "prior_mean": float(prior_mean),
                "prior_variance": float(prior_variance),
                "process_noise": float(process_noise),
                "measurement_noise": float(measurement_noise),
                "observations": [float(v) for v in observations],
            }
        )
        if resp is not None:
            resp["backend"] = "rust"
            return resp
    return _py_kalman_calibrate(
        prior_mean, prior_variance, process_noise, measurement_noise, observations
    )
