"""Synthetic telemetry generation with labeled failure injection.

Produces per-minute service metrics (p95 latency, error rate) that mimic the
shapes stored in ClickHouse, then injects the same failure types the payment
service can simulate (scripts/inject_failure.py): latency spikes, error
bursts, and intermittent faults. Labels mark the injected windows so
detectors can be scored with precision/recall.
"""

from dataclasses import dataclass, field

import numpy as np

SCENARIOS = ("latency_spike", "error_burst", "intermittent_fault")


@dataclass
class LabeledSeries:
    """One metric series plus ground-truth anomaly labels."""

    scenario: str
    timestamps: np.ndarray  # minutes since start
    latency_p95: np.ndarray
    error_rate: np.ndarray
    labels: np.ndarray  # 1 = inside an injected failure window
    injected_windows: list[tuple[int, int]] = field(default_factory=list)


def _baseline(minutes: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(minutes)
    # Gentle diurnal-ish drift plus noise, resembling healthy payment traffic.
    latency = 120 + 15 * np.sin(t / 45.0) + rng.normal(0, 8, minutes)
    error_rate = np.clip(rng.normal(0.02, 0.008, minutes), 0, 1)
    return np.clip(latency, 40, None), error_rate


def _pick_windows(
    minutes: int, count: int, width_range: tuple[int, int], rng: np.random.Generator
) -> list[tuple[int, int]]:
    windows: list[tuple[int, int]] = []
    attempts = 0
    while len(windows) < count and attempts < 200:
        attempts += 1
        width = rng.integers(width_range[0], width_range[1] + 1)
        start = int(rng.integers(30, minutes - width - 1))
        if all(start > e + 10 or start + width < s - 10 for s, e in windows):
            windows.append((start, start + int(width)))
    return sorted(windows)


def make_series(scenario: str, minutes: int = 720, seed: int = 7) -> LabeledSeries:
    """Build a labeled series for one failure scenario."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario!r}, expected one of {SCENARIOS}")

    rng = np.random.default_rng(seed)
    latency, error_rate = _baseline(minutes, rng)
    labels = np.zeros(minutes, dtype=int)

    if scenario == "latency_spike":
        windows = _pick_windows(minutes, count=6, width_range=(5, 15), rng=rng)
        for start, end in windows:
            magnitude = rng.uniform(3.0, 8.0)
            latency[start:end] *= magnitude
            labels[start:end] = 1

    elif scenario == "error_burst":
        windows = _pick_windows(minutes, count=6, width_range=(4, 12), rng=rng)
        for start, end in windows:
            error_rate[start:end] = rng.uniform(0.35, 0.85)
            # Failures shed load slightly, latency barely moves.
            latency[start:end] *= rng.uniform(0.9, 1.1)
            labels[start:end] = 1

    else:  # intermittent_fault: short, spaced-out blips — the hard case
        windows = _pick_windows(minutes, count=14, width_range=(1, 3), rng=rng)
        for start, end in windows:
            if rng.random() < 0.5:
                latency[start:end] *= rng.uniform(2.0, 4.0)
            else:
                error_rate[start:end] = rng.uniform(0.15, 0.45)
            labels[start:end] = 1

    return LabeledSeries(
        scenario=scenario,
        timestamps=np.arange(minutes),
        latency_p95=latency,
        error_rate=error_rate,
        labels=labels,
        injected_windows=windows,
    )


def baseline_ratio_features(series: LabeledSeries, window: int = 60) -> np.ndarray:
    """Features for the Isolation Forest: deviation from a robust baseline.

    Latency is expressed as log(p95 / trailing-median) over a long window —
    the median resists contamination from the anomaly itself, so sustained
    spikes stay visible instead of being absorbed into a rolling mean
    (the masking failure that hurts the z-score baseline). Error rate is
    kept raw since its healthy range is naturally tight.
    """
    lat = series.latency_p95
    err = series.error_rate
    n = len(lat)
    out = np.zeros((n, 2))
    for i in range(n):
        lo = max(0, i - window)
        ref = lat[lo:i] if i > lo else lat[: i + 1]
        out[i, 0] = np.log1p(lat[i] / (np.median(ref) + 1e-6))
        out[i, 1] = err[i]
    return out


def feature_matrix(series: LabeledSeries, window: int = 15) -> np.ndarray:
    """Per-minute feature vectors shared by the ML detectors.

    Rolling statistics give the models the local baseline context that the
    production rule-based checks encode by hand.
    """
    lat = series.latency_p95
    err = series.error_rate
    n = len(lat)

    def rolling(arr: np.ndarray, fn) -> np.ndarray:
        out = np.empty(n)
        for i in range(n):
            lo = max(0, i - window)
            ref = arr[lo:i] if i > lo else arr[: i + 1]
            out[i] = fn(ref)
        return out

    lat_mean = rolling(lat, np.mean)
    lat_std = rolling(lat, lambda a: np.std(a) + 1e-6)
    err_mean = rolling(err, np.mean)

    return np.column_stack([
        lat,
        err,
        (lat - lat_mean) / lat_std,
        err - err_mean,
        np.gradient(lat),
    ])
