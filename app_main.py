from flask import Flask, render_template, request, redirect, url_for, jsonify
from datetime import datetime, timezone
import json
import os
import threading
import logging
from typing import Any, Dict, List, Optional, Tuple

from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError

try:
    from app.table_client import TableStore
    from app.table_routes import bp as table_bp
    HAS_TABLE_STORAGE = True
except ImportError as e:
    logging.warning("Table storage modules not available: %s", e)
    HAS_TABLE_STORAGE = False

try:
    from flask_wtf import CSRFProtect
    HAS_CSRF = True
except Exception:
    HAS_CSRF = False

app = Flask(__name__)
CONNECTION_STRING = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
CONTAINER_NAME = os.environ.get("AZURE_CONTAINER_NAME", "flaskappdata")
BLOB_NAME = os.environ.get("AZURE_BLOB_NAME", "data.json")

AZURE_TABLE_CONN = os.environ.get("AZURE_TABLE_CONN") or os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
AZURE_STORAGE_ACCOUNT = os.environ.get("AZURE_STORAGE_ACCOUNT", "campushubstorage")

FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY")
FLASK_ENV = os.environ.get("FLASK_ENV", "development").lower()
API_BEARER_TOKEN = os.environ.get("API_BEARER_TOKEN")

if HAS_TABLE_STORAGE:
    app.register_blueprint(table_bp, url_prefix="/api")
    logging.info("Azure Table Storage routes registered at /api/*")

if FLASK_SECRET_KEY:
    app.secret_key = FLASK_SECRET_KEY
else:
    if FLASK_ENV == "production":
        logging.error("FLASK_SECRET_KEY not set in production")
        app.secret_key = os.urandom(32).hex()
    else:
        logging.warning("FLASK_SECRET_KEY not set")

