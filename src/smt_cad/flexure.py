"""BWI-317 (Flexure-N1): Monolithic N=1 compliant flexure beam synthesizer."""

from __future__ import annotations

from dataclasses import dataclass

from .rust_core import eval_flexure as _bridge_eval_flexure


@dataclass(frozen=True)
class FlexureReport:
    """Evaluation report for a monolithic N=1 compliant flexure beam."""

    bending_stiffness_n_per_mm: float
    axial_stiffness_n_per_mm: float
    axial_to_bending_ratio: float
    max_stress_mpa: float
    safety_factor: float
    passed_sf_gate: bool
    min_sf: float
    guided: bool
    backend: str

    def to_dict(self) -> dict[str, object]:
        return {
            "bending_stiffness_n_per_mm": self.bending_stiffness_n_per_mm,
            "axial_stiffness_n_per_mm": self.axial_stiffness_n_per_mm,
            "axial_to_bending_ratio": self.axial_to_bending_ratio,
            "max_stress_mpa": self.max_stress_mpa,
            "safety_factor": self.safety_factor,
            "passed_sf_gate": self.passed_sf_gate,
            "min_sf": self.min_sf,
            "guided": self.guided,
            "backend": self.backend,
        }


def analyze_flexure(
    e_mpa: float,
    sigma_y_mpa: float,
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    deflection_mm: float,
    *,
    min_sf: float = 1.5,
    guided: bool = False,
    use_rust: bool = True,
) -> FlexureReport:
    """Compute stiffness, axial-to-bending ratio, stress, and SF>=min_sf gate."""
    raw = _bridge_eval_flexure(
        e_mpa=e_mpa,
        sigma_y_mpa=sigma_y_mpa,
        length_mm=length_mm,
        width_mm=width_mm,
        thickness_mm=thickness_mm,
        deflection_mm=deflection_mm,
        min_sf=min_sf,
        guided=guided,
        use_rust=use_rust,
    )
    return FlexureReport(
        bending_stiffness_n_per_mm=float(raw["bending_stiffness_n_per_mm"]),
        axial_stiffness_n_per_mm=float(raw["axial_stiffness_n_per_mm"]),
        axial_to_bending_ratio=float(raw["axial_to_bending_ratio"]),
        max_stress_mpa=float(raw["max_stress_mpa"]),
        safety_factor=float(raw["safety_factor"]),
        passed_sf_gate=bool(raw["passed_sf_gate"]),
        min_sf=float(min_sf),
        guided=bool(guided),
        backend=str(raw.get("backend", "python-fallback")),
    )


def synthesize_flexure(
    e_mpa: float,
    sigma_y_mpa: float,
    length_mm: float,
    width_mm: float,
    deflection_mm: float,
    *,
    min_sf: float = 1.5,
    guided: bool = False,
    thickness_candidates_mm: tuple[float, ...] = (0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0),
) -> tuple[float, FlexureReport] | None:
    """Select the stiffest thickness candidate that satisfies the SF >= min_sf gate."""
    best: tuple[float, FlexureReport] | None = None
    for h in sorted(thickness_candidates_mm, reverse=True):
        rep = analyze_flexure(
            e_mpa=e_mpa,
            sigma_y_mpa=sigma_y_mpa,
            length_mm=length_mm,
            width_mm=width_mm,
            thickness_mm=h,
            deflection_mm=deflection_mm,
            min_sf=min_sf,
            guided=guided,
        )
        if rep.passed_sf_gate:
            best = (h, rep)
            break
    return best
