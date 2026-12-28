# Architecture: smt-cad

This document specifies the internal architecture, exact rational Simplex solver, monolithic flexure evaluator, modal G-code verifier, Kalman digital-twin calibrator, dual-plane Python/Rust parity contract, and AIAG-VDA FMEA for `smt-cad` (`v0.1.2`, `PROTO-V49-02`).

---

## 1. Architectural Overview

`smt-cad` is a **zero-runtime-dependency Python (`>=3.10`) parametric geometry and manufacturing verification suite** (`dependencies = []` in `pyproject.toml`) paired with a Pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates) JSON-over-stdio worker. It replaces floating-point heuristics and manual slicer inspection with four deterministic, auditable engineering kernels (`CAP-316`–`CAP-319`).

---

## 2. End-to-End Verification Pipeline

```text
  +----------------------------+     +----------------------------+
  | Constraints / Flexure /    | --> | cli.py (smt-cad) /         |
  | G-Code / Sensor Samples    |     | mcp_server.py (smt-cad-mcp)|
  +----------------------------+     +----------------------------+
                                                  |
          +-------------------+-------------------+-------------------+
          v                   v                   v                   v
  +---------------+   +---------------+   +---------------+   +---------------+
  | simplex.py    |   | flexure.py    |   | gcode_fence.py|   | kalman_twin.py|
  | Exact Fraction|   | N=1 beam      |   | ISO-6983 /    |   | Bayesian /    |
  | Two-Phase     |   | stiffness &   |   | Marlin modal  |   | Kalman 95% CI |
  | Bland's rule  |   | SF >= 1.5     |   | state machine |   | calibration   |
  +-------+-------+   +-------+-------+   +-------+-------+   +-------+-------+
          |                   |                   |                   |
          +-------------------+-------------------+-------------------+
                                                  |
                          +-----------------------+-----------------------+
                          v                                               v
          +-------------------------------+               +-------------------------------+
          | Safe Rust Worker (rust/)      |               | rust_core/ (Pure-Python)      |
          | #![forbid(unsafe_code)]       |               | Exact Fallback Parity         |
          | JSON-over-stdio, 0 crates     |               | fractions.Fraction arithmetic |
          +-------------------------------+               +-------------------------------+
```

---

## 3. Core Module Responsibilities (`src/smt_cad/`)

| Module | Capability ID | Key Symbols / Responsibility |
| :--- | :--- | :--- |
| `src/smt_cad/simplex.py` | **CAP-316** (`Simplex-Fit`) | Exact rational (`fractions.Fraction`) two-phase Simplex solver with Bland's anti-cycling rule; returns certified SAT witnesses or minimal unsatisfiable subsets (MUS). |
| `src/smt_cad/flexure.py` | **CAP-317** (`Flexure-N1`) | Monolithic `N=1` compliant flexure beam evaluator and thickness synthesizer computing bending stiffness, axial-to-bending ratio, peak stress, and `SF >= 1.5` safety gate. |
| `src/smt_cad/gcode_fence.py` | **CAP-318** (`GCode-Fence`) | Modal state-machine verifier for ISO-6983 / Marlin G-code (`G90`/`G91`, `M82`/`M83`, `G0`–`G3`, `X`/`Y`/`Z` bounds, feedrate, thermal limits, extrusion monotonicity) with 1-based line diagnostics. |
| `src/smt_cad/kalman_twin.py` | **CAP-319** (`Kalman-Twin`) | Recursive Bayesian/Kalman residual calibrator updating analytical stiffness and thermal multipliers plus 95% confidence intervals from sparse sensor samples. |
| `src/smt_cad/cli.py` | — | `smt-cad` CLI entrypoint (`doctor`, `lineage`, `simplex`, `flexure`, `gcode-fence`, `kalman-twin`, `--json`). |
| `src/smt_cad/mcp_server.py` | — | `smt-cad-mcp` Stdio JSON-RPC 2.0 MCP server (`--self-test`) for agent-driven mechanical verification. |
| `src/smt_cad/rust_core/` | — | Bridge to the `#![forbid(unsafe_code)]` Rust worker with transparent pure-Python fallback. |