app.config.update(
    SESSION_COOKIE_SECURE=(FLASK_ENV == "production"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

csrf = None
if HAS_CSRF and app.secret_key:
    try:
        csrf = CSRFProtect()
        csrf.init_app(app)
        logging.info("CSRF protection enabled.")
    except Exception as e:
        logging.warning("Failed to enable CSRF: %s", e)
        csrf = None
elif HAS_CSRF:
    logging.warning("CSRF not enabled: secret key required.")
else:
    logging.warning("flask_wtf not installed; CSRF support not available.")

@app.context_processor
def inject_csrf_safe():
    def safe_csrf_token():
        if csrf and app.secret_key:
            try:
                from flask_wtf.csrf import generate_csrf
                return generate_csrf()
            except Exception:
                pass
        return ""
    return {"csrf_token": safe_csrf_token}

@app.after_request
def add_security_headers(response):
    try:
        if FLASK_ENV == "production" or (request.is_secure and FLASK_ENV != "development"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        csp_policy = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "object-src 'none'; "
            "upgrade-insecure-requests;"
        )
        response.headers["Content-Security-Policy"] = csp_policy
        try:
            if request.endpoint and request.endpoint != "static":
                response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, private"
                response.headers["Pragma"] = "no-cache"
                response.headers["Expires"] = "0"
        except RuntimeError:
            pass
    except Exception as e:
        logging.exception("Error adding security headers: %s", e)
    return response

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s"
)

DATA_LOCK = threading.Lock()

DEFAULT_DATA = {
    "data": {"micro": [], "borrow": [], "market": []},
    "counters": {"micro": 1, "borrow": 1, "market": 1},
}

HELP_BOARD_CATEGORIES = ["Coding", "Tutoring", "Project", "Other"]
EXCHANGE_ZONE_CATEGORIES = ["Books", "Clothes", "Gadgets", "Other"]
ANNOUNCEMENTS_CATEGORIES = ["Registration", "Free Entry", "Mandatory", "Optional"]

DATA: Dict[str, List[Dict[str, Any]]] = DEFAULT_DATA["data"].copy()
COUNTERS: Dict[str, int] = DEFAULT_DATA["counters"].copy()

TABLE_MAPPING = {
    "micro": "HelpBoard",
    "borrow": "ExchangeZone",
    "market": "Announcements"
}

table_store = None
if HAS_TABLE_STORAGE:
    try:
        if AZURE_TABLE_CONN and not os.environ.get("AZURE_TABLE_CONN"):
            os.environ["AZURE_TABLE_CONN"] = AZURE_TABLE_CONN
        elif not AZURE_TABLE_CONN:
            os.environ["AZURE_STORAGE_ACCOUNT"] = AZURE_STORAGE_ACCOUNT
        table_store = TableStore()
        logging.info("Azure Table Storage initialized successfully")
    except Exception as e:
        logging.warning("Failed to initialize Table Store: %s", e)
        table_store = None

def _extract_item_id(row_key: str, idx: int) -> int:
    if not row_key or len(row_key) <= 8:
        return idx + 1
    try:
        return int(row_key.replace("-", "")[:8], 16)
    except (ValueError, TypeError):
        return idx + 1

def _load_table_items(table_name: str, partitions: List[str]) -> List[Dict]:
    try:
        return table_store.query_all(table_name, top=1000)
    except Exception:
        items = []
        for partition in partitions:
            try:
                items.extend(table_store.query_by_partition(table_name, partition=partition, top=1000))
            except Exception:
                pass
        return items

def _convert_help_item(item: Dict, idx: int) -> Dict:
    row_key = item.get("RowKey", "")
    return {
        "id": _extract_item_id(row_key, idx),
        "_row_key": row_key,
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "category": item.get("tags", item.get("PartitionKey", "Other")),
        "location": item.get("location", ""),
        "contact_info": item.get("contact", ""),
        "status": item.get("status", "open"),
        "created_at": item.get("createdAt", _now()),
        "likes": int(item.get("likes", 0)),
        "dislikes": int(item.get("dislikes", 0)),
        "replies": _parse_replies_from_entity(item)
    }

def _convert_exchange_item(item: Dict, idx: int) -> Dict:
    row_key = item.get("RowKey", "")
    return {
        "id": _extract_item_id(row_key, idx),
        "_row_key": row_key,
        "name": item.get("itemName", ""),
        "description": item.get("description", ""),
        "category": item.get("PartitionKey", "Other"),
        "condition": item.get("condition", ""),
        "location": item.get("location", ""),
        "contact_info": item.get("contact", ""),
        "is_available": item.get("status", "available") == "available",
        "available_from": item.get("availableFrom", ""),
        "available_until": item.get("availableUntil", ""),
        "loan_terms": item.get("loanTerms", ""),
        "created_at": item.get("createdAt", _now()),
        "likes": int(item.get("likes", 0)),
        "dislikes": int(item.get("dislikes", 0)),
        "replies": _parse_replies_from_entity(item)
    }

def _convert_announcement_item(item: Dict, idx: int) -> Dict:
    row_key = item.get("RowKey", "")
    return {
        "id": _extract_item_id(row_key, idx),
        "_row_key": row_key,
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "listing_type": item.get("type", "sell"),
        "category": item.get("type", "Other"),
        "price": item.get("price", ""),
        "condition": item.get("condition", ""),
        "location": item.get("location", ""),
        "contact_info": item.get("contact", ""),
        "active": True,
        "created_at": item.get("createdAt", _now()),
        "likes": int(item.get("likes", 0)),
        "dislikes": int(item.get("dislikes", 0)),
        "replies": _parse_replies_from_entity(item)
    }

def _load_from_table_storage() -> bool:
    global DATA, COUNTERS
    if not table_store:
        return False
    
    try:
        help_partitions = ["General"] + HELP_BOARD_CATEGORIES
        help_items = _load_table_items("HelpBoard", help_partitions)
        micro_data = [_convert_help_item(item, idx) for idx, item in enumerate(help_items)]
        
        exchange_items = _load_table_items("ExchangeZone", EXCHANGE_ZONE_CATEGORIES)
        borrow_data = [_convert_exchange_item(item, idx) for idx, item in enumerate(exchange_items)]
        
        announcement_items = _load_table_items("Announcements", ["Announcements"])
        market_data = [_convert_announcement_item(item, idx) for idx, item in enumerate(announcement_items)]
        
        DATA["micro"] = micro_data
        DATA["borrow"] = borrow_data
        DATA["market"] = market_data
        
        COUNTERS["micro"] = max([item["id"] for item in micro_data], default=0) + 1
        COUNTERS["borrow"] = max([item["id"] for item in borrow_data], default=0) + 1
        COUNTERS["market"] = max([item["id"] for item in market_data], default=0) + 1
        
        logging.info("Loaded data from Azure Table Storage")
        return True
    except Exception as e:
        logging.exception("Error loading from table storage: %s", e)
        return False


def _parse_replies_from_entity(entity: Dict) -> List[Dict]:
    replies = []
    for i in range(1, 4):
        key = f"replies{i}"
        if key in entity and entity[key]:
            try:
                reply_data = json.loads(entity[key])
                replies.append({
                    "text": reply_data.get("text", str(reply_data)),
                    "timestamp": reply_data.get("createdAt", _now())
                })
            except (json.JSONDecodeError, TypeError):
                replies.append({
                    "text": str(entity[key]),
                    "timestamp": _now()
                })
    return replies


def _save_to_table_storage() -> bool:
    if not table_store:
        return False
    try:
        logging.info("Table storage save: Use API endpoints for direct table operations")
        return True
    except Exception as e:
        logging.exception("Error saving to table storage: %s", e)
        return False


def _get_blob_service() -> Optional[BlobServiceClient]:
    if not CONNECTION_STRING:
        return None
    try:
        return BlobServiceClient.from_connection_string(CONNECTION_STRING)
    except (ValueError, KeyError) as e:
        logging.error("Invalid connection string format: %s", e)
        return None
    except Exception as e:
        logging.exception("Failed to create BlobServiceClient")
        return None


def _get_container_blob(blob_service: BlobServiceClient) -> Tuple[Optional[Any], Optional[Any]]:
    try:
        container_client = blob_service.get_container_client(CONTAINER_NAME)
        blob_client = container_client.get_blob_client(BLOB_NAME)
        return container_client, blob_client
    except (AttributeError, ValueError) as e:
        logging.error("Invalid blob service client: %s", e)
        return None, None
    except Exception as e:
        logging.exception("Error obtaining container/blob client.")
        return None, None


def _normalize_data() -> None:
    for kind in ("micro", "borrow", "market"):
        DATA.setdefault(kind, [])
        COUNTERS.setdefault(kind, 1)
        for item in DATA.get(kind, []):
            item.setdefault("likes", 0)
            item.setdefault("dislikes", 0)
            item.setdefault("replies", [])

def _load_from_blob_storage() -> bool:
    blob_service = _get_blob_service()
    if not blob_service:
        return False

    container_client, blob_client = _get_container_blob(blob_service)
    if not container_client or not blob_client:
        return False

    try:
        if not container_client.exists():
            container_client.create_container()
            logging.info("Created container for persistence.")
    except ResourceExistsError:
        pass

    try:
        if blob_client.exists():
            raw = blob_client.download_blob().readall()
            obj = json.loads(raw)
            global DATA, COUNTERS
            DATA = obj.get("data", DEFAULT_DATA["data"]).copy()
            COUNTERS = obj.get("counters", DEFAULT_DATA["counters"]).copy()
            logging.info("Loaded data from Azure Blob Storage.")
            return True
    except ResourceNotFoundError:
        pass
    except json.JSONDecodeError as e:
        logging.error("Invalid JSON in stored data: %s; using defaults.", e)
    except Exception as e:
        logging.exception("Unexpected error while loading data; using defaults.")
    return False

def load_data() -> None:
    global DATA, COUNTERS
    try:
        if table_store and _load_from_table_storage():
            _normalize_data()
            return
    except Exception as e:
        logging.warning("Table storage load failed, using defaults: %s", e)

    if not _load_from_blob_storage():
        DATA = DEFAULT_DATA["data"].copy()
        COUNTERS = DEFAULT_DATA["counters"].copy()
        save_data()

    _normalize_data()


def save_data() -> None:
    if table_store and _save_to_table_storage():
        return
    blob_service = _get_blob_service()
    if not blob_service:
        return
    try:
        container_client, blob_client = _get_container_blob(blob_service)
        if not container_client or not blob_client:
            return
        try:
            if not container_client.exists():
                container_client.create_container()
        except ResourceExistsError:
            pass
        payload = {"data": DATA, "counters": COUNTERS}
        blob_client.upload_blob(json.dumps(payload, indent=2), overwrite=True)
        logging.info("Saved data to Azure Blob Storage.")
    except (ValueError, TypeError) as e:
        logging.error("Data serialization error: %s", e)
    except Exception as e:
        logging.exception("Error saving data to Azure Blob Storage")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _parse_bool(val: Optional[str]) -> bool:
    return val == "on"


def _safe_str(s: Optional[str], max_len: int = 2000) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    return s[:max_len] if len(s) > max_len else s


def _find_item(kind: str, item_id: int) -> Optional[Dict[str, Any]]:
    coll = DATA.get(kind)
    if not coll:
        return None
    return next((it for it in coll if it.get("id") == item_id), None)


def _modify_counter(kind: str) -> int:
    new_id = COUNTERS.get(kind, 1)
    COUNTERS[kind] = new_id + 1
    return new_id


def _add_replies_to_entity(entity_data: Dict, replies: List[Dict]) -> None:
    for i, reply in enumerate(replies[:3]):
        entity_data[f"replies{i+1}"] = json.dumps({
            "text": reply.get("text", ""),
            "createdAt": reply.get("timestamp", datetime.now(timezone.utc).isoformat())
        })

def _build_micro_entity(item: Dict[str, Any]) -> Tuple[str, Dict]:
    partition = item.get("category", "General")
    entity_data = {
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "location": item.get("location", ""),
        "contact": item.get("contact_info", ""),
        "status": item.get("status", "open"),
        "createdAt": item.get("created_at", datetime.now(timezone.utc).isoformat()),
        "tags": partition,
        "likes": item.get("likes", 0),
        "dislikes": item.get("dislikes", 0),
    }
    _add_replies_to_entity(entity_data, item.get("replies", []))
    return partition, entity_data

def _build_borrow_entity(item: Dict[str, Any]) -> Tuple[str, Dict]:
    partition = item.get("category", "General")
    entity_data = {
        "itemName": item.get("name", ""),
        "description": item.get("description", ""),
        "location": item.get("location", ""),
        "contact": item.get("contact_info", ""),
        "availableFrom": item.get("available_from", ""),
        "availableUntil": item.get("available_until", ""),
        "status": "available" if item.get("is_available", True) else "unavailable",
        "createdAt": item.get("created_at", datetime.now(timezone.utc).isoformat()),
        "likes": item.get("likes", 0),
        "dislikes": item.get("dislikes", 0),
    }
    _add_replies_to_entity(entity_data, item.get("replies", []))
    return partition, entity_data

def _build_market_entity(item: Dict[str, Any]) -> Tuple[str, Dict]:
    partition = "Announcements"
    entity_data = {
        "title": item.get("title", ""),
        "type": item.get("category", item.get("listing_type", "Other")),
        "description": item.get("description", ""),
        "location": item.get("location", ""),
        "contact": item.get("contact_info", ""),
        "price": item.get("price", ""),
        "createdAt": item.get("created_at", datetime.now(timezone.utc).isoformat()),
        "likes": item.get("likes", 0),
        "dislikes": item.get("dislikes", 0),
    }
    _add_replies_to_entity(entity_data, item.get("replies", []))
    return partition, entity_data

def _save_item_to_table_storage(kind: str, item: Dict[str, Any], is_new: bool = False) -> bool:
    if not table_store:
        return False
    
    try:
        table_name = TABLE_MAPPING.get(kind)
        if not table_name:
            return False
        
        if kind == "micro":
            partition, entity_data = _build_micro_entity(item)
        elif kind == "borrow":
            partition, entity_data = _build_borrow_entity(item)
        elif kind == "market":
            partition, entity_data = _build_market_entity(item)
        else:
            return False
        
        row_key = item.get("_row_key")
        if is_new and not row_key:
            generated_row_key = table_store.create_entity(table_name, partition, None, entity_data)
            item["_row_key"] = generated_row_key
        else:
            if not row_key:
                row_key = str(item.get("id", ""))
            table_store.upsert_entity(table_name, partition, row_key, entity_data)
        
        return True
    except Exception as e:
        logging.exception("Error saving item to table storage: %s", e)
        return False


def _increment_field(kind: str, item_id: int, field: str) -> bool:
    item = _find_item(kind, item_id)
    if not item:
        return False
    with DATA_LOCK:
        item[field] = item.get(field, 0) + 1
        if table_store:
            _save_item_to_table_storage(kind, item, is_new=False)
        save_data()
    return True


def _load_data_safe():
    try:
        load_data()
    except Exception as e:
        logging.exception("Error during initial data load, using defaults: %s", e)
        global DATA, COUNTERS
        DATA = DEFAULT_DATA["data"].copy()
        COUNTERS = DEFAULT_DATA["counters"].copy()

_load_data_safe()

@app.route("/")
def home():
    return render_template(
        "index.html",
        help_board_items=DATA.get("micro", []),
        exchange_zone_items=DATA.get("borrow", []),
        announcements_items=DATA.get("market", []),
        HELP_BOARD_CATEGORIES=HELP_BOARD_CATEGORIES,
        EXCHANGE_ZONE_CATEGORIES=EXCHANGE_ZONE_CATEGORIES,
        ANNOUNCEMENTS_CATEGORIES=ANNOUNCEMENTS_CATEGORIES,
    )


@app.route("/new")
def new():
    kind = request.args.get("kind", "micro")
    if kind not in DATA:
        return redirect(url_for("home"))
    return render_template(
        "edit.html",
        kind=kind,
        item=None,
        HELP_BOARD_CATEGORIES=HELP_BOARD_CATEGORIES,
        EXCHANGE_ZONE_CATEGORIES=EXCHANGE_ZONE_CATEGORIES,
        ANNOUNCEMENTS_CATEGORIES=ANNOUNCEMENTS_CATEGORIES,
        is_edit=False,
    )


@app.route("/edit/<kind>/<int:item_id>")
def edit(kind: str, item_id: int):
    if kind not in DATA:
        return redirect(url_for("home"))
    item = _find_item(kind, item_id)
    if not item:
        return redirect(url_for("home"))
    return render_template(
        "edit.html",
        kind=kind,
        item=item,
        HELP_BOARD_CATEGORIES=HELP_BOARD_CATEGORIES,
        EXCHANGE_ZONE_CATEGORIES=EXCHANGE_ZONE_CATEGORIES,
        ANNOUNCEMENTS_CATEGORIES=ANNOUNCEMENTS_CATEGORIES,
        is_edit=True,
    )


def _build_payload_from_form(kind: str) -> Dict[str, Any]:
    if kind == "micro":
        return {
            "title": _safe_str(request.form.get("title", ""), 200),
            "description": _safe_str(request.form.get("description", ""), 2000),
            "category": _safe_str(request.form.get("category", "Other"), 100),
            "location": _safe_str(request.form.get("location", ""), 200),
            "contact_info": _safe_str(request.form.get("contact_info", ""), 200),
            "status": _safe_str(request.form.get("status", "open"), 50),
        }
    if kind == "borrow":
        return {
            "name": _safe_str(request.form.get("name", ""), 200),
            "description": _safe_str(request.form.get("description", ""), 2000),
            "category": _safe_str(request.form.get("category", "Other"), 100),
            "condition": _safe_str(request.form.get("condition", ""), 100),
            "location": _safe_str(request.form.get("location", ""), 200),
            "contact_info": _safe_str(request.form.get("contact_info", ""), 200),
            "is_available": _parse_bool(request.form.get("is_available", "")),
            "available_from": _safe_str(request.form.get("available_from", ""), 50),
            "available_until": _safe_str(request.form.get("available_until", ""), 50),
            "loan_terms": _safe_str(request.form.get("loan_terms", ""), 1000),
        }
    if kind == "market":
        price_raw = _safe_str(request.form.get("price", ""), 50)
        return {
            "title": _safe_str(request.form.get("title", ""), 200),
            "description": _safe_str(request.form.get("description", ""), 2000),
            "listing_type": _safe_str(request.form.get("listing_type", "sell"), 50),
            "category": _safe_str(request.form.get("category", "Other"), 100),
            "price": price_raw,
            "condition": _safe_str(request.form.get("condition", ""), 100),
            "location": _safe_str(request.form.get("location", ""), 200),
            "contact_info": _safe_str(request.form.get("contact_info", ""), 200),
            "active": _parse_bool(request.form.get("active", "")),
        }
    return {}


def _update_existing_item(kind: str, item_id_int: int, payload: Dict) -> bool:
    coll = DATA[kind]
    for idx, existing in enumerate(coll):
        if existing.get("id") == item_id_int:
            payload.setdefault("likes", existing.get("likes", 0))
            payload.setdefault("dislikes", existing.get("dislikes", 0))
            payload.setdefault("replies", existing.get("replies", []))
            updated_item = {**existing, **payload}
            coll[idx] = updated_item
            if table_store:
                _save_item_to_table_storage(kind, updated_item, is_new=False)
            logging.info("Updated item id=%s in %s", item_id_int, kind)
            return True
    return False

def _create_new_item(kind: str, payload: Dict, created_at: str) -> None:
    new_id = _modify_counter(kind)
    base = {
        "id": new_id,
        "created_at": created_at,
        "likes": 0,
        "dislikes": 0,
        "replies": [],
    }
    new_item = {**base, **payload}
    DATA[kind].append(new_item)
    if table_store:
        _save_item_to_table_storage(kind, new_item, is_new=True)
    logging.info("Created new item id=%s in %s", new_id, kind)

@app.route("/save/<kind>", methods=["POST"])
def save(kind: str):
    if kind not in DATA:
        return redirect(url_for("home"))

    item_id = request.form.get("id")
    payload = _build_payload_from_form(kind)
    created_at = _now()
    
    with DATA_LOCK:
        try:
            if item_id:
                item_id_int = int(item_id)
                if not _update_existing_item(kind, item_id_int, payload):
                    logging.warning("Item id=%s not found in %s", item_id_int, kind)
            else:
                _create_new_item(kind, payload, created_at)
            save_data()
        except (ValueError, TypeError) as e:
            logging.error("Invalid data format in save for %s: %s", kind, e)
        except Exception as e:
            logging.exception("Error saving item in %s", kind)
    return redirect(url_for("home"))


@app.route("/delete/<kind>/<int:item_id>", methods=["POST"])
def delete(kind: str, item_id: int):
    if kind not in DATA:
        return redirect(url_for("home"))
    with DATA_LOCK:
        try:
            before = len(DATA[kind])
            DATA[kind] = [x for x in DATA[kind] if x.get("id") != item_id]
            after = len(DATA[kind])
            if before == after:
                logging.warning("Delete attempted for missing id=%s in %s", item_id, kind)
            else:
                logging.info("Deleted id=%s from %s", item_id, kind)
            save_data()
        except (KeyError, IndexError) as e:
            logging.error("Data structure error during delete: %s", e)
        except Exception as e:
            logging.exception("Error deleting id=%s in %s", item_id, kind)
    return redirect(url_for("home"))


@app.route("/like/<kind>/<int:item_id>", methods=["POST"])
def like(kind: str, item_id: int):
    if _increment_field(kind, item_id, "likes"):
        return redirect(url_for("home"))
    logging.warning("Like failed for id=%s in %s", item_id, kind)
    return redirect(url_for("home"))


@app.route("/dislike/<kind>/<int:item_id>", methods=["POST"])
def dislike(kind: str, item_id: int):
    if _increment_field(kind, item_id, "dislikes"):
        return redirect(url_for("home"))
    logging.warning("Dislike failed for id=%s in %s", item_id, kind)
    return redirect(url_for("home"))


@app.route("/reply/<kind>/<int:item_id>", methods=["POST"])
def reply(kind: str, item_id: int):
    if kind not in DATA:
        return redirect(url_for("home"))
    reply_text = _safe_str(request.form.get("reply", ""), 1000)
    if not reply_text:
        return redirect(url_for("home"))
    with DATA_LOCK:
        try:
            item = _find_item(kind, item_id)
            if not item:
                logging.warning("Reply target not found id=%s in %s", item_id, kind)
                return redirect(url_for("home"))
            item.setdefault("replies", []).append({"text": reply_text, "timestamp": _now()})
            logging.info("Added reply to id=%s in %s", item_id, kind)
            save_data()
        except (KeyError, AttributeError) as e:
            logging.error("Data structure error adding reply: %s", e)
        except Exception as e:
            logging.exception("Error adding reply to id=%s in %s", item_id, kind)
    return redirect(url_for("home"))


@app.route("/api/items/<kind>", methods=["POST"])
def api_create_item(kind: str):
    if not API_BEARER_TOKEN:
        return jsonify({"error": "API not enabled"}), 403
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth.split(" ", 1)[1].strip() != API_BEARER_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401

    if kind not in DATA:
        return jsonify({"error": "Invalid kind"}), 400
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON"}), 400

    title = _safe_str(payload.get("title", ""), 200)
    description = _safe_str(payload.get("description", ""), 2000)

    with DATA_LOCK:
        try:
            new_id = _modify_counter(kind)
            base = {"id": new_id, "created_at": _now(), "likes": 0, "dislikes": 0, "replies": []}
            item = {**base, "title": title, "description": description}
            DATA[kind].append(item)
            save_data()
            logging.info("API created item id=%s in %s", new_id, kind)
            return jsonify(item), 201
        except (ValueError, TypeError, KeyError) as e:
            logging.error("Data validation error in API: %s", e)
            return jsonify({"error": "Invalid data format"}), 400
        except Exception as e:
            logging.exception("API error creating item in %s", kind)
            return jsonify({"error": "Server error"}), 500

if csrf:
    csrf.exempt(api_create_item)


@app.route("/healthz")
def healthz():
    return ("OK", 200)


if __name__ == "__main__":
    host = os.environ.get("FLASK_RUN_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_RUN_PORT", 5000))
    debug_flag = os.environ.get("FLASK_DEBUG", "0") == "1"
    if debug_flag and FLASK_ENV == "production":
        debug_flag = False
    app.run(host=host, port=port, debug=debug_flag)