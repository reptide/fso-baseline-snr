# Static FSM SNR Benchmark

This procedure creates the static alignment baseline for a photodiode-based
FSO OOK test. It answers one narrow question:

> Which fixed FSM X/Y command gives the best repeatable OOK SNR without
> clipping?

The answer becomes the reference point for later jitter injection and
correction-algorithm experiments.

## Setup

1. Warm up the optical transmitter, photodiode receiver, TIA, FSM driver, and
   oscilloscope/ADC.
2. Configure the receiver gain and digitizer range so the best expected spot
   does not clip.
3. Fix the transmitter state sequence used for the scan. A simple low hold and
   high hold is enough for static statistics.
4. Set the scope/ADC bandwidth limit and sample rate before the scan starts.
5. Record the receiver-chain metadata described in
   [06-photodiode-receiver-chain.md](06-photodiode-receiver-chain.md).

## Scan Grid

Choose a small X/Y grid around the current alignment estimate. For a first
scan, a coarse 5 x 5 or 7 x 7 grid is usually enough. After finding the high
SNR region, run a finer scan around that region.

Use the template:

```text
data/templates/fsm_static_scan_template.csv
```

Important columns:

* `fsm_x_cmd`, `fsm_y_cmd`: FSM command values in the controller's native
  units.
* `repeat_index`: repeat number for the same X/Y command.
* `mu_low_v`, `mu_high_v`: measured OOK state means.
* `sigma_low_v`, `sigma_high_v`: measured state standard deviations.
* `noise_used_v`: optional scalar noise value for SNR calculations.
* `v_min_v`, `v_max_v`, `adc_min_v`, `adc_max_v`, `clipped`: clipping checks.

## Capture Procedure

At each FSM point:

1. Command the FSM X/Y position and wait for the mirror to settle.
2. Capture the low-state waveform segment and record `mu_low_v` and
   `sigma_low_v`.
3. Capture the high-state waveform segment and record `mu_high_v` and
   `sigma_high_v`.
4. Record waveform extrema and clipping status.
5. Repeat the same point at least three times if possible.

Repeats matter because the benchmark should choose a repeatable alignment
point, not a one-shot bright sample.

## Analysis

Run:

```bash
python scripts/analyze_fsm_static_scan.py path/to/fsm_scan.csv \
  --output-dir results/fsm_static_scan \
  --min-repeats 3
```

The script calculates:

* `delta_v`
* `noise_used_v`
* `snr_step_db`
* `snr_decision_db`
* `q_factor`
* `ber_estimate`
* clipping and validity flags

It writes:

* an annotated metrics CSV,
* a JSON summary,
* heatmaps for SNR, voltage, noise, and Q-factor.

## Best-Point Rule

The best static FSM point is selected from points that:

* have no clipped rows,
* have positive `Delta V`,
* have valid nonzero noise measurements,
* meet the requested minimum repeat count.

Among those candidates, select the highest mean `SNR_step_dB`. This makes the
benchmark SNR-driven, not voltage-driven. A point with slightly lower voltage
but lower noise can be better than the brightest point.

If two points have nearly identical SNR, prefer the one with lower clipping
risk, lower repeat-to-repeat SNR spread, and more margin from the FSM command
limits.

## What To Save

For each scan, save:

* raw CSV from the measurement,
* analysis JSON summary,
* annotated metrics CSV,
* heatmaps,
* short lab note describing optical alignment, receiver gain, and any rejected
  points.

These files are the static baseline package for future jitter and correction
comparisons.
