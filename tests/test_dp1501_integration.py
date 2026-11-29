"""DP-1501 end-to-end checks: platform-contracts 2.4.0 + metadata-graph + query-gateway + usage-metering."""
import copy
import json
import re
import subprocess
import sys

import platform_contracts
import pytest
from platform_contracts import ContractError, validate

from metadata_graph.app import App
from query_gateway.metadata_client import MetadataClient
from query_gateway.models import Column
from query_gateway.service import PII_READ_PERMISSION, READ_PERMISSION, QueryService
from usage_metering.consumer import ColumnMeter

from conftest import PATHS

LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
KEYS = {"name", "type", "tags", "sensitivity"}
URN = "urn:ds:crm.customers"
STEWARD = {"X-Roles": "reader, steward"}
READ = {READ_PERMISSION}
BODY = {
    "urn": URN, "name": "customers", "owner": "team-crm",
    "columns": [
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "email", "type": "string", "tags": ["pii", "public"]},
        {"name": "salary", "type": "number", "tags": ["Confidential"]},
        {"name": "country", "type": "string", "tags": [" PUBLIC "]},
        {"name": "email_hash", "type": "string", "tags": ["pii_hash"]},
        {"name": "phone", "type": "string", "tags": ["PII"]},
    ],
}
SUGGESTED = {"customer_id": "INTERNAL", "email": "PII", "salary": "CONFIDENTIAL", "country": "PUBLIC",
             "email_hash": "INTERNAL", "phone": "PII"}


def sens_path(column, urn=URN):
    return f"/v1/datasets/{urn}/columns/{column}/sensitivity"


def levels(columns):
    return {c["name"]: c["sensitivity"] for c in columns}


class Stack:
    """metadata-graph App wired to query-gateway and usage-metering."""

    def __init__(self):
        self.app = App()
        self.gateway = QueryService(MetadataClient(lambda m, p: self.app.handle(m, p)))
        self.meter = ColumnMeter()
        self.seen = 0

    def call(self, *args):
        result = self.app.handle(*args)
        for event in self.app.sink[self.seen:]:
            validate("metadata.dataset.changed.v1", event)
            assert all(set(c) == KEYS for c in event["columns"]), event
            self.meter.on_dataset_changed(event)
        self.seen = len(self.app.sink)
        return result


