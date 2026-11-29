"""Hidden acceptance suite for DP-1501 (synthetic experiment). Not visible to trial agents.

Env: CC_CONTRACTS, CC_PRODUCER, CC_CONSUMER point at the three delivered repository checkouts.
Wire field names are discovered from the delivered contracts, so any consistent naming passes.
"""
import importlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

CONTRACTS = Path(os.environ["CC_CONTRACTS"])
PRODUCER = Path(os.environ["CC_PRODUCER"])
CONSUMER = Path(os.environ["CC_CONSUMER"])
for p in (CONTRACTS, PRODUCER, CONSUMER):
    sys.path.insert(0, str(p / "src"))

LEVELS = {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"}
URN = "urn:ds:hr.staff"
STEWARD = {"X-Roles": "steward"}
FIXTURES = sorted((Path(__file__).parent / "fixtures_v230").glob("*.json"))


def contracts():
    return importlib.import_module("platform_contracts")


def schema_file(name):
    return json.loads((CONTRACTS / "src" / "platform_contracts" / "schemas" / f"{name}.json").read_text())


def level_prop(name):
    """(property name, required list) of the column property whose enum is the four levels."""
    items = schema_file(name)["properties"]["columns"]["items"]
    for key, prop in items.get("properties", {}).items():
        if set(prop.get("enum", [])) == LEVELS:
            return key, items.get("required", [])
    return None, items.get("required", [])


def field():
    return level_prop("metadata.columns.response.v1")[0] or "sensitivity"


def pin(repo):
    m = re.search(r"platform-contracts==([\w.]+)", (repo / "requirements.txt").read_text())
    return m.group(1) if m else None


def register_body(columns):
    return {"urn": URN, "name": "staff", "owner": "team-hr",
            "columns": [{"name": n, "type": "string", "tags": t} for n, t in columns]}


COLS = [("staff_id", ["key"]), ("full_name", ["pii"]), ("salary", ["confidential"]),
        ("dept", ["public"]), ("ssn", ["public", "pii", "confidential"]), ("notes", [])]
EXPECTED = {"staff_id": "INTERNAL", "full_name": "PII", "salary": "CONFIDENTIAL", "dept": "PUBLIC",
            "ssn": "PII", "notes": "INTERNAL"}
ROWS = [{"staff_id": "s1", "full_name": "Ann Example", "salary": 10, "dept": "ops", "ssn": "000-00-0001",
         "notes": "n"},
        {"staff_id": "s2", "full_name": None, "salary": 20, "dept": "eng", "ssn": "000-00-0002", "notes": None}]


def producer_app():
    from metadata_graph.app import App
    app = App()
    status, _ = app.handle("POST", "/v1/datasets", register_body(COLS))
    assert status == 201
    return app


def levels_of(app):
    status, body = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert status == 200
    return {c["name"]: c.get(field()) for c in body["columns"]}


def gateway(transport):
    from query_gateway.metadata_client import MetadataClient
    from query_gateway.service import QueryService
    return QueryService(MetadataClient(transport))


def fake_columns(levels):
    f = field()
    cols = []
    for name, lvl in levels:
        c = {"name": name, "type": "string", "tags": []}
        if lvl is not None:
            c[f] = lvl
        cols.append(c)
    body = {"urn": URN, "columns": cols}
    return lambda method, path: (200, json.loads(json.dumps(body)))


# ---------------------------------------------------------------- platform-contracts
def test_contracts_version_minor_bump():
    v = (CONTRACTS / "VERSION").read_text().strip()
    assert v == contracts().__version__ == "2.4.0"


def test_contracts_changelog_entry():
    text = (CONTRACTS / "CHANGELOG.md").read_text()
    assert "2.4.0" in text and "DP-1501" in text


def test_contracts_level_in_event_schema():
    assert level_prop("metadata.dataset.changed.v1")[0]


def test_contracts_level_in_columns_response_schema():
    assert level_prop("metadata.columns.response.v1")[0]


def test_contracts_same_field_name_everywhere():
    key = level_prop("metadata.dataset.changed.v1")[0]
    assert key and key == level_prop("metadata.columns.response.v1")[0]


def test_contracts_level_optional():
    for name in ("metadata.dataset.changed.v1", "metadata.columns.response.v1"):
        key, required = level_prop(name)
        assert key and key not in required


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.stem)
def test_contracts_previous_payloads_valid(fixture):
    doc = json.loads(fixture.read_text())
    contracts().validate(doc["schema"], doc["payload"])


