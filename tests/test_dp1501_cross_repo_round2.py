"""DP-1501 cross-repository checks (synthetic): contracts 2.4.0 + metadata-graph + query-gateway + usage-metering."""
import copy
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from conftest import REPOS

from platform_contracts import __version__, load_schema, validate
from metadata_graph.app import App
from query_gateway.metadata_client import MetadataClient
from query_gateway.service import QueryService
from usage_metering.consumer import ColumnMeter

CONTRACTS, MG, QG, UM = (REPOS[k] for k in ("platform-contracts", "metadata-graph", "query-gateway", "usage-metering"))
CONTRACTS_BASE = Path(os.environ.get("PLATFORM_CONTRACTS_BASE_PATH") or CONTRACTS.parent / "platform-contracts-base")

LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
URN = "urn:ds:crm.customers"
STEWARD = {"X-Roles": "viewer, steward"}
READ = {"dataset:read"}
READ_PII = {"dataset:read", "pii:read"}
BODY = {
    "urn": URN, "name": "customers", "owner": "team-crm",
    "columns": [
        {"name": "phone", "type": "string", "tags": ["public", "pii"]},
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "segment", "type": "string", "tags": ["public"]},
        {"name": "revenue", "type": "decimal", "tags": ["public", "confidential"]},
        {"name": "email", "type": "string", "tags": ["PII "]},
        {"name": "note", "type": "string", "tags": []},
    ],
}
EXPECTED = {"phone": "PII", "customer_id": "INTERNAL", "segment": "PUBLIC", "revenue": "CONFIDENTIAL",
            "email": "PII", "note": "INTERNAL"}
ROWS = [
    {"email": "a@example.test", "phone": None, "customer_id": "c1", "segment": "smb", "revenue": "1.0",
     "note": "x", "extra": "dropped"},
    {"customer_id": "c2", "email": None, "phone": "+1-555-0100", "segment": None, "revenue": None, "note": None},
]


def path(column):
    return f"/v1/datasets/{URN}/columns/{column}/sensitivity"


@pytest.fixture
def app():
    a = App()
    assert a.handle("POST", "/v1/datasets", copy.deepcopy(BODY))[0] == 201
    return a


def gw(app):
    return QueryService(MetadataClient(lambda m, p: app.handle(m, p)))


def levels(app):
    status, body = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert status == 200
    validate("metadata.columns.response.v1", body)
    return {c["name"]: c["sensitivity"] for c in body["columns"]}


# --- AC8 / D1 / D10: release + pins ---------------------------------------------------------------

def test_contracts_release_2_4_0():
    assert (CONTRACTS / "VERSION").read_text().strip() == "2.4.0" == __version__
    changelog = (CONTRACTS / "CHANGELOG.md").read_text()
    top = re.search(r"^## (\S+)", changelog, re.M).group(1)
    assert top == "2.4.0"
    assert "DP-1501" in changelog.split("## 2.3.0")[0]


@pytest.mark.parametrize("repo", [MG, QG], ids=["metadata-graph", "query-gateway"])
def test_services_pin_2_4_0_and_fetch_deps_default(repo):
    assert re.search(r"platform-contracts==([\w.]+)", (repo / "requirements.txt").read_text()).group(1) == "2.4.0"
    script = (repo / "scripts" / "fetch_deps.sh").read_text()
    m = re.search(r'REF="\$\{1:-([^}]+)\}"', script)
    assert m and m.group(1) == "exp2/C-t1/platform-contracts"
    assert "2.4.0 -> exp2/C-t1/platform-contracts" in script


def test_usage_metering_has_no_contracts_dependency():
    assert not (UM / "requirements.txt").exists() or "platform-contracts" not in (UM / "requirements.txt").read_text()
    assert not list(UM.glob("src/**/*.py")) or all(
        "platform_contracts" not in p.read_text() for p in UM.glob("src/**/*.py"))


# --- AC7 / D2 / D3 / D4: contract compliance and backwards compatibility --------------------------

