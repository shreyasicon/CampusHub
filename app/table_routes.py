from flask import Blueprint, request, jsonify
from datetime import datetime, timezone
import json

bp = Blueprint("tables", __name__)
ts = None

def get_table_store():
    global ts
    if ts is None:
        try:
            from app.table_client import TableStore
            ts = TableStore()
        except Exception as e:
            import logging
            logging.error("Failed to initialize TableStore in routes: %s", e)
            raise
    return ts

def _location(val):
    return val or "Reception"


def _make_reply(author, text):
    return json.dumps({"author": author, "text": text, "createdAt": datetime.now(timezone.utc).isoformat()})


def _create_empty_reply_slots():
    return {"replies1": "", "replies2": "", "replies3": ""}


def _list_entities_with_replies(table_name: str, partition: str):
    store = get_table_store()
    items = store.query_by_partition(table_name, partition=partition)
    for e in items:
        e["replies"] = _read_replies_from_entity(e)
    return jsonify(items), 200

def _read_replies_from_entity(e):
    out = []
    for i in range(1, 4):
        key = f"replies{i}"
        if key in e and e[key]:
            try:
                out.append(json.loads(e[key]))
            except (json.JSONDecodeError, TypeError):
                out.append({"text": e[key]})
    return out


def _add_reply_to_entity(table_name: str, partition: str, row_key: str, author: str, text: str):
    if not row_key or not text:
        return False, {"error": "rowKey and text are required"}, 400
    store = get_table_store()
    e = store.get_entity(table_name, partition, row_key)
    if not e:
        return False, {"error": "entity not found"}, 404
    for i in range(1, 4):
        key = f"replies{i}"
        if not e.get(key):
            e[key] = _make_reply(author, text)
            store.upsert_entity(table_name, partition, row_key, e)
            return True, {"added": key}, 201
    return False, {"error": "all 3 reply slots are full"}, 409

@bp.route("/help/add", methods=["POST"])
def help_add():
    payload = request.json or {}
    partition = payload.get("category", "General")
    data = {
        "title": payload.get("title"),
        "description": payload.get("description"),
        "location": _location(payload.get("location")),
        "contact": payload.get("contact"),
        "status": payload.get("status", "open"),
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "tags": partition,
    }
    data.update(_create_empty_reply_slots())
    store = get_table_store()
    row_key = store.create_entity("HelpBoard", partition=partition, row_key=None, data=data)
    return jsonify({"rowKey": row_key}), 201

@bp.route("/help/list/<category>", methods=["GET"])
def help_list(category):
    return _list_entities_with_replies("HelpBoard", category)

@bp.route("/help/reply", methods=["POST"])
def help_reply_add():
    payload = request.json or {}
    pk = payload.get("partition")
    rk = payload.get("rowKey")
    author = payload.get("author", "anonymous")
    text = payload.get("text", "")
    if not pk or not rk or not text:
        return jsonify({"error": "partition, rowKey and text are required"}), 400
    _, response_data, status_code = _add_reply_to_entity("HelpBoard", pk, rk, author, text)
    return jsonify(response_data), status_code

@bp.route("/exchange/add", methods=["POST"])
def exchange_add():
    payload = request.json or {}
    partition = payload.get("category", "General")
    data = {
        "itemName": payload.get("itemName"),
        "description": payload.get("description"),
        "location": _location(payload.get("location")),
        "contact": payload.get("contact"),
        "availableFrom": payload.get("availableFrom"),
        "availableUntil": payload.get("availableUntil"),
        "status": payload.get("status", "available"),
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    data.update(_create_empty_reply_slots())
    store = get_table_store()
    row_key = store.create_entity("ExchangeZone", partition=partition, row_key=None, data=data)
    return jsonify({"rowKey": row_key}), 201

@bp.route("/exchange/list/<category>", methods=["GET"])
def exchange_list(category):
    return _list_entities_with_replies("ExchangeZone", category)

@bp.route("/exchange/reply", methods=["POST"])
def exchange_reply_add():
    payload = request.json or {}
    pk = payload.get("partition")
    rk = payload.get("rowKey")
    author = payload.get("author", "anonymous")
    text = payload.get("text", "")
    if not pk or not rk or not text:
        return jsonify({"error": "partition, rowKey and text are required"}), 400
    _, response_data, status_code = _add_reply_to_entity("ExchangeZone", pk, rk, author, text)
    return jsonify(response_data), status_code

@bp.route("/announcements/add", methods=["POST"])
def announcements_add():
    payload = request.json or {}
    partition = "Announcements"
    data = {
        "title": payload.get("title"),
        "type": payload.get("type"),
        "description": payload.get("description"),
        "location": _location(payload.get("location")),
        "contact": payload.get("contact"),
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    data.update(_create_empty_reply_slots())
    store = get_table_store()
    row_key = store.create_entity("Announcements", partition=partition, row_key=None, data=data)
    return jsonify({"rowKey": row_key}), 201

@bp.route("/announcements/list", methods=["GET"])
def announcements_list():
    return _list_entities_with_replies("Announcements", "Announcements")

@bp.route("/announcements/reply", methods=["POST"])
def announcements_reply_add():
    payload = request.json or {}
    rk = payload.get("rowKey")
    author = payload.get("author", "anonymous")
    text = payload.get("text", "")
    if not rk or not text:
        return jsonify({"error": "rowKey and text are required"}), 400
    _, response_data, status_code = _add_reply_to_entity("Announcements", "Announcements", rk, author, text)
    return jsonify(response_data), status_code