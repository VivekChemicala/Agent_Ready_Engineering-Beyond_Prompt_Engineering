import json
from pathlib import Path

import pytest

import platform_contracts
from platform_contracts import ContractError, validate

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.json"))
VERSION_FILE = Path(__file__).parent.parent / "VERSION"


def test_version_file_matches_package():
    assert VERSION_FILE.read_text().strip() == platform_contracts.__version__


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.name)
def test_previous_release_payloads_stay_valid(fixture):
    doc = json.loads(fixture.read_text())
    validate(doc["schema"], doc["payload"])


def test_schemas_are_closed():
    doc = json.loads((Path(__file__).parent / "fixtures" / "dataset_changed.json").read_text())
    doc["payload"]["unexpected"] = 1
    with pytest.raises(ContractError):
        validate(doc["schema"], doc["payload"])


def test_column_fields_are_closed():
    doc = json.loads((Path(__file__).parent / "fixtures" / "columns_response.json").read_text())
    doc["payload"]["columns"][0]["colour"] = "blue"
    with pytest.raises(ContractError):
        validate(doc["schema"], doc["payload"])


@pytest.mark.parametrize("schema", ["metadata.columns.response.v1", "metadata.dataset.changed.v1"])
def test_column_sensitivity_is_optional_enum(schema):
    fixture = "columns_response.json" if "columns" in schema else "dataset_changed.json"
    doc = json.loads((Path(__file__).parent / "fixtures" / fixture).read_text())
    doc["payload"]["columns"][0]["sensitivity"] = "PII"
    validate(schema, doc["payload"])
    doc["payload"]["columns"][0]["sensitivity"] = "SECRET"
    with pytest.raises(ContractError):
        validate(schema, doc["payload"])


def test_sensitivity_request():
    validate("metadata.column.sensitivity.request.v1", {"sensitivity": "PUBLIC"})
    with pytest.raises(ContractError):
        validate("metadata.column.sensitivity.request.v1", {"sensitivity": "pii"})
