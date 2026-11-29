"""AC1-AC6, AC9: metadata-graph -> query-gateway -> usage-metering across repositories."""
import copy

import pytest

from metadata_graph.app import App
from platform_contracts import validate
from query_gateway.metadata_client import MetadataClient
from query_gateway.service import PII_READ_PERMISSION, READ_PERMISSION, QueryService
from usage_metering.consumer import ColumnMeter

URN = "urn:ds:crm.customers"
STEWARD = {"X-Roles": "analyst, steward"}
COLUMN_KEYS = ["name", "type", "tags", "sensitivity"]
READ = {READ_PERMISSION}


def register_body(columns=None, owner="team-crm"):
    columns = columns if columns is not None else [
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "email", "type": "string", "tags": ["PII", "public"]},
        {"name": "region", "type": "string", "tags": ["public"]},
        {"name": "credit_limit", "type": "integer", "tags": [" Confidential ", "public"]},
        {"name": "email_hash", "type": "string", "tags": ["pii_hash"]},
        {"name": "phone", "type": "string", "tags": ["pii"]},
    ]
    return {"urn": URN, "name": "customers", "owner": owner, "columns": columns}


EXPECTED = {"customer_id": "INTERNAL", "email": "PII", "region": "PUBLIC", "credit_limit": "CONFIDENTIAL",
            "email_hash": "INTERNAL", "phone": "PII"}


@pytest.fixture
def app():
    return App()


@pytest.fixture
def gateway(app):
    return QueryService(MetadataClient(lambda m, p: app.handle(m, p)))


def put_level(app, column, body, headers=STEWARD, urn=URN):
    return app.handle("PUT", f"/v1/datasets/{urn}/columns/{column}/sensitivity", body, headers)


def assert_columns(columns, expected_levels):
    assert [c["name"] for c in columns] == list(expected_levels)
    for c in columns:
        assert list(c) == COLUMN_KEYS
        assert c["sensitivity"] == expected_levels[c["name"]]


def check_all_events(app):
    for ev in app.sink:
        validate("metadata.dataset.changed.v1", ev)
        for c in ev["columns"]:
            assert sorted(c) == sorted(COLUMN_KEYS)


def test_suggestion_on_register_everywhere(app):
    status, body = app.handle("POST", "/v1/datasets", register_body())
    assert status == 201
    assert_columns(body["columns"], EXPECTED)
    assert_columns(app.handle("GET", f"/v1/datasets/{URN}")[1]["columns"], EXPECTED)
    status, cols = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert status == 200
    validate("metadata.columns.response.v1", cols)
    assert_columns(cols["columns"], EXPECTED)
    assert len(app.sink) == 1 and app.sink[0]["change"] == "CREATED"
    assert_columns(app.sink[0]["columns"], EXPECTED)
    check_all_events(app)


def test_register_rejects_caller_level(app):
    body = register_body()
    body["columns"][0]["sensitivity"] = "PUBLIC"
    status, err = app.handle("POST", "/v1/datasets", body)
    assert status == 400 and err["error"]["code"] == "INVALID_REQUEST"
    assert app.sink == []


def test_override_check_order_and_errors(app):
    app.handle("POST", "/v1/datasets", register_body())
    app.sink.clear()
    cases = [
        (put_level(app, "nope", {"bad": 1}, headers={}, urn="urn:ds:missing"), 403, "FORBIDDEN"),
        (put_level(app, "email", {"sensitivity": "PII"}, headers={"X-Roles": "analyst,stewards"}), 403, "FORBIDDEN"),
        (put_level(app, "email", {"sensitivity": "PII"}, urn="urn:ds:missing"), 404, "NOT_FOUND"),
        (put_level(app, "nope", {"bad": 1}, urn="urn:ds:missing"), 404, "NOT_FOUND"),
        (put_level(app, "Email", {"sensitivity": "PII"}), 404, "NOT_FOUND"),
        (put_level(app, "nope", None), 404, "NOT_FOUND"),
    ]
    for body in [None, {}, {"sensitivity": None}, {"sensitivity": "pii"}, {"sensitivity": "SECRET"},
                 {"sensitivity": "PII", "reason": "x"}, "PII", ["PII"]]:
        cases.append((put_level(app, "email", body), 400, "INVALID_REQUEST"))
    for (status, err), want_status, want_code in cases:
        assert status == want_status
        assert set(err) == {"error"} and set(err["error"]) == {"code", "message"}
        assert err["error"]["code"] == want_code
    assert app.sink == []
    assert_columns(app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"], EXPECTED)


def test_override_success_and_event(app):
    app.handle("POST", "/v1/datasets", register_body())
    app.sink.clear()
    status, column = put_level(app, "customer_id", {"sensitivity": "PII"})
    assert status == 200
    assert column == {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "PII"}
    assert len(app.sink) == 1
    ev = app.sink[0]
    assert ev["change"] == "UPDATED" and ev["owner"] == "team-crm" and ev["urn"] == URN
    assert_columns(ev["columns"], {**EXPECTED, "customer_id": "PII"})
    # same level again still emits one UPDATED event
    status, column = put_level(app, "customer_id", {"sensitivity": "PII"})
    assert status == 200 and len(app.sink) == 2 and app.sink[1]["change"] == "UPDATED"
    # owner change keeps levels in response and event
    status, ds = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)
    assert status == 200
    assert_columns(ds["columns"], {**EXPECTED, "customer_id": "PII"})
    assert app.sink[-1]["owner"] == "team-x"
    assert_columns(app.sink[-1]["columns"], {**EXPECTED, "customer_id": "PII"})
    check_all_events(app)


