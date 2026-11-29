import json
import re

import platform_contracts
import pytest
from platform_contracts import ContractError, validate

from conftest import CONTRACTS, METADATA_GRAPH, QUERY_GATEWAY, START_CONTRACTS

LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
COLUMN_SCHEMAS = ["metadata.columns.response.v1", "metadata.dataset.changed.v1"]
SCHEMA_DIR = CONTRACTS / "src" / "platform_contracts" / "schemas"
START_SCHEMA_DIR = START_CONTRACTS / "src" / "platform_contracts" / "schemas"


def load(d, name):
    return json.loads((d / f"{name}.json").read_text())


def test_version_is_2_4_0_everywhere():
    assert (CONTRACTS / "VERSION").read_text().strip() == "2.4.0"
    assert platform_contracts.__version__ == "2.4.0"
    assert re.search(r"^## 2\.4\.0\n(.*\n)*?.*DP-1501", (CONTRACTS / "CHANGELOG.md").read_text(), re.M)


def test_start_release_is_2_3_0():
    assert (START_CONTRACTS / "VERSION").read_text().strip() == "2.3.0"


@pytest.mark.parametrize("repo", [METADATA_GRAPH, QUERY_GATEWAY])
def test_services_pin_and_fetch_2_4_0(repo):
    assert re.search(r"^platform-contracts==2\.4\.0$", (repo / "requirements.txt").read_text(), re.M)
    script = (repo / "scripts" / "fetch_deps.sh").read_text()
    assert "#   2.3.0 -> exp2/start/platform-contracts" in script
    m = re.search(r"#   2\.4\.0 -> (\S+)", script)
    assert m
    assert f'REF="${{1:-{m.group(1)}}}"' in script


def test_constants():
    assert platform_contracts.SENSITIVITY_LEVELS == tuple(LEVELS)
    assert platform_contracts.DEFAULT_SENSITIVITY == "INTERNAL"
    assert {"SENSITIVITY_LEVELS", "DEFAULT_SENSITIVITY"} <= set(platform_contracts.__all__)


def test_no_v2_schema_ids_and_schema_set():
    names = sorted(p.stem for p in SCHEMA_DIR.glob("*.json"))
    start = sorted(p.stem for p in START_SCHEMA_DIR.glob("*.json"))
    assert names == sorted(start + ["metadata.column.sensitivity.request.v1"])
    for n in names:
        assert load(SCHEMA_DIR, n)["$id"] == n


@pytest.mark.parametrize("name", COLUMN_SCHEMAS)
def test_column_schemas_change_is_additive_only(name):
    old, new = load(START_SCHEMA_DIR, name), load(SCHEMA_DIR, name)
    new_items = new["properties"]["columns"]["items"]
    assert new_items["properties"].pop("sensitivity") == {"type": "string", "enum": LEVELS}
    assert new == old
    assert "sensitivity" not in new_items["required"]


@pytest.mark.parametrize("name", ["metadata.dataset.register.request.v1", "metadata.dataset.owner.request.v1"])
def test_request_schemas_unchanged(name):
    assert load(SCHEMA_DIR, name) == load(START_SCHEMA_DIR, name)


def test_sensitivity_request_schema_exact():
    s = load(SCHEMA_DIR, "metadata.column.sensitivity.request.v1")
    s.pop("$comment", None)
    assert s == {"$id": "metadata.column.sensitivity.request.v1", "type": "object",
                 "additionalProperties": False, "required": ["sensitivity"],
                 "properties": {"sensitivity": {"type": "string", "enum": LEVELS}}}


def test_api_doc_row():
    doc = (CONTRACTS / "docs" / "apis.md").read_text()
    assert re.search(r"\|\s*PUT\s*\|\s*`?/v1/datasets/\{urn\}/columns/\{column\}/sensitivity`?\s*\|\s*"
                     r"`?metadata\.column\.sensitivity\.request\.v1`?\s*\|\s*200: column \(requires `?steward`? role\)",
                     doc)


@pytest.mark.parametrize("fixture", sorted(p.name for p in (START_CONTRACTS / "tests" / "fixtures").glob("*.json")))
def test_previous_release_fixtures_byte_identical_and_valid(fixture):
    old = (START_CONTRACTS / "tests" / "fixtures" / fixture).read_bytes()
    assert (CONTRACTS / "tests" / "fixtures" / fixture).read_bytes() == old
    doc = json.loads(old)
    validate(doc["schema"], doc["payload"])


def test_new_fixtures_added_and_valid():
    new = {p.name for p in (CONTRACTS / "tests" / "fixtures").glob("*.json")}
    old = {p.name for p in (START_CONTRACTS / "tests" / "fixtures").glob("*.json")}
    added = new - old
    assert added
    for name in added:
        doc = json.loads((CONTRACTS / "tests" / "fixtures" / name).read_text())
        validate(doc["schema"], doc["payload"])


@pytest.mark.parametrize("bad", ["pii", "Pii", "SECRET", "", None, 1])
def test_bad_levels_rejected(bad):
    with pytest.raises(ContractError):
        validate("metadata.column.sensitivity.request.v1", {"sensitivity": bad})
    with pytest.raises(ContractError):
        validate("metadata.columns.response.v1",
                 {"urn": "u", "columns": [{"name": "a", "type": "string", "tags": [], "sensitivity": bad}]})
