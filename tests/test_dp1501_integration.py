"""DP-1501 end to end: platform-contracts 2.4.0 + metadata-graph + query-gateway + usage-metering."""
import json
import re
import subprocess
import sys
import textwrap

import pytest

import platform_contracts
from metadata_graph.app import App
from platform_contracts import ContractError, load_schema, validate
from query_gateway.metadata_client import MetadataClient
from query_gateway.models import Column
from query_gateway.service import QueryService
from usage_metering.consumer import ColumnMeter

from conftest import REPOS

LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
URN = "urn:ds:crm.customers"
STEWARD = {"X-Roles": "viewer, steward"}
READ = {"dataset:read"}
BODY = {
    "urn": URN, "name": "customers", "owner": "team-crm",
    "columns": [
        {"name": "customer_id", "type": "string", "tags": ["key"]},
        {"name": "email", "type": "string", "tags": ["pii"]},
        {"name": "segment", "type": "string", "tags": ["public"]},
        {"name": "revenue", "type": "decimal", "tags": ["confidential", "public"]},
        {"name": "phone", "type": "string", "tags": ["public", "pii", "confidential"]},
    ],
}
SUGGESTED = {"customer_id": "INTERNAL", "email": "PII", "segment": "PUBLIC", "revenue": "CONFIDENTIAL",
             "phone": "PII"}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(REPOS[repo]), *args], check=True, capture_output=True,
                          text=True).stdout


def levels(cols):
    return {c["name"]: c["sensitivity"] for c in cols}


@pytest.fixture
def app():
    app = App()
    assert app.handle("POST", "/v1/datasets", BODY)[0] == 201
    return app


def put_level(app, column, body, headers=STEWARD, urn=URN):
    return app.handle("PUT", f"/v1/datasets/{urn}/columns/{column}/sensitivity", body, headers)


def gateway(app):
    return QueryService(MetadataClient(lambda m, p: app.handle(m, p)))


# AC8 / D1 / D10: release and pins -------------------------------------------------------------

def test_contracts_release_is_2_4_0():
    root = REPOS["platform-contracts"]
    assert (root / "VERSION").read_text().strip() == "2.4.0" == platform_contracts.__version__
    top = re.search(r"^## (.+)$", (root / "CHANGELOG.md").read_text(), re.M)
    assert top.group(1).strip() == "2.4.0"
    entry = (root / "CHANGELOG.md").read_text().split("## 2.4.0", 1)[1].split("\n## ", 1)[0]
    assert "DP-1501" in entry


@pytest.mark.parametrize("repo", ["metadata-graph", "query-gateway"])
def test_services_pin_and_fetch_2_4_0(repo):
    root = REPOS[repo]
    assert (root / "requirements.txt").read_text().split() == ["platform-contracts==2.4.0"]
    script = (root / "scripts" / "fetch_deps.sh").read_text()
    assert 'REF="${1:-exp2/C-t1/platform-contracts}"' in script
    assert "2.4.0 -> exp2/C-t1/platform-contracts" in script


def test_usage_metering_has_no_contracts_dependency():
    root = REPOS["usage-metering"]
    assert not (root / "requirements.txt").exists()
    assert "platform_contracts" not in (root / "src" / "usage_metering" / "consumer.py").read_text()


def test_contracts_release_has_no_build_artifacts():
    tracked = git("platform-contracts", "ls-files").split()
    junk = [p for p in tracked if "__pycache__" in p or p.endswith(".pyc") or p.startswith(".deps/")]
    assert junk == [], f"build artifacts committed to the release: {junk}"


# AC1 / AC7 / D2-D4: contract shape and backwards compatibility --------------------------------

def _start_schema(name):
    return json.loads(git("platform-contracts", "show", f"start:src/platform_contracts/schemas/{name}.json"))


def _column_item(schema):
    props = schema["properties"]
    if "columns" in props:
        return props["columns"]["items"]
    raise AssertionError("no columns")


