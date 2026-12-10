"""BWI-318 (GCode-Fence): Modal state-machine verifier for ISO-6983 / Marlin G-code."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_PAREN_COMMENT_RE = re.compile(r"\([^)]*\)")
_WORD_RE = re.compile(r"([A-Za-z])([+-]?\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class EnvelopeConfig:
    """Work-envelope, feedrate, thermal, and extrusion safety bounds."""

    x_bounds: tuple[float, float] = (0.0, 220.0)
    y_bounds: tuple[float, float] = (0.0, 220.0)
    z_bounds: tuple[float, float] = (0.0, 250.0)
    max_feedrate_mm_min: float = 9000.0
    max_hotend_c: float = 285.0
    max_bed_c: float = 110.0
    max_retract_mm: float = 0.0
    require_thermal_monotonic: bool = False


@dataclass(frozen=True)
class GCodeDiagnostic:
    """A single line-numbered G-code verification diagnostic."""

    line: int
    code: str
    message: str

    def to_dict(self) -> dict[str, object]:
        return {"line": self.line, "code": self.code, "message": self.message}


@dataclass(frozen=True)
class GCodeReport:
    """Summary of modal state-machine verification."""

    passed: bool
    lines_scanned: int
    motion_commands: int
    final_position: dict[str, float]
    max_feedrate_seen: float
    diagnostics: list[GCodeDiagnostic] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "lines_scanned": self.lines_scanned,
            "motion_commands": self.motion_commands,
            "final_position": dict(self.final_position),
            "max_feedrate_seen": self.max_feedrate_seen,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }


def _strip_comments(line: str) -> str:
    no_semi = line.split(";", 1)[0]
    return _PAREN_COMMENT_RE.sub("", no_semi).strip()


def verify_gcode(gcode_text: str, config: EnvelopeConfig | None = None) -> GCodeReport:
    """Verify G-code against modal positioning, envelope, feedrate, and thermal/extrusion rules."""
    cfg = config or EnvelopeConfig()
    absolute_xyz = True
    absolute_e = True

    pos_x = 0.0
    pos_y = 0.0
    pos_z = 0.0
    pos_e = 0.0
    feedrate = 0.0
    max_feed_seen = 0.0
    last_hotend_c = 0.0
    last_bed_c = 0.0
    motion_count = 0
    diagnostics: list[GCodeDiagnostic] = []

    lines = gcode_text.splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        cleaned = _strip_comments(raw_line)
        if not cleaned:
            continue

        words = [(m.group(1).upper(), float(m.group(2))) for m in _WORD_RE.finditer(cleaned)]
        if not words:
            continue

        g_codes = [round(v) for k, v in words if k == "G"]
        m_codes = [round(v) for k, v in words if k == "M"]
        params = {k: v for k, v in words if k not in ("G", "M")}

        for g in g_codes:
            if g == 90:
                absolute_xyz = True
            elif g == 91:
                absolute_xyz = False

        for m in m_codes:
            if m == 82:
                absolute_e = True
            elif m == 83:
                absolute_e = False
            elif m in (104, 109) and "S" in params:
                temp = params["S"]
                if temp < 0.0 or temp > cfg.max_hotend_c:
                    diagnostics.append(
                        GCodeDiagnostic(
                            line=line_no,
                            code="GC-THERMAL-HOTEND",
                            message=f"Hotend target {temp:.1f}C outside [0, {cfg.max_hotend_c:.1f}]",
                        )
                    )
                if cfg.require_thermal_monotonic and temp < last_hotend_c:
                    diagnostics.append(
                        GCodeDiagnostic(
                            line=line_no,
                            code="GC-THERMAL-DROP",
                            message=f"Hotend target dropped from {last_hotend_c:.1f}C to {temp:.1f}C",
                        )
                    )
                last_hotend_c = temp
            elif m in (140, 190) and "S" in params:
                temp = params["S"]
                if temp < 0.0 or temp > cfg.max_bed_c:
                    diagnostics.append(
                        GCodeDiagnostic(
                            line=line_no,
                            code="GC-THERMAL-BED",
                            message=f"Bed target {temp:.1f}C outside [0, {cfg.max_bed_c:.1f}]",
                        )
                    )
                if cfg.require_thermal_monotonic and temp < last_bed_c:
                    diagnostics.append(
                        GCodeDiagnostic(
                            line=line_no,
                            code="GC-THERMAL-BED-DROP",
                            message=f"Bed target dropped from {last_bed_c:.1f}C to {temp:.1f}C",
                        )
                    )
                last_bed_c = temp

        if 92 in g_codes:
            if "X" in params:
                pos_x = params["X"]
            if "Y" in params:
                pos_y = params["Y"]
            if "Z" in params:
                pos_z = params["Z"]
            if "E" in params:
                pos_e = params["E"]
            continue

        motion_g = [g for g in g_codes if g in (0, 1, 2, 3)]
        if not motion_g:
            continue

        motion_count += 1
        if "F" in params:
            feedrate = params["F"]
            max_feed_seen = max(max_feed_seen, feedrate)
            if feedrate <= 0.0 or feedrate > cfg.max_feedrate_mm_min:
                diagnostics.append(
                    GCodeDiagnostic(
                        line=line_no,
                        code="GC-FEEDRATE",
                        message=f"Feedrate F={feedrate:.1f} outside (0, {cfg.max_feedrate_mm_min:.1f}]",
                    )
                )

        next_x = params["X"] if (absolute_xyz and "X" in params) else pos_x + params.get("X", 0.0)
        next_y = params["Y"] if (absolute_xyz and "Y" in params) else pos_y + params.get("Y", 0.0)
        next_z = params["Z"] if (absolute_xyz and "Z" in params) else pos_z + params.get("Z", 0.0)

        for axis, val, bounds in (
            ("X", next_x, cfg.x_bounds),
            ("Y", next_y, cfg.y_bounds),
            ("Z", next_z, cfg.z_bounds),
        ):
            if val < bounds[0] or val > bounds[1]:
                diagnostics.append(
                    GCodeDiagnostic(
                        line=line_no,
                        code=f"GC-BOUNDS-{axis}",
                        message=f"{axis}={val:.3f} outside [{bounds[0]:.3f}, {bounds[1]:.3f}]",
                    )
                )

        if "E" in params:
            e_val = params["E"]
            delta_e = (e_val - pos_e) if absolute_e else e_val
            if delta_e < -cfg.max_retract_mm - 1e-9:
                diagnostics.append(
                    GCodeDiagnostic(
                        line=line_no,
                        code="GC-EXTRUSION-NONMONOTONIC",
                        message=f"Extrusion delta {delta_e:.4f} violates retraction limit -{cfg.max_retract_mm:.4f}",
                    )
                )
            pos_e = e_val if absolute_e else pos_e + e_val

        pos_x, pos_y, pos_z = next_x, next_y, next_z

    return GCodeReport(
        passed=len(diagnostics) == 0,
        lines_scanned=len(lines),
        motion_commands=motion_count,
        final_position={"X": pos_x, "Y": pos_y, "Z": pos_z, "E": pos_e},
        max_feedrate_seen=max_feed_seen,
        diagnostics=diagnostics,
    )
