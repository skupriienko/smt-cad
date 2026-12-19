"""Integration tests for CLI and JSON-RPC 2.0 MCP server."""

from __future__ import annotations

import json
from pathlib import Path

from smt_cad.cli import main as cli_main
from smt_cad.mcp_server import handle_jsonrpc_request, run_self_test


def test_cli_lineage_and_doctor(capsys: object) -> None:
    assert cli_main(["--json", "lineage"]) == 0
    out_lineage = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert out_lineage["lineage"]["prototype"]["id"] == "PROTO-V49-02"

    assert cli_main(["--json", "doctor"]) == 0
    out_doc = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert out_doc["version"] == "0.1.2"


def test_cli_subcommands(tmp_path: Path, capsys: object) -> None:
    assert cli_main(["--json", "simplex", "--min-clearance", "2.0", "--max-envelope", "40.0"]) == 0
    s_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert s_out["sat"] is True

    assert cli_main(["--json", "flexure", "--length-mm", "20", "--deflection-mm", "0.5"]) == 0
    f_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert f_out["passed_sf_gate"] is True

    gcode_file = tmp_path / "sample.gcode"
    gcode_file.write_text("G90\nG1 X10 Y10 F1200\n", encoding="utf-8")
    assert cli_main(["--json", "gcode-fence", str(gcode_file)]) == 0
    g_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert g_out["passed"] is True

    assert cli_main(["--json", "kalman-twin", "--samples", "1.05,1.07,1.06"]) == 0
    k_out = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert k_out["posterior_mean"] > 1.0


def test_mcp_self_test_and_tools() -> None:
    summary = run_self_test()
    assert summary["self_test_ok"] is True
    assert summary["tools_count"] == 5

    resp = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {
                "name": "smt_simplex_solve",
                "arguments": {
                    "constraints": [
                        {"cid": "a", "coeffs": {"x": 1}, "op": ">=", "rhs": 2},
                        {"cid": "b", "coeffs": {"x": 1}, "op": "<=", "rhs": 5},
                    ]
                },
            },
        }
    )
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["sat"] is True
