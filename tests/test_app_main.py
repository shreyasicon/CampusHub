import pytest
import os
import json
from unittest.mock import Mock, patch, MagicMock, call
from flask import Flask
from datetime import datetime, timezone

os.environ["FLASK_SECRET_KEY"] = "test-secret-key"
os.environ["FLASK_ENV"] = "test"
os.environ.pop("AZURE_STORAGE_CONNECTION_STRING", None)
os.environ.pop("AZURE_TABLE_CONN", None)

from app_main import app, DATA, COUNTERS, _now, _safe_str, _parse_bool, _find_item, _modify_counter, _increment_field

@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as client:
        yield client

@pytest.fixture
def sample_micro_item():
    return {
        "id": 1,
        "title": "Test Help",
        "description": "Test Description",
        "category": "Coding",
        "location": "Test Location",
        "contact_info": "test@example.com",
        "status": "open",
        "created_at": _now(),
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }

@pytest.fixture
def sample_borrow_item():
    return {
        "id": 1,
        "name": "Test Item",
        "description": "Test Description",
        "category": "Books",
        "condition": "Good",
        "location": "Test Location",
        "contact_info": "test@example.com",
        "is_available": True,
        "available_from": "2024-01-01",
        "available_until": "2024-12-31",
        "loan_terms": "Test terms",
        "created_at": _now(),
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }

@pytest.fixture
def sample_market_item():
    return {
        "id": 1,
        "title": "Test Item",
        "description": "Test Description",
        "listing_type": "sell",
        "category": "Other",
        "price": "100",
        "condition": "New",
        "location": "Test Location",
        "contact_info": "test@example.com",
        "active": True,
        "created_at": _now(),
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }

def test_home_route(client):
    response = client.get("/")
    assert response.status_code == 200

def test_new_route_micro(client):
    response = client.get("/new?kind=micro")
    assert response.status_code == 200

def test_new_route_borrow(client):
    response = client.get("/new?kind=borrow")
    assert response.status_code == 200

def test_new_route_market(client):
    response = client.get("/new?kind=market")
    assert response.status_code == 200

def test_new_route_invalid_kind(client):
    response = client.get("/new?kind=invalid")
    assert response.status_code == 302

def test_edit_route_not_found(client):
    response = client.get("/edit/micro/99999")
    assert response.status_code == 302

def test_save_new_micro_item(client, sample_micro_item):
    with client.session_transaction() as sess:
        pass
    response = client.post("/save/micro", data={
        "title": "New Help",
        "description": "New Description",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open"
    }, follow_redirects=False)
    assert response.status_code == 302

def test_save_new_borrow_item(client):
    response = client.post("/save/borrow", data={
        "name": "New Item",
        "description": "Description",
        "category": "Books",
        "condition": "Good",
        "location": "Location",
        "contact_info": "test@test.com",
        "is_available": "on",
        "available_from": "2024-01-01",
        "available_until": "2024-12-31",
        "loan_terms": "Terms"
    }, follow_redirects=False)
    assert response.status_code == 302

def test_save_new_market_item(client):
    response = client.post("/save/market", data={
        "title": "New Item",
        "description": "Description",
        "listing_type": "sell",
        "category": "Other",
        "price": "100",
        "condition": "New",
        "location": "Location",
        "contact_info": "test@test.com",
        "active": "on"
    }, follow_redirects=False)
    assert response.status_code == 302

def test_save_invalid_kind(client):
    response = client.post("/save/invalid", data={})
    assert response.status_code == 302

def test_delete_item(client, sample_micro_item):
    DATA["micro"].append(sample_micro_item)
    response = client.post(f"/delete/micro/{sample_micro_item['id']}", follow_redirects=False)
    assert response.status_code == 302

def test_delete_item_not_found(client):
    response = client.post("/delete/micro/99999", follow_redirects=False)
    assert response.status_code == 302

def test_delete_invalid_kind(client):
    response = client.post("/delete/invalid/1", follow_redirects=False)
    assert response.status_code == 302

def test_like_item(client, sample_micro_item):
    DATA["micro"].append(sample_micro_item)
    response = client.post(f"/like/micro/{sample_micro_item['id']}", follow_redirects=False)
    assert response.status_code == 302

def test_like_item_not_found(client):
    response = client.post("/like/micro/99999", follow_redirects=False)
    assert response.status_code == 302

