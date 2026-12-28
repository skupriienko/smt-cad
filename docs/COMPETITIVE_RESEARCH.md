# Competitive Research: smt-cad

**Document Type:** Parametric CAD, Constraint Solver & G-Code Verification Analysis  
**Target System:** `smt-cad` — zero-dependency Python (`>=3.10`) + `#![forbid(unsafe_code)]` Rust suite providing exact rational Simplex clearance checking (`CAP-316`), monolithic compliant flexure synthesis (`CAP-317`), modal ISO-6983 G-code envelope verification (`CAP-318`), and Kalman digital-twin calibration (`CAP-319`).

---

## 1. Executive Summary

Open-source parametric CAD ecosystems—**FreeCAD**, **OpenSCAD**, **CadQuery**, and **SolveSpace**—excel at interactive 3D modeling, scriptable CSG/B-rep geometry, and STEP/STL generation. Meanwhile, formal SMT theorem provers like **Microsoft Z3** offer exact symbolic solving but require heavy C++ runtimes and have no native G-code or compliant-flexure verification layers.

`smt-cad` fills the lightweight **pre-fabrication verification and CI/CD gate** wedge: running headless with zero external Python runtime dependencies and zero external Rust crates to certify clearances with exact rational Simplex (SAT/MUS), size monolithic flexures (`SF >= 1.5`), lint ISO-6983/Marlin G-code with 1-based line diagnostics, and calibrate stiffness residuals with a Kalman filter—directly over CLI or Stdio MCP (`smt-cad-mcp`).

---

## 2. Key Research Findings

1. **FreeCAD (~37k GitHub stars) dominates interactive open-source parametric CAD with a numerical Sketcher solver.** Its Sketcher workbench uses Levenberg-Marquardt / Newton-Raphson non-linear numerical solving with a Degree-of-Freedom (DoF) counter, which is powerful for GUI drafting but relies on floating-point approximations rather than exact rational SAT/MUS certificates.
   - Source: https://github.com/FreeCAD/FreeCAD
2. **OpenSCAD (~11k GitHub stars) is purely procedural CSG with no constraint solver.** Engineers calculate clearances and offsets explicitly in scripts; there is no built-in minimal unsatisfiable subset (MUS) reporting when design constraints conflict.
   - Source: https://github.com/openscad/openscad
3. **CadQuery (~6.4k GitHub stars) brings Pythonic B-rep modeling over OpenCASCADE.** While ideal for programmatic STEP exports, it carries the heavy OpenCASCADE (`OCP`) native stack and does not include modal G-code envelope checking or Kalman digital-twin calibration.
   - Source: https://github.com/CadQuery/cadquery
4. **SolveSpace (~4.3k GitHub stars) unifies 2D/3D sketching and linkages in a single numerical constraint solver.** It isolates over-constrained sketches cleanly, yet uses floating-point Newton iteration rather than exact rational two-phase Simplex with Bland's anti-cycling rule.
   - Source: https://github.com/solvespace/solvespace
5. **Z3 SMT Solver provides exact DPLL(T) arithmetic solving without CAD/CAM ergonomics.** Researchers occasionally embed Z3 to verify geometric invariants symbolically, but it introduces a large C++ dependency and omits flexure mechanics, G-code modal verification, and sensor calibration.
   - Source: https://github.com/Z3Prover/z3
6. **ISO 6983 (RS-274) modal G-code verification prevents silent toolhead collisions and thermal hazards.** Because `G90`/`G91` and `M82`/`M83` persist across lines, stateless regex checks miss cumulative envelope drift—requiring a true modal state machine with 1-based line diagnostics.
   - Source: https://www.iso.org/standard/43401.html

---

## 3. Competitor Profiles

### 3.1 FreeCAD (`FreeCAD/FreeCAD`)

- **Architecture:** Modular C++/Python GUI CAD platform with Sketcher numerical constraint solver and Path/CAM workbenches.
- **Strengths:** Full-featured feature-tree modeling, B-rep solids, STEP/IGES exchange, and large ecosystem (~37k stars).
- **Gaps vs `smt-cad`:** Heavy desktop footprint; numerical solver lacks exact rational SAT/MUS certificates, headless Stdio MCP integration, and built-in Kalman residual calibration.
- **Source:** https://github.com/FreeCAD/FreeCAD

### 3.2 OpenSCAD (`openscad/openscad`)

- **Architecture:** Script-driven procedural CSG modeler rendering polygon meshes.
- **Strengths:** Diff-friendly text source and strong 3D-printing community (~11k stars).
- **Gaps vs `smt-cad`:** No constraint solver, no compliant flexure safety gate, and no G-code envelope verification.
- **Source:** https://github.com/openscad/openscad

### 3.3 CadQuery (`CadQuery/cadquery`)

- **Architecture:** Python library wrapping OpenCASCADE (`OCP`) with fluent workplane selectors.
- **Strengths:** True B-rep geometry, fillets, lofts, and STEP exports from Python (~6.4k stars).
- **Gaps vs `smt-cad`:** Heavy native dependency (`OCP`); lacks exact rational Simplex MUS, modal G-code linting, and Stdio MCP server.
- **Source:** https://github.com/CadQuery/cadquery

