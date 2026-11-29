from query_gateway.metadata_client import MetadataClient
from query_gateway.service import QueryService

URN = "urn:ds:crm.customers"
COLUMNS = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"]},
    {"name": "email", "type": "string", "tags": ["pii"]},
]}
ROWS = [{"customer_id": "c1", "email": "a@example.test"}, {"customer_id": "c2", "email": None}]


def service(body=COLUMNS, status=200):
    return QueryService(MetadataClient(lambda method, path: (status, body)))


def test_requires_read_permission():
    assert service().run("u1", set(), URN, ROWS)["status"] == 403


def test_returns_rows_for_known_columns():
    out = service().run("u1", {"dataset:read"}, URN, ROWS)
    assert out["status"] == 200
    assert out["rows"] == ROWS
    assert out["masked_columns"] == []


def test_upstream_contract_violation_is_502():
    bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "colour": "blue"}]}
    assert service(bad).run("u1", {"dataset:read"}, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_error_is_502():
    assert service({}, status=500).run("u1", {"dataset:read"}, URN, ROWS)["status"] == 502


LEVELLED = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "INTERNAL"},
    {"name": "email", "type": "string", "tags": ["pii"], "sensitivity": "PII"},
]}


def test_masks_pii_without_permission():
    out = service(LEVELLED).run("u1", {"dataset:read"}, URN, ROWS)
    assert out["rows"] == [{"customer_id": "c1", "email": "***"}, {"customer_id": "c2", "email": None}]
    assert out["masked_columns"] == ["email"]


def test_pii_read_sees_values():
    out = service(LEVELLED).run("u1", {"dataset:read", "pii:read"}, URN, ROWS)
    assert out["rows"] == ROWS and out["masked_columns"] == []
