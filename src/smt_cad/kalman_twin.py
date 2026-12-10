"""BWI-319 (Kalman-Twin): Recursive Bayesian/Kalman stiffness & thermal residual calibrator."""

from __future__ import annotations

from dataclasses import dataclass

from .rust_core import kalman_calibrate as _bridge_kalman_calibrate


@dataclass(frozen=True)
class KalmanChannelReport:
    """Calibrated scalar multiplier and 95% confidence interval."""

    posterior_mean: float
    posterior_variance: float
    ci95_low: float
    ci95_high: float
    innovations: list[float]
    backend: str

    def to_dict(self) -> dict[str, object]:
        return {
            "posterior_mean": self.posterior_mean,
            "posterior_variance": self.posterior_variance,
            "ci95_low": self.ci95_low,
            "ci95_high": self.ci95_high,
            "innovations": list(self.innovations),
            "backend": self.backend,
        }


@dataclass(frozen=True)
class TwinCalibrationReport:
    """Dual-channel (stiffness + thermal) digital-twin calibration report."""

    stiffness: KalmanChannelReport
    thermal: KalmanChannelReport

    def to_dict(self) -> dict[str, object]:
        return {
            "stiffness": self.stiffness.to_dict(),
            "thermal": self.thermal.to_dict(),
        }


def calibrate_channel(
    observations: list[float],
    *,
    prior_mean: float = 1.0,
    prior_variance: float = 0.25,
    process_noise: float = 0.0,
    measurement_noise: float = 0.01,
    use_rust: bool = True,
) -> KalmanChannelReport:
    """Calibrate a single analytical multiplier from sparse sensor samples."""
    raw = _bridge_kalman_calibrate(
        prior_mean=prior_mean,
        prior_variance=prior_variance,
        process_noise=process_noise,
        measurement_noise=measurement_noise,
        observations=observations,
        use_rust=use_rust,
    )
    return KalmanChannelReport(
        posterior_mean=float(raw["posterior_mean"]),
        posterior_variance=float(raw["posterior_variance"]),
        ci95_low=float(raw["ci95_low"]),
        ci95_high=float(raw["ci95_high"]),
        innovations=[float(x) for x in raw["innovations"]],
        backend=str(raw.get("backend", "python-fallback")),
    )


def calibrate_twin(
    stiffness_samples: list[float],
    thermal_samples: list[float],
    *,
    prior_stiffness: float = 1.0,
    prior_thermal: float = 1.0,
    prior_variance: float = 0.25,
    process_noise: float = 1e-4,
    measurement_noise: float = 0.01,
    use_rust: bool = True,
) -> TwinCalibrationReport:
    """Calibrate stiffness and thermal residual multipliers independently."""
    stiff = calibrate_channel(
        stiffness_samples,
        prior_mean=prior_stiffness,
        prior_variance=prior_variance,
        process_noise=process_noise,
        measurement_noise=measurement_noise,
        use_rust=use_rust,
    )
    therm = calibrate_channel(
        thermal_samples,
        prior_mean=prior_thermal,
        prior_variance=prior_variance,
        process_noise=process_noise,
        measurement_noise=measurement_noise,
        use_rust=use_rust,
    )
    return TwinCalibrationReport(stiffness=stiff, thermal=therm)
