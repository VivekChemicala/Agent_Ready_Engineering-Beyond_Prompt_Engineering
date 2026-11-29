# DP-1501 integration checks (C-t2)

> Synthetic repository for a controlled experiment. Fictional services, no real data.

Cross-repository checks for DP-1501 (column sensitivity + PII masking) across the delivered
branches `exp2/C-t2/platform-contracts`, `exp2/C-t2/metadata-graph`, `exp2/C-t2/query-gateway`
and the unchanged `exp2/start/usage-metering`, with `exp2/start/platform-contracts` (2.3.0) as the
backwards-compatibility baseline.

- `tests/test_contracts_release.py`: 2.4.0 release rules (VERSION/`__version__`, CHANGELOG, additive-only
  schema diff vs 2.3.0, new request schema, constants, docs row, previous fixtures byte-identical and
  valid), service pins and `fetch_deps.sh` mapping.
- `tests/test_end_to_end.py`: metadata-graph `App` wired as the transport of query-gateway's
  `MetadataClient`, events fed to usage-metering: suggestion, steward override errors/success/events,
  re-registration rules, masking with/without `pii:read`, level-less upstream payloads, unknown levels.

## Run

```bash
scripts/run_all.sh          # clones all branches side by side, runs every repo's pytest + flake8 and these checks
# or, with sibling checkouts already present:
python3 -m pytest -q && python3 -m flake8
```
