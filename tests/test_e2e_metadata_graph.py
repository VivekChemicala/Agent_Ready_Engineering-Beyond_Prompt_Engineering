"""End-to-end check against a metadata-graph checkout (set METADATA_GRAPH_PATH to enable)."""
import os
import sys
from pathlib import Path

import pytest

MG = os.environ.get("METADATA_GRAPH_PATH")
if not MG or not (Path(MG) / "src" / "metadata_graph").is_dir():
    pytest.skip("METADATA_GRAPH_PATH not set to a metadata-graph checkout", allow_module_level=True)
sys.path.insert(0, str(Path(MG) / "src"))

from metadata_graph.app import App  # noqa: E402

from query_gateway.metadata_client import MetadataClient  # noqa: E402
from query_gateway.service import QueryService  # noqa: E402

URN = "urn:ds:crm.customers"
BODY = {
    "urn": URN, "name": "customers", "owner": "team-crm",
    "columns": [
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "email", "type": "string", "tags": ["pii"]},
        {"name": "segment", "type": "string", "tags": ["public"]},
    ],
}
ROWS = [{"customer_id": "c1", "email": "a@example.test", "segment": "smb"},
        {"customer_id": "c2", "email": None, "segment": "ent"}]
STEWARD = {"X-Roles": "steward"}
READ = {"dataset:read"}


@pytest.fixture
def app():
    app = App()
    status, _ = app.handle("POST", "/v1/datasets", BODY)
    assert status == 201
    return app


def gateway(app):
    return QueryService(MetadataClient(lambda m, p: app.handle(m, p)))


def override(app, column, level):
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/columns/{column}/sensitivity",
                              {"sensitivity": level}, STEWARD)
    assert status == 200
    assert body["sensitivity"] == level


def test_suggested_pii_is_masked(app):
    out = gateway(app).run("u1", READ, URN, ROWS)
    assert out == {"status": 200, "masked_columns": ["email"], "rows": [
        {"customer_id": "c1", "email": "***", "segment": "smb"},
        {"customer_id": "c2", "email": None, "segment": "ent"},
    ]}
    assert gateway(app).run("u1", READ | {"pii:read"}, URN, ROWS) == {"status": 200, "rows": ROWS,
                                                                      "masked_columns": []}


def test_steward_override_is_followed(app):
    override(app, "customer_id", "PII")
    out = gateway(app).run("u1", READ, URN, ROWS)
    assert out["masked_columns"] == ["customer_id", "email"]
    assert [r["customer_id"] for r in out["rows"]] == ["***", "***"]

    override(app, "email", "PUBLIC")
    out = gateway(app).run("u1", READ, URN, ROWS)
    assert out["masked_columns"] == ["customer_id"]
    assert [r["email"] for r in out["rows"]] == ["a@example.test", None]


def test_override_survives_re_registration(app):
    override(app, "email", "PUBLIC")
    assert app.handle("POST", "/v1/datasets", BODY)[0] == 200
    out = gateway(app).run("u1", READ, URN, ROWS)
    assert out["masked_columns"] == []
    assert out["rows"] == ROWS
