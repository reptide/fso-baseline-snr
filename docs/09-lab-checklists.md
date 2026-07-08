# Lab Checklists

These checklists are intentionally short. Use them before capture, during
capture, and during review so the static FSM SNR benchmark is repeatable.

## Before Power-On

* Confirm laser safety controls and eyewear requirements.
* Check beam path, beam stops, apertures, and enclosure status.
* Verify FSM driver, photodiode receiver, TIA, and scope/ADC are connected.
* Confirm the receiver output cannot exceed the scope/ADC input rating.
* Create a new scan CSV from `data/templates/fsm_static_scan_template.csv`.

## Receiver Setup

* Record photodiode, TIA, filter, and digitizer settings.
* Set scope/ADC coupling, bandwidth limit, sample rate, and vertical range.
* Capture dark/no-light baseline if possible.
* Verify low and high OOK states are stable.
* Check that the brightest expected alignment point does not clip.

## Static FSM Scan

* Define the FSM X/Y grid before starting.
* Wait for FSM settling at each point.
* Capture low-state mean and standard deviation.
* Capture high-state mean and standard deviation.
* Record waveform extrema and clipping status.
* Repeat promising points at least three times.
* Do not change receiver gain or scope range mid-scan unless the scan is
  restarted or the change is documented clearly.

## Analysis Review

* Run `scripts/analyze_fsm_static_scan.py`.
* Confirm clipped rows were flagged and excluded from best-point selection.
* Confirm the selected point is SNR-driven, not simply the highest voltage.
* Check SNR, voltage, noise, and Q-factor heatmaps for inconsistent points.
* Save the raw CSV, annotated CSV, JSON summary, heatmaps, and lab notes
  together.

## Before Jitter Or Correction Tests

* Re-run or confirm the static baseline point.
* Keep optical power, receiver gain, bandwidth, and digitizer range fixed.
* Record jitter amplitude, frequency content, and injection method.
* Record correction algorithm name, version, and tuning parameters.
* Compare against the static baseline using
  `scripts/compare_jitter_cases.py`.
