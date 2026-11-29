import pytest

from query_gateway.metadata_client import MetadataClient
from query_gateway.models import Column
from query_gateway.service import QueryService

URN = "urn:ds:crm.customers"
COLUMNS = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "INTERNAL"},
    {"name": "email", "type": "string", "tags": ["pii"], "sensitivity": "PII"},
]}
LEGACY_COLUMNS = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"]},
    {"name": "email", "type": "string", "tags": ["pii"]},
]}
ROWS = [{"customer_id": "c1", "email": "a@example.test"}, {"customer_id": "c2", "email": None}]
READ = {"dataset:read"}


def service(body=COLUMNS, status=200):
    return QueryService(MetadataClient(lambda method, path: (status, body)))


def test_requires_read_permission():
    assert service().run("u1", set(), URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_pii_read_alone_does_not_grant_read():
    assert service().run("u1", {"pii:read"}, URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_returns_rows_for_known_columns_with_pii_read():
    out = service().run("u1", READ | {"pii:read"}, URN, ROWS)
    assert out == {"status": 200, "rows": ROWS, "masked_columns": []}


def test_masks_pii_without_pii_read_and_keeps_nulls():
    out = service().run("u1", READ, URN, ROWS)
    assert out == {"status": 200, "masked_columns": ["email"], "rows": [
        {"customer_id": "c1", "email": "***"},
        {"customer_id": "c2", "email": None},
    ]}


def test_missing_value_in_pii_column_stays_null():
    out = service().run("u1", READ, URN, [{"customer_id": "c3"}])
    assert out["rows"] == [{"customer_id": "c3", "email": None}]


def test_masks_non_string_values():
    out = service().run("u1", READ, URN, [{"customer_id": "c1", "email": 0}, {"customer_id": "c2", "email": ""}])
    assert [r["email"] for r in out["rows"]] == ["***", "***"]


def test_masked_columns_listed_without_rows():
    assert service().run("u1", READ, URN, []) == {"status": 200, "rows": [], "masked_columns": ["email"]}


def test_input_rows_not_mutated():
    rows = [{"customer_id": "c1", "email": "a@example.test"}]
    service().run("u1", READ, URN, rows)
    assert rows == [{"customer_id": "c1", "email": "a@example.test"}]


@pytest.mark.parametrize("level", ["PUBLIC", "INTERNAL", "CONFIDENTIAL"])
def test_non_pii_levels_not_masked(level):
    body = {"urn": URN, "columns": [{"name": "salary", "type": "int", "tags": [], "sensitivity": level}]}
    out = service(body).run("u1", READ, URN, [{"salary": 100}])
    assert out == {"status": 200, "rows": [{"salary": 100}], "masked_columns": []}


def test_masked_columns_follow_dataset_column_order():
    body = {"urn": URN, "columns": [
        {"name": "phone", "type": "string", "tags": [], "sensitivity": "PII"},
        {"name": "customer_id", "type": "string", "tags": [], "sensitivity": "INTERNAL"},
        {"name": "email", "type": "string", "tags": [], "sensitivity": "PII"},
        {"name": "tier", "type": "string", "tags": [], "sensitivity": "CONFIDENTIAL"},
    ]}
    rows = [{"email": "a@example.test", "tier": "gold", "customer_id": "c1", "phone": "555"}]
    out = service(body).run("u1", READ, URN, rows)
    assert out["masked_columns"] == ["phone", "email"]
    assert out["rows"] == [{"phone": "***", "customer_id": "c1", "email": "***", "tier": "gold"}]


def test_legacy_response_without_sensitivity_is_not_masked():
    out = service(LEGACY_COLUMNS).run("u1", READ, URN, ROWS)
    assert out == {"status": 200, "rows": ROWS, "masked_columns": []}


@pytest.mark.parametrize("level", ["pii", "SECRET", None, ""])
def test_invalid_sensitivity_from_upstream_is_502(level):
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": [], "sensitivity": level}]}
    assert service(body).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_contract_violation_is_502():
    bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "colour": "blue"}]}
    assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_error_is_502():
    assert service({}, status=500).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM"}


def test_column_defaults_to_internal():
    assert Column.from_dict({"name": "a", "type": "string", "tags": []}).sensitivity == "INTERNAL"


@pytest.mark.parametrize("level", ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"])
def test_column_parses_each_level(level):
    assert Column.from_dict({"name": "a", "type": "string", "tags": [], "sensitivity": level}).sensitivity == level
