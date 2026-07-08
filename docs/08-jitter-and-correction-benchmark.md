# Jitter And Correction Benchmark

This document defines the comparison format for later tests after the static
FSM alignment baseline is established.

The static benchmark answers: "Where is the best fixed alignment point?" The
jitter/correction benchmark answers: "How much SNR do we lose under motion,
and how much does a correction algorithm recover?"

## Case Types

Use a separate row for each benchmark case:

* `static_baseline`: best fixed FSM point, no injected jitter.
* `open_loop_jitter`: jitter or disturbance applied, no correction.
* `closed_loop_correction`: jitter applied with tracking or correction active.
* `algorithm_variant`: alternate correction algorithm, tuning, or sensor input.

Keep optical power, receiver gain, digitizer bandwidth, and bit-rate settings
unchanged across cases unless the purpose of the case is to study that change.

## Comparison CSV Format

The `scripts/compare_jitter_cases.py` script expects a CSV with at least these
columns:

```text
case_id,case_type,snr_step_db,q_factor,ber_estimate
```

Recommended columns:

```text
case_id
case_type
correction_algorithm
jitter_rms_urad
jitter_peak_urad
fsm_x_cmd
fsm_y_cmd
snr_step_db
snr_decision_db
q_factor
ber_estimate
clipped_fraction
lock_fraction
sample_count
notes
```

Example:

```csv
case_id,case_type,correction_algorithm,jitter_rms_urad,jitter_peak_urad,fsm_x_cmd,fsm_y_cmd,snr_step_db,snr_decision_db,q_factor,ber_estimate,clipped_fraction,lock_fraction,sample_count,notes
static_baseline,static,none,0,0,0.00,0.00,32.1,26.1,7.2,3.0e-13,0.0,1.0,100000,best static point
open_loop_50urad,open_loop,none,50,150,0.00,0.00,18.4,12.4,2.8,2.6e-3,0.0,1.0,100000,jitter injected
closed_loop_pid_50urad,closed_loop,pid,50,150,0.00,0.00,27.9,21.9,5.6,1.1e-8,0.0,0.98,100000,PID correction
```

## Metrics

Primary metrics:

* `snr_step_db`: full-step OOK SNR in dB.
* `snr_decision_db`: decision-distance SNR in dB.
* `q_factor`: separation of OOK state means relative to state noise.
* `ber_estimate`: Gaussian-tail BER estimate.

Operational metrics:

* `clipped_fraction`: fraction of captured windows rejected due to clipping.
* `lock_fraction`: fraction of time the correction loop stayed locked.
* `sample_count`: number of waveform or decision samples in the case.

## Comparison Rules

Compare every jitter/correction case against the static baseline:

* `delta_snr_step_db = case_snr_step_db - baseline_snr_step_db`
* `delta_q_factor = case_q_factor - baseline_q_factor`
* `ber_ratio = case_ber_estimate / baseline_ber_estimate`

The static case should have the best SNR unless a correction test changes the
measurement setup. If a corrected case appears better than the static baseline,
check for receiver gain changes, bandwidth changes, clipping, or a different
optical power level before treating it as a real improvement.

## Running The Comparison

```bash
python scripts/compare_jitter_cases.py path/to/jitter_cases.csv \
  --baseline-case static_baseline \
  --output-dir results/jitter_comparison
```

The script writes a sorted comparison CSV, a JSON summary, and bar plots for
SNR, Q-factor, and BER estimate.