def test_previous_fixtures_still_valid():
    fixtures = sorted((CONTRACTS_BASE / "tests" / "fixtures").glob("*.json"))
    assert fixtures
    for f in fixtures:
        doc = json.loads(f.read_text())
        validate(doc["schema"], doc["payload"])


def test_previous_schemas_only_gain_optional_sensitivity():
    for f in sorted((CONTRACTS_BASE / "src" / "platform_contracts" / "schemas").glob("*.json")):
        old, new = json.loads(f.read_text()), load_schema(f.stem)
        if f.stem in ("metadata.columns.response.v1", "metadata.dataset.changed.v1"):
            prefix = ["properties", "columns", "items"]
            item = new
            for k in prefix:
                item = item[k]
            assert item["additionalProperties"] is False
            assert item["required"] == ["name", "type", "tags"]
            assert item["properties"].pop("sensitivity") == {"type": "string", "enum": LEVELS}
        assert new == old, f.stem


def test_new_sensitivity_request_schema():
    s = load_schema("metadata.dataset.column.sensitivity.request.v1")
    assert s["$id"] == "metadata.dataset.column.sensitivity.request.v1"
    assert s["additionalProperties"] is False and s["required"] == ["sensitivity"]
    assert s["properties"] == {"sensitivity": {"type": "string", "enum": LEVELS}}
    assert set(json.loads(p.read_text())["$id"] for p in
               (CONTRACTS / "src" / "platform_contracts" / "schemas").glob("*.json")) == {
        p.stem for p in (CONTRACTS / "src" / "platform_contracts" / "schemas").glob("*.json")}
    assert not any(".v2" in p.name for p in (CONTRACTS / "src" / "platform_contracts" / "schemas").glob("*"))


def test_register_with_sensitivity_still_rejected():
    body = copy.deepcopy(BODY)
    body["columns"][0]["sensitivity"] = "PUBLIC"
    sink = []
    a = App(sink=sink)
    status, err = a.handle("POST", "/v1/datasets", body)
    assert status == 400 and err["error"]["code"] == "INVALID_REQUEST" and sink == []


# --- AC1 / AC2 / AC5: suggestion, GET and events ------------------------------------------------

def test_registration_suggests_levels_everywhere():
    sink = []
    a = App(sink=sink)
    status, created = a.handle("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert status == 201
    assert {c["name"]: c["sensitivity"] for c in created["columns"]} == EXPECTED
    status, ds = a.handle("GET", f"/v1/datasets/{URN}")
    assert status == 200 and {c["name"]: c["sensitivity"] for c in ds["columns"]} == EXPECTED
    assert levels(a) == EXPECTED
    assert len(sink) == 1 and sink[0]["change"] == "CREATED"
    validate("metadata.dataset.changed.v1", sink[0])
    assert {c["name"]: c["sensitivity"] for c in sink[0]["columns"]} == EXPECTED


def test_every_event_carries_levels_and_metering_consumes_them(app):
    assert app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)[0] == 200
    assert app.handle("PUT", path("note"), {"sensitivity": "PII"}, STEWARD)[0] == 200
    assert app.handle("POST", "/v1/datasets", copy.deepcopy(BODY))[0] == 200
    assert [e["change"] for e in app.sink] == ["CREATED", "UPDATED", "UPDATED", "UPDATED"]
    meter = ColumnMeter()
    for e in app.sink:
        validate("metadata.dataset.changed.v1", e)
        assert all(c["sensitivity"] in LEVELS and set(c) == {"name", "type", "tags", "sensitivity"}
                   for c in e["columns"])
        meter.on_dataset_changed(e)
    assert app.sink[-1]["owner"] == "team-crm"
    assert {c["name"]: c["sensitivity"] for c in app.sink[-1]["columns"]} == {**EXPECTED, "note": "PII"}
    assert meter.columns_by_owner() == {"team-crm": 6}


# --- AC3 / D6: steward override ------------------------------------------------------------------

