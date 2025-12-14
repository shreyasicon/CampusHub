import pytest
import os
import json
from unittest.mock import Mock, patch, MagicMock
from flask import Flask

os.environ["FLASK_SECRET_KEY"] = "test-secret-key"
os.environ["FLASK_ENV"] = "test"
os.environ.pop("AZURE_STORAGE_CONNECTION_STRING", None)
os.environ.pop("AZURE_TABLE_CONN", None)

from app_main import (
    _update_existing_item, _create_new_item, _load_table_items,
    _convert_help_item, _convert_exchange_item, _convert_announcement_item,
    _parse_replies_from_entity, DATA, COUNTERS, _now
)

@pytest.fixture(autouse=True, scope="function")
def reset_data_additional():
    with patch("app_main.save_data"), \
         patch("app_main.table_store", None):
        DATA["micro"] = []
        DATA["borrow"] = []
        DATA["market"] = []
        yield
        DATA["micro"] = []
        DATA["borrow"] = []
        DATA["market"] = []

def test_update_existing_item_not_found():
    DATA["micro"] = []
    result = _update_existing_item("micro", 99999, {"title": "Test"})
    assert result == False

def test_update_existing_item_success():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    item = {"id": 1, "title": "Original", "likes": 5, "dislikes": 2, "replies": []}
    DATA["micro"] = [item.copy()]
    result = _update_existing_item("micro", 1, {"title": "Updated"})
    assert result == True
    updated_item = DATA["micro"][0] if DATA["micro"] else None
    assert updated_item is not None
    assert updated_item["title"] == "Updated"
    assert updated_item["likes"] == 5

@patch("app_main.table_store")
def test_update_existing_item_with_table_storage(mock_store):
    mock_store.__bool__ = lambda x: True
    mock_store.upsert_entity = MagicMock(return_value=True)
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    item = {"id": 1, "title": "Original", "likes": 0, "dislikes": 0, "replies": []}
    DATA["micro"] = [item]
    result = _update_existing_item("micro", 1, {"title": "Updated"})
    assert result == True
    assert mock_store.upsert_entity.called

@patch("app_main.table_store")
def test_create_new_item_with_table_storage(mock_store):
    mock_store.__bool__ = lambda x: True
    mock_store.create_entity = MagicMock(return_value="test-key")
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    initial_count = len(DATA["micro"])
    payload = {"title": "Test", "category": "Coding", "location": "", "contact_info": "", "status": "open"}
    _create_new_item("micro", payload, _now())
    assert len(DATA["micro"]) == initial_count + 1
    assert mock_store.create_entity.called

def test_load_table_items_partition_exception():
    with patch("app_main.table_store") as mock_store:
        mock_store.__bool__ = lambda x: True
        mock_store.query_all = MagicMock(side_effect=Exception("Error"))
        mock_store.query_by_partition = MagicMock(side_effect=Exception("Error"))
        result = _load_table_items("TestTable", ["Partition1"])
        assert isinstance(result, list)

def test_convert_help_item_no_tags():
    item = {
        "RowKey": "test-key",
        "title": "Test",
        "PartitionKey": "Coding",
        "createdAt": "2024-01-01T00:00:00"
    }
    result = _convert_help_item(item, 0)
    assert result["category"] == "Coding"

def test_convert_exchange_item_unavailable():
    item = {
        "RowKey": "test-key",
        "itemName": "Item",
        "status": "unavailable",
        "createdAt": "2024-01-01T00:00:00"
    }
    result = _convert_exchange_item(item, 0)
    assert result["is_available"] == False

def test_convert_announcement_item_no_type():
    item = {
        "RowKey": "test-key",
        "title": "Test",
        "createdAt": "2024-01-01T00:00:00"
    }
    result = _convert_announcement_item(item, 0)
    assert result["category"] == "Other"

def test_parse_replies_from_entity_no_created_at():
    entity = {
        "replies1": json.dumps({"text": "Reply 1"})
    }
    result = _parse_replies_from_entity(entity)
    assert len(result) == 1
    assert "timestamp" in result[0]

def test_parse_replies_from_entity_text_only():
    entity = {
        "replies1": json.dumps({"text": "Reply 1", "createdAt": "2024-01-01T00:00:00"})
    }
    result = _parse_replies_from_entity(entity)
    assert len(result) == 1
    assert result[0]["text"] == "Reply 1"
