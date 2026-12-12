# Changelog

All notable changes to `smt-cad` are documented in this file.

## [0.1.1] - 2026-12-12

### Changed
- Standardized CI matrix, packaging floors, 5-tier smoke tests, and release hygiene.

## [0.1.0] - 2026-12-10

### Added
- Initial release of `smt-cad` (`PROTO-V49-02`) implementing BWI-316 through BWI-319:
  - `simplex`: Exact rational/linear Simplex & DPLL(T)-style inequality solver for parametric CSG clearances.
  - `flexure`: Monolithic N=1 compliant flexure beam synthesizer with bending stiffness, axial stiffness ratio, max stress, and Safety Factor (SF >= 1.5) gate.
  - `gcode_fence`: Modal state-machine verifier for ISO-6983/Marlin G-code checking G90/G91, G0/G1/G2/G3, work-envelope bounds X/Y/Z, feedrate ceilings, and thermal/extrusion monotonicity.
  - `kalman_twin`: Recursive Bayesian/Kalman stiffness & thermal residual calibrator.
- Safe Rust core (`#![forbid(unsafe_code)]`, zero external crates) with `smt-cad-worker` JSON-over-stdio binary and pure-Python fallback.
- CLI (`smt-cad`) with `--json`, `lineage`, `doctor`, and 4 algorithmic subcommands (`simplex`, `flexure`, `gcode-fence`, `kalman-twin`).
- Zero-dependency JSON-RPC 2.0 stdio MCP server (`smt-cad-mcp`) with `--self-test`.
- 5-tier test suite (`unit`, `integration`, `property`, `fuzz`, `mutation`) and CI workflow.