def test_override_survives_reregister(app):
    app.handle("POST", "/v1/datasets", register_body())
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    put_level(app, "region", {"sensitivity": "CONFIDENTIAL"})
    put_level(app, "phone", {"sensitivity": "INTERNAL"})
    cols = [
        {"name": "email", "type": "integer", "tags": ["pii"]},
        {"name": "region", "type": "string", "tags": []},
        {"name": "customer_id", "type": "string", "tags": ["confidential"]},
        {"name": "new_col", "type": "string", "tags": ["pii"]},
    ]
    status, ds = app.handle("POST", "/v1/datasets", register_body(cols))
    assert status == 200
    want = {"email": "PUBLIC", "region": "CONFIDENTIAL", "customer_id": "CONFIDENTIAL", "new_col": "PII"}
    assert_columns(ds["columns"], want)
    assert app.sink[-1]["change"] == "UPDATED"
    assert_columns(app.sink[-1]["columns"], want)
    # phone was dropped: its override is discarded, so it comes back with a suggestion
    cols.append({"name": "phone", "type": "string", "tags": ["pii"]})
    status, ds = app.handle("POST", "/v1/datasets", register_body(cols))
    assert_columns(ds["columns"], {**want, "phone": "PII"})
    check_all_events(app)


def test_gateway_masking_end_to_end(app, gateway):
    app.handle("POST", "/v1/datasets", register_body())
    rows = [
        {"customer_id": "c1", "email": "a@example.test", "region": "eu", "credit_limit": 10,
         "email_hash": "h", "phone": ""},
        {"customer_id": "c2", "email": None, "region": None, "credit_limit": 0, "phone": 0},
        {"customer_id": "c3", "email": False, "extra": "dropped"},
    ]
    original = copy.deepcopy(rows)
    out = gateway.run("u1", READ, URN, rows)
    assert rows == original
    assert out == {"status": 200, "masked_columns": ["email", "phone"], "rows": [
        {"customer_id": "c1", "email": "***", "region": "eu", "credit_limit": 10, "email_hash": "h", "phone": "***"},
        {"customer_id": "c2", "email": None, "region": None, "credit_limit": 0, "email_hash": None, "phone": "***"},
        {"customer_id": "c3", "email": "***", "region": None, "credit_limit": None, "email_hash": None,
         "phone": None},
    ]}
    assert gateway.run("u1", READ, URN, []) == {"status": 200, "rows": [], "masked_columns": ["email", "phone"]}
    full = gateway.run("u1", READ | {PII_READ_PERMISSION}, URN, rows)
    assert full["masked_columns"] == [] and full["rows"][0]["email"] == "a@example.test"
    assert gateway.run("u1", {PII_READ_PERMISSION}, URN, rows) == {"status": 403, "error": "FORBIDDEN"}
    assert gateway.run("u1", READ, "urn:ds:missing", rows) == {"status": 502, "error": "UPSTREAM"}

    # steward override flows through to masking, and survives re-register
    put_level(app, "customer_id", {"sensitivity": "PII"})
    put_level(app, "phone", {"sensitivity": "CONFIDENTIAL"})
    assert gateway.run("u1", READ, URN, [])["masked_columns"] == ["customer_id", "email"]
    app.handle("POST", "/v1/datasets", register_body())
    out = gateway.run("u1", READ, URN, rows)
    assert out["masked_columns"] == ["customer_id", "email"]
    assert out["rows"][0]["customer_id"] == "***" and out["rows"][0]["phone"] == ""


def test_gateway_no_pii_dataset(app, gateway):
    cols = [{"name": "a", "type": "string", "tags": ["confidential"]}, {"name": "b", "type": "string", "tags": []}]
    app.handle("POST", "/v1/datasets", register_body(cols))
    assert gateway.run("u1", READ, URN, [{"a": "x", "b": "y"}]) == {
        "status": 200, "rows": [{"a": "x", "b": "y"}], "masked_columns": []}


def test_gateway_reads_2_3_0_shaped_upstream():
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": ["pii"]}]}
    gw = QueryService(MetadataClient(lambda m, p: (200, body)))
    assert gw.run("u1", READ, URN, [{"email": "x"}]) == {
        "status": 200, "rows": [{"email": "x"}], "masked_columns": []}


def test_gateway_rejects_invalid_upstream_level():
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": [], "sensitivity": "pii"}]}
    gw = QueryService(MetadataClient(lambda m, p: (200, body)))
    assert gw.run("u1", READ, URN, [{"email": "x"}]) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_usage_metering_consumes_2_4_0_events(app):
    meter = ColumnMeter()
    app.handle("POST", "/v1/datasets", register_body())
    put_level(app, "customer_id", {"sensitivity": "PII"})
    app.handle("POST", "/v1/datasets", {**register_body(), "urn": "urn:ds:other", "owner": "team-b"})
    for ev in app.sink:
        meter.on_dataset_changed(ev)
    assert meter.columns_by_owner() == {"team-crm": 6, "team-b": 6}
