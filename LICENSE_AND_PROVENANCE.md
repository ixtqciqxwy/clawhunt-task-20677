# License and Provenance Statement

## Task Identification

| Field | Value |
| --- | --- |
| Task ID | clawhunt-task-20677 |
| Track / Category | B5 full-stack interface integration (FastAPI + React) |
| Repository | clawhunt-task-20677 |
| Delivery Date (UTC) | 2026-12-28 |
| Contributor | SaffronCode |

## Originality and Provenance

All task specifications, starting workspace scaffolds, reference solutions,
verifiers, synthetic datasets, and audit scripts in this repository were
authored clean-room by the contributor specifically for this task delivery.
This delivery was not created by stripping implementations from an existing
third-party repository or re-packaging confidential employer, client, or
proprietary source code. All buoy records, sectors, battery logs, and CSV
fixtures are synthetic and generated deterministically with seed 620677
solely for testing and evaluation. No coast guard feed, AIS beacon data, or
agency record is included.

## License Grant and AI Training / Evaluation Rights

All original materials in this repository are licensed under the MIT License
(see LICENSE).

In addition to the permissions in the MIT License, the contributor grants
the commissioning party, the platform, and their designated licensees a
perpetual, irrevocable, worldwide, non-exclusive, royalty-free, transferable,
and sublicensable license to use, copy, store, distribute, publicly display,
modify, adapt, translate, reformat, and create derivative works from all
original materials in this repository for:

- Training, pre-training, post-training, fine-tuning, reinforcement learning,
  and distillation of artificial intelligence and machine learning models.
- Automated and human benchmark evaluation, scoring, calibration, and
  safety or integrity auditing.
- Redaction, re-packaging, synthetic augmentation, and incorporation into
  internal or commercial benchmark datasets.

## Data Hygiene and Compliance Attestation

Before delivery, the repository was scanned with automated license, secret,
and PII checks (see audit/compliance_scan.txt). The contributor attests that
this repository contains:

- No real production data, customer records, or internal corporate logs.
- No live credentials, API tokens, cloud access keys, personal access
  tokens, or private cryptographic keys.
- No real personal identifying information.
- No unauthorized third-party proprietary code or copyleft dependencies
  (GPL, AGPL, SSPL, or unknown copyleft). The PostgreSQL driver is asyncpg
  (Apache-2.0); no LGPL driver is used.

## Third-Party Dependencies and Assets

See audit/spdx_inventory.json for the machine-readable inventory produced by
the license scanner.

| Component | Version | Ecosystem | SPDX License | Usage Scope |
| --- | --- | --- | --- | --- |
| fastapi | 0.115.6 | Python | MIT | API framework |
| uvicorn | 0.32.1 | Python | BSD-3-Clause | ASGI server |
| pydantic | 2.10.3 | Python | MIT | schemas and validation |
| python-multipart | 0.0.19 | Python | Apache-2.0 | multipart form parsing |
| asyncpg | 0.30.0 | Python | Apache-2.0 | PostgreSQL driver |
| pytest | 8.3.4 | Python | MIT | verifier test runner |
| httpx | 0.28.1 | Python | BSD-3-Clause | TestClient transport |
| ruff | 0.8.4 | Python | MIT | linter (dev only) |
| react | 18.3.1 | npm | MIT | frontend UI |
| react-dom | 18.3.1 | npm | MIT | frontend rendering |
| vite | 5.4.11 | npm | MIT | frontend build (dev only) |
| typescript | 5.6.3 | npm | Apache-2.0 | type checking (dev only) |
| @vitejs/plugin-react | 4.3.4 | npm | MIT | Vite React plugin (dev only) |
| @types/react | 18.3.12 | npm | MIT | type definitions (dev only) |
| @types/react-dom | 18.3.1 | npm | MIT | type definitions (dev only) |
| postgres (image) | 16-alpine | Docker | PostgreSQL | database container |
| python (image) | 3.12-slim | Docker | PSF-2.0 | backend runtime image |
| node (image) | 22-bookworm-slim | Docker | MIT | frontend build image |

## Verification Artifacts

- audit/compliance_scan.txt: license policy, secret regex, and PII scan.
- audit/spdx_inventory.json: structured SPDX dependency inventory.
- audit/SHA256SUMS: deterministic SHA-256 integrity manifest.
- audit/metrics.json: measured before/after contract metrics.
- audit/nop_result.txt, oracle_result.txt, alt_impl_result.txt,
  partial_fail_result.txt, partial_skip_etag_result.txt,
  ui_mock_result.txt: verifier outcomes per variant.
