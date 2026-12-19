#!/usr/bin/env python3
"""Edge cases and fallback benchmark for smt-cad."""
from __future__ import annotations

import time

from smt_cad.rust_core.fallback import eval_flexure, kalman_calibrate


def main() -> None:
    res = eval_flexure(2100.0, 45.0, 20.0, 6.0, 1.0, 0.5)
    assert "safety_factor" in res

    t0 = time.perf_counter()
    for _ in range(100):
        kalman_calibrate(1.0, 1.0, 0.01, 0.05, [1.1, 1.09, 1.11])
    dt_ms = (time.perf_counter() - t0) * 1000.0
    print(f"Flexure SF={res['safety_factor']:.2f}, 100 Kalman calibrations in {dt_ms:.2f} ms")


if __name__ == "__main__":
    main()
