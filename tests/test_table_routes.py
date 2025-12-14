import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from flask import Flask

import os
os.environ.pop("AZURE_TABLE_CONN", None)
os.environ.pop("AZURE_STORAGE_ACCOUNT", None)

@pytest.fixture
def client():
    from app_main import app
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

@pytest.fixture
def mock_table_store():
    mock_store = MagicMock()
    mock_entity = {
        "PartitionKey": "General",
        "RowKey": "test-key",
        "title": "Test",
        "replies1": json.dumps({"author": "user", "text": "reply1"}),
        "replies2": "",
        "replies3": ""
    }
    mock_store.get_entity = MagicMock(return_value=mock_entity)
    mock_store.create_entity = MagicMock(return_value="new-row-key")
    mock_store.upsert_entity = MagicMock(return_value=True)
    mock_store.query_by_partition = MagicMock(return_value=[mock_entity])
    return mock_store

def test_location():
    from app.table_routes import _location
    assert _location("Test") == "Test"
    assert _location(None) == "Reception"
    assert _location("") == "Reception"

def test_make_reply():
    from app.table_routes import _make_reply
    result = _make_reply("author1", "text1")
    data = json.loads(result)
    assert data["author"] == "author1"
    assert data["text"] == "text1"
    assert "createdAt" in data

def test_create_empty_reply_slots():
    from app.table_routes import _create_empty_reply_slots
    result = _create_empty_reply_slots()
    assert "replies1" in result
    assert "replies2" in result
    assert "replies3" in result
    assert result["replies1"] == ""
    assert result["replies2"] == ""
    assert result["replies3"] == ""

def test_read_replies_from_entity():
    from app.table_routes import _read_replies_from_entity
    entity = {
        "replies1": json.dumps({"author": "user1", "text": "reply1"}),
        "replies2": json.dumps({"author": "user2", "text": "reply2"}),
        "replies3": ""
    }
    result = _read_replies_from_entity(entity)
    assert len(result) == 2
    assert result[0]["author"] == "user1"
    assert result[1]["author"] == "user2"

def test_read_replies_from_entity_invalid_json():
    from app.table_routes import _read_replies_from_entity
    entity = {
        "replies1": "invalid json",
        "replies2": "",
        "replies3": ""
    }
    result = _read_replies_from_entity(entity)
    assert len(result) == 1
    assert result[0]["text"] == "invalid json"

@patch("app.table_routes.get_table_store")
def test_help_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/help/add", json={
        "title": "Test Help",
        "description": "Test Description",
        "category": "Coding",
        "location": "Location",
        "contact": "test@test.com",
        "status": "open"
    })
    assert response.status_code == 201
    data = json.loads(response.data)
    assert "rowKey" in data

@patch("app.table_routes.get_table_store")
def test_help_list(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.get("/api/help/list/General")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert isinstance(data, list)

@patch("app.table_routes.get_table_store")
def test_help_reply_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/help/reply", json={
        "partition": "General",
        "rowKey": "test-key",
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 201

@patch("app.table_routes.get_table_store")
def test_help_reply_add_missing_fields(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/help/reply", json={
        "partition": "General"
    })
    assert response.status_code == 400

@patch("app.table_routes.get_table_store")
def test_help_reply_add_not_found(mock_get_store, client, mock_table_store):
    mock_table_store.get_entity = MagicMock(return_value=None)
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/help/reply", json={
        "partition": "General",
        "rowKey": "nonexistent",
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 404

@patch("app.table_routes.get_table_store")
def test_help_reply_add_full_slots(mock_get_store, client, mock_table_store):
    mock_entity = {
        "PartitionKey": "General",
        "RowKey": "test-key",
        "replies1": "filled",
        "replies2": "filled",
        "replies3": "filled"
    }
    mock_table_store.get_entity = MagicMock(return_value=mock_entity)
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/help/reply", json={
        "partition": "General",
        "rowKey": "test-key",
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 409