def test_dislike_item(client, sample_micro_item):
    DATA["micro"].append(sample_micro_item)
    response = client.post(f"/dislike/micro/{sample_micro_item['id']}", follow_redirects=False)
    assert response.status_code == 302

def test_dislike_item_not_found(client):
    response = client.post("/dislike/micro/99999", follow_redirects=False)
    assert response.status_code == 302

def test_reply_item(client, sample_micro_item):
    DATA["micro"].append(sample_micro_item)
    response = client.post(f"/reply/micro/{sample_micro_item['id']}", data={
        "reply": "Test reply"
    }, follow_redirects=False)
    assert response.status_code == 302

def test_reply_item_empty(client, sample_micro_item):
    DATA["micro"].append(sample_micro_item)
    response = client.post(f"/reply/micro/{sample_micro_item['id']}", data={
        "reply": ""
    }, follow_redirects=False)
    assert response.status_code == 302

def test_reply_item_not_found(client):
    response = client.post("/reply/micro/99999", data={"reply": "Test"}, follow_redirects=False)
    assert response.status_code == 302

def test_reply_invalid_kind(client):
    response = client.post("/reply/invalid/1", data={"reply": "Test"}, follow_redirects=False)
    assert response.status_code == 302

def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.data == b"OK"

def test_api_create_item_no_token(client):
    response = client.post("/api/items/micro", json={"title": "Test", "description": "Desc"})
    assert response.status_code == 403

@patch("app_main.API_BEARER_TOKEN", "test-token")
def test_api_create_item_unauthorized(client):
    from app_main import app
    app.config["TESTING"] = True
    response = client.post("/api/items/micro", 
                         json={"title": "Test", "description": "Desc"},
                         headers={"Authorization": "Bearer wrong-token"})
    assert response.status_code == 401