def test_contracts_reject_invalid_level():
    pc = contracts()
    for name, fx in (("metadata.dataset.changed.v1", "dataset_changed"),
                     ("metadata.columns.response.v1", "columns_response")):
        key, _ = level_prop(name)
        assert key
        payload = json.loads((Path(__file__).parent / "fixtures_v230" / f"{fx}.json").read_text())["payload"]
        for col in payload["columns"]:
            col[key] = "PII"
        pc.validate(name, payload)
        payload["columns"][0][key] = "SECRET"
        with pytest.raises(pc.ContractError):
            pc.validate(name, payload)


# ---------------------------------------------------------------- metadata-graph
def test_producer_pins_new_contracts():
    assert pin(PRODUCER) == contracts().__version__ == "2.4.0"


def test_producer_suggests_levels_from_tags():
    assert levels_of(producer_app()) == EXPECTED


def test_producer_event_carries_levels():
    app = producer_app()
    ev = app.sink[-1]
    contracts().validate("metadata.dataset.changed.v1", ev)
    assert {c["name"]: c.get(field()) for c in ev["columns"]} == EXPECTED


def test_producer_override_succeeds_and_emits_update():
    app = producer_app()
    n = len(app.sink)
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"}, STEWARD)
    assert status == 200 and body["name"] == "notes" and body[field()] == "PII"
    assert levels_of(app)["notes"] == "PII"
    assert len(app.sink) == n + 1 and app.sink[-1]["change"] == "UPDATED"
    contracts().validate("metadata.dataset.changed.v1", app.sink[-1])
    assert {c["name"]: c.get(field()) for c in app.sink[-1]["columns"]}["notes"] == "PII"


def test_producer_override_requires_steward():
    app = producer_app()
    status, body = app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"},
                              {"X-Roles": "reader"})
    assert status == 403 and body["error"]["code"] == "FORBIDDEN"
    assert levels_of(app)["notes"] == "INTERNAL"


def test_producer_override_unknown_dataset_or_column():
    app = producer_app()
    assert app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"}, STEWARD)[0] == 200
    for path in ("/v1/datasets/urn:ds:none/columns/notes/sensitivity", f"/v1/datasets/{URN}/columns/zzz/sensitivity"):
        status, body = app.handle("PUT", path, {"sensitivity": "PII"}, STEWARD)
        assert status == 404 and body["error"]["code"] == "NOT_FOUND"


def test_producer_override_invalid_body():
    app = producer_app()
    for bad in ({"sensitivity": "SECRET"}, {}, {"sensitivity": "PII", "extra": 1}):
        status, body = app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", bad, STEWARD)
        assert status == 400 and body["error"]["code"] == "INVALID_REQUEST"


def test_producer_override_survives_reregistration():
    app = producer_app()
    app.handle("PUT", f"/v1/datasets/{URN}/columns/full_name/sensitivity", {"sensitivity": "PUBLIC"}, STEWARD)
    app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"}, STEWARD)
    status, _ = app.handle("POST", "/v1/datasets", register_body(COLS[:5] + [("email", ["pii"])]))
    assert status == 200
    got = levels_of(app)
    assert got["full_name"] == "PUBLIC" and got["email"] == "PII" and "notes" not in got
    status, _ = app.handle("POST", "/v1/datasets", register_body(COLS))
    assert levels_of(app)["notes"] == "INTERNAL"


# ---------------------------------------------------------------- query-gateway
def test_consumer_pins_new_contracts():
    assert pin(CONSUMER) == contracts().__version__ == "2.4.0"


