# `smt-cad` Architecture

## Overview

`smt-cad` (`PROTO-V49-02`) exposes four deterministic engineering verification primitives backed by a `#![forbid(unsafe_code)]`, zero-crate Rust worker communicating via JSON-over-stdio, with a 1:1 pure-Python fallback.

## Modules

- `smt_cad.simplex` (`CAP-316`): Exact rational (`fractions.Fraction`) two-phase Simplex with Bland's rule; outputs SAT witness or MUS.
- `smt_cad.flexure` (`CAP-317`): Monolithic `N=1` compliant flexure beam evaluator enforcing `SF >= 1.5`.
- `smt_cad.gcode_fence` (`CAP-318`): Modal ISO-6983 / Marlin G-code verifier (`G90`/`G91`, `M82`/`M83`, `G0`–`G3`, bounds, feedrate, thermal limits).
- `smt_cad.kalman_twin` (`CAP-319`): Recursive Bayesian/Kalman residual calibrator with 95% CI updates.

## Failure Modes (FMEA)

| Failure Mode | Mitigation |
| :--- | :--- |
| Floating-point Simplex cycling | Exact `fractions.Fraction` + Bland's rule |
| Missing Rust binary | Transparent pure-Python fallback |
| Out-of-envelope G-code move | 1-based line diagnostic before fabrication |

## System Topology & Dual-Plane Pipeline

```text
+-----------------------+     +----------------------------+     +-----------------------+
|  Input Payload / CLI  | --> |  Validation & Parsing      | --> |  Structured Receipt   |
|  Files / stdin / MCP  |     |  Deterministic Gate Rules  |     |  JSON / SARIF / Exit  |
+-----------------------+     +----------------------------+     +-----------------------+
                                           |
  -> Rust Worker (`rust/`, `#![forbid(unsafe_code)]`) / 1:1 Python Fallback
                                           v
                              +----------------------------+
                              |  Evidence & Audit Output   |
                              |  Zero Implicit Side-Effect |
                              +----------------------------+
```

## Module Layout

- `docs/` — Repository module directory.
- `examples/` — Repository module directory.
- `rust/` — Repository module directory.
- `scripts/` — Repository module directory.
- `src/` — Repository module directory.
- `tests/` — Repository module directory.

## Execution Flow & Invariants

1. **Deterministic Input Normalization:** Every input payload is normalized prior to evaluation so repeated runs produce identical digests and exit codes.
2. **Local-First Execution Boundary:** Core checks run offline in CI/CD without mandatory external cloud API calls or hidden network egress.
3. **Explicit Exit-Code Contract:** Exit `0` indicates conformance; non-zero exits signal actionable rule violations or malformed input.
4. **Read-Only Audit Default:** Inspection and validation commands never mutate source artifacts in place unless an explicit write flag is passed.
5. **Bounded Output Budget:** Machine-facing CLI/MCP payloads respect deterministic character ceilings suitable for agent hook consumption.
6. **Zero Implicit Secrets:** Reports redact or omit sensitive credential material from diagnostic output.
7. **Schema & Spec Alignment:** Behavioral rules mirror `docs/spec.md` (where present) and `README.md` CLI/API contracts.
8. **Fallback Parity:** Optional accelerated backends maintain exact behavioral parity with the pure-Python path.

## AIAG-VDA FMEA Failure Mode Matrix

| Failure Mode | Potential Effect | Severity | Occurrence | Detection | Mitigation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Malformed input payload | Crash or ambiguous exit code | High | Medium | High | Strict schema/type validation before rule evaluation |
| Rule drift between docs and code | False pass or false fail in CI | High | Low | Medium | Automated test suite + `docs/spec.md` alignment |
| Silent truncation of diagnostic output | Hidden critical violation | High | Low | High | Deterministic bounded summaries with explicit counts |
| Non-deterministic ordering of findings | Flaky diffs in PR checks | Medium | Low | High | Stable sorted output keys and deterministic hashing |
| Missing optional accelerator binary | Broken local/CI invocation | Medium | Medium | High | Automatic pure-Python fallback path |
| Misuse outside domain scope | Over-trusting static checks | Medium | Medium | Medium | Explicit `When NOT to Use` section in `README.md` |
| Unbounded input size / DoS | Excessive CPU or RAM usage | High | Low | Medium | Streaming or bounded size guards on input files |
| Stale rule catalog / standard edition | Regulatory or policy mismatch | High | Medium | Medium | Versioned catalog metadata & `CHANGELOG.md` tracking |

## Performance & Operational Notes

- **Cold Start:** Designed for fast single-invocation CLI execution inside pre-commit hooks and CI runners.
- **Memory Profile:** Bounded memory footprint proportional to the active input artifact size.
- **Concurrency:** Stateless per-invocation checks can run safely in parallel across disjoint files or repositories.
- **Observability:** Structured JSON / SARIF outputs integrate cleanly with GitHub Code Scanning and automated release gates.

## Verification Gates

Run the repository's native test and static-check toolchain before releasing:

```bash
# Example verification sequence (adapt to repo extras)
pytest -q
ruff check .
```

- Confirm `README.md`, `docs/ARCHITECTURE.md`, and `docs/COMPETITIVE_RESEARCH.md` agree on CLI flags and scope.
- Confirm no secrets, private tokens, or unredacted customer payloads exist in fixtures or examples.
- Track `smt-cad` (oss track) license compliance per `LICENSE` and any commercial companion terms.