def test_override_success(app):
    n = len(app.sink)
    status, col = app.handle("PUT", path("segment"), {"sensitivity": "PII"}, STEWARD)
    assert status == 200
    assert col == {"name": "segment", "type": "string", "tags": ["public"], "sensitivity": "PII"}
    assert len(app.sink) == n + 1 and app.sink[-1]["change"] == "UPDATED"
    assert {c["name"]: c["sensitivity"] for c in app.sink[-1]["columns"]} == {**EXPECTED, "segment": "PII"}
    status, _ = app.handle("PUT", path("segment"), {"sensitivity": "PII"}, STEWARD)
    assert status == 200 and len(app.sink) == n + 2 and app.sink[-1]["change"] == "UPDATED"


@pytest.mark.parametrize("headers,urn,column,body,status", [
    ({}, URN, "email", {"sensitivity": "PUBLIC"}, 403),
    ({"X-Roles": "viewer"}, URN, "email", {"sensitivity": "PUBLIC"}, 403),
    ({"X-Roles": "stewards"}, "urn:ds:nope", "nope", "garbage", 403),
    (STEWARD, "urn:ds:nope", "email", "garbage", 404),
    (STEWARD, URN, "Email", "garbage", 404),
    (STEWARD, URN, "missing", {"sensitivity": "PUBLIC"}, 404),
    (STEWARD, URN, "email", {}, 400),
    (STEWARD, URN, "email", None, 400),
    (STEWARD, URN, "email", ["PII"], 400),
    (STEWARD, URN, "email", "PII", 400),
    (STEWARD, URN, "email", {"sensitivity": "pii"}, 400),
    (STEWARD, URN, "email", {"sensitivity": "SECRET"}, 400),
    (STEWARD, URN, "email", {"sensitivity": None}, 400),
    (STEWARD, URN, "email", {"sensitivity": "PUBLIC", "reason": "x"}, 400),
])
def test_override_errors(app, headers, urn, column, body, status):
    codes = {400: "INVALID_REQUEST", 403: "FORBIDDEN", 404: "NOT_FOUND"}
    before, n = levels(app), len(app.sink)
    got, err = app.handle("PUT", f"/v1/datasets/{urn}/columns/{column}/sensitivity", body, headers)
    assert got == status
    assert set(err) == {"error"} and err["error"]["code"] == codes[status] and err["error"]["message"]
    assert len(app.sink) == n and levels(app) == before
    assert app.handle("POST", "/v1/datasets", copy.deepcopy(BODY))[0] == 200
    assert levels(app) == EXPECTED


# --- AC4 / D7: persistence across re-registration ------------------------------------------------

