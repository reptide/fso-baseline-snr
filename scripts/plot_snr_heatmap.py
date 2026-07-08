#!/usr/bin/env python3
"""Plot heatmaps from FSM X/Y scan CSV data.

The CSV can be a raw scan with measured voltage columns or an annotated scan
created by analyze_fsm_static_scan.py. Any numeric value column can be plotted
against fsm_x_cmd and fsm_y_cmd.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _format_tick(value: object) -> str:
    """Format numeric command ticks without noisy floating-point tails."""
    try:
        return f"{float(value):.4g}"
    except (TypeError, ValueError):
        return str(value)


def _tick_positions(length: int, max_ticks: int = 9) -> list[int]:
    """Return a readable subset of tick positions for dense scans."""
    if length <= max_ticks:
        return list(range(length))
    return sorted(set(np.linspace(0, length - 1, max_ticks, dtype=int).tolist()))


def build_heatmap_table(
    df: pd.DataFrame,
    value_column: str,
    x_column: str = "fsm_x_cmd",
    y_column: str = "fsm_y_cmd",
) -> pd.DataFrame:
    """Return a sorted Y-by-X pivot table for one scan metric."""
    required = {x_column, y_column, value_column}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")

    table = df.pivot_table(
        index=y_column,
        columns=x_column,
        values=value_column,
        aggfunc="mean",
    )
    return table.sort_index().sort_index(axis=1)


def plot_heatmap(
    df: pd.DataFrame,
    value_column: str,
    output_path: Path,
    *,
    x_column: str = "fsm_x_cmd",
    y_column: str = "fsm_y_cmd",
    title: str | None = None,
    cmap: str = "viridis",
) -> Path:
    """Plot one heatmap and save it to output_path."""
    table = build_heatmap_table(df, value_column, x_column=x_column, y_column=y_column)
    if table.empty:
        raise ValueError("Heatmap table is empty; check scan columns and values.")

    values = table.to_numpy(dtype=float)
    masked_values = np.ma.masked_invalid(values)

    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    image = ax.imshow(masked_values, origin="lower", aspect="auto", cmap=cmap)
    colorbar = fig.colorbar(image, ax=ax)
    colorbar.set_label(value_column)

    x_ticks = _tick_positions(len(table.columns))
    y_ticks = _tick_positions(len(table.index))
    ax.set_xticks(x_ticks)
    ax.set_xticklabels([_format_tick(table.columns[i]) for i in x_ticks])
    ax.set_yticks(y_ticks)
    ax.set_yticklabels([_format_tick(table.index[i]) for i in y_ticks])

    ax.set_xlabel(x_column)
    ax.set_ylabel(y_column)
    ax.set_title(title or value_column)
    ax.grid(False)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path, help="FSM scan CSV file to plot.")
    parser.add_argument(
        "--value-column",
        default="snr_step_db",
        help="Numeric column to plot as the heatmap value.",
    )
    parser.add_argument("--x-column", default="fsm_x_cmd", help="FSM X command column.")
    parser.add_argument("--y-column", default="fsm_y_cmd", help="FSM Y command column.")
    parser.add_argument("--output", type=Path, help="Output PNG path.")
    parser.add_argument("--title", help="Plot title.")
    parser.add_argument("--cmap", default="viridis", help="Matplotlib color map.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.csv_path)
    output = args.output
    if output is None:
        output = args.csv_path.with_name(f"{args.csv_path.stem}_{args.value_column}_heatmap.png")

    saved_path = plot_heatmap(
        df,
        args.value_column,
        output,
        x_column=args.x_column,
        y_column=args.y_column,
        title=args.title,
        cmap=args.cmap,
    )
    print(f"Saved heatmap: {saved_path}")


if __name__ == "__main__":
    main()