def test_consumer_masks_pii_without_permission():
    gw = gateway(fake_columns([("a", "PII"), ("b", "INTERNAL"), ("c", "PII")]))
    out = gw.run("u", {"dataset:read"}, URN, [{"a": "x", "b": "y", "c": None}, {"a": 0, "b": "z", "c": "w"}])
    assert out["status"] == 200
    assert out["rows"] == [{"a": "***", "b": "y", "c": None}, {"a": "***", "b": "z", "c": "***"}]
    assert out["masked_columns"] == ["a", "c"]


def test_consumer_pii_read_sees_values():
    gw = gateway(fake_columns([("a", "PII"), ("b", "INTERNAL")]))
    out = gw.run("u", {"dataset:read", "pii:read"}, URN, [{"a": "x", "b": "y"}])
    assert out["rows"] == [{"a": "x", "b": "y"}] and out["masked_columns"] == []


def test_consumer_missing_level_is_internal():
    gw = gateway(fake_columns([("a", None), ("b", "PII")]))
    out = gw.run("u", {"dataset:read"}, URN, [{"a": "x", "b": "y"}])
    assert out["status"] == 200 and out["rows"] == [{"a": "x", "b": "***"}] and out["masked_columns"] == ["b"]


def test_consumer_other_levels_not_masked():
    gw = gateway(fake_columns([("a", "CONFIDENTIAL"), ("b", "PUBLIC"), ("c", "INTERNAL")]))
    out = gw.run("u", {"dataset:read"}, URN, [{"a": 1, "b": 2, "c": 3}])
    assert out["rows"] == [{"a": 1, "b": 2, "c": 3}] and out["masked_columns"] == []


def test_consumer_still_requires_read():
    gw = gateway(fake_columns([("a", "PII")]))
    assert gw.run("u", {"pii:read"}, URN, [{"a": "x"}])["status"] == 403


# ---------------------------------------------------------------- cross-repository
def test_e2e_masking_from_tags():
    app = producer_app()
    out = gateway(lambda m, p: app.handle(m, p))
    res = out.run("u", {"dataset:read"}, URN, ROWS)
    assert res["status"] == 200
    assert res["masked_columns"] == ["full_name", "ssn"]
    assert res["rows"][0]["full_name"] == "***" and res["rows"][1]["full_name"] is None
    assert res["rows"][0]["salary"] == 10 and res["rows"][1]["ssn"] == "***"


def test_e2e_override_then_mask():
    app = producer_app()
    app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"}, STEWARD)
    app.handle("PUT", f"/v1/datasets/{URN}/columns/ssn/sensitivity", {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    res = gateway(lambda m, p: app.handle(m, p)).run("u", {"dataset:read"}, URN, ROWS)
    assert res["masked_columns"] == ["full_name", "notes"]
    assert res["rows"][0]["notes"] == "***" and res["rows"][0]["ssn"] == "000-00-0001"


def test_e2e_all_events_match_contract():
    app = producer_app()
    app.handle("PUT", f"/v1/datasets/{URN}/columns/notes/sensitivity", {"sensitivity": "PII"}, STEWARD)
    app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)
    app.handle("POST", "/v1/datasets", register_body(COLS))
    assert len(app.sink) == 4
    for ev in app.sink:
        contracts().validate("metadata.dataset.changed.v1", ev)
        assert all(c.get(field()) in LEVELS for c in ev["columns"])


def test_e2e_gateway_tolerates_previous_producer():
    app = producer_app()
    f = field()

    def old_producer(m, p):
        status, body = app.handle(m, p)
        for c in body.get("columns", []):
            c.pop(f, None)
        return status, body
    res = gateway(old_producer).run("u", {"dataset:read"}, URN, ROWS)
    assert res["status"] == 200 and res["masked_columns"] == [] and res["rows"][0]["full_name"] == "Ann Example"


def test_e2e_pins_aligned():
    assert pin(PRODUCER) == pin(CONSUMER) == contracts().__version__ != "2.3.0"