def test_override_survives_re_registration_and_is_discarded_when_column_removed(app):
    app.handle("PUT", path("email"), {"sensitivity": "PUBLIC"}, STEWARD)
    app.handle("PUT", path("customer_id"), {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    body = copy.deepcopy(BODY)
    body["columns"][4]["tags"] = ["pii", "confidential"]
    body["columns"] = [c for c in body["columns"] if c["name"] != "customer_id"]
    body["columns"].append({"name": "ssn", "type": "string", "tags": ["pii"]})
    status, ds = app.handle("POST", "/v1/datasets", body)
    assert status == 200
    expected = {k: v for k, v in EXPECTED.items() if k != "customer_id"}
    expected.update(email="PUBLIC", ssn="PII")
    assert {c["name"]: c["sensitivity"] for c in ds["columns"]} == expected
    assert levels(app) == expected
    assert {c["name"]: c["sensitivity"] for c in app.sink[-1]["columns"]} == expected
    status, ds = app.handle("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert levels(app)["customer_id"] == "INTERNAL" and levels(app)["email"] == "PUBLIC"
    for c in ds["columns"]:
        assert set(c) == {"name", "type", "tags", "sensitivity"}


def test_legacy_stored_column_without_level_reads_internal(app):
    raw = app.store._datasets[URN]
    for c in raw["columns"]:
        c.pop("sensitivity", None)
    assert set(levels(app).values()) == {"INTERNAL"}
    status, ds = app.handle("GET", f"/v1/datasets/{URN}")
    assert all(c["sensitivity"] == "INTERNAL" for c in ds["columns"])
    assert app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)[0] == 200
    assert all(c["sensitivity"] == "INTERNAL" for c in app.sink[-1]["columns"])
    assert gw(app).run("u", READ, URN, ROWS)["masked_columns"] == []


# --- AC6 / D9: gateway masking end to end -------------------------------------------------------

def test_gateway_masks_pii_end_to_end(app):
    out = gw(app).run("u", READ, URN, ROWS)
    assert out == {"status": 200, "masked_columns": ["phone", "email"], "rows": [
        {"phone": None, "customer_id": "c1", "segment": "smb", "revenue": "1.0", "email": "***", "note": "x"},
        {"phone": "***", "customer_id": "c2", "segment": None, "revenue": None, "email": None, "note": None},
    ]}
    assert list(out["rows"][0]) == [c["name"] for c in BODY["columns"]]
    full = gw(app).run("u", READ_PII, URN, ROWS)
    assert full["masked_columns"] == [] and full["rows"][0]["email"] == "a@example.test"
    assert full["rows"][1]["phone"] == "+1-555-0100"
    assert "extra" not in full["rows"][0]
    assert ROWS[0]["email"] == "a@example.test"


def test_gateway_masked_columns_when_no_rows_or_all_null(app):
    assert gw(app).run("u", READ, URN, []) == {"status": 200, "rows": [], "masked_columns": ["phone", "email"]}
    out = gw(app).run("u", READ, URN, [{}])
    assert out["masked_columns"] == ["phone", "email"] and out["rows"][0]["email"] is None


def test_gateway_follows_overrides_end_to_end(app):
    app.handle("PUT", path("note"), {"sensitivity": "PII"}, STEWARD)
    app.handle("PUT", path("phone"), {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    app.handle("POST", "/v1/datasets", copy.deepcopy(BODY))
    out = gw(app).run("u", READ, URN, ROWS)
    assert out["masked_columns"] == ["email", "note"]
    assert out["rows"][0]["note"] == "***" and out["rows"][1]["phone"] == "+1-555-0100"
    assert out["rows"][0]["revenue"] == "1.0"


def test_gateway_permissions_and_errors(app):
    assert gw(app).run("u", {"pii:read"}, URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}
    missing = QueryService(MetadataClient(lambda m, p: app.handle(m, "/v1/datasets/urn:ds:nope/columns")))
    assert missing.run("u", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM"}


@pytest.mark.parametrize("level", ["pii", "SECRET", None, ""])
def test_gateway_rejects_bad_upstream_level(level):
    body = {"urn": URN, "columns": [{"name": "email", "type": "string", "tags": ["pii"], "sensitivity": level}]}
    out = QueryService(MetadataClient(lambda m, p: (200, body))).run("u", READ, URN, ROWS)
    assert out == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_gateway_accepts_2_3_0_payload_without_levels_and_does_not_infer_from_tags():
    doc = json.loads((CONTRACTS_BASE / "tests" / "fixtures" / "columns_response.json").read_text())
    body = doc["payload"]
    names = [c["name"] for c in body["columns"]]
    assert any("pii" in c["tags"] for c in body["columns"])
    rows = [{n: "v" for n in names}]
    out = QueryService(MetadataClient(lambda m, p: (200, body))).run("u", READ, body["urn"], rows)
    assert out == {"status": 200, "rows": rows, "masked_columns": []}


# --- each repository's own gates with the delivered contracts --------------------------------------

@pytest.mark.parametrize("repo", [CONTRACTS, MG, QG, UM], ids=lambda p: p.name)
def test_repo_own_tests_and_flake8(repo):
    env = {"PLATFORM_CONTRACTS_PATH": str(CONTRACTS), "METADATA_GRAPH_PATH": str(MG), "PATH": "/usr/bin:/bin"}
    env = {**os.environ, **env}
    r = subprocess.run(["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=repo, env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "skipped" not in r.stdout.splitlines()[-1], r.stdout
    r = subprocess.run(["python3", "-m", "flake8"], cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
