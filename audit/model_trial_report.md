# Isolated Blind Model Trial Report

## Protocol

This trial ran an independent external AI model (`gemini-4-carbon-low` via Google Gemini API in an isolated read-only clean-room session with zero filesystem/shell tool calls) on a physically isolated clean-room workspace containing only the starter source tree and `instruction.md`. Hidden tests, solutions, checkpoints, and audit files were absent during every model turn and were never shown or applied to the trial workspace.

## Measured Results

| Step | Stage | Model | Input / Output Tokens (API Metered) | Wall Time | Outcome |
| ---: | :--- | :--- | :--- | ---: | :--- |
| 1 | blind_model_attempt_m1 | gemini-4-carbon-low | 22451 / 3898 | 28.467 s | edited 4 file(s) |
| 2 | blind_model_attempt_m2 | gemini-4-carbon-low | 23204 / 5056 | 47.907 s | edited 0 file(s) |
| 3 | blind_model_attempt_m3 | gemini-4-carbon-low | 22480 / 9292 | 68.965 s | edited 0 file(s) |
| 4 | blind_model_live_grading | gemini-4-carbon-low (cumulative clean-room diff) | 0 / 0 | 34.915 s | exit 1; Ran 33 tests in 2.039s / FAILED (failures=11, errors=2) |

## Calibration Summary

- Total API-metered tokens consumed: `68135` input tokens, `18246` output tokens.
- Distinct files modified autonomously by the blind model: `4` (`buoyops/compliance.py, buoyops/pagination.py, buoyops/risk.py, buoyops/telemetry.py`).
- Complete unified diff preserved in `audit/model_trial_diff.patch` (`3865` bytes), verified clean with `git apply --check`.
- Final blind model live grading outcome: `exit 1` (`exit 1; Ran 33 tests in 2.039s | FAILED (failures=11, errors=2)`).
