"""metadata-graph App -> query-gateway MetadataClient/QueryService -> usage-metering consumer."""
import copy

import pytest
from metadata_graph.app import App
from platform_contracts import validate
from query_gateway.metadata_client import MetadataClient
from query_gateway.models import Column
from query_gateway.service import QueryService
from usage_metering.consumer import ColumnMeter

URN = "urn:ds:crm.customers"
STEWARD = {"X-Roles": "viewer, steward"}
COLUMN_KEYS = {"name", "type", "tags", "sensitivity"}
REGISTER = {"urn": URN, "name": "customers", "owner": "team-crm", "columns": [
    {"name": "customer_id", "type": "string", "tags": ["key"]},
    {"name": "email", "type": "string", "tags": [" PII "]},
    {"name": "segment", "type": "string", "tags": ["public", "confidential"]},
    {"name": "country", "type": "string", "tags": ["Public"]},
    {"name": "phone", "type": "string", "tags": ["confidential", "pii", "public"]},
    {"name": "signup_date", "type": "date", "tags": []},
]}
SUGGESTED = {"customer_id": "INTERNAL", "email": "PII", "segment": "CONFIDENTIAL",
             "country": "PUBLIC", "phone": "PII", "signup_date": "INTERNAL"}
ROWS = [
    {"customer_id": "c1", "email": "a@example.test", "segment": "gold", "country": "NL",
     "phone": "555", "signup_date": "2026-01-01"},
    {"customer_id": "c2", "email": None, "segment": None, "country": None, "phone": "", "signup_date": None},
    {"customer_id": "c3", "phone": 0, "email": False},
]


def put_level(app, column, level, headers=STEWARD, urn=URN):
    return app.handle("PUT", f"/v1/datasets/{urn}/columns/{column}/sensitivity", {"sensitivity": level}, headers)


def gateway(app):
    return QueryService(MetadataClient(lambda method, path: app.handle(method, path)))


def levels(columns):
    return {c["name"]: c["sensitivity"] for c in columns}


def assert_closed(columns):
    for c in columns:
        assert set(c) == COLUMN_KEYS


@pytest.fixture
def app():
    a = App()
    status, _ = a.handle("POST", "/v1/datasets", copy.deepcopy(REGISTER))
    assert status == 201
    return a


def test_register_suggests_and_every_output_carries_levels(app):
    status, body = app.handle("POST", "/v1/datasets", copy.deepcopy(REGISTER))
    assert status == 200
    assert levels(body["columns"]) == SUGGESTED
    assert [c["tags"] for c in body["columns"]] == [c["tags"] for c in REGISTER["columns"]]
    assert_closed(body["columns"])
    _, ds = app.handle("GET", f"/v1/datasets/{URN}")
    assert levels(ds["columns"]) == SUGGESTED
    assert_closed(ds["columns"])
    _, cols = app.handle("GET", f"/v1/datasets/{URN}/columns")
    validate("metadata.columns.response.v1", cols)
    assert [c["name"] for c in cols["columns"]] == [c["name"] for c in REGISTER["columns"]]
    assert levels(cols["columns"]) == SUGGESTED
    assert [e["change"] for e in app.sink] == ["CREATED", "UPDATED"]
    for e in app.sink:
        validate("metadata.dataset.changed.v1", e)
        assert levels(e["columns"]) == SUGGESTED
        assert_closed(e["columns"])


def test_register_rejects_sensitivity_field(app):
    body = copy.deepcopy(REGISTER)
    body["urn"] = "urn:ds:other"
    body["columns"][0]["sensitivity"] = "PII"
    status, err = app.handle("POST", "/v1/datasets", body)
    assert status == 400 and err["error"]["code"] == "INVALID_REQUEST"
    assert len(app.sink) == 1


@pytest.mark.parametrize("headers,urn,column,body,status,code", [
    ({}, URN, "email", {"sensitivity": "PUBLIC"}, 403, "FORBIDDEN"),
    ({"X-Roles": "viewer"}, "urn:ds:missing", "nope", None, 403, "FORBIDDEN"),
    ({"X-Roles": "stewards"}, URN, "email", {"sensitivity": "PUBLIC"}, 403, "FORBIDDEN"),
    (STEWARD, "urn:ds:missing", "email", None, 404, "NOT_FOUND"),
    (STEWARD, URN, "Email", None, 404, "NOT_FOUND"),
    (STEWARD, URN, "nope", {"sensitivity": "bad"}, 404, "NOT_FOUND"),
    (STEWARD, URN, "email", None, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "public"}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "SECRET"}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "PUBLIC", "reason": "x"}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", ["PUBLIC"], 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", "PUBLIC", 400, "INVALID_REQUEST"),
])
def test_put_sensitivity_errors(app, headers, urn, column, body, status, code):
    got_status, err = app.handle("PUT", f"/v1/datasets/{urn}/columns/{column}/sensitivity", body, headers)
    assert got_status == status
    assert set(err) == {"error"} and err["error"]["code"] == code and isinstance(err["error"]["message"], str)
    assert len(app.sink) == 1
    _, cols = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert levels(cols["columns"]) == SUGGESTED