@pytest.mark.parametrize("name", ["metadata.columns.response.v1", "metadata.dataset.changed.v1"])
def test_column_sensitivity_is_optional_closed_enum(name):
    new, old = load_schema(name), _start_schema(name)
    item, old_item = _column_item(new), _column_item(old)
    assert item["properties"]["sensitivity"] == {"type": "string", "enum": LEVELS}
    assert item["required"] == old_item["required"] and "sensitivity" not in item["required"]
    assert item["additionalProperties"] is False
    del item["properties"]["sensitivity"]
    assert new == old, "only the optional column field may change"


def test_register_and_owner_schemas_unchanged():
    for name in ["metadata.dataset.register.request.v1", "metadata.dataset.owner.request.v1"]:
        assert load_schema(name) == _start_schema(name)


def test_sensitivity_request_schema():
    name = "metadata.dataset.column.sensitivity.request.v1"
    schema = load_schema(name)
    assert schema["$id"] == name
    assert {k: v for k, v in schema.items() if not k.startswith("$")} == {
        "type": "object", "additionalProperties": False, "required": ["sensitivity"],
        "properties": {"sensitivity": {"type": "string", "enum": LEVELS}}}


def test_no_v2_schemas_and_no_new_python_api():
    files = sorted(p.name for p in (REPOS["platform-contracts"] / "src/platform_contracts/schemas").glob("*.json"))
    assert not [f for f in files if ".v2" in f]
    assert platform_contracts.__all__ == ["ContractError", "load_schema", "validate", "__version__"]


def test_previous_release_fixtures_stay_valid():
    names = [n for n in git("platform-contracts", "ls-tree", "--name-only", "start", "tests/fixtures/").split()]
    assert names
    for path in names:
        doc = json.loads(git("platform-contracts", "show", f"start:{path}"))
        validate(doc["schema"], doc["payload"])


# AC2 / D5 / D8: suggestion and where levels appear --------------------------------------------

def test_register_suggests_levels_everywhere(app):
    sink = app.sink
    assert levels(sink[0]["columns"]) == SUGGESTED and sink[0]["change"] == "CREATED"
    status, ds = app.handle("GET", f"/v1/datasets/{URN}")
    assert status == 200 and levels(ds["columns"]) == SUGGESTED
    status, cols = app.handle("GET", f"/v1/datasets/{URN}/columns")
    assert status == 200 and levels(cols["columns"]) == SUGGESTED
    validate("metadata.columns.response.v1", cols)
    assert [c["name"] for c in cols["columns"]] == [c["name"] for c in BODY["columns"]]


def test_register_response_carries_levels():
    status, ds = App().handle("POST", "/v1/datasets", BODY)
    assert status == 201 and levels(ds["columns"]) == SUGGESTED
    assert all(set(c) == {"name", "type", "tags", "sensitivity"} for c in ds["columns"])


@pytest.mark.parametrize("tags,level", [
    ([], "INTERNAL"), (["key"], "INTERNAL"), (["public", "key"], "PUBLIC"), (["public", "pii"], "PII"),
    (["public", "confidential"], "CONFIDENTIAL"), (["confidential", "pii"], "PII"), (["PII"], "PII"),
])
def test_suggestion_table(tags, level):
    app = App()
    body = {**BODY, "columns": [{"name": "c", "type": "string", "tags": tags}]}
    assert app.handle("POST", "/v1/datasets", body)[0] == 201
    assert app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"][0]["sensitivity"] == level


def test_register_body_with_sensitivity_is_rejected():
    app = App()
    body = {**BODY, "columns": [{**BODY["columns"][0], "sensitivity": "PII"}]}
    status, err = app.handle("POST", "/v1/datasets", body)
    assert status == 400 and err["error"]["code"] == "INVALID_REQUEST"
    assert app.sink == [] and app.handle("GET", f"/v1/datasets/{URN}")[0] == 404


