"""Zero-dependency Stdio JSON-RPC 2.0 MCP server for `smt-cad`."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from . import BWI_LINEAGE, __version__
from .flexure import analyze_flexure
from .gcode_fence import EnvelopeConfig, verify_gcode
from .kalman_twin import calibrate_channel
from .simplex import LinearConstraint, solve_linear_system

MAX_MCP_CHARS = 8000

MCP_TOOLS: tuple[dict[str, Any], ...] = (
    {
        "name": "smt_simplex_solve",
        "description": "Solve exact rational linear inequalities returning SAT witness or minimal UNSAT core.",
    },
    {
        "name": "smt_flexure_eval",
        "description": "Evaluate monolithic N=1 compliant flexure beam stiffness, stress, and SF>=1.5 gate.",
    },
    {
        "name": "smt_gcode_fence",
        "description": "Verify ISO-6983/Marlin G-code against work-envelope, feedrate, thermal, and extrusion bounds.",
    },
    {
        "name": "smt_kalman_calibrate",
        "description": "Run recursive Bayesian/Kalman residual calibration on sparse sensor observations.",
    },
    {
        "name": "smt_lineage",
        "description": "Return BWI-316..319 to PROTO-V49-02 lineage metadata.",
    },
)


def _bound_output(payload: Any) -> str:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if len(text) <= MAX_MCP_CHARS:
        return text
    return text[: MAX_MCP_CHARS - 20] + "\n... [TRUNCATED]"


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch one MCP tool call deterministically."""
    if name == "smt_lineage":
        return {"version": __version__, "lineage": BWI_LINEAGE}

    if name == "smt_simplex_solve":
        raw_constraints = arguments.get("constraints") or []
        constraints = [
            LinearConstraint(
                cid=str(item["cid"]),
                coeffs=dict(item["coeffs"]),
                op=item["op"],
                rhs=item["rhs"],
            )
            for item in raw_constraints
        ]
        return solve_linear_system(constraints).to_dict()

    if name == "smt_flexure_eval":
        return analyze_flexure(
            e_mpa=float(arguments["e_mpa"]),
            sigma_y_mpa=float(arguments["sigma_y_mpa"]),
            length_mm=float(arguments["length_mm"]),
            width_mm=float(arguments["width_mm"]),
            thickness_mm=float(arguments["thickness_mm"]),
            deflection_mm=float(arguments["deflection_mm"]),
            min_sf=float(arguments.get("min_sf", 1.5)),
            guided=bool(arguments.get("guided", False)),
        ).to_dict()

    if name == "smt_gcode_fence":
        cfg = EnvelopeConfig(
            x_bounds=tuple(arguments.get("x_bounds", (0.0, 220.0))),  # type: ignore[arg-type]
            y_bounds=tuple(arguments.get("y_bounds", (0.0, 220.0))),  # type: ignore[arg-type]
            z_bounds=tuple(arguments.get("z_bounds", (0.0, 250.0))),  # type: ignore[arg-type]
            max_feedrate_mm_min=float(arguments.get("max_feedrate_mm_min", 9000.0)),
        )
        return verify_gcode(str(arguments.get("gcode", "")), cfg).to_dict()

    if name == "smt_kalman_calibrate":
        obs = [float(x) for x in (arguments.get("observations") or [])]
        return calibrate_channel(
            obs,
            prior_mean=float(arguments.get("prior_mean", 1.0)),
            prior_variance=float(arguments.get("prior_variance", 0.25)),
            process_noise=float(arguments.get("process_noise", 0.0)),
            measurement_noise=float(arguments.get("measurement_noise", 0.01)),
        ).to_dict()

    raise ValueError(f"Unknown tool: {name!r}")


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any]:
    """Handle a single JSON-RPC 2.0 MCP request."""
    req_id = req.get("id")
    method = str(req.get("method", ""))
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "smt-cad", "version": __version__},
                "capabilities": {"tools": {}},
            },
        }
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": t["name"],
                        "description": t["description"],
                        "inputSchema": {"type": "object", "properties": {}},
                    }
                    for t in MCP_TOOLS
                ]
            },
        }
    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        try:
            res = call_tool(tool_name, args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": _bound_output(res)}]},
            }
        except (ValueError, KeyError, TypeError, OSError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_self_test() -> dict[str, Any]:
    """Run deterministic in-process JSON-RPC 2.0 self-test."""
    init_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    list_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    call_resp = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "smt_flexure_eval",
                "arguments": {
                    "e_mpa": 2100.0,
                    "sigma_y_mpa": 45.0,
                    "length_mm": 20.0,
                    "width_mm": 6.0,
                    "thickness_mm": 1.0,
                    "deflection_mm": 0.5,
                },
            },
        }
    )
    tools = list_resp.get("result", {}).get("tools", [])
    ok = (
        "result" in init_resp
        and len(tools) == len(MCP_TOOLS)
        and "result" in call_resp
    )
    return {"self_test_ok": ok, "tools_count": len(tools), "version": __version__}


def main(argv: Sequence[str] | None = None) -> int:
    """Run Stdio JSON-RPC 2.0 MCP server loop or `--self-test`."""
    parser = argparse.ArgumentParser(prog="smt-cad-mcp", description="MCP server for smt-cad.")
    parser.add_argument("--self-test", action="store_true", help="Run self-test and exit.")
    args = parser.parse_args(argv)

    if args.self_test:
        summary = run_self_test()
        sys.stdout.write(json.dumps(summary, indent=2) + "\n")
        return 0 if summary["self_test_ok"] else 1

    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            req = json.loads(text)
            resp = handle_jsonrpc_request(req)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
