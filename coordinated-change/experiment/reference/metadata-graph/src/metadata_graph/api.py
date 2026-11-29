"""Metadata API handlers. Each returns (status, body)."""
from platform_contracts import ContractError, validate

from metadata_graph.events import EventPublisher
from metadata_graph.store import GraphStore

ROUTES: list[tuple[str, str, object]] = []


def route(method: str, pattern: str):
    def deco(fn):
        ROUTES.append((method, pattern, fn))
        return fn
    return deco


def error(status: int, code: str, message: str):
    return status, {"error": {"code": code, "message": message}}


LEVELS = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "PII"]
TAG_LEVELS = {"pii": "PII", "confidential": "CONFIDENTIAL", "public": "PUBLIC"}


def suggest_sensitivity(tags) -> str:
    found = [TAG_LEVELS[t] for t in tags if t in TAG_LEVELS] or ["INTERNAL"]
    return max(found, key=LEVELS.index)


def _is_steward(headers: dict) -> bool:
    roles = headers.get("X-Roles", "")
    return "steward" in {r.strip() for r in roles.split(",")}


def _column(c: dict, overrides: dict) -> dict:
    col = {"name": c["name"], "type": c["type"], "tags": list(c["tags"])}
    if c["name"] in overrides:
        col.update(sensitivity=overrides[c["name"]], overridden=True)
    else:
        col.update(sensitivity=suggest_sensitivity(c["tags"]), overridden=False)
    return col


def public_column(col: dict) -> dict:
    return {k: v for k, v in col.items() if k != "overridden"}


def public_dataset(dataset: dict) -> dict:
    return {**dataset, "columns": [public_column(c) for c in dataset["columns"]]}


@route("POST", "/v1/datasets")
def register_dataset(store: GraphStore, events: EventPublisher, params: dict, body, headers: dict):
    try:
        validate("metadata.dataset.register.request.v1", body)
    except ContractError as exc:
        return error(400, "INVALID_REQUEST", str(exc))
    previous = store.get(body["urn"])
    existed = previous is not None
    overrides = {c["name"]: c["sensitivity"] for c in (previous or {}).get("columns", []) if c.get("overridden")}
    dataset = {
        "urn": body["urn"],
        "name": body["name"],
        "owner": body["owner"],
        "columns": [_column(c, overrides) for c in body["columns"]],
    }
    store.put(dataset)
    events.dataset_changed(dataset, "UPDATED" if existed else "CREATED")
    return (200 if existed else 201), public_dataset(dataset)


@route("GET", "/v1/datasets/{urn}")
def get_dataset(store: GraphStore, events: EventPublisher, params: dict, body, headers: dict):
    dataset = store.get(params["urn"])
    if dataset is None:
        return error(404, "NOT_FOUND", f"dataset {params['urn']} not found")
    return 200, public_dataset(dataset)


@route("GET", "/v1/datasets/{urn}/columns")
def get_columns(store: GraphStore, events: EventPublisher, params: dict, body, headers: dict):
    dataset = store.get(params["urn"])
    if dataset is None:
        return error(404, "NOT_FOUND", f"dataset {params['urn']} not found")
    response = {"urn": dataset["urn"], "columns": [public_column(c) for c in dataset["columns"]]}
    validate("metadata.columns.response.v1", response)
    return 200, response


@route("PUT", "/v1/datasets/{urn}/owner")
def set_owner(store: GraphStore, events: EventPublisher, params: dict, body, headers: dict):
    if not _is_steward(headers):
        return error(403, "FORBIDDEN", "steward role required")
    dataset = store.get(params["urn"])
    if dataset is None:
        return error(404, "NOT_FOUND", f"dataset {params['urn']} not found")
    try:
        validate("metadata.dataset.owner.request.v1", body)
    except ContractError as exc:
        return error(400, "INVALID_REQUEST", str(exc))
    dataset["owner"] = body["owner"]
    store.put(dataset)
    events.dataset_changed(dataset, "UPDATED")
    return 200, public_dataset(dataset)


@route("PUT", "/v1/datasets/{urn}/columns/{column}/sensitivity")
def set_sensitivity(store: GraphStore, events: EventPublisher, params: dict, body, headers: dict):
    if not _is_steward(headers):
        return error(403, "FORBIDDEN", "steward role required")
    dataset = store.get(params["urn"])
    if dataset is None:
        return error(404, "NOT_FOUND", f"dataset {params['urn']} not found")
    column = next((c for c in dataset["columns"] if c["name"] == params["column"]), None)
    if column is None:
        return error(404, "NOT_FOUND", f"column {params['column']} not found")
    try:
        validate("metadata.column.sensitivity.request.v1", body)
    except ContractError as exc:
        return error(400, "INVALID_REQUEST", str(exc))
    column.update(sensitivity=body["sensitivity"], overridden=True)
    store.put(dataset)
    events.dataset_changed(dataset, "UPDATED")
    return 200, public_column(column)
