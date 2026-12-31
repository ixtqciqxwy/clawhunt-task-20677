# Isolated Blind Model Trial Report

## Protocol

This trial ran an independent external AI model (`gpt-6.3-astra` via OpenAI Codex CLI `--json`) inside a physically isolated clean-room workspace containing only the starter source tree and task environment. Hidden tests, solutions, checkpoints, and audit files were absent during every model turn and were never shown or applied to the trial workspace.

## Measured Results

| Step | Stage | Model | Input / Output Tokens (API Metered) | Wall Time | Outcome |
| ---: | :--- | :--- | :--- | ---: | :--- |
| 1 | blind_model_attempt_m1 | gpt-6.3-astra | 20806 / 3743 | 79.211 s | edited 4 file(s) |
| 2 | blind_model_attempt_m2 | gpt-6.3-astra | 21536 / 4478 | 93.651 s | edited 4 file(s) |
| 3 | blind_model_attempt_m3 | gpt-6.3-astra | 20882 / 7901 | 162.056 s | edited 5 file(s) |
| 4 | blind_model_live_grading | gpt-6.3-astra (cumulative clean-room diff) | 0 / 0 | 27.664 s | exit 1; Ran 33 tests in 1.506s / FAILED (failures=7) |

## Calibration Summary

- Total API-metered tokens consumed: `63224` input tokens, `16122` output tokens.
- Distinct files modified autonomously by the blind model: `13` (`buoyops/cache.py, buoyops/compliance.py, buoyops/importers.py, buoyops/inventory.py, buoyops/models.py, buoyops/normalization.py, buoyops/pagination.py, buoyops/reporting.py, buoyops/repository.py, buoyops/risk.py, buoyops/routing.py, buoyops/scheduling.py, buoyops/telemetry.py`).
- Complete unified diff preserved in `audit/model_trial_diff.patch` (`42410` bytes), verified clean with `git apply --check`.
- Final blind model live grading outcome: `exit 1` (`exit 1; Ran 33 tests in 1.506s | FAILED (failures=7)`).
