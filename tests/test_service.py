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
    {"name": "email", "type": "string", "tags": ["pii"], "sensitivity": "PII"},
    {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "INTERNAL"},
    {"name": "phone", "type": "string", "tags": ["pii"], "sensitivity": "PII"},
    {"name": "segment", "type": "string", "tags": ["public"], "sensitivity": "PUBLIC"},
    {"name": "revenue", "type": "decimal", "tags": ["confidential"], "sensitivity": "CONFIDENTIAL"},
]}
LEVELLED_ROWS = [
    {"customer_id": "c1", "email": "a@example.test", "phone": None, "segment": "smb", "revenue": "10.5"},
    {"phone": "+1-555-0100", "revenue": None, "segment": "ent", "email": None, "customer_id": "c2"},
]
READ = {"dataset:read"}
READ_PII = {"dataset:read", "pii:read"}


def service(body=COLUMNS, status=200):
    return QueryService(MetadataClient(lambda method, path: (status, body)))


def test_requires_read_permission():
    assert service().run("u1", set(), URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_pii_read_alone_does_not_grant_read():
    assert service(LEVELLED).run("u1", {"pii:read"}, URN, LEVELLED_ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_returns_rows_for_known_columns():
    out = service().run("u1", READ, URN, ROWS)
    assert out == {"status": 200, "rows": ROWS, "masked_columns": []}


def test_pii_masked_without_pii_read():
    out = service(LEVELLED).run("u1", READ, URN, LEVELLED_ROWS)
    assert out["status"] == 200
    assert out["rows"] == [
        {"email": "***", "customer_id": "c1", "phone": None, "segment": "smb", "revenue": "10.5"},
        {"email": None, "customer_id": "c2", "phone": "***", "segment": "ent", "revenue": None},
    ]
    assert out["masked_columns"] == ["email", "phone"]


def test_masked_columns_follow_dataset_column_order():
    body = {"urn": URN, "columns": [
        {"name": "b", "type": "string", "tags": [], "sensitivity": "PII"},
        {"name": "x", "type": "string", "tags": []},
        {"name": "a", "type": "string", "tags": [], "sensitivity": "PII"},
    ]}
    out = service(body).run("u1", READ, URN, [{"a": 1, "x": 2, "b": 3}])
    assert out["masked_columns"] == ["b", "a"]
    assert out["rows"] == [{"b": "***", "x": 2, "a": "***"}]


def test_non_string_pii_values_masked():
    body = {"urn": URN, "columns": [{"name": "age", "type": "int", "tags": [], "sensitivity": "PII"}]}
    out = service(body).run("u1", READ, URN, [{"age": 0}, {"age": 42}, {"age": None}, {}])
    assert out["rows"] == [{"age": "***"}, {"age": "***"}, {"age": None}, {"age": None}]


def test_pii_unmasked_with_pii_read():
    out = service(LEVELLED).run("u1", READ_PII, URN, LEVELLED_ROWS)
    assert out == {"status": 200, "rows": [{c["name"]: r.get(c["name"]) for c in LEVELLED["columns"]}
                                           for r in LEVELLED_ROWS], "masked_columns": []}


def test_other_levels_not_masked():
    out = service(LEVELLED).run("u1", READ, URN, LEVELLED_ROWS)
    for row, src in zip(out["rows"], LEVELLED_ROWS):
        for name in ("customer_id", "segment", "revenue"):
            assert row[name] == src[name]


def test_column_without_sensitivity_is_internal_and_not_masked():
    out = service(COLUMNS).run("u1", READ, URN, ROWS)
    assert out["rows"] == ROWS
    assert out["masked_columns"] == []


def test_empty_rows_still_report_masked_columns():
    assert service(LEVELLED).run("u1", READ, URN, []) == {"status": 200, "rows": [],
                                                          "masked_columns": ["email", "phone"]}
    assert service(LEVELLED).run("u1", READ_PII, URN, []) == {"status": 200, "rows": [], "masked_columns": []}


def test_all_null_pii_still_reported_masked():
    out = service(LEVELLED).run("u1", READ, URN, [{"email": None, "phone": None}])
    assert out["masked_columns"] == ["email", "phone"]
    assert out["rows"][0]["email"] is None and out["rows"][0]["phone"] is None


def test_masking_does_not_mutate_input_rows():
    rows = [{"email": "a@example.test"}]
    service(LEVELLED).run("u1", READ, URN, rows)
    assert rows == [{"email": "a@example.test"}]


def test_invalid_sensitivity_upstream_is_502():
    for level in ("pii", "SECRET", None, 3):
        bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "sensitivity": level}]}
        assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_contract_violation_is_502():
    bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "colour": "blue"}]}
    assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}
    bad = {"urn": URN, "columns": [{"name": "x", "type": "string", "tags": [], "sensitivity": "PII", "colour": "b"}]}
    assert service(bad).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_upstream_error_is_502():
    assert service({}, status=500).run("u1", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM"}


def test_column_from_dict_sensitivity():
    assert Column.from_dict({"name": "a", "type": "string", "tags": []}).sensitivity == "INTERNAL"
    legacy = Column.from_dict({"name": "a", "type": "string", "tags": ["pii"], "sensitivity": None})
    assert legacy.sensitivity == "INTERNAL"
    assert Column.from_dict({"name": "a", "type": "string", "tags": [], "sensitivity": "PII"}).sensitivity == "PII"
