#!/usr/bin/env python3
"""Analyze a static fast-steering-mirror OOK SNR scan.

Input rows should follow data/templates/fsm_static_scan_template.csv. The
script computes OOK voltage separation, scalar SNR, decision-distance SNR,
Q-factor, BER estimate, clipping flags, and the best repeatable FSM X/Y point.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from plot_snr_heatmap import plot_heatmap


REQUIRED_COLUMNS = {
    "fsm_x_cmd",
    "fsm_y_cmd",
    "mu_low_v",
    "mu_high_v",
    "sigma_low_v",
    "sigma_high_v",
}


def q_function(x: float) -> float:
    """Return the Gaussian Q-function using only the Python standard library."""
    if not math.isfinite(x):
        return math.nan
    return 0.5 * math.erfc(x / math.sqrt(2.0))


def _truthy(value: object) -> bool:
    """Interpret common CSV boolean spellings."""
    if pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "clipped"}


def validate_columns(df: pd.DataFrame) -> None:
    """Raise a readable error if the scan CSV is missing required columns."""
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")


def add_metrics(df: pd.DataFrame, clip_margin_v: float) -> pd.DataFrame:
    """Add OOK SNR, Q-factor, BER, clipping, and validity columns."""
    validate_columns(df)
    out = df.copy()

    numeric_columns = [
        "fsm_x_cmd",
        "fsm_y_cmd",
        "mu_low_v",
        "mu_high_v",
        "sigma_low_v",
        "sigma_high_v",
        "noise_used_v",
        "v_min_v",
        "v_max_v",
        "adc_min_v",
        "adc_max_v",
    ]
    for column in numeric_columns:
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")

    out["delta_v"] = out["mu_high_v"] - out["mu_low_v"]

    if "noise_used_v" in out.columns:
        explicit_noise = out["noise_used_v"]
    else:
        explicit_noise = pd.Series(np.nan, index=out.index)

    fallback_noise = out[["sigma_high_v", "sigma_low_v"]].max(axis=1)
    out["noise_used_v"] = explicit_noise.where(explicit_noise > 0, fallback_noise)

    valid_delta = out["delta_v"] > 0
    valid_noise = out["noise_used_v"] > 0
    valid_q_noise = (out["sigma_high_v"] + out["sigma_low_v"]) > 0

    out["snr_step_linear"] = np.where(
        valid_delta & valid_noise,
        (out["delta_v"] / out["noise_used_v"]) ** 2,
        np.nan,
    )
    out["snr_decision_linear"] = np.where(
        valid_delta & valid_noise,
        ((out["delta_v"] / 2.0) / out["noise_used_v"]) ** 2,
        np.nan,
    )
    out["snr_step_db"] = np.where(
        valid_delta & valid_noise,
        20.0 * np.log10(out["delta_v"] / out["noise_used_v"]),
        np.nan,
    )
    out["snr_decision_db"] = np.where(
        valid_delta & valid_noise,
        20.0 * np.log10((out["delta_v"] / 2.0) / out["noise_used_v"]),
        np.nan,
    )

    q_denominator = out["sigma_high_v"] + out["sigma_low_v"]
    out["q_factor"] = np.where(valid_delta & valid_q_noise, out["delta_v"] / q_denominator, np.nan)
    out["ber_estimate"] = out["q_factor"].apply(q_function)

    manual_clipped = (
        out["clipped"].apply(_truthy)
        if "clipped" in out.columns
        else pd.Series(False, index=out.index)
    )
    high_clipped = (
        (out["v_max_v"] >= (out["adc_max_v"] - clip_margin_v))
        if {"v_max_v", "adc_max_v"}.issubset(out.columns)
        else pd.Series(False, index=out.index)
    )
    low_clipped = (
        (out["v_min_v"] <= (out["adc_min_v"] + clip_margin_v))
        if {"v_min_v", "adc_min_v"}.issubset(out.columns)
        else pd.Series(False, index=out.index)
    )
    out["is_clipped"] = manual_clipped | high_clipped.fillna(False) | low_clipped.fillna(False)

    out["is_valid_for_best"] = (
        valid_delta
        & valid_noise
        & valid_q_noise
        & out["snr_step_db"].notna()
        & ~out["is_clipped"]
    )
    return out


def summarize_by_point(metrics: pd.DataFrame) -> pd.DataFrame:
    """Aggregate repeated rows for each FSM X/Y command."""
    grouped = metrics.groupby(["fsm_x_cmd", "fsm_y_cmd"], dropna=False)
    summary = grouped.agg(
        repeat_count=("snr_step_db", "size"),
        valid_count=("is_valid_for_best", "sum"),
        clipped_count=("is_clipped", "sum"),
        delta_v_mean=("delta_v", "mean"),
        noise_used_v_mean=("noise_used_v", "mean"),
        snr_step_db_mean=("snr_step_db", "mean"),
        snr_step_db_std=("snr_step_db", "std"),
        snr_decision_db_mean=("snr_decision_db", "mean"),
        q_factor_mean=("q_factor", "mean"),
        ber_estimate_mean=("ber_estimate", "mean"),
    )
    summary = summary.reset_index()
    summary["snr_step_db_std"] = summary["snr_step_db_std"].fillna(0.0)
    return summary


def select_best_point(point_summary: pd.DataFrame, min_repeats: int) -> dict[str, Any] | None:
    """Select the highest repeatable non-clipped SNR point."""
    candidates = point_summary[
        (point_summary["valid_count"] >= min_repeats)
        & (point_summary["clipped_count"] == 0)
        & point_summary["snr_step_db_mean"].notna()
    ].copy()

    if candidates.empty:
        return None

    candidates = candidates.sort_values(
        by=["snr_step_db_mean", "q_factor_mean", "delta_v_mean"],
        ascending=[False, False, False],
    )
    return candidates.iloc[0].to_dict()


def _json_ready(value: Any) -> Any:
    """Convert numpy/pandas scalars and NaN values to JSON-friendly values."""
    if isinstance(value, dict):
        return {str(k): _json_ready(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_ready(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if pd.isna(value):
        return None
    return value


def write_summary_json(
    path: Path,
    *,
    input_csv: Path,
    metrics: pd.DataFrame,
    point_summary: pd.DataFrame,
    best_point: dict[str, Any] | None,
    min_repeats: int,
    clip_margin_v: float,
) -> None:
    """Write a compact JSON summary for lab records and later scripts."""
    summary = {
        "input_csv": str(input_csv),
        "row_count": int(len(metrics)),
        "point_count": int(len(point_summary)),
        "valid_row_count": int(metrics["is_valid_for_best"].sum()),
        "clipped_row_count": int(metrics["is_clipped"].sum()),
        "min_repeats": int(min_repeats),
        "clip_margin_v": float(clip_margin_v),
        "conventions": {
            "delta_v": "mu_high_v - mu_low_v",
            "snr_step": "(Delta V)^2 / sigma^2",
            "snr_decision": "((Delta V / 2)^2) / sigma^2",
            "snr_step_db": "20 log10(Delta V / sigma)",
            "snr_decision_db": "20 log10((Delta V / 2) / sigma)",
            "q_factor": "(mu_high - mu_low) / (sigma_high + sigma_low)",
            "ber_estimate": "Q((mu_high - mu_low) / (sigma_high + sigma_low))",
            "noise_used_v": "explicit noise_used_v if valid, else max(sigma_high_v, sigma_low_v)",
        },
        "best_point": best_point,
    }
    path.write_text(json.dumps(_json_ready(summary), indent=2) + "\n", encoding="utf-8")


def generate_heatmaps(metrics: pd.DataFrame, output_dir: Path, stem: str) -> list[str]:
    """Create standard heatmaps for the scan and return saved paths."""
    heatmap_specs = [
        ("snr_step_db", "Full-step OOK SNR (dB)", "viridis"),
        ("delta_v", "OOK voltage step Delta V (V)", "magma"),
        ("noise_used_v", "Noise used for SNR (V RMS)", "cividis"),
        ("q_factor", "Q-factor", "plasma"),
    ]

    saved_paths: list[str] = []
    for value_column, title, cmap in heatmap_specs:
        output_path = output_dir / f"{stem}_{value_column}_heatmap.png"
        saved = plot_heatmap(metrics, value_column, output_path, title=title, cmap=cmap)
        saved_paths.append(str(saved))
    return saved_paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, help="Static FSM scan CSV.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results/fsm_static_scan"),
        help="Directory for summary JSON, annotated CSV, and heatmaps.",
    )
    parser.add_argument(
        "--clip-margin-v",
        type=float,
        default=0.005,
        help="Voltage margin from ADC min/max used to infer clipping.",
    )
    parser.add_argument(
        "--min-repeats",
        type=int,
        default=1,
        help="Minimum valid repeats needed for best-point selection.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.min_repeats < 1:
        raise ValueError("--min-repeats must be at least 1")

    df = pd.read_csv(args.csv_path)
    metrics = add_metrics(df, clip_margin_v=args.clip_margin_v)
    point_summary = summarize_by_point(metrics)
    best_point = select_best_point(point_summary, min_repeats=args.min_repeats)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.csv_path.stem
    metrics_csv = args.output_dir / f"{stem}_metrics.csv"
    point_summary_csv = args.output_dir / f"{stem}_point_summary.csv"
    summary_json = args.output_dir / f"{stem}_summary.json"

    metrics.to_csv(metrics_csv, index=False)
    point_summary.to_csv(point_summary_csv, index=False)
    heatmaps = generate_heatmaps(metrics, args.output_dir, stem)
    write_summary_json(
        summary_json,
        input_csv=args.csv_path,
        metrics=metrics,
        point_summary=point_summary,
        best_point=best_point,
        min_repeats=args.min_repeats,
        clip_margin_v=args.clip_margin_v,
    )

    print(f"Rows analyzed: {len(metrics)}")
    print(f"Clipped rows: {int(metrics['is_clipped'].sum())}")
    print(f"Annotated metrics CSV: {metrics_csv}")
    print(f"Point summary CSV: {point_summary_csv}")
    print(f"Summary JSON: {summary_json}")
    for heatmap in heatmaps:
        print(f"Heatmap: {heatmap}")

    if best_point is None:
        print("Best point: none found with the current clipping and repeat filters")
    else:
        print(
            "Best point: "
            f"x={best_point['fsm_x_cmd']}, y={best_point['fsm_y_cmd']}, "
            f"SNR_step={best_point['snr_step_db_mean']:.2f} dB, "
            f"Q={best_point['q_factor_mean']:.2f}"
        )


if __name__ == "__main__":
    main()
