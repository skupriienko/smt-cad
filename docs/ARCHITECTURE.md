# `smt-cad` Architecture (`PROTO-V49-02`)

`smt-cad` is organized as a zero-dependency Python package backed by a pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates) JSON-over-stdio worker (`smt-cad-worker`) with a transparent pure-Python fallback.

## Module Map

| Capability ID | Module | Responsibility |
| :--- | :--- | :--- |
| **CAP-316** | `smt_cad.simplex` | Exact `Fraction` two-phase Simplex with Bland's rule and deletion-based MUS extraction. |
| **CAP-317** | `smt_cad.flexure` | Monolithic `N=1` compliant flexure beam evaluator and thickness synthesizer (`SF >= 1.5`). |
| **CAP-318** | `smt_cad.gcode_fence` | Modal state-machine verifier for ISO-6983/Marlin G-code (`G90/G91`, `M82/M83`, bounds, feedrate, thermal). |
| **CAP-319** | `smt_cad.kalman_twin` | Recursive Bayesian/Kalman stiffness and thermal residual calibrator with 95% confidence intervals. |

## Execution Flow

1. `smt_cad.rust_core.bridge` checks for `smt-cad-worker` via `SMT_CAD_WORKER_BIN`, `rust/target/release/smt-cad-worker`, `rust/target/debug/smt-cad-worker`, or `PATH`.
2. When available, `flexure` and `kalman_twin` dispatch JSON-over-stdio requests using `subprocess.run(..., shell=False, timeout=5.0)`.
3. If the binary is absent, `bridge.py` executes the identical deterministic pure-Python implementation.
4. `smt-cad-mcp` exposes all five tools over Stdio JSON-RPC 2.0 with bounded output (`<= 8000` chars).
