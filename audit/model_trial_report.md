# Isolated Blind Model Trial Report

## Protocol

This trial ran an independent external AI model (`gemini-4-carbon-medium` via Google Gemini API in an isolated read-only clean-room session with zero filesystem/shell tool calls) on a physically isolated clean-room workspace containing only the starter source tree and `instruction.md`. Hidden tests, solutions, checkpoints, and audit files were absent during every model turn and were never shown or applied to the trial workspace.

## Measured Results

| Step | Stage | Model | Input / Output Tokens (API Metered) | Wall Time | Outcome |
| ---: | :--- | :--- | :--- | ---: | :--- |
| 1 | blind_model_attempt_m1 | gemini-4-carbon-medium | 22444 / 16615 | 175.381 s | edited 4 file(s) |
| 2 | blind_model_attempt_m2 | gemini-4-carbon-medium | 23199 / 13406 | 113.405 s | edited 4 file(s) |
| 3 | blind_model_attempt_m3 | gemini-4-carbon-medium | 22464 / 38519 | 299.607 s | edited 5 file(s) |
| 4 | blind_model_live_grading | gemini-4-carbon-medium (cumulative clean-room diff) | 0 / 0 | 28.61 s | exit 1; Ran 33 tests in 2.007s / FAILED (failures=7) |

## Calibration Summary

- Total API-metered tokens consumed: `68107` input tokens, `68540` output tokens.
- Distinct files modified autonomously by the blind model: `13` (`buoyops/cache.py, buoyops/compliance.py, buoyops/importers.py, buoyops/inventory.py, buoyops/normalization.py, buoyops/pagination.py, buoyops/reporting.py, buoyops/repository.py, buoyops/risk.py, buoyops/routing.py, buoyops/scheduling.py, buoyops/seed_data.py, buoyops/telemetry.py`).
- Complete unified diff preserved in `audit/model_trial_diff.patch` (`36173` bytes), verified clean with `git apply --check`.
- Final blind model live grading outcome: `exit 1` (`exit 1; Ran 33 tests in 2.007s | FAILED (failures=7)`).