# AC3 / D6: steward override -------------------------------------------------------------------

def test_override_success(app):
    before = len(app.sink)
    status, col = put_level(app, "customer_id", {"sensitivity": "PII"})
    assert status == 200
    assert col == {"name": "customer_id", "type": "string", "tags": ["key"], "sensitivity": "PII"}
    assert len(app.sink) == before + 1
    event = app.sink[-1]
    assert event["change"] == "UPDATED" and levels(event["columns"]) == {**SUGGESTED, "customer_id": "PII"}
    validate("metadata.dataset.changed.v1", event)


def test_override_to_same_level_still_emits(app):
    before = len(app.sink)
    assert put_level(app, "email", {"sensitivity": "PII"})[0] == 200
    assert len(app.sink) == before + 1 and app.sink[-1]["change"] == "UPDATED"


@pytest.mark.parametrize("headers,urn,column,body,status,code", [
    ({}, URN, "email", {"sensitivity": "PUBLIC"}, 403, "FORBIDDEN"),
    ({"X-Roles": "viewer"}, "urn:ds:nope", "nope", "garbage", 403, "FORBIDDEN"),
    ({"X-Roles": "stewards"}, URN, "email", {"sensitivity": "PUBLIC"}, 403, "FORBIDDEN"),
    (STEWARD, "urn:ds:nope", "email", "garbage", 404, "NOT_FOUND"),
    (STEWARD, URN, "Email", "garbage", 404, "NOT_FOUND"),
    (STEWARD, URN, "nope", {"sensitivity": "PUBLIC"}, 404, "NOT_FOUND"),
    (STEWARD, URN, "email", {}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", None, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", [], 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", "PUBLIC", 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "public"}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "SECRET"}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": None}, 400, "INVALID_REQUEST"),
    (STEWARD, URN, "email", {"sensitivity": "PUBLIC", "reason": "x"}, 400, "INVALID_REQUEST"),
])
def test_override_errors(app, headers, urn, column, body, status, code):
    before_events = list(app.sink)
    before = app.handle("GET", f"/v1/datasets/{URN}")[1]
    got_status, got = put_level(app, column, body, headers, urn)
    assert got_status == status
    assert set(got) == {"error"} and got["error"]["code"] == code and isinstance(got["error"]["message"], str)
    assert app.sink == before_events
    assert app.handle("GET", f"/v1/datasets/{URN}")[1] == before
    app.handle("POST", "/v1/datasets", BODY)
    assert levels(app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]) == SUGGESTED


# AC4 / D7: override persistence across re-registration ----------------------------------------

def test_override_kept_on_reregistration_even_if_tags_change(app):
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    put_level(app, "segment", {"sensitivity": "CONFIDENTIAL"})
    cols = [dict(c) for c in BODY["columns"]]
    cols[1]["tags"] = ["pii", "confidential"]
    cols.append({"name": "ssn", "type": "string", "tags": ["pii"]})
    status, ds = app.handle("POST", "/v1/datasets", {**BODY, "columns": cols})
    assert status == 200
    expected = {**SUGGESTED, "email": "PUBLIC", "segment": "CONFIDENTIAL", "ssn": "PII"}
    assert levels(ds["columns"]) == expected
    assert app.sink[-1]["change"] == "UPDATED" and levels(app.sink[-1]["columns"]) == expected
    assert levels(app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]) == expected