@patch("app.table_routes.get_table_store")
def test_exchange_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/exchange/add", json={
        "itemName": "Test Item",
        "description": "Description",
        "category": "Books",
        "location": "Location",
        "contact": "test@test.com",
        "availableFrom": "2024-01-01",
        "availableUntil": "2024-12-31",
        "status": "available"
    })
    assert response.status_code == 201

@patch("app.table_routes.get_table_store")
def test_exchange_list(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.get("/api/exchange/list/Books")
    assert response.status_code == 200

@patch("app.table_routes.get_table_store")
def test_exchange_reply_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/exchange/reply", json={
        "partition": "Books",
        "rowKey": "test-key",
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 201

@patch("app.table_routes.get_table_store")
def test_announcements_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/announcements/add", json={
        "title": "Test Announcement",
        "type": "Registration",
        "description": "Description",
        "location": "Location",
        "contact": "test@test.com"
    })
    assert response.status_code == 201

@patch("app.table_routes.get_table_store")
def test_announcements_list(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.get("/api/announcements/list")
    assert response.status_code == 200

@patch("app.table_routes.get_table_store")
def test_announcements_reply_add(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/announcements/reply", json={
        "rowKey": "test-key",
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 201

@patch("app.table_routes.get_table_store")
def test_announcements_reply_add_missing_rowkey(mock_get_store, client, mock_table_store):
    mock_get_store.return_value = mock_table_store
    response = client.post("/api/announcements/reply", json={
        "author": "testuser",
        "text": "Test reply"
    })
    assert response.status_code == 400

def test_add_reply_to_entity_no_rowkey():
    from app.table_routes import _add_reply_to_entity
    with patch("app.table_routes.get_table_store") as mock_get:
        result = _add_reply_to_entity("Table", "Partition", "", "author", "text")
        assert result[0] == False
        assert result[2] == 400

def test_add_reply_to_entity_no_text():
    from app.table_routes import _add_reply_to_entity
    with patch("app.table_routes.get_table_store") as mock_get:
        result = _add_reply_to_entity("Table", "Partition", "rowkey", "author", "")
        assert result[0] == False
        assert result[2] == 400

@patch("app.table_routes.get_table_store")
def test_list_entities_with_replies(mock_get_store, client, mock_table_store):
    from app.table_routes import _list_entities_with_replies
    mock_get_store.return_value = mock_table_store
    mock_table_store.query_by_partition.return_value = [
        {"PartitionKey": "General", "RowKey": "key1", "replies1": json.dumps({"text": "reply1"})}
    ]
    with client.application.app_context():
        result = _list_entities_with_replies("HelpBoard", "General")
        assert result[1] == 200

def test_read_replies_from_entity_empty():
    from app.table_routes import _read_replies_from_entity
    entity = {}
    result = _read_replies_from_entity(entity)
    assert result == []

def test_read_replies_from_entity_none_values():
    from app.table_routes import _read_replies_from_entity
    entity = {
        "replies1": None,
        "replies2": "",
        "replies3": ""
    }
    result = _read_replies_from_entity(entity)
    assert result == []

@patch("app.table_routes.get_table_store")
def test_help_add_missing_fields(mock_get_store, mock_table_store):
    mock_get_store.return_value = mock_table_store
    from app.table_routes import help_add
    from flask import Flask
    app = Flask(__name__)
    with app.test_request_context('/api/help/add', method='POST', json={}):
        response = help_add()
        assert response[1] == 201  # Should still create with defaults

@patch("app.table_routes.get_table_store")
def test_exchange_add_missing_fields(mock_get_store, mock_table_store):
    mock_get_store.return_value = mock_table_store
    from app.table_routes import exchange_add
    from flask import Flask
    app = Flask(__name__)
    with app.test_request_context('/api/exchange/add', method='POST', json={}):
        response = exchange_add()
        assert response[1] == 201

@patch("app.table_routes.get_table_store")
def test_announcements_add_missing_fields(mock_get_store, mock_table_store):
    mock_get_store.return_value = mock_table_store
    from app.table_routes import announcements_add
    from flask import Flask
    app = Flask(__name__)
    with app.test_request_context('/api/announcements/add', method='POST', json={}):
        response = announcements_add()
        assert response[1] == 201

