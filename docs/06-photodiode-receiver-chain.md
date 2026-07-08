# Photodiode Receiver Chain

This document defines the receiver-side conventions for the experimental FSO
baseline. It is intentionally practical: record enough metadata to understand
the measurement later, and keep the signal/noise definitions consistent across
static alignment, jitter, and correction tests.

## Chain Under Test

A typical baseline chain is:

```text
OOK optical transmitter
  -> free-space path and optics
  -> fast steering mirror (FSM)
  -> focusing optic / detector aperture
  -> photodiode
  -> transimpedance amplifier (TIA)
  -> optional analog filter / gain stage
  -> oscilloscope or ADC
  -> CSV analysis
```

The FSM is part of the receive alignment path. During the static benchmark it
is commanded to fixed X/Y points while the receiver voltage statistics are
recorded.

## Voltage States

For OOK, record two steady-state voltage distributions at each FSM point:

* `mu_low_v`: mean receiver voltage for optical low / laser OFF.
* `mu_high_v`: mean receiver voltage for optical high / laser ON.
* `sigma_low_v`: standard deviation during the low state.
* `sigma_high_v`: standard deviation during the high state.

The signal step is:

```text
Delta V = V_high - V_low = mu_high_v - mu_low_v
```

Use the sign as a diagnostic. For the expected receiver polarity,
`Delta V > 0`. If your hardware inverts the signal, either swap the high/low
state labels during analysis or explicitly document the polarity conversion.

## Noise Used For SNR

The scripts calculate scalar SNR with a single `sigma`:

```text
SNR_step = (Delta V)^2 / sigma^2
SNR_decision = ((Delta V / 2)^2) / sigma^2
SNR_step_dB = 20 log10(Delta V / sigma)
SNR_decision_dB = 20 log10((Delta V / 2) / sigma)
```

Preferred convention:

1. If the CSV includes a valid `noise_used_v`, use it.
2. If `noise_used_v` is blank, use `max(sigma_high_v, sigma_low_v)`.

The fallback is conservative for unequal high/low noise. It prevents an
optimistic SNR when the high state has extra shot noise, RIN, TIA overload, or
laser intensity noise.

## Q-Factor And BER Estimate

The Q-factor uses the separated state noise values:

```text
Q-factor = (mu_high - mu_low) / (sigma_high + sigma_low)
```

The baseline BER estimate is:

```text
BER = Q((mu_high - mu_low) / (sigma_high + sigma_low))
```

This is a Gaussian-tail estimate for symmetric OOK decision statistics. Treat
it as a fast benchmark number, not a replacement for measured BER once a real
bit stream and clock recovery path are running.

## Clipping And Saturation Checks

Do not select a best FSM point from clipped data. A high voltage can be a bad
measurement if the TIA, ADC, or scope input is saturated.

Record these fields when possible:

* `v_min_v` and `v_max_v`: observed waveform extrema at that point.
* `adc_min_v` and `adc_max_v`: digitizer or scope range limits.
* `clipped`: manual true/false flag from the scope display or acquisition
  software.
* `notes`: short context such as "TIA gain changed" or "scope range adjusted".

A row is treated as clipped when `clipped` is true, `v_max_v` is too close to
`adc_max_v`, or `v_min_v` is too close to `adc_min_v`.

## Receiver Metadata To Preserve

For repeatable lab work, store the following in the scan file, lab notebook,
or adjacent metadata:

* Photodiode part number, active area, and responsivity wavelength.
* TIA model, transimpedance gain, bandwidth, and coupling mode.
* Scope or ADC sample rate, vertical range, and bandwidth limit.
* Optical wavelength, transmitter drive level, and OOK pattern or state hold.
* Aperture/focusing optic details and detector position.
* FSM model, command units, and X/Y command range.

Small changes in bandwidth, gain, or digitizer range can move the measured SNR,
so the receiver chain should be considered part of the benchmark.
