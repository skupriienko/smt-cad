"""Deterministic fuzz tests for G-code parser and MCP JSON-RPC dispatcher."""

from __future__ import annotations

import random

from smt_cad import verify_gcode
from smt_cad.mcp_server import handle_jsonrpc_request


def test_fuzz_gcode_never_crashes() -> None:
    rng = random.Random(42)
    tokens = [
        "G0",
        "G1",
        "G2",
        "G90",
        "G91",
        "G92",
        "M82",
        "M83",
        "M104",
        "X10",
        "Y-5",
        "Z300",
        "F5000",
        "E1.2",
        "; comment",
        "(paren)",
        "BAD",
    ]
    for _ in range(50):
        lines = [
            " ".join(rng.choices(tokens, k=rng.randint(1, 5))) for _ in range(rng.randint(1, 10))
        ]
        rep = verify_gcode("\n".join(lines))
        assert isinstance(rep.passed, bool)
        assert rep.lines_scanned == len(lines)


def test_fuzz_mcp_malformed_requests_return_jsonrpc_error() -> None:
    for bad_method in ("", "unknown/op", "tools/missing"):
        resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": bad_method})
        assert "error" in resp
        assert resp["error"]["code"] == -32601
