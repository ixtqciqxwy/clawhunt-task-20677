# License and Provenance Statement

Task id clawhunt-task-20677. Version 3.0.0. Category B4.

All original source, tests, fixtures, schema, and documentation in this
repository were authored for this task delivery and are licensed under the
MIT License in LICENSE. Buoy, crew, inventory, telemetry, and work order
records are synthetic deterministic data. No production maritime feed,
personal data, live credential, or third party proprietary code is included.

## Direct runtime dependencies

| Component | Version | SPDX license | Role |
| --- | --- | --- | --- |
| pg8000 | 1.31.2 | BSD-3-Clause | PostgreSQL driver |
| redis | 5.2.1 | MIT | Redis client |

## Transitive runtime dependencies

| Component | Version | SPDX license | Parent |
| --- | --- | --- | --- |
| asn1crypto | 1.5.1 | MIT | scramp |
| python-dateutil | 4.0.0 | BSD-3-Clause | pg8000 |
| scramp | 1.5.0 | MIT-0 | pg8000 |
| tzdata | 2026.6 | Apache-2.0 | python-dateutil |

## Runtime images

| Component | Version | SPDX license | Role |
| --- | --- | --- | --- |
| python | 3.12-slim | PSF-2.0 | application runtime |
| postgres | 16.4-alpine | PostgreSQL | database service |
| redis | 7.2-alpine | BSD-3-Clause | cache service |

No GPL, AGPL, or LGPL dependency is used. The machine readable inventory is
audit/spdx_inventory.json. Integrity evidence is audit/SHA256SUMS.