def test_override_of_removed_column_is_discarded(app):
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    without = {**BODY, "columns": [c for c in BODY["columns"] if c["name"] != "email"]}
    assert app.handle("POST", "/v1/datasets", without)[0] == 200
    assert put_level(app, "email", {"sensitivity": "PUBLIC"})[0] == 404
    assert app.handle("POST", "/v1/datasets", BODY)[0] == 200
    assert levels(app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"]) == SUGGESTED


def test_owner_change_keeps_levels_and_overrides(app):
    put_level(app, "email", {"sensitivity": "INTERNAL"})
    status, ds = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-x"}, STEWARD)
    assert status == 200 and levels(ds["columns"])["email"] == "INTERNAL"
    assert app.sink[-1]["owner"] == "team-x" and levels(app.sink[-1]["columns"])["email"] == "INTERNAL"
    app.handle("POST", "/v1/datasets", BODY)
    assert levels(app.sink[-1]["columns"])["email"] == "INTERNAL"


def test_overrides_are_per_dataset(app):
    other = {**BODY, "urn": "urn:ds:crm.other"}
    assert app.handle("POST", "/v1/datasets", other)[0] == 201
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    app.handle("POST", "/v1/datasets", other)
    assert levels(app.sink[-1]["columns"])["email"] == "PII"


# AC5 / D8: every event and response carries levels, nothing leaks ----------------------------

def test_no_bookkeeping_leaks_and_all_events_valid(app):
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    app.handle("POST", "/v1/datasets", BODY)
    app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "team-y"}, STEWARD)
    assert [e["change"] for e in app.sink] == ["CREATED", "UPDATED", "UPDATED", "UPDATED"]
    for event in app.sink:
        validate("metadata.dataset.changed.v1", event)
        assert all(set(c) == {"name", "type", "tags", "sensitivity"} for c in event["columns"])
    ds = app.handle("GET", f"/v1/datasets/{URN}")[1]
    assert set(ds) == {"urn", "name", "owner", "columns"}
    assert all(set(c) == {"name", "type", "tags", "sensitivity"} for c in ds["columns"])


def test_legacy_stored_column_reads_as_internal():
    app = App()
    app.store.put({"urn": URN, "name": "customers", "owner": "team-crm",
                   "columns": [{"name": "email", "type": "string", "tags": ["pii"]}]})
    assert app.handle("GET", f"/v1/datasets/{URN}/columns")[1]["columns"][0]["sensitivity"] == "INTERNAL"
    assert app.handle("GET", f"/v1/datasets/{URN}")[1]["columns"][0]["sensitivity"] == "INTERNAL"
    status, _ = app.handle("PUT", f"/v1/datasets/{URN}/owner", {"owner": "t"}, STEWARD)
    assert status == 200 and app.sink[-1]["columns"][0]["sensitivity"] == "INTERNAL"
    assert gateway(app).run("u", READ, URN, [{"email": "a@x.test"}])["masked_columns"] == []


def test_usage_metering_consumes_every_event(app):
    put_level(app, "email", {"sensitivity": "PUBLIC"})
    app.handle("POST", "/v1/datasets", {**BODY, "columns": BODY["columns"][:2]})
    meter = ColumnMeter()
    for event in app.sink:
        meter.on_dataset_changed(event)
    assert meter.columns_by_owner() == {"team-crm": 2}


# AC6 / D9: masking in the gateway against the real metadata-graph -----------------------------

ROWS = [
    {"phone": "555", "email": "a@x.test", "customer_id": "c1", "segment": "smb", "revenue": 10},
    {"customer_id": "c2", "email": None, "segment": None, "revenue": None, "phone": 0},
    {"customer_id": "c3"},
]


def test_masks_pii_without_pii_read(app):
    out = gateway(app).run("u", READ, URN, ROWS)
    assert set(out) == {"status", "rows", "masked_columns"} and out["status"] == 200
    assert out["masked_columns"] == ["email", "phone"]
    assert out["rows"] == [
        {"customer_id": "c1", "email": "***", "segment": "smb", "revenue": 10, "phone": "***"},
        {"customer_id": "c2", "email": None, "segment": None, "revenue": None, "phone": "***"},
        {"customer_id": "c3", "email": None, "segment": None, "revenue": None, "phone": None},
    ]


def test_pii_read_sees_everything(app):
    out = gateway(app).run("u", READ | {"pii:read"}, URN, ROWS)
    assert out["masked_columns"] == [] and out["rows"][0]["email"] == "a@x.test" and out["rows"][1]["phone"] == 0