---

## 4. Mathematical & Safety Invariants

1. **Exact Rational Feasibility (Zero Floating-Point Cycling):** `simplex.py` uses `fractions.Fraction` with Bland's rule so degenerate constraint systems terminate deterministically without floating-point rounding drift.
2. **Flexure Safety Margin (`SF >= 1.5`):** `flexure.py` rejects candidate beam geometries whose peak bending stress violates the safety factor ceiling.
3. **Modal G-Code Tracking:** `gcode_fence.py` tracks absolute vs relative positioning (`G90`/`G91`) and extrusion (`M82`/`M83`) line-by-line before checking envelope limits, emitting exact 1-based line numbers on violation.
4. **Uncertainty Propagation:** `kalman_twin.py` reports both posterior mean multipliers and 95% confidence bounds rather than bare point estimates.

---

## 5. AIAG-VDA Failure Mode & Effects Analysis (FMEA)

| Failure Mode | Potential Effect | Root Cause | Severity | Mitigation | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Floating-point Simplex cycling | Infinite loop or false SAT | Degenerate pivot under IEEE-754 | High | Exact `Fraction` + Bland's rule | Property + unit tests |
| Flexure plastic yielding | Broken compliant joint | Peak stress exceeds yield / SF | Critical | Mandatory `SF >= 1.5` gate in `flexure.py` | Boundary unit tests |
| G-code envelope crash | Toolhead collision / fire | Out-of-bounds `X`/`Y`/`Z` or temp | Critical | Modal `G90`/`G91` + thermal check (`gcode_fence.py`) | G-code fixture tests |
| Uncalibrated digital twin | Drift between CAD & print | Unmodeled material stiffness | Medium | Kalman posterior + 95% CI (`kalman_twin.py`) | Calibration tests |
| Rust/Python parity drift | Divergent feasibility verdict | Single-plane edit | High | Shared golden fixtures across `rust_core/` | CI parity gate |
| Missing Rust worker | Slightly higher latency | Release crate unbuilt | Low | Automatic pure-Python fallback | Doctor check |

---

## 6. Exit Codes & Integration

| Exit Code | Meaning | Action |
| :--- | :--- | :--- |
| `0` | Constraint system SAT, flexure `SF >= 1.5`, G-code within envelope | Safe to proceed to slicing/fabrication |
| `1` | UNSAT (with MUS), safety factor fail, or G-code violation | Inspect exact 1-based line or MUS diagnostics |
| `2` | Invalid CLI flag or malformed input | Run `smt-cad --help` |

---

## 7. Related Documentation

- [README](../README.md) — overview, quickstart, capability lineage, and competitive matrix
- [Quickstart Example](../examples/quickstart.py) — runnable end-to-end verification script
- [Competitive Research](COMPETITIVE_RESEARCH.md) — comparison vs FreeCAD, OpenSCAD, CadQuery, SolveSpace, and Z3 SMT

---

## 8. Capability Lineage (`PROTO-V49-02`)

| Capability ID | Module | Purpose |
| :--- | :--- | :--- |
| `CAP-316` | `src/smt_cad/simplex.py` | Exact rational two-phase Simplex with Bland's rule (`Simplex-Fit`) |
| `CAP-317` | `src/smt_cad/flexure.py` | Monolithic `N=1` flexure beam synthesis (`Flexure-N1`) |
| `CAP-318` | `src/smt_cad/gcode_fence.py` | Modal ISO-6983 / Marlin G-code verifier (`GCode-Fence`) |
| `CAP-319` | `src/smt_cad/kalman_twin.py` | Bayesian/Kalman stiffness & thermal residual calibrator (`Kalman-Twin`) |

## 9. Operational Constraints

- Zero external Python runtime dependencies (`dependencies = []`) and zero external Rust crates.
- Safe Rust worker uses `#![forbid(unsafe_code)]` over JSON-over-stdio with exact Python fallback.
- Run `smt-cad --json doctor` and `smt-cad-mcp --self-test` after installation to verify runtime health.
- Exact `fractions.Fraction` arithmetic avoids IEEE-754 cycling on degenerate linear constraints.