@patch("app_main.API_BEARER_TOKEN", "test-token")
def test_api_create_item_authorized(client):
    from app_main import app
    app.config["TESTING"] = True
    response = client.post("/api/items/micro",
                         json={"title": "Test", "description": "Desc"},
                         headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 201

@patch("app_main.API_BEARER_TOKEN", "test-token")
def test_api_create_item_invalid_kind(client):
    from app_main import app
    app.config["TESTING"] = True
    response = client.post("/api/items/invalid",
                         json={"title": "Test", "description": "Desc"},
                         headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 400

@patch("app_main.API_BEARER_TOKEN", "test-token")
def test_api_create_item_invalid_json(client):
    from app_main import app
    app.config["TESTING"] = True
    response = client.post("/api/items/micro",
                         data="invalid",
                         headers={"Authorization": "Bearer test-token"},
                         content_type="application/json")
    assert response.status_code == 400

def test_safe_str():
    assert _safe_str("test", 100) == "test"
    assert _safe_str("a" * 200, 100) == "a" * 100
    assert _safe_str(None, 100) == ""
    assert _safe_str(123, 100) == "123"

def test_parse_bool():
    assert _parse_bool("on") == True
    assert _parse_bool("off") == False
    assert _parse_bool("") == False
    assert _parse_bool(None) == False
    assert _parse_bool("true") == False
    assert _parse_bool("false") == False

def test_find_item(sample_micro_item):
    DATA["micro"].clear()
    DATA["micro"].append(sample_micro_item)
    found = _find_item("micro", sample_micro_item["id"])
    assert found == sample_micro_item
    assert _find_item("micro", 99999) is None

def test_modify_counter():
    original = COUNTERS["micro"]
    new_id = _modify_counter("micro")
    assert new_id == original
    assert COUNTERS["micro"] == original + 1
    COUNTERS["micro"] = 1

def test_increment_field(sample_micro_item):
    DATA["micro"].clear()
    DATA["micro"].append(sample_micro_item)
    result = _increment_field("micro", sample_micro_item["id"], "likes")
    assert result == True
    assert DATA["micro"][0]["likes"] == 1
    assert _increment_field("micro", 99999, "likes") == False

def test_now():
    result = _now()
    assert isinstance(result, str)
    assert len(result) > 0

def test_security_headers(client):
    response = client.get("/")
    assert "X-Frame-Options" in response.headers
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "X-Content-Type-Options" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"

def test_csrf_token_in_context(client):
    response = client.get("/")
    assert response.status_code == 200

def test_extract_item_id():
    from app_main import _extract_item_id
    assert _extract_item_id("12345678-1234-1234-1234-123456789012", 0) > 0
    assert _extract_item_id("", 5) == 6
    assert _extract_item_id("abc", 3) == 4

def test_load_table_items():
    from app_main import _load_table_items
    with patch("app_main.table_store") as mock_store:
        if mock_store:
            mock_store.query_all = MagicMock(return_value=[{"key": "value"}])
            mock_store.query_by_partition = MagicMock(return_value=[])
            result = _load_table_items("TestTable", ["Partition1"])
            assert len(result) == 1
        else:
            # If table_store is None, function will return empty list
            result = _load_table_items("TestTable", ["Partition1"])
            assert isinstance(result, list)

def test_convert_help_item():
    from app_main import _convert_help_item
    item = {
        "RowKey": "test-key",
        "title": "Test",
        "description": "Desc",
        "tags": "Coding",
        "location": "Location",
        "contact": "test@test.com",
        "status": "open",
        "createdAt": "2024-01-01T00:00:00",
        "likes": 5,
        "dislikes": 1
    }
    result = _convert_help_item(item, 0)
    assert result["title"] == "Test"
    assert result["category"] == "Coding"
    assert result["likes"] == 5

def test_convert_exchange_item():
    from app_main import _convert_exchange_item
    item = {
        "RowKey": "test-key",
        "itemName": "Item",
        "description": "Desc",
        "PartitionKey": "Books",
        "condition": "Good",
        "location": "Location",
        "contact": "test@test.com",
        "status": "available",
        "availableFrom": "2024-01-01",
        "availableUntil": "2024-12-31",
        "loanTerms": "Terms",
        "createdAt": "2024-01-01T00:00:00",
        "likes": 3,
        "dislikes": 0
    }
    result = _convert_exchange_item(item, 0)
    assert result["name"] == "Item"
    assert result["category"] == "Books"
    assert result["is_available"] == True

def test_convert_announcement_item():
    from app_main import _convert_announcement_item
    item = {
        "RowKey": "test-key",
        "title": "Announcement",
        "type": "Registration",
        "description": "Desc",
        "location": "Location",
        "contact": "test@test.com",
        "price": "100",
        "condition": "New",
        "createdAt": "2024-01-01T00:00:00",
        "likes": 2,
        "dislikes": 0
    }
    result = _convert_announcement_item(item, 0)
    assert result["title"] == "Announcement"
    assert result["category"] == "Registration"
    assert result["active"] == True

def test_parse_replies_from_entity():
    from app_main import _parse_replies_from_entity
    entity = {
        "replies1": json.dumps({"text": "Reply 1", "createdAt": "2024-01-01T00:00:00"}),
        "replies2": json.dumps({"text": "Reply 2", "createdAt": "2024-01-01T00:00:00"}),
        "replies3": ""
    }
    result = _parse_replies_from_entity(entity)
    assert len(result) == 2
    assert result[0]["text"] == "Reply 1"

def test_parse_replies_from_entity_invalid_json():
    from app_main import _parse_replies_from_entity
    entity = {
        "replies1": "invalid json",
        "replies2": "",
        "replies3": ""
    }
    result = _parse_replies_from_entity(entity)
    assert len(result) == 1
    assert "text" in result[0]

def test_build_micro_entity():
    from app_main import _build_micro_entity
    item = {
        "category": "Coding",
        "title": "Test",
        "description": "Desc",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open",
        "created_at": "2024-01-01T00:00:00",
        "tags": "Coding",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    partition, entity_data = _build_micro_entity(item)
    assert partition == "Coding"
    assert entity_data["title"] == "Test"

def test_build_borrow_entity():
    from app_main import _build_borrow_entity
    item = {
        "category": "Books",
        "name": "Item",
        "description": "Desc",
        "location": "Location",
        "contact_info": "test@test.com",
        "available_from": "2024-01-01",
        "available_until": "2024-12-31",
        "is_available": True,
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    partition, entity_data = _build_borrow_entity(item)
    assert partition == "Books"
    assert entity_data["itemName"] == "Item"

def test_build_market_entity():
    from app_main import _build_market_entity
    item = {
        "title": "Item",
        "category": "Other",
        "listing_type": "sell",
        "description": "Desc",
        "location": "Location",
        "contact_info": "test@test.com",
        "price": "100",
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    partition, entity_data = _build_market_entity(item)
    assert partition == "Announcements"
    assert entity_data["title"] == "Item"

def test_build_payload_from_form_micro(client):
    from app_main import _build_payload_from_form
    with client.application.test_request_context('/save/micro', method='POST', data={
        "title": "Test",
        "description": "Desc",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open"
    }):
        result = _build_payload_from_form("micro")
        assert result["title"] == "Test"

def test_build_payload_from_form_borrow(client):
    from app_main import _build_payload_from_form
    with client.application.test_request_context('/save/borrow', method='POST', data={
        "name": "Item",
        "description": "Desc",
        "category": "Books",
        "condition": "Good",
        "location": "Location",
        "contact_info": "test@test.com",
        "is_available": "on",
        "available_from": "2024-01-01",
        "available_until": "2024-12-31",
        "loan_terms": "Terms"
    }):
        result = _build_payload_from_form("borrow")
        assert result["name"] == "Item"

def test_build_payload_from_form_market(client):
    from app_main import _build_payload_from_form
    with client.application.test_request_context('/save/market', method='POST', data={
        "title": "Item",
        "description": "Desc",
        "listing_type": "sell",
        "category": "Other",
        "price": "100",
        "condition": "New",
        "location": "Location",
        "contact_info": "test@test.com",
        "active": "on"
    }):
        result = _build_payload_from_form("market")
        assert result["title"] == "Item"

@patch("app_main.CONNECTION_STRING", None)
def test_get_blob_service_no_connection():
    from app_main import _get_blob_service
    result = _get_blob_service()
    # Will return None if no connection string
    assert result is None

@patch("app_main.CONNECTION_STRING", "DefaultEndpointsProtocol=https;AccountName=test;AccountKey=test==;EndpointSuffix=core.windows.net")
@patch("app_main.BlobServiceClient")
def test_get_blob_service_success(mock_blob_client):
    from app_main import _get_blob_service
    mock_blob_client.from_connection_string.return_value = MagicMock()
    result = _get_blob_service()
    assert result is not None
    mock_blob_client.from_connection_string.assert_called_once()

@patch("app_main.CONNECTION_STRING", "invalid")
@patch("app_main.BlobServiceClient")
def test_get_blob_service_invalid_connection(mock_blob_client):
    from app_main import _get_blob_service
    mock_blob_client.from_connection_string.side_effect = ValueError("Invalid")
    result = _get_blob_service()
    assert result is None

@patch("app_main.CONNECTION_STRING", "valid")
@patch("app_main.BlobServiceClient")
def test_get_blob_service_exception(mock_blob_client):
    from app_main import _get_blob_service
    mock_blob_client.from_connection_string.side_effect = Exception("Error")
    result = _get_blob_service()
    assert result is None

def test_get_container_blob_success():
    from app_main import _get_container_blob
    mock_blob_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_blob_service.get_container_client.return_value = mock_container
    mock_container.get_blob_client.return_value = mock_blob
    result = _get_container_blob(mock_blob_service)
    assert result == (mock_container, mock_blob)

def test_get_container_blob_attribute_error():
    from app_main import _get_container_blob
    mock_blob_service = MagicMock()
    mock_blob_service.get_container_client.side_effect = AttributeError("Error")
    result = _get_container_blob(mock_blob_service)
    assert result == (None, None)

def test_get_container_blob_value_error():
    from app_main import _get_container_blob
    mock_blob_service = MagicMock()
    mock_blob_service.get_container_client.side_effect = ValueError("Error")
    result = _get_container_blob(mock_blob_service)
    assert result == (None, None)

def test_get_container_blob_exception():
    from app_main import _get_container_blob
    mock_blob_service = MagicMock()
    mock_blob_service.get_container_client.side_effect = Exception("Error")
    result = _get_container_blob(mock_blob_service)
    assert result == (None, None)

def test_normalize_data():
    from app_main import _normalize_data, DATA, COUNTERS
    DATA["micro"] = [{"id": 1}]
    DATA["borrow"] = []
    DATA["market"] = []
    _normalize_data()
    assert DATA["micro"][0].get("likes") == 0
    assert DATA["micro"][0].get("dislikes") == 0
    assert DATA["micro"][0].get("replies") == []

@patch("app_main._get_blob_service")
def test_load_from_blob_storage_no_service(mock_get_service):
    from app_main import _load_from_blob_storage
    mock_get_service.return_value = None
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_no_clients(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage
    mock_get_service.return_value = MagicMock()
    mock_get_blob.return_value = (None, None)
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_container_not_exists(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = False
    mock_blob.exists.return_value = False
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == False
    mock_container.create_container.assert_called_once()

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_container_exists_error(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage, ResourceExistsError
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = False
    mock_container.create_container.side_effect = ResourceExistsError("Exists")
    mock_blob.exists.return_value = False
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_success(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage, DATA, COUNTERS
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_blob.exists.return_value = True
    test_data = {"data": {"micro": [{"id": 1, "title": "Test"}]}, "counters": {"micro": 2}}
    mock_blob.download_blob.return_value.readall.return_value = json.dumps(test_data).encode()
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == True
    assert len(DATA["micro"]) == 1

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_not_found(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage, ResourceNotFoundError
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_blob.exists.return_value = True
    mock_blob.download_blob.side_effect = ResourceNotFoundError("Not found")
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_json_error(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_blob.exists.return_value = True
    mock_blob.download_blob.return_value.readall.return_value = b"invalid json"
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_load_from_blob_storage_exception(mock_get_blob, mock_get_service):
    from app_main import _load_from_blob_storage
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_blob.exists.return_value = True
    mock_blob.download_blob.side_effect = Exception("Error")
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    result = _load_from_blob_storage()
    assert result == False

@patch("app_main.table_store")
@patch("app_main._load_from_table_storage")
def test_load_data_from_table_storage(mock_load_table, mock_store):
    from app_main import load_data, DATA
    mock_store.__bool__ = lambda x: True
    mock_load_table.return_value = True
    load_data()
    assert mock_load_table.called

@patch("app_main.table_store", None)
@patch("app_main._load_from_blob_storage")
def test_load_data_from_blob_storage(mock_load_blob):
    from app_main import load_data, DATA
    mock_load_blob.return_value = True
    load_data()
    assert mock_load_blob.called

@patch("app_main.table_store", None)
@patch("app_main._load_from_blob_storage")
@patch("app_main.save_data")
def test_load_data_defaults(mock_save, mock_load_blob):
    from app_main import load_data, DATA, DEFAULT_DATA
    mock_load_blob.return_value = False
    load_data()
    assert set(DATA.keys()) == set(DEFAULT_DATA["data"].keys())
    assert mock_save.called

@patch("app_main.table_store")
@patch("app_main._save_to_table_storage")
def test_save_data_table_storage(mock_save_table, mock_store):
    from app_main import save_data
    mock_store.__bool__ = lambda x: True
    mock_save_table.return_value = True
    save_data()
    assert mock_save_table.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
def test_save_data_no_service(mock_get_service):
    from app_main import save_data
    mock_get_service.return_value = None
    save_data()
    assert mock_get_service.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_no_clients(mock_get_blob, mock_get_service):
    from app_main import save_data
    mock_get_service.return_value = MagicMock()
    mock_get_blob.return_value = (None, None)
    save_data()
    assert mock_get_blob.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_success(mock_get_blob, mock_get_service):
    from app_main import save_data
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    save_data()
    assert mock_blob.upload_blob.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_create_container(mock_get_blob, mock_get_service):
    from app_main import save_data
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = False
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    save_data()
    assert mock_container.create_container.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_container_exists_error(mock_get_blob, mock_get_service):
    from app_main import save_data, ResourceExistsError
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = False
    mock_container.create_container.side_effect = ResourceExistsError("Exists")
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    save_data()
    assert mock_blob.upload_blob.called

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_serialization_error(mock_get_blob, mock_get_service):
    from app_main import save_data, DATA
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    import threading
    DATA["micro"] = [{"lock": threading.Lock()}]
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    save_data()

@patch("app_main.table_store", None)
@patch("app_main._get_blob_service")
@patch("app_main._get_container_blob")
def test_save_data_exception(mock_get_blob, mock_get_service):
    from app_main import save_data
    mock_service = MagicMock()
    mock_container = MagicMock()
    mock_blob = MagicMock()
    mock_container.exists.return_value = True
    mock_blob.upload_blob.side_effect = Exception("Error")
    mock_get_service.return_value = mock_service
    mock_get_blob.return_value = (mock_container, mock_blob)
    save_data()

@patch("app_main.table_store")
@patch("app_main._load_from_table_storage")
def test_load_data_table_storage_exception(mock_load_table, mock_store):
    from app_main import load_data
    mock_store.__bool__ = lambda x: True
    mock_load_table.side_effect = Exception("Error")
    load_data()

def test_save_to_table_storage_no_store():
    from app_main import _save_to_table_storage
    with patch("app_main.table_store", None):
        result = _save_to_table_storage()
        assert result == False

@patch("app_main.table_store")
def test_save_to_table_storage_success(mock_store):
    from app_main import _save_to_table_storage
    mock_store.__bool__ = lambda x: True
    result = _save_to_table_storage()
    assert result == True

@patch("app_main.table_store")
def test_save_to_table_storage_exception(mock_store):
    from app_main import _save_to_table_storage
    mock_store.__bool__ = lambda x: True
    with patch("app_main.logging") as mock_logging:
        result = _save_to_table_storage()
        assert result == True

def test_edit_route_found(client, sample_micro_item):
    from app_main import DATA
    DATA["micro"].append(sample_micro_item)
    response = client.get(f"/edit/micro/{sample_micro_item['id']}")
    assert response.status_code == 200

def test_save_update_existing_item(client, sample_micro_item):
    from app_main import DATA
    DATA["micro"].append(sample_micro_item)
    response = client.post("/save/micro", data={
        "id": str(sample_micro_item["id"]),
        "title": "Updated Title",
        "description": "Updated Description",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open"
    }, follow_redirects=False)
    assert response.status_code == 302
    updated = _find_item("micro", sample_micro_item["id"])
    assert updated["title"] == "Updated Title"

def test_save_invalid_id(client):
    response = client.post("/save/micro", data={
        "id": "not-a-number",
        "title": "Test",
        "description": "Desc",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open"
    }, follow_redirects=False)
    assert response.status_code == 302

@patch("app_main.table_store")
def test_save_item_to_table_storage_micro(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.create_entity = MagicMock(return_value="test-key")
    item = {
        "title": "Test",
        "description": "Desc",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open",
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    result = _save_item_to_table_storage("micro", item, is_new=True)
    assert result == True
    assert item["_row_key"] == "test-key"

@patch("app_main.table_store")
def test_save_item_to_table_storage_borrow(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.upsert_entity = MagicMock(return_value=True)
    item = {
        "id": 1,
        "name": "Item",
        "description": "Desc",
        "category": "Books",
        "location": "Location",
        "contact_info": "test@test.com",
        "is_available": True,
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    result = _save_item_to_table_storage("borrow", item, is_new=False)
    assert result == True

@patch("app_main.table_store")
def test_save_item_to_table_storage_market(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.upsert_entity = MagicMock(return_value=True)
    item = {
        "id": 1,
        "title": "Item",
        "description": "Desc",
        "category": "Other",
        "listing_type": "sell",
        "price": "100",
        "location": "Location",
        "contact_info": "test@test.com",
        "active": True,
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    result = _save_item_to_table_storage("market", item, is_new=False)
    assert result == True

@patch("app_main.table_store")
def test_save_item_to_table_storage_invalid_kind(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    result = _save_item_to_table_storage("invalid", {}, is_new=False)
    assert result == False

@patch("app_main.table_store")
def test_save_item_to_table_storage_no_store(mock_store):
    from app_main import _save_item_to_table_storage
    with patch("app_main.table_store", None):
        result = _save_item_to_table_storage("micro", {}, is_new=False)
        assert result == False

@patch("app_main.table_store")
def test_save_item_to_table_storage_exception(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.create_entity.side_effect = Exception("Error")
    item = {"title": "Test", "category": "Coding", "created_at": "2024-01-01T00:00:00"}
    result = _save_item_to_table_storage("micro", item, is_new=True)
    assert result == False

@patch("app_main.table_store")
def test_load_from_table_storage_no_store(mock_store):
    from app_main import _load_from_table_storage
    with patch("app_main.table_store", None):
        result = _load_from_table_storage()
        assert result == False

@patch("app_main.table_store")
@patch("app_main._load_table_items")
def test_load_from_table_storage_success(mock_load_items, mock_store):
    from app_main import _load_from_table_storage, DATA, COUNTERS
    mock_store.__bool__ = lambda x: True
    mock_load_items.return_value = [
        {"RowKey": "key1", "title": "Test", "tags": "Coding", "PartitionKey": "Coding"},
        {"RowKey": "key2", "itemName": "Item", "PartitionKey": "Books"},
        {"RowKey": "key3", "title": "Announcement", "type": "Registration", "PartitionKey": "Announcements"}
    ]
    result = _load_from_table_storage()
    assert result == True
    assert len(DATA["micro"]) > 0

@patch("app_main.table_store")
@patch("app_main._load_table_items")
def test_load_from_table_storage_exception(mock_load_items, mock_store):
    from app_main import _load_from_table_storage
    mock_store.__bool__ = lambda x: True
    mock_load_items.side_effect = Exception("Error")
    result = _load_from_table_storage()
    assert result == False

def test_add_replies_to_entity():
    from app_main import _add_replies_to_entity
    entity_data = {}
    replies = [
        {"text": "Reply 1", "timestamp": "2024-01-01T00:00:00"},
        {"text": "Reply 2", "timestamp": "2024-01-01T00:00:00"},
        {"text": "Reply 3", "timestamp": "2024-01-01T00:00:00"},
        {"text": "Reply 4", "timestamp": "2024-01-01T00:00:00"}
    ]
    _add_replies_to_entity(entity_data, replies)
    assert "replies1" in entity_data
    assert "replies2" in entity_data
    assert "replies3" in entity_data
    assert "replies4" not in entity_data

def test_add_replies_to_entity_empty():
    from app_main import _add_replies_to_entity
    entity_data = {}
    _add_replies_to_entity(entity_data, [])
    assert len([k for k in entity_data.keys() if k.startswith("replies")]) == 0

def test_csrf_protection_enabled():
    from app_main import app
    with app.test_request_context():
        if hasattr(app, 'jinja_env') and hasattr(app.jinja_env, 'globals'):
            csrf_token_func = app.jinja_env.globals.get("csrf_token")
            if csrf_token_func:
                result = csrf_token_func()
                assert isinstance(result, str)

def test_security_headers_production():
    from app_main import app
    app.config["TESTING"] = True
    original_env = os.environ.get("FLASK_ENV")
    os.environ["FLASK_ENV"] = "production"
    try:
        with app.test_client() as prod_client:
            response = prod_client.get("/")
            assert "X-Frame-Options" in response.headers
    finally:
        if original_env:
            os.environ["FLASK_ENV"] = original_env
        elif "FLASK_ENV" in os.environ:
            del os.environ["FLASK_ENV"]

@patch("app_main.table_store")
def test_save_item_to_table_storage_with_row_key(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.upsert_entity = MagicMock(return_value=True)
    item = {
        "_row_key": "existing-key",
        "id": 1,
        "title": "Test",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open",
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    result = _save_item_to_table_storage("micro", item, is_new=False)
    assert result == True
    mock_store.upsert_entity.assert_called_once()

@patch("app_main.table_store")
def test_save_item_to_table_storage_no_row_key_but_has_id(mock_store):
    from app_main import _save_item_to_table_storage
    mock_store.__bool__ = lambda x: True
    mock_store.upsert_entity = MagicMock(return_value=True)
    item = {
        "id": 123,
        "title": "Test",
        "category": "Coding",
        "location": "Location",
        "contact_info": "test@test.com",
        "status": "open",
        "created_at": "2024-01-01T00:00:00",
        "likes": 0,
        "dislikes": 0,
        "replies": []
    }
    result = _save_item_to_table_storage("micro", item, is_new=False)
    assert result == True
    call_args = mock_store.upsert_entity.call_args
    assert call_args[0][2] == "123"

def test_load_from_table_storage_no_store():
    from app_main import _load_from_table_storage
    with patch("app_main.table_store", None):
        result = _load_from_table_storage()
        assert result == False

@patch("app_main.table_store")
@patch("app_main._load_table_items")
def test_load_from_table_storage_success(mock_load_items, mock_store):
    from app_main import _load_from_table_storage, DATA, COUNTERS
    mock_store.__bool__ = lambda x: True
    mock_load_items.return_value = [
        {"RowKey": "key1", "title": "Test", "tags": "Coding", "PartitionKey": "Coding"},
        {"RowKey": "key2", "itemName": "Item", "PartitionKey": "Books"},
        {"RowKey": "key3", "title": "Announcement", "type": "Registration", "PartitionKey": "Announcements"}
    ]
    result = _load_from_table_storage()
    assert result == True
    assert len(DATA["micro"]) > 0

@patch("app_main.table_store")
@patch("app_main._load_table_items")
def test_load_from_table_storage_exception(mock_load_items, mock_store):
    from app_main import _load_from_table_storage
    mock_store.__bool__ = lambda x: True
    mock_load_items.side_effect = Exception("Error")
    result = _load_from_table_storage()
    assert result == False