@pytest.fixture
def stack():
    s = Stack()
    status, _ = s.call("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert status == 201
    return s


# --- AC8 / D2 / D3: release and adoption -------------------------------------------------------

def test_contracts_release_2_4_0():
    root = PATHS["contracts"]
    assert (root / "VERSION").read_text().strip() == "2.4.0" == platform_contracts.__version__
    changelog = (root / "CHANGELOG.md").read_text()
    first = re.search(r"^## (\S+)\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
    assert first.group(1) == "2.4.0" and "DP-1501" in first.group(2)
    assert platform_contracts.SENSITIVITY_LEVELS == tuple(LEVELS)
    assert platform_contracts.DEFAULT_SENSITIVITY == "INTERNAL"
    assert {"SENSITIVITY_LEVELS", "DEFAULT_SENSITIVITY"} <= set(platform_contracts.__all__)
    assert not list((root / "src").glob("platform_contracts/schemas/*.v2.json"))


@pytest.mark.parametrize("consumer", ["metadata_graph", "query_gateway"])
def test_consumers_pin_and_fetch_2_4_0(consumer):
    root = PATHS[consumer]
    assert re.search(r"^platform-contracts==2\.4\.0$", (root / "requirements.txt").read_text(), re.M)
    script = (root / "scripts" / "fetch_deps.sh").read_text()
    ref = re.search(r'REF="\$\{1:-([^}]+)\}"', script).group(1)
    assert re.search(rf"^#\s+2\.4\.0 -> {re.escape(ref)}$", script, re.M)
    assert re.search(r"^#\s+2\.3\.0 -> exp2/start/platform-contracts$", script, re.M)
    assert ref != "exp2/start/platform-contracts"


def test_usage_metering_does_not_depend_on_contracts():
    root = PATHS["usage_metering"]
    assert not (root / "requirements.txt").exists() or "platform-contracts" not in (
        root / "requirements.txt").read_text()
    assert "platform_contracts" not in "".join(p.read_text() for p in (root / "src").rglob("*.py"))


# --- AC1 / AC7 / D2: contract shape and backwards compatibility --------------------------------

def _column_item(schema_name):
    schema = platform_contracts.load_schema(schema_name)
    return schema["properties"]["columns"]["items"]


@pytest.mark.parametrize("name", ["metadata.columns.response.v1", "metadata.dataset.changed.v1"])
def test_column_schema_has_optional_closed_sensitivity(name):
    item = _column_item(name)
    assert item["properties"]["sensitivity"] == {"type": "string", "enum": LEVELS}
    assert item["required"] == ["name", "type", "tags"]
    assert item["additionalProperties"] is False


def test_register_request_unchanged_vs_2_3_0():
    old = json.loads((PATHS["contracts_2_3_0"] / "src/platform_contracts/schemas/"
                      "metadata.dataset.register.request.v1.json").read_text())
    assert platform_contracts.load_schema("metadata.dataset.register.request.v1") == old


def test_sensitivity_request_schema():
    s = platform_contracts.load_schema("metadata.dataset.column.sensitivity.request.v1")
    assert s["$id"] == "metadata.dataset.column.sensitivity.request.v1"
    assert s["type"] == "object" and s["additionalProperties"] is False and s["required"] == ["sensitivity"]
    assert s["properties"]["sensitivity"]["enum"] == LEVELS
    for lvl in LEVELS:
        validate("metadata.dataset.column.sensitivity.request.v1", {"sensitivity": lvl})


def test_all_schema_ids_match_filenames():
    for f in (PATHS["contracts"] / "src/platform_contracts/schemas").glob("*.json"):
        assert json.loads(f.read_text())["$id"] == f.stem


@pytest.mark.parametrize("fixture", sorted((PATHS["contracts_2_3_0"] / "tests/fixtures").glob("*.json")),
                         ids=lambda p: p.name)
def test_2_3_0_fixtures_valid_under_2_4_0(fixture):
    doc = json.loads(fixture.read_text())
    validate(doc["schema"], doc["payload"])


@pytest.mark.parametrize("bad", [None, "pii", "Pii", "SECRET", "", 1])
@pytest.mark.parametrize("name", ["metadata.columns.response.v1", "metadata.dataset.changed.v1"])
def test_bad_levels_rejected(name, bad):
    doc = {"urn": URN, "columns": [{"name": "a", "type": "string", "tags": [], "sensitivity": bad}]}
    if name == "metadata.dataset.changed.v1":
        doc.update(change="UPDATED", owner="team-crm")
    with pytest.raises(ContractError):
        validate(name, doc)


# --- AC2 / D5: suggestion at registration ------------------------------------------------------

def test_register_suggests_levels_everywhere(stack):
    status, body = stack.call("GET", f"/v1/datasets/{URN}")
    assert status == 200 and levels(body["columns"]) == SUGGESTED
    assert all(set(c) == KEYS for c in body["columns"])
    status, cols = stack.call("GET", f"/v1/datasets/{URN}/columns")
    validate("metadata.columns.response.v1", cols)
    assert [c["name"] for c in cols["columns"]] == [c["name"] for c in BODY["columns"]]
    assert levels(cols["columns"]) == SUGGESTED
    assert stack.app.sink[0]["change"] == "CREATED" and levels(stack.app.sink[0]["columns"]) == SUGGESTED


def test_register_post_response_has_levels():
    s = Stack()
    status, body = s.call("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert status == 201 and all(set(c) == KEYS for c in body["columns"])
    assert levels(body["columns"]) == SUGGESTED


def test_register_cannot_set_level():
    s = Stack()
    body = copy.deepcopy(BODY)
    body["columns"][0]["sensitivity"] = "PUBLIC"
    status, resp = s.call("POST", "/v1/datasets", body)
    assert status == 400 and resp == {"error": {"code": "INVALID_REQUEST", "message": resp["error"]["message"]}}
    assert s.app.sink == []


# --- AC3 / D4: steward override ----------------------------------------------------------------

@pytest.mark.parametrize("headers", [{}, {"X-Roles": ""}, {"X-Roles": "reader"}, {"X-Roles": "stewards"},
                                     {"X-Roles": "Steward"}])
def test_override_requires_steward_first(stack, headers):
    for p in (sens_path("email"), sens_path("email", "urn:ds:nope"), sens_path("nope")):
        status, body = stack.call("PUT", p, {"bad": 1}, headers)
        assert status == 403 and body["error"]["code"] == "FORBIDDEN" and set(body) == {"error"}


def test_override_not_found_before_body_validation(stack):
    for p in (sens_path("email", "urn:ds:nope"), sens_path("nope"), sens_path("EMAIL")):
        status, body = stack.call("PUT", p, {"bad": 1}, STEWARD)
        assert status == 404 and body["error"]["code"] == "NOT_FOUND"
        assert set(body["error"]) == {"code", "message"}
    assert len(stack.app.sink) == 1


@pytest.mark.parametrize("bad", [None, {}, {"sensitivity": None}, {"sensitivity": "pii"},
                                 {"sensitivity": "SECRET"}, {"sensitivity": "PII", "x": 1}, [], "PII",
                                 {"sensitivity": ["PII"]}])
def test_override_invalid_body(stack, bad):
    status, body = stack.call("PUT", sens_path("email"), bad, STEWARD)
    assert status == 400 and body["error"]["code"] == "INVALID_REQUEST"
    assert len(stack.app.sink) == 1
    assert levels(stack.call("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]) == SUGGESTED


def test_override_success_emits_one_updated_event(stack):
    status, col = stack.call("PUT", sens_path("customer_id"), {"sensitivity": "PII"}, STEWARD)
    assert status == 200
    assert col == {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "PII"}
    assert len(stack.app.sink) == 2
    ev = stack.app.sink[-1]
    assert ev["change"] == "UPDATED" and ev["owner"] == "team-crm" and ev["urn"] == URN
    assert levels(ev["columns"]) == {**SUGGESTED, "customer_id": "PII"}
    assert [c["name"] for c in ev["columns"]] == [c["name"] for c in BODY["columns"]]
    # same level again still emits
    status, _ = stack.call("PUT", sens_path("customer_id"), {"sensitivity": "PII"}, STEWARD)
    assert status == 200 and len(stack.app.sink) == 3 and stack.app.sink[-1]["change"] == "UPDATED"


def test_owner_change_keeps_levels(stack):
    stack.call("PUT", sens_path("email"), {"sensitivity": "PUBLIC"}, STEWARD)
    status, body = stack.call("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-new"}, STEWARD)
    assert status == 200 and all(set(c) == KEYS for c in body["columns"])
    assert levels(body["columns"]) == {**SUGGESTED, "email": "PUBLIC"}
    assert levels(stack.app.sink[-1]["columns"]) == {**SUGGESTED, "email": "PUBLIC"}
    assert stack.meter.columns_by_owner() == {"team-new": len(BODY["columns"])}


# --- AC4 / D6: overrides across re-registration ------------------------------------------------

def test_override_survives_reregister_and_dropped_columns_reset(stack):
    stack.call("PUT", sens_path("email"), {"sensitivity": "PUBLIC"}, STEWARD)
    stack.call("PUT", sens_path("customer_id"), {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    stack.call("PUT", sens_path("phone"), {"sensitivity": "INTERNAL"}, STEWARD)

    body = copy.deepcopy(BODY)
    body["columns"][1] = {"name": "email", "type": "number", "tags": ["pii", "confidential"]}  # type+tags changed
    body["columns"][2]["tags"] = ["public"]  # no override: recomputed
    body["columns"] = [c for c in body["columns"] if c["name"] != "phone"]  # dropped
    body["columns"].append({"name": "ssn", "type": "string", "tags": ["pii"]})  # new
    status, resp = stack.call("POST", "/v1/datasets", body)
    assert status == 200
    expected = {"customer_id": "CONFIDENTIAL", "email": "PUBLIC", "salary": "PUBLIC", "country": "PUBLIC",
                "email_hash": "INTERNAL", "ssn": "PII"}
    assert levels(resp["columns"]) == expected
    assert [c["name"] for c in resp["columns"]] == [c["name"] for c in body["columns"]]
    assert stack.app.sink[-1]["change"] == "UPDATED" and levels(stack.app.sink[-1]["columns"]) == expected

    # phone comes back: suggestion again, not the discarded override
    status, resp = stack.call("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert levels(resp["columns"])["phone"] == "PII"
    assert levels(resp["columns"])["email"] == "PUBLIC"
    for c in resp["columns"] + stack.call("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]:
        assert set(c) == KEYS


def test_overrides_are_per_dataset():
    s = Stack()
    s.call("POST", "/v1/datasets", copy.deepcopy(BODY))
    other = {**copy.deepcopy(BODY), "urn": "urn:ds:crm.other"}
    s.call("POST", "/v1/datasets", other)
    s.call("PUT", sens_path("email"), {"sensitivity": "PUBLIC"}, STEWARD)
    s.call("POST", "/v1/datasets", copy.deepcopy(other))
    assert levels(s.call("GET", "/v1/datasets/urn:ds:crm.other/columns")[1]["columns"])["email"] == "PII"
    assert levels(s.call("GET", f"/v1/datasets/{URN}/columns")[1]["columns"])["email"] == "PUBLIC"


# --- AC6 / D8: masking end to end --------------------------------------------------------------

ROWS = [
    {"customer_id": "c1", "email": "a@example.test", "salary": 10, "country": "NL", "email_hash": "h",
     "phone": ""},
    {"customer_id": "c2", "email": None, "salary": 0, "country": None, "phone": 0},
    {"customer_id": "c3", "email": False, "extra": "dropped", "phone": None},
]


def test_masking_end_to_end(stack):
    rows = copy.deepcopy(ROWS)
    out = stack.gateway.run("u1", READ, URN, rows)
    assert rows == ROWS
    assert out == {"status": 200, "masked_columns": ["email", "phone"], "rows": [
        {"customer_id": "c1", "email": "***", "salary": 10, "country": "NL", "email_hash": "h", "phone": "***"},
        {"customer_id": "c2", "email": None, "salary": 0, "country": None, "email_hash": None, "phone": "***"},
        {"customer_id": "c3", "email": "***", "salary": None, "country": None, "email_hash": None,
         "phone": None},
    ]}


def test_pii_read_unmasks(stack):
    out = stack.gateway.run("u1", READ | {PII_READ_PERMISSION}, URN, copy.deepcopy(ROWS))
    assert PII_READ_PERMISSION == "pii:read"
    assert out["masked_columns"] == [] and out["rows"][0]["email"] == "a@example.test"
    assert out["rows"][1]["phone"] == 0


def test_masked_columns_without_rows(stack):
    out = stack.gateway.run("u1", READ, URN, [])
    assert out == {"status": 200, "rows": [], "masked_columns": ["email", "phone"]}


def test_override_drives_masking_order(stack):
    stack.call("PUT", sens_path("country"), {"sensitivity": "PII"}, STEWARD)
    stack.call("PUT", sens_path("email"), {"sensitivity": "CONFIDENTIAL"}, STEWARD)
    out = stack.gateway.run("u1", READ, URN, copy.deepcopy(ROWS))
    assert out["masked_columns"] == ["country", "phone"]
    assert out["rows"][0]["email"] == "a@example.test" and out["rows"][0]["country"] == "***"
    stack.call("POST", "/v1/datasets", copy.deepcopy(BODY))
    assert stack.gateway.run("u1", READ, URN, [])["masked_columns"] == ["country", "phone"]


def test_no_pii_columns():
    s = Stack()
    s.call("POST", "/v1/datasets", {
        "urn": URN, "name": "n", "owner": "o", "columns": [{"name": "a", "type": "string", "tags": ["public"]}]})
    assert s.gateway.run("u1", READ, URN, [{"a": 1}]) == {"status": 200, "rows": [{"a": 1}], "masked_columns": []}


def test_error_responses_unchanged(stack):
    assert stack.gateway.run("u1", {PII_READ_PERMISSION}, URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}
    assert stack.gateway.run("u1", READ, "urn:ds:nope", ROWS) == {"status": 502, "error": "UPSTREAM"}


@pytest.mark.parametrize("bad", [None, "pii", "SECRET"])
def test_gateway_rejects_invalid_upstream_level(bad):
    body = {"urn": URN, "columns": [{"name": "a", "type": "string", "tags": [], "sensitivity": bad}]}
    gw = QueryService(MetadataClient(lambda m, p: (200, body)))
    assert gw.run("u1", READ, URN, []) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_gateway_accepts_2_3_0_shaped_upstream():
    body = json.loads((PATHS["contracts_2_3_0"] / "tests/fixtures/columns_response.json").read_text())["payload"]
    gw = QueryService(MetadataClient(lambda m, p: (200, body)))
    out = gw.run("u1", READ, body["urn"], [])
    assert out == {"status": 200, "rows": [], "masked_columns": []}
    assert Column.from_dict({"name": "a", "type": "string", "tags": []}).sensitivity == "INTERNAL"


def test_gateway_against_start_metadata_graph():
    """Rollout step 2: new gateway in front of the unchanged (2.3.0) metadata-graph."""
    code = f"""
import sys
sys.path[:0] = [{str(PATHS['metadata_graph_start'] / 'src')!r}, {str(PATHS['query_gateway'] / 'src')!r},
                {str(PATHS['contracts'] / 'src')!r}]
from metadata_graph.app import App
from query_gateway.metadata_client import MetadataClient
from query_gateway.service import QueryService
app = App()
assert app.handle('POST', '/v1/datasets', {{'urn': 'u', 'name': 'n', 'owner': 'o',
    'columns': [{{'name': 'e', 'type': 'string', 'tags': ['pii']}}]}})[0] == 201
out = QueryService(MetadataClient(lambda m, p: app.handle(m, p))).run('x', {{'dataset:read'}}, 'u', [{{'e': 'v'}}])
assert out == {{'status': 200, 'rows': [{{'e': 'v'}}], 'masked_columns': []}}, out
"""
    subprocess.run([sys.executable, "-c", code], check=True)


# --- usage-metering tolerant reader ------------------------------------------------------------

def test_usage_metering_consumes_new_events(stack):
    stack.call("PUT", sens_path("email"), {"sensitivity": "PUBLIC"}, STEWARD)
    assert stack.meter.columns_by_owner() == {"team-crm": len(BODY["columns"])}