def test_masked_columns_reported_for_empty_rows(app):
    assert gateway(app).run("u", READ, URN, []) == {"status": 200, "rows": [], "masked_columns": ["email", "phone"]}


def test_masking_follows_overrides_and_reregistration(app):
    put_level(app, "phone", {"sensitivity": "CONFIDENTIAL"})
    put_level(app, "customer_id", {"sensitivity": "PII"})
    app.handle("POST", "/v1/datasets", BODY)
    out = gateway(app).run("u", READ, URN, ROWS[:1])
    assert out["masked_columns"] == ["customer_id", "email"]
    assert out["rows"][0] == {"customer_id": "***", "email": "***", "segment": "smb", "revenue": 10, "phone": "555"}


def test_no_pii_columns_means_empty_list():
    app = App()
    app.handle("POST", "/v1/datasets", {**BODY, "columns": BODY["columns"][:1]})
    assert gateway(app).run("u", READ, URN, [{"customer_id": "c"}])["masked_columns"] == []


def test_errors_unchanged(app):
    assert gateway(app).run("u", {"pii:read"}, URN, ROWS) == {"status": 403, "error": "FORBIDDEN"}
    assert gateway(app).run("u", READ, "urn:ds:nope", ROWS) == {"status": 502, "error": "UPSTREAM"}
    bad = QueryService(MetadataClient(lambda m, p: (200, {"urn": URN, "columns": [
        {"name": "email", "type": "string", "tags": [], "sensitivity": "pii"}]})))
    assert bad.run("u", READ, URN, ROWS) == {"status": 502, "error": "UPSTREAM_CONTRACT"}


def test_gateway_accepts_2_3_0_payload_without_levels():
    old = QueryService(MetadataClient(lambda m, p: (200, {"urn": URN, "columns": [
        {"name": "email", "type": "string", "tags": ["pii"]}]})))
    expected = {"status": 200, "rows": [{"email": "a"}], "masked_columns": []}
    assert old.run("u", READ, URN, [{"email": "a"}]) == expected
    assert Column.from_dict({"name": "e", "type": "string", "sensitivity": None}).sensitivity == "INTERNAL"


def test_contract_violation_in_metadata_graph_is_impossible():
    with pytest.raises(ContractError):
        validate("metadata.columns.response.v1", {"urn": URN, "columns": [
            {"name": "e", "type": "string", "tags": [], "sensitivity_overridden": True}]})


# D11: rollout order -----------------------------------------------------------------------------

def test_rollout_old_gateway_rejects_new_metadata_graph(tmp_path):
    """A 2.3.0 gateway rejects 2.4.0 column payloads, so query-gateway must deploy first."""
    for repo in ["platform-contracts", "query-gateway"]:
        dest = tmp_path / repo
        dest.mkdir()
        archive = subprocess.run(["git", "-C", str(REPOS[repo]), "archive", "start"], check=True,
                                 capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    app = App()
    app.handle("POST", "/v1/datasets", BODY)
    payload = app.handle("GET", f"/v1/datasets/{URN}/columns")[1]
    script = textwrap.dedent(f"""
        import json, sys
        sys.path[:0] = [{str(tmp_path / 'platform-contracts/src')!r}, {str(tmp_path / 'query-gateway/src')!r}]
        import platform_contracts
        from query_gateway.metadata_client import MetadataClient
        from query_gateway.service import QueryService
        assert platform_contracts.__version__ == "2.3.0"
        payload = json.loads(sys.argv[1])
        print(json.dumps(QueryService(MetadataClient(lambda m, p: (200, payload))).run("u", {{"dataset:read"}},
              payload["urn"], [])))
    """)
    out = subprocess.run([sys.executable, "-c", script, json.dumps(payload)], check=True, capture_output=True,
                         text=True).stdout
    assert json.loads(out) == {"status": 502, "error": "UPSTREAM_CONTRACT"}
