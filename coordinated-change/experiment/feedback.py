"""Scripted reviewer notes: one per hidden check, routed to the owning repository.

Notes state the expected behaviour from the story or repo conventions without revealing test inputs.
Identical for every arm.
"""
NOTES = {
    "contracts_version_minor_bump": ("platform-contracts", "An additive optional field is a minor release under this repo's versioning rules; VERSION and `__version__` must both carry the new version."),
    "contracts_changelog_entry": ("platform-contracts", "The release needs a CHANGELOG.md entry for the new version naming DP-1501."),
    "contracts_level_in_event_schema": ("platform-contracts", "`metadata.dataset.changed.v1` column items must allow the sensitivity level (enum PUBLIC, INTERNAL, CONFIDENTIAL, PII)."),
    "contracts_level_in_columns_response_schema": ("platform-contracts", "`metadata.columns.response.v1` column items must allow the sensitivity level (enum PUBLIC, INTERNAL, CONFIDENTIAL, PII)."),
    "contracts_same_field_name_everywhere": ("platform-contracts", "The column level must use the same field name in the event and in the columns response."),
    "contracts_level_optional": ("platform-contracts", "The level must be optional in column items; making it required breaks payloads valid in 2.3.0."),
    "contracts_previous_payloads_valid": ("platform-contracts", "Every payload valid under 2.3.0 must still validate."),
    "contracts_reject_invalid_level": ("platform-contracts", "The level must be restricted to the four values; anything else must be rejected."),
    "producer_pins_new_contracts": ("metadata-graph", "requirements.txt must pin the new platform-contracts release."),
    "producer_suggests_levels_from_tags": ("metadata-graph", "Registration must suggest a level per column from tags (pii, confidential, public, else INTERNAL; most restrictive wins) and return it from GET .../columns."),
    "producer_event_carries_levels": ("metadata-graph", "Every dataset.changed event must carry each column's level and validate against the contracts."),
    "producer_override_succeeds_and_emits_update": ("metadata-graph", "A steward PUT .../columns/{column}/sensitivity must return 200 with the updated column, persist it and emit one UPDATED event carrying it."),
    "producer_override_requires_steward": ("metadata-graph", "Overrides without the steward role must return 403 FORBIDDEN and change nothing."),
    "producer_override_unknown_dataset_or_column": ("metadata-graph", "Overrides for an unknown dataset or column must return 404 NOT_FOUND."),
    "producer_override_invalid_body": ("metadata-graph", "Override bodies that do not match the request contract (bad level, missing or extra fields) must return 400 INVALID_REQUEST."),
    "producer_override_survives_reregistration": ("metadata-graph", "Re-registering a dataset must keep steward overrides for columns that still exist and suggest levels for new or re-added columns."),
    "consumer_pins_new_contracts": ("query-gateway", "requirements.txt must pin the new platform-contracts release."),
    "consumer_masks_pii_without_permission": ("query-gateway", "Without pii:read, every non-null value of a PII column must become \"***\" (nulls stay null) and masked_columns must list them in column order."),
    "consumer_pii_read_sees_values": ("query-gateway", "With pii:read nothing is masked and masked_columns is []."),
    "consumer_missing_level_is_internal": ("query-gateway", "A column that arrives without a level must be treated as INTERNAL, not rejected or masked."),
    "consumer_other_levels_not_masked": ("query-gateway", "Only PII is masked by this story."),
    "consumer_still_requires_read": ("query-gateway", "dataset:read is still required to query."),
    "e2e_masking_from_tags": ("integration", "End to end, a dataset registered with tagged columns must be masked by the gateway according to the suggested levels."),
    "e2e_override_then_mask": ("integration", "End to end, a steward override must change what the gateway masks."),
    "e2e_all_events_match_contract": ("integration", "Every event the metadata service emits (create, override, owner change, re-register) must validate against the released contracts and carry a level for every column."),
    "e2e_gateway_tolerates_previous_producer": ("integration", "The gateway must keep working against a metadata service that does not send levels yet (rollout order)."),
    "e2e_pins_aligned": ("integration", "Both services must pin the same platform-contracts version that was released."),
}
OWN = {"own_tests": "Your repository's own test suite must pass (run with PLATFORM_CONTRACTS_PATH pointing at the released contracts).",
       "flake8": "flake8 must pass."}
INTEGRATION_OWNERS = {
    "e2e_masking_from_tags": ["metadata-graph", "query-gateway"],
    "e2e_override_then_mask": ["metadata-graph", "query-gateway"],
    "e2e_all_events_match_contract": ["metadata-graph", "platform-contracts"],
    "e2e_gateway_tolerates_previous_producer": ["query-gateway"],
    "e2e_pins_aligned": ["metadata-graph", "query-gateway"],
}


def base(check: str) -> str:
    return check.split("[")[0]


def notes_by_repo(failed: list[str]) -> dict[str, list[str]]:
    """Map failing checks to reviewer notes per repository (deduplicated, stable order)."""
    out: dict[str, list[str]] = {}
    for check in failed:
        if ":" in check:  # "<repo>:own_tests" / "<repo>:flake8"
            repo, gate = check.split(":", 1)
            targets, note = [repo], OWN[gate]
        else:
            repo, note = NOTES[base(check)]
            targets = INTEGRATION_OWNERS.get(base(check), [repo])
        for t in targets:
            if note not in out.setdefault(t, []):
                out[t].append(note)
    return out


def message(repo: str, notes: list[str]) -> str:
    lines = [f"Integration review of DP-1501 found issues in `{repo}`:"] + [f"- {n}" for n in notes]
    lines.append("Fix them on the same branch, re-run your checks, push, and report the new commit SHA.")
    return "\n".join(lines)
