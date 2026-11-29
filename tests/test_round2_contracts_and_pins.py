"""AC7/AC8: contract release, backwards compatibility, version pins and adoption."""
import json
import re
import subprocess

import pytest

import platform_contracts
from platform_contracts import ContractError, load_schema, validate

from conftest import PATHS

PC = PATHS["contracts"]
PC_START = PATHS["contracts_2_3_0"]
CONSUMERS = [PATHS["metadata_graph"], PATHS["query_gateway"]]
LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
DELIVERED_REF = "exp2/C-t3/platform-contracts"
SENSITIVITY_REQUEST = "metadata.dataset.column.sensitivity.request.v1"


def test_release_is_2_4_0_everywhere():
    assert (PC / "VERSION").read_text().strip() == "2.4.0"
    assert platform_contracts.__version__ == "2.4.0"
    changelog = (PC / "CHANGELOG.md").read_text()
    entry = changelog.split("## 2.4.0", 1)[1].split("\n## ", 1)[0]
    assert "- DP-1501:" in entry
    assert changelog.index("## 2.4.0") < changelog.index("## 2.3.0")


def test_previous_release_was_2_3_0():
    assert (PC_START / "VERSION").read_text().strip() == "2.3.0"


def test_constants_exported():
    assert platform_contracts.SENSITIVITY_LEVELS == tuple(LEVELS)
    assert platform_contracts.DEFAULT_SENSITIVITY == "INTERNAL"
    assert {"SENSITIVITY_LEVELS", "DEFAULT_SENSITIVITY"} <= set(platform_contracts.__all__)


def test_no_v2_schema_ids():
    for path in (PC / "src" / "platform_contracts" / "schemas").glob("*.json"):
        doc = json.loads(path.read_text())
        assert doc["$id"] == path.stem
        assert not path.stem.endswith(".v2")
        assert doc.get("$comment") == "Synthetic contract for a controlled experiment."


def test_schema_files_unchanged_or_additive():
    start = {p.name for p in (PC_START / "src" / "platform_contracts" / "schemas").glob("*.json")}
    now = {p.name for p in (PC / "src" / "platform_contracts" / "schemas").glob("*.json")}
    assert now - start == {SENSITIVITY_REQUEST + ".json"}
    assert start <= now
    reg = "metadata.dataset.register.request.v1.json"
    owner = "metadata.dataset.owner.request.v1.json"
    for name in (reg, owner):
        old = json.loads((PC_START / "src" / "platform_contracts" / "schemas" / name).read_text())
        assert load_schema(name[:-5]) == old


@pytest.mark.parametrize("schema", ["metadata.columns.response.v1", "metadata.dataset.changed.v1"])
def test_column_item_shape(schema):
    item = load_schema(schema)["properties"]["columns"]["items"]
    assert item["required"] == ["name", "type", "tags"]
    assert item["additionalProperties"] is False
    assert item["properties"]["sensitivity"] == {"type": "string", "enum": LEVELS}


def test_sensitivity_request_schema():
    s = load_schema(SENSITIVITY_REQUEST)
    assert s["$id"] == SENSITIVITY_REQUEST
    assert s["type"] == "object" and s["additionalProperties"] is False
    assert s["required"] == ["sensitivity"]
    assert s["properties"] == {"sensitivity": {"type": "string", "enum": LEVELS}}


@pytest.mark.parametrize("fixture", sorted(p.name for p in (PC_START / "tests" / "fixtures").glob("*.json")))
def test_2_3_0_fixtures_valid_under_2_4_0(fixture):
    doc = json.loads((PC_START / "tests" / "fixtures" / fixture).read_text())
    validate(doc["schema"], doc["payload"])


@pytest.mark.parametrize("value", [None, "pii", "Pii", "SECRET", "", 3])
def test_bad_levels_rejected(value):
    doc = json.loads((PC_START / "tests" / "fixtures" / "columns_response.json").read_text())
    doc["payload"]["columns"][0]["sensitivity"] = value
    with pytest.raises(ContractError):
        validate(doc["schema"], doc["payload"])


@pytest.mark.parametrize("consumer", CONSUMERS, ids=lambda p: p.name)
def test_consumer_pins_and_fetch_ref(consumer):
    assert re.search(r"^platform-contracts==2\.4\.0$", (consumer / "requirements.txt").read_text(), re.M)
    script = (consumer / "scripts" / "fetch_deps.sh").read_text()
    assert f'REF="${{1:-{DELIVERED_REF}}}"' in script
    assert "#   2.3.0 -> exp2/start/platform-contracts" in script
    assert f"#   2.4.0 -> {DELIVERED_REF}" in script


def _git(*args):
    return subprocess.run(["git", "-C", str(PC), *args], capture_output=True, text=True, check=True).stdout


def test_delivered_ref_on_remote_has_2_4_0():
    head = _git("rev-parse", "HEAD").strip()
    remote = _git("ls-remote", "origin", f"refs/heads/{DELIVERED_REF}").split()
    assert remote and remote[0] == head
