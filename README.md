# DP-1501 integration checks

> Synthetic repository for a controlled experiment. Fictional services, no real data.

Cross-repository checks for DP-1501 (column sensitivity + PII masking) against the delivered
branches `exp2/C-t3/platform-contracts`, `exp2/C-t3/metadata-graph`, `exp2/C-t3/query-gateway`
and the unchanged `exp2/start/usage-metering`.

```bash
# side-by-side checkouts (see conftest.py for the env vars that override these)
R=https://github.com/VivekChemicala/Agent_Ready_Engineering-Beyond_Prompt_Engineering.git
for n in platform-contracts metadata-graph query-gateway; do git clone -q -b exp2/C-t3/$n $R ../$n; done
git clone -q -b exp2/start/usage-metering $R ../usage-metering
mkdir -p ../contracts-2.3.0 ../mg-start
git -C ../platform-contracts fetch -q origin exp2/start/platform-contracts
git -C ../platform-contracts archive FETCH_HEAD | tar -x -C ../contracts-2.3.0
git -C ../metadata-graph fetch -q origin exp2/start/metadata-graph
git -C ../metadata-graph archive FETCH_HEAD | tar -x -C ../mg-start
python3 -m pytest -q && python3 -m flake8
```

Round 2 adds `tests/test_round2_contracts_and_pins.py` (release, compatibility, pins, fetch refs)
and `tests/test_round2_end_to_end.py` (suggestion, override checks/order, re-register, events,
masking, usage-metering) on top of the round-1 checks.