def test_put_sensitivity_success_and_event(app):
    status, col = put_level(app, "customer_id", "PII")
    assert status == 200
    assert col == {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "PII"}
    assert len(app.sink) == 2
    ev = app.sink[-1]
    validate("metadata.dataset.changed.v1", ev)
    assert ev["change"] == "UPDATED" and ev["urn"] == URN and ev["owner"] == "team-crm"
    assert levels(ev["columns"]) == {**SUGGESTED, "customer_id": "PII"}
    assert_closed(ev["columns"])
    status, _ = put_level(app, "customer_id", "PII")
    assert status == 200 and len(app.sink) == 3 and app.sink[-1]["change"] == "UPDATED"


def test_override_lifecycle_across_reregistration(app):
    assert put_level(app, "email", "PUBLIC")[0] == 200
    assert put_level(app, "segment", "CONFIDENTIAL")[0] == 200
    body = copy.deepcopy(REGISTER)
    body["columns"] = [
        {"name": "email", "type": "string", "tags": ["pii", "confidential"]},
        {"name": "segment", "type": "string", "tags": ["public"]},
        {"name": "country", "type": "string", "tags": ["pii"]},
        {"name": "added", "type": "string", "tags": ["confidential"]},
    ]
    status, ds = app.handle("POST", "/v1/datasets", body)
    assert status == 200
    expected = {"email": "PUBLIC", "segment": "CONFIDENTIAL", "country": "PII", "added": "CONFIDENTIAL"}
    assert levels(ds["columns"]) == expected
    assert app.sink[-1]["change"] == "UPDATED" and levels(app.sink[-1]["columns"]) == expected
    assert_closed(app.sink[-1]["columns"])
    body["columns"] = [c for c in body["columns"] if c["name"] != "email"]
    app.handle("POST", "/v1/datasets", copy.deepcopy(body))
    body["columns"].append({"name": "email", "type": "string", "tags": ["pii"]})
    _, ds = app.handle("POST", "/v1/datasets", body)
    assert levels(ds["columns"])["email"] == "PII"
    assert levels(ds["columns"])["segment"] == "CONFIDENTIAL"


def test_owner_change_keeps_levels_and_override(app):
    put_level(app, "email", "INTERNAL")
    status, ds = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)
    assert status == 200
    assert levels(ds["columns"]) == {**SUGGESTED, "email": "INTERNAL"}
    assert_closed(ds["columns"])
    _, ds = app.handle("POST", "/v1/datasets", copy.deepcopy(REGISTER))
    assert levels(ds["columns"])["email"] == "INTERNAL"


def test_gateway_masks_pii_end_to_end(app):
    out = gateway(app).run("u1", {"dataset:read"}, URN, ROWS)
    assert out == {"status": 200, "masked_columns": ["email", "phone"], "rows": [
        {"customer_id": "c1", "email": "***", "segment": "gold", "country": "NL",
         "phone": "***", "signup_date": "2026-01-01"},
        {"customer_id": "c2", "email": None, "segment": None, "country": None, "phone": "***",
         "signup_date": None},
        {"customer_id": "c3", "email": "***", "segment": None, "country": None, "phone": "***",
         "signup_date": None},
    ]}
    assert gateway(app).run("u1", {"dataset:read"}, URN, [])["masked_columns"] == ["email", "phone"]


def test_gateway_pii_read_sees_everything(app):
    out = gateway(app).run("u1", {"dataset:read", "pii:read"}, URN, ROWS)
    assert out["masked_columns"] == [] and out["rows"][0]["email"] == "a@example.test"
    assert out["rows"][2]["phone"] == 0 and out["rows"][2]["email"] is False


def test_gateway_requires_dataset_read(app):
    assert gateway(app).run("u1", {"pii:read"}, URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}


def test_steward_override_changes_masking(app):
    put_level(app, "email", "CONFIDENTIAL")
    put_level(app, "signup_date", "PII")
    out = gateway(app).run("u1", {"dataset:read"}, URN, ROWS)
    assert out["masked_columns"] == ["phone", "signup_date"]
    assert out["rows"][0]["email"] == "a@example.test" and out["rows"][0]["signup_date"] == "***"
    assert out["rows"][1]["signup_date"] is None


def test_gateway_backwards_compatible_with_levelless_upstream():
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": ["pii"]}]}
    svc = QueryService(MetadataClient(lambda m, p: (200, body)))
    assert svc.run("u1", {"dataset:read"}, URN, [{"email": "x"}]) == {
        "status": 200, "rows": [{"email": "x"}], "masked_columns": []}
    assert Column.from_dict(body["columns"][0]).sensitivity == "INTERNAL"


def test_gateway_rejects_unknown_level():
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": [], "sensitivity": "pii"}]}
    out = QueryService(MetadataClient(lambda m, p: (200, body))).run("u1", {"dataset:read"}, URN, [])
    assert out["status"] == 502 and "masked_columns" not in out


def test_gateway_upstream_404_unchanged(app):
    out = gateway(app).run("u1", {"dataset:read"}, "urn:ds:missing", [])
    assert out["status"] == 502 and "masked_columns" not in out


def test_usage_metering_consumes_new_events(app):
    put_level(app, "email", "PUBLIC")
    meter = ColumnMeter()
    for e in app.sink:
        meter.on_dataset_changed(e)
    assert meter.columns_by_owner() == {"team-crm": 6}
