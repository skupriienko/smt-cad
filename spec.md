# `smt-cad` Specification (`PROTO-V49-02`)

**Version:** 0.1.0  
**License:** Apache-2.0  
**Lineage:** BWI-316 (Simplex-Fit), BWI-317 (Flexure-N1), BWI-318 (GCode-Fence), BWI-319 (Kalman-Twin) -> `PROTO-V49-02`

## 1. Overview

`smt-cad` is a deterministic verification and synthesis toolkit for parametric CAD clearances, monolithic compliant flexures, ISO-6983/Marlin G-code toolpaths, and recursive Kalman digital-twin residual calibration.

## 2. Core Modules

### 2.1 `simplex` (BWI-316 — Simplex-Fit)
- **Purpose:** Exact rational linear inequality solver and DPLL(T)-style feasibility checker for parametric CSG clearances.
- **Arithmetic:** Exact `fractions.Fraction` (zero floating-point drift).
- **Outputs:**
  - `sat`: `bool`
  - `witness`: `dict[str, str]` (exact rational string `"p/q"` or `"n"` for each variable when SAT)
  - `unsat_core`: `list[str]` (minimal conflicting constraint IDs when UNSAT, computed via deterministic deletion-based MUS extraction)

### 2.2 `flexure` (BWI-317 — Flexure-N1)
- **Purpose:** Monolithic `N=1` compliant rectangular/cantilever flexure beam synthesizer.
- **Inputs:** Young's modulus `E` (MPa), yield strength `sigma_y` (MPa), length `L` (mm), width `b` (mm), thickness `h` (mm), target deflection `delta` (mm), minimum safety factor `min_sf` (default `1.5`).
- **Outputs:**
  - `bending_stiffness_n_per_mm`: $k_b = \frac{E b h^3}{4 L^3}$ (cantilever end-load) or guided-beam $k_g = \frac{E b h^3}{L^3}$ (configurable `guided: bool`, default `False`)
  - `axial_stiffness_n_per_mm`: $k_a = \frac{E b h}{L}$
  - `axial_to_bending_ratio`: $k_a / k_b$
  - `max_stress_mpa`: $\sigma_{\max}$ at `delta`
  - `safety_factor`: $\sigma_y / \sigma_{\max}$
  - `passed_sf_gate`: `safety_factor >= min_sf`

### 2.3 `gcode_fence` (BWI-318 — GCode-Fence)
- **Purpose:** Modal state-machine verifier for ISO-6983 / Marlin G-code.
- **Checks:**
  - Positioning mode `G90` (absolute) / `G91` (incremental)
  - Motion commands `G0`, `G1`, `G2`, `G3`
  - Work-envelope bounds `X`, `Y`, `Z` (`[min, max]` per axis)
  - Feedrate ceiling `F` (mm/min)
  - Thermal (`M104`/`M109`/`M140`/`M190`) and extrusion (`E` monotonicity in `M82`/`M83` or `G90`/`G91`) diagnostics with 1-based line numbers.

### 2.4 `kalman_twin` (BWI-319 — Kalman-Twin)
- **Purpose:** Recursive 1D/multi-channel Bayesian/Kalman stiffness & thermal residual calibrator updating analytical multipliers and 95% uncertainty intervals from sparse sensor samples.
- **Outputs:** Posterior multiplier, posterior variance, 95% confidence interval `[low, high]`, and step-by-step innovation residuals.

## 3. Interfaces
- **Safe Rust Worker:** `rust/Cargo.toml` (`#![forbid(unsafe_code)]`, zero external crates) -> `smt-cad-worker` JSON-over-stdio binary, with transparent pure-Python fallback in `smt_cad.rust_core.bridge`.
- **CLI (`smt-cad`):** `--json`, `lineage`, `doctor`, `simplex`, `flexure`, `gcode-fence`, `kalman-twin`.
- **MCP Server (`smt-cad-mcp`):** Zero-dependency JSON-RPC 2.0 stdio server with `--self-test`.
