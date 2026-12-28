# `smt-cad`

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg?style=flat-square)](https://www.python.org/downloads/)
[![Safe Rust Core](https://img.shields.io/badge/core-forbid(unsafe__code)-orange.svg?style=flat-square)](rust/Cargo.toml)
[![MCP](https://img.shields.io/badge/MCP-stdio%20JSON--RPC-green.svg?style=flat-square)](src/smt_cad/)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg?style=flat-square)](LICENSE)

**Deterministic SMT parametric geometry, monolithic compliant flexure synthesis, G-code envelope verification, and Kalman digital-twin residual calibration.** `smt-cad` (`PROTO-V49-02`) provides zero-dependency Python modules backed by a pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates) JSON-over-stdio worker with a transparent pure-Python fallback.

## The Problem

Parametric CAD clearances, compliant flexure safety factors, and G-code machine envelopes are typically checked with floating-point heuristics or manual slicer inspection, risking silent collisions, over-stress, or unverified toolpaths.

```text
  Constraints / Flexure / G-Code / Sensor Samples
                        |
                        v
  +--------------------------------------------+
  | Simplex-Fit | Flexure-N1 | GCode-Fence |   |
  | Kalman-Twin                                |
  +---------------------+----------------------+
                        |
          +-------------+-------------+
          v                           v
   [Safe Rust Worker]          [Pure-Python]
   (JSON-over-stdio)          (Exact Fallback)
```

## Quickstart

```bash
smt-cad --json doctor
smt-cad --json lineage
smt-cad --json simplex --min-clearance 1.5 --max-envelope 45.0
smt-cad --json flexure --length-mm 20 --deflection-mm 0.5
smt-cad --json kalman-twin --samples 1.12,1.10,1.11
smt-cad-mcp --self-test
```

See [examples/quickstart.py](examples/quickstart.py) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Installation

```bash
cargo build --release --manifest-path rust/Cargo.toml
pip install -e ".[dev]"
```

## Features & Capability Lineage

- **Simplex-Fit (`smt_cad.simplex`):** Exact rational (`fractions.Fraction`) two-phase Simplex solver with Bland's rule, returning certified SAT witnesses or minimal conflicting constraint sets (MUS) for parametric CSG clearances.
- **Flexure-N1 (`smt_cad.flexure`):** Monolithic `N=1` compliant flexure beam evaluator and thickness synthesizer computing bending stiffness, axial-to-bending stiffness ratio, peak stress, and the `SF >= 1.5` safety gate.
- **GCode-Fence (`smt_cad.gcode_fence`):** Modal state-machine verifier for ISO-6983 / Marlin G-code checking `G90`/`G91`, `M82`/`M83`, `G0`–`G3` motion, `X`/`Y`/`Z` work-envelope bounds, feedrate ceilings, thermal limits, and extrusion monotonicity with 1-based line diagnostics.
- **Kalman-Twin (`smt_cad.kalman_twin`):** Recursive Bayesian/Kalman stiffness and thermal residual calibrator updating analytical multipliers and 95% confidence intervals from sparse sensor samples.
- **CLI & MCP Server:** `smt-cad` CLI (`--json`, `lineage`, `doctor`, and 4 subcommands) and `smt-cad-mcp` Stdio JSON-RPC 2.0 server (`--self-test`).

| Capability ID | Name | Tier | Module | Prototype |
| :--- | :--- | :--- | :--- | :--- |
| **CAP-316** | Simplex-Fit | GREEN Top-5 ROI #2 | `smt_cad.simplex` | `PROTO-V49-02` |
| **CAP-317** | Flexure-N1 | BLUE | `smt_cad.flexure` | `PROTO-V49-02` |
| **CAP-318** | GCode-Fence | BLUE | `smt_cad.gcode_fence` | `PROTO-V49-02` |
| **CAP-319** | Kalman-Twin | BLUE | `smt_cad.kalman_twin` | `PROTO-V49-02` |

## Benchmarks

- Exact rational arithmetic eliminates floating-point cycling in two-phase Simplex.
- Zero external Python runtime dependencies and zero external Rust crates.

## Competitive Comparison Matrix

| Capability | `FreeCAD` | `OpenSCAD` | `CadQuery` | `SolveSpace` | `Z3 SMT` | `smt-cad` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Exact Rational SAT / MUS | No (numerical) | No | No | No (numerical) | Yes (heavy C++) | Yes (`Simplex-Fit`) |
| Monolithic `N=1` Flexure Gate | Manual | No | Manual | No | No | Yes (`Flexure-N1`) |
| 1-Based G-Code Safety Diagnostics | Visual only | No | No | No | No | Yes (`GCode-Fence`) |
| Kalman Digital-Twin Calibration | No | No | No | No | No | Yes (`Kalman-Twin`) |
| CI/CD & Stdio MCP Native | No | CLI render | Python lib | CLI export | Library | Yes (`smt-cad-mcp`) |
| Runtime Dependencies | Heavy desktop | C++/CGAL | OpenCASCADE | C++ GUI | C++ solver | Zero |

See [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md).

## When NOT to Use

- Do **not** use `smt-cad` for freeform organic B-spline/NURBS sculpting or photorealistic rendering.
- Do **not** use `smt-cad` as a full 3D finite-element solver (FEA) for nonlinear plasticity or thermal-fluid CFD.

## Documentation & Verification

- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Competitive Research: [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md)
- Quickstart Example: [examples/quickstart.py](examples/quickstart.py)

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
