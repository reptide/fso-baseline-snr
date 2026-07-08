#!/usr/bin/env python3
"""Compare static, jittered, and corrected FSO benchmark cases."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {"case_id", "case_type", "snr_step_db", "q_factor", "ber_estimate"}


def validate_cases(df: pd.DataFrame) -> None:
    """Raise a readable error if the comparison CSV is missing columns."""
    missing = REQUIRED_COLUMNS.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")


def add_baseline_deltas(df: pd.DataFrame, baseline_case: str | None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Add metric deltas relative to a named or first-row baseline case."""
    validate_cases(df)
    out = df.copy()
    for column in ["snr_step_db", "snr_decision_db", "q_factor", "ber_estimate"]:
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")

    if baseline_case is None:
        baseline_row = out.iloc[0]
    else:
        matches = out[out["case_id"] == baseline_case]
        if matches.empty:
            raise ValueError(f"Baseline case_id not found: {baseline_case}")
        baseline_row = matches.iloc[0]

    baseline = baseline_row.to_dict()
    out["delta_snr_step_db"] = out["snr_step_db"] - baseline_row["snr_step_db"]
    out["delta_q_factor"] = out["q_factor"] - baseline_row["q_factor"]

    baseline_ber = baseline_row["ber_estimate"]
    if pd.notna(baseline_ber) and baseline_ber > 0:
        out["ber_ratio_vs_baseline"] = out["ber_estimate"] / baseline_ber
    else:
        out["ber_ratio_vs_baseline"] = np.nan

    return out.sort_values("snr_step_db", ascending=False), baseline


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


def plot_bar(
    df: pd.DataFrame,
    value_column: str,
    output_path: Path,
    *,
    ylabel: str,
    log_y: bool = False,
) -> Path:
    """Save a simple case-by-case bar chart."""
    fig, ax = plt.subplots(figsize=(8, 4.8), constrained_layout=True)
    x = np.arange(len(df))
    values = pd.to_numeric(df[value_column], errors="coerce")
    ax.bar(x, values)
    ax.set_xticks(x)
    ax.set_xticklabels(df["case_id"], rotation=30, ha="right")
    ax.set_ylabel(ylabel)
    ax.set_xlabel("case_id")
    ax.set_title(ylabel)
    if log_y:
        positive_values = values[values > 0]
        if not positive_values.empty:
            ax.set_yscale("log")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


def write_summary_json(path: Path, comparison: pd.DataFrame, baseline: dict[str, Any]) -> None:
    """Write a compact comparison summary."""
    best = comparison.iloc[0].to_dict() if not comparison.empty else None
    summary = {
        "baseline_case": baseline,
        "best_snr_case": best,
        "case_count": int(len(comparison)),
        "columns": list(comparison.columns),
    }
    path.write_text(json.dumps(_json_ready(summary), indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, help="Jitter/correction comparison CSV.")
    parser.add_argument("--baseline-case", help="case_id to use as the baseline.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results/jitter_comparison"),
        help="Directory for comparison outputs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.csv_path)
    comparison, baseline = add_baseline_deltas(df, args.baseline_case)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.csv_path.stem
    comparison_csv = args.output_dir / f"{stem}_comparison.csv"
    summary_json = args.output_dir / f"{stem}_summary.json"
    comparison.to_csv(comparison_csv, index=False)
    write_summary_json(summary_json, comparison, baseline)

    snr_plot = plot_bar(comparison, "snr_step_db", args.output_dir / f"{stem}_snr_step_db.png", ylabel="SNR_step_dB")
    q_plot = plot_bar(comparison, "q_factor", args.output_dir / f"{stem}_q_factor.png", ylabel="Q-factor")
    ber_plot = plot_bar(
        comparison,
        "ber_estimate",
        args.output_dir / f"{stem}_ber_estimate.png",
        ylabel="BER estimate",
        log_y=True,
    )

    print(f"Comparison CSV: {comparison_csv}")
    print(f"Summary JSON: {summary_json}")
    print(f"Plot: {snr_plot}")
    print(f"Plot: {q_plot}")
    print(f"Plot: {ber_plot}")


if __name__ == "__main__":
    main()
