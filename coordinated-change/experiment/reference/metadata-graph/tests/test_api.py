import pytest

from metadata_graph.app import App

URN = "urn:ds:crm.customers"
BODY = {
    "urn": URN, "name": "customers", "owner": "team-crm",
    "columns": [
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "email", "type": "string", "tags": ["pii"]},
    ],
}
STEWARD = {"X-Roles": "reader,steward"}


@pytest.fixture
def app():
    return App()


def test_register_creates_and_emits(app):
    status, body = app.handle("POST", "/v1/datasets", BODY)
    assert status == 201 and body["urn"] == URN
    assert [e["change"] for e in app.sink] == ["CREATED"]


def test_reregister_is_update(app):
    app.handle("POST", "/v1/datasets", BODY)
    status, _ = app.handle("POST", "/v1/datasets", BODY)
    assert status == 200
    assert [e["change"] for e in app.sink] == ["CREATED", "UPDATED"]


def test_register_rejects_invalid(app):
    status, body = app.handle("POST", "/v1/datasets", {"urn": URN})
    assert status == 400 and body["error"]["code"] == "INVALID_REQUEST"


def test_get_columns(app):
    app.handle("POST", "/v1/datasets", BODY)
    status, body = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert status == 200
    assert [c["name"] for c in body["columns"]] == ["customer_id", "email"]


def test_get_columns_unknown(app):
    status, body = app.handle("GET", "/v1/datasets/urn:ds:nope/columns")
    assert status == 404 and body["error"]["code"] == "NOT_FOUND"


def test_set_owner_requires_steward(app):
    app.handle("POST", "/v1/datasets", BODY)
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, {"X-Roles": "reader"})
    assert status == 403 and body["error"]["code"] == "FORBIDDEN"


def test_set_owner(app):
    app.handle("POST", "/v1/datasets", BODY)
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)
    assert status == 200 and body["owner"] == "team-x"
    assert app.sink[-1]["owner"] == "team-x"


def test_set_owner_validates_body(app):
    app.handle("POST", "/v1/datasets", BODY)
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": ""}, STEWARD)
    assert status == 400 and body["error"]["code"] == "INVALID_REQUEST"


def levels(app):
    return {c["name"]: c["sensitivity"] for c in app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]}


def test_suggested_sensitivity(app):
    app.handle("POST", "/v1/datasets", BODY)
    assert levels(app) == {"customer_id": "INTERNAL", "email": "PII"}
    assert [c["sensitivity"] for c in app.sink[-1]["columns"]] == ["INTERNAL", "PII"]


def test_override_sensitivity(app):
    app.handle("POST", "/v1/datasets", BODY)
    path = f"/v1/datasets/{URN}/columns/customer_id/sensitivity"
    status, body = app.handle("PUT", path, {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    assert status == 200 and body["sensitivity"] == "CONFIDENTIAL"
    assert app.sink[-1]["change"] == "UPDATED"
    app.handle("POST", "/v1/datasets", BODY)
    assert levels(app)["customer_id"] == "CONFIDENTIAL"


@pytest.mark.parametrize("path,body,headers,status,code", [
    (f"/v1/datasets/{URN}/columns/email/sensitivity", {"sensitivity": "PII"}, {}, 403, "FORBIDDEN"),
    ("/v1/datasets/urn:ds:nope/columns/email/sensitivity", {"sensitivity": "PII"}, STEWARD, 404, "NOT_FOUND"),
    (f"/v1/datasets/{URN}/columns/nope/sensitivity", {"sensitivity": "PII"}, STEWARD, 404, "NOT_FOUND"),
    (f"/v1/datasets/{URN}/columns/email/sensitivity", {"sensitivity": "SECRET"}, STEWARD, 400, "INVALID_REQUEST"),
])
def test_override_errors(app, path, body, headers, status, code):
    app.handle("POST", "/v1/datasets", BODY)
    got_status, got = app.handle("PUT", path, body, headers)
    assert got_status == status and got["error"]["code"] == code