### 3.4 SolveSpace (`solvespace/solvespace`)

- **Architecture:** Lightweight C++ parametric 2D/3D CAD and linkage simulator with custom numerical solver.
- **Strengths:** Fast constraint solving for mechanical linkages and assemblies (~4.3k stars).
- **Gaps vs `smt-cad`:** Desktop-oriented numerical solver; no G-code safety fence, flexure `SF >= 1.5` gate, or MCP interface.
- **Source:** https://github.com/solvespace/solvespace

### 3.5 Z3 Theorem Prover (`Z3Prover/z3`)

- **Architecture:** High-performance C++ DPLL(T) SMT solver over exact reals, integers, and bitvectors.
- **Strengths:** General-purpose symbolic reasoning and automated proof generation.
- **Gaps vs `smt-cad`:** Heavy C++ dependency and no domain kernels for compliant flexures, ISO-6983 G-code, or Kalman calibration.
- **Source:** https://github.com/Z3Prover/z3

---

## 4. Multi-Dimensional Comparison Matrix

| Dimension | `smt-cad` | `FreeCAD` | `OpenSCAD` | `CadQuery` | `SolveSpace` | `Z3 SMT` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Exact rational SAT / MUS** | Yes (`Fraction`) | No (num.) | No | No | No (num.) | Yes |
| **Monolithic `N=1` flexure gate** | Yes (`SF >= 1.5`) | Manual | No | Manual | No | No |
| **Modal ISO-6983 G-code fence** | Yes (1-based) | Visual/CAM | No | No | No | No |
| **Kalman digital-twin calibration** | Yes (95% CI) | No | No | No | No | No |
| **3D B-rep / mesh modeling** | No | Yes | Mesh | Yes | Yes | No |
| **GUI interactive sketching** | No | Yes | No | No | Yes | No |
| **Headless Stdio MCP server** | Built-in | No | No | No | No | No |
| **Runtime dependency footprint** | `0` (stdlib) | Heavy GUI | C++/CGAL | OpenCASCADE | C++ GUI | C++ lib |
| **Safe Rust zero-crate worker** | Yes | No | No | No | No | No |

---

## 5. When Competitors Are Strictly Superior

- Choose **FreeCAD** for full-featured interactive 3D parametric feature-tree modeling and STEP/IGES assembly workflows.
- Choose **OpenSCAD** for scriptable CSG mesh generation targeting hobbyist and rapid 3D-printing workflows.
- Choose **CadQuery** for programmatic Python B-rep CAD generation with true fillets, lofts, and STEP outputs.
- Choose **SolveSpace** for fast interactive 2D/3D mechanical linkage sketching and assembly animation.
- Choose **Z3 SMT** for general-purpose nonlinear symbolic proofs or formal verification beyond linear rational Simplex constraints.

---

## 6. Hybrid Fabrication Pipeline

1. Author 3D geometry in **CadQuery**, **OpenSCAD**, or **FreeCAD**.
2. Run **`smt-cad`** headless in CI (or via `smt-cad-mcp`) to certify clearance constraints (`simplex`), compliant beam safety (`flexure`), and sliced ISO-6983 G-code envelopes (`gcode-fence`).
3. Feed sparse physical test measurements into `kalman-twin` to update analytical stiffness/thermal multipliers with 95% confidence bounds.

---

## 7. Verification & Benchmark Posture

`smt-cad` publishes no fabricated competitor benchmarks. Local checks confirm exact rational anti-cycling behavior in `simplex.py`, `SF >= 1.5` gating in `flexure.py`, modal `G90`/`G91` tracking in `gcode_fence.py`, and Safe Rust parity with pure-Python fallback.

---

## 8. Verified Primary Sources

- https://github.com/FreeCAD/FreeCAD
- https://github.com/openscad/openscad
- https://github.com/CadQuery/cadquery
- https://github.com/solvespace/solvespace
- https://github.com/Z3Prover/z3
- https://www.iso.org/standard/43401.html

---

## 9. Engineering Scope Boundaries

| Workload | Recommended Tool | Reason |
| :--- | :--- | :--- |
| Exact linear clearance SAT / MUS in CI | `smt-cad` (`simplex.py`) | Zero-dep `Fraction` solver |
| Monolithic `N=1` flexure beam sizing | `smt-cad` (`flexure.py`) | Built-in `SF >= 1.5` gate |
| ISO-6983 / Marlin G-code safety lint | `smt-cad` (`gcode_fence.py`) | Modal 1-based line diagnostics |
| Organic NURBS / B-rep sculpting | **FreeCAD** / **CadQuery** | Full 3D CAD kernel |
| Nonlinear 3D FEA / CFD simulation | Dedicated FEA suite | Beyond 1D beam analytics |

---

## 10. Maintenance & Re-Evaluation Triggers

- Re-evaluate this comparison if **FreeCAD**, **CadQuery**, or **SolveSpace** ship headless exact-rational MUS solvers or native Stdio MCP verification servers.
- Re-check `gcode_fence.py` modal rules when adopting new Marlin or ISO-6983 dialect extensions.
