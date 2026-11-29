from query_gateway.metadata_client import MetadataClient
from query_gateway.models import Column
from query_gateway.service import QueryService

URN = "urn:ds:crm.customers"
COLUMNS = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"]},
    {"name": "email", "type": "string", "tags": ["pii"]},
]}
ROWS = [{"customer_id": "c1", "email": "a@example.test"}, {"customer_id": "c2", "email": None}]

LEVELLED = {"urn": URN, "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "INTERNAL"},
    {"name": "email", "type": "string", "tags": ["pii"], "sensitivity": "PII"},
    {"name": "segment", "type": "string", "tags": ["public"], "sensitivity": "PUBLIC"},
    {"name": "income", "type": "number", "tags": ["confidential"], "sensitivity": "CONFIDENTIAL"},
    {"name": "phone", "type": "string", "tags": [], "sensitivity": "PII"},
]}
LEVELLED_ROWS = [
    {"customer_id": "c1", "email": "a@example.test", "segment": "gold", "income": 10, "phone": "555"},
    {"customer_id": "c2", "email": None, "segment": None, "income": None, "phone": ""},
    {"customer_id": "c3", "segment": "silver", "income": 0, "phone": 0},
]
READ = {"dataset:read"}


def service(body=COLUMNS, status=200):
    return QueryService(MetadataClient(lambda method, path: (status, body)))


def test_requires_read_permission():
    assert service().run("u1", set(), URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_requires_read_permission_even_with_pii_read():
    assert service(LEVELLED).run("u1", {"pii:read"}, URN, LEVELLED_ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_returns_rows_for_known_columns():
    out = service().run("u1", READ, URN, ROWS)
    assert out == {"status": 200, "rows": ROWS, "masked_columns": []}


def test_column_without_sensitivity_is_internal_and_not_masked():
    columns = MetadataClient(lambda method, path: (200, COLUMNS)).get_columns(URN)
    assert [c.sensitivity for c in columns] == ["INTERNAL", "INTERNAL"]
    assert Column.from_dict({"name": "x", "type": "string", "sensitivity": None}).sensitivity == "INTERNAL"


def test_pii_columns_masked_without_pii_read():
    out = service(LEVELLED).run("u1", READ, URN, LEVELLED_ROWS)
    assert out["status"] == 200
    assert out["masked_columns"] == ["email", "phone"]
    assert out["rows"] == [
        {"customer_id": "c1", "email": "***", "segment": "gold", "income": 10, "phone": "***"},
        {"customer_id": "c2", "email": None, "segment": None, "income": None, "phone": "***"},
        {"customer_id": "c3", "email": None, "segment": "silver", "income": 0, "phone": "***"},
    ]


def test_falsy_non_null_values_are_masked():
    rows = [{"email": "", "phone": 0}, {"email": False, "phone": None}]
    out = service(LEVELLED).run("u1", READ, URN, rows)
    assert [(r["email"], r["phone"]) for r in out["rows"]] == [("***", "***"), ("***", None)]


def test_no_masking_with_pii_read():
    out = service(LEVELLED).run("u1", READ | {"pii:read"}, URN, LEVELLED_ROWS)
    assert out["masked_columns"] == []
    assert out["rows"] == [{c["name"]: row.get(c["name"]) for c in LEVELLED["columns"]} for row in LEVELLED_ROWS]


def test_other_levels_never_masked():
    body = {"urn": URN, "columns": [
        {"name": n, "type": "string", "tags": [], "sensitivity": lvl}
        for n, lvl in [("a", "PUBLIC"), ("b", "INTERNAL"), ("c", "CONFIDENTIAL")]]}
    rows = [{"a": "1", "b": "2", "c": "3"}]
    assert service(body).run("u1", READ, URN, rows) == {"status": 200, "rows": rows, "masked_columns": []}


def test_masked_columns_follow_column_order():
    body = {"urn": URN, "columns": [
        {"name": n, "type": "string", "tags": [], "sensitivity": "PII"} for n in ["zeta", "alpha", "mid"]]}
    assert service(body).run("u1", READ, URN, [])["masked_columns"] == ["zeta", "alpha", "mid"]


def test_masked_columns_listed_even_when_no_rows_or_all_null():
    expected = {"status": 200, "rows": [], "masked_columns": ["email", "phone"]}
    assert service(LEVELLED).run("u1", READ, URN, []) == expected
    out = service(LEVELLED).run("u1", READ, URN, [{"email": None}])
    assert out["masked_columns"] == ["email", "phone"]
    assert out["rows"][0]["email"] is None


def test_invalid_sensitivity_level_is_502():
    for level in ["SECRET", "pii", ""]:
        bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "sensitivity": level}]}
        assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_contract_violation_is_502():
    bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "colour": "blue"}]}
    assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_error_is_502():
    assert service({}, status=500).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM"}
