import pytest
import os
from unittest.mock import patch

os.environ["FLASK_SECRET_KEY"] = "test-secret-key"
os.environ["FLASK_ENV"] = "test"
os.environ.pop("AZURE_STORAGE_CONNECTION_STRING", None)
os.environ.pop("AZURE_TABLE_CONN", None)
os.environ.pop("AZURE_STORAGE_ACCOUNT", None)

from app.crud_operations import (
    create_help_item,
    create_exchange_item,
    create_announcement_item,
    get_item,
    update_item,
    delete_item,
    list_items,
    add_reply,
    increment_likes,
    increment_dislikes
)
from app_main import DATA, COUNTERS

@pytest.fixture(autouse=True, scope="function")
def reset_data():
    with patch("app.crud_operations.save_data"), \
         patch("app_main.save_data"), \
         patch("app_main.table_store", None):
        DATA["micro"] = []
        DATA["borrow"] = []
        DATA["market"] = []
        yield
        DATA["micro"] = []
        DATA["borrow"] = []
        DATA["market"] = []

def test_create_help_item():
    item = create_help_item(
        title="Test Help",
        description="Test Description",
        category="Coding",
        location="Location",
        contact_info="test@test.com",
        status="open"
    )
    assert item["id"] == 1
    assert item["title"] == "Test Help"
    assert item["description"] == "Test Description"
    assert item["category"] == "Coding"
    assert item["likes"] == 0
    assert item["dislikes"] == 0
    assert len(DATA["micro"]) == 1
    assert DATA["micro"][0] == item

def test_create_help_item_defaults():
    item = create_help_item(
        title="Test",
        description="Desc"
    )
    assert item["category"] == "Other"
    assert item["status"] == "open"
    assert item["location"] == ""
    assert item["contact_info"] == ""

def test_create_exchange_item():
    DATA["borrow"] = []
    COUNTERS["borrow"] = 1
    item = create_exchange_item(
        name="Test Item",
        description="Test Description",
        category="Books",
        condition="Good",
        location="Location",
        contact_info="test@test.com",
        is_available=True,
        available_from="2024-01-01",
        available_until="2024-12-31",
        loan_terms="Terms"
    )
    assert item["id"] == 1
    assert item["name"] == "Test Item"
    assert item["category"] == "Books"
    assert item["is_available"] == True
    assert len(DATA["borrow"]) == 1

def test_create_exchange_item_defaults():
    item = create_exchange_item(
        name="Test",
        description="Desc"
    )
    assert item["category"] == "Other"
    assert item["is_available"] == True
    assert item["condition"] == ""

def test_create_announcement_item():
    DATA["market"] = []
    COUNTERS["market"] = 1
    item = create_announcement_item(
        title="Test Announcement",
        description="Test Description",
        listing_type="sell",
        category="Other",
        price="100",
        condition="New",
        location="Location",
        contact_info="test@test.com",
        active=True
    )
    assert item["id"] == 1
    assert item["title"] == "Test Announcement"
    assert item["listing_type"] == "sell"
    assert item["active"] == True
    assert len(DATA["market"]) == 1

def test_create_announcement_item_defaults():
    item = create_announcement_item(
        title="Test",
        description="Desc"
    )
    assert item["listing_type"] == "sell"
    assert item["category"] == "Other"
    assert item["active"] == True
    assert item["price"] == ""

def test_get_item_found():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Test", description="Desc")
    item = get_item("micro", created["id"])
    assert item is not None
    assert item["id"] == created["id"]
    assert item["title"] == "Test"

def test_get_item_not_found():
    item = get_item("micro", 99999)
    assert item is None

def test_get_item_invalid_kind():
    item = get_item("invalid", 1)
    assert item is None

def test_update_item():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Original", description="Original Desc")
    updated = update_item("micro", created["id"], title="Updated", description="Updated Desc")
    assert updated is not None
    assert updated["title"] == "Updated"
    assert updated["description"] == "Updated Desc"
    assert updated["id"] == created["id"]
    item = get_item("micro", created["id"])
    assert item["title"] == "Updated"

def test_update_item_not_found():
    updated = update_item("micro", 99999, title="Updated")
    assert updated is None

def test_update_item_invalid_kind():
    updated = update_item("invalid", 1, title="Updated")
    assert updated is None

def test_delete_item():
    created = create_help_item(title="Test", description="Desc")
    item_id = created["id"]
    result = delete_item("micro", item_id)
    assert result == True
    assert get_item("micro", item_id) is None
    assert len(DATA["micro"]) == 0

def test_delete_item_not_found():
    result = delete_item("micro", 99999)
    assert result == False

def test_delete_item_invalid_kind():
    result = delete_item("invalid", 1)
    assert result == False

def test_list_items():
    create_help_item(title="Item 1", description="Desc 1", category="Coding")
    create_help_item(title="Item 2", description="Desc 2", category="Tutoring")
    create_help_item(title="Item 3", description="Desc 3", category="Coding")
    
    all_items = list_items("micro")
    assert len(all_items) == 3
    
    coding_items = list_items("micro", category="Coding")
    assert len(coding_items) == 2
    assert all(item["category"] == "Coding" for item in coding_items)

def test_list_items_empty():
    items = list_items("micro")
    assert items == []

def test_list_items_invalid_kind():
    items = list_items("invalid")
    assert items == []

def test_add_reply():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Test", description="Desc")
    result = add_reply("micro", created["id"], "Test reply")
    assert result == True
    
    item = get_item("micro", created["id"])
    assert item is not None
    assert len(item["replies"]) == 1
    assert item["replies"][0]["text"] == "Test reply"
    assert "timestamp" in item["replies"][0]

def test_add_reply_not_found():
    result = add_reply("micro", 99999, "Test reply")
    assert result == False

def test_add_multiple_replies():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Test", description="Desc")
    add_reply("micro", created["id"], "Reply 1")
    add_reply("micro", created["id"], "Reply 2")
    add_reply("micro", created["id"], "Reply 3")
    
    item = get_item("micro", created["id"])
    assert item is not None
    assert len(item["replies"]) == 3

def test_increment_likes():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Test", description="Desc")
    likes = increment_likes("micro", created["id"])
    assert likes == 1
    item = get_item("micro", created["id"])
    assert item is not None
    assert item["likes"] == 1
    likes = increment_likes("micro", created["id"])
    assert likes == 2
    assert item["likes"] == 2

def test_increment_likes_not_found():
    likes = increment_likes("micro", 99999)
    assert likes is None

def test_increment_dislikes():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    created = create_help_item(title="Test", description="Desc")
    dislikes = increment_dislikes("micro", created["id"])
    assert dislikes == 1
    
    item = get_item("micro", created["id"])
    assert item is not None
    assert item["dislikes"] == 1

def test_increment_dislikes_not_found():
    dislikes = increment_dislikes("micro", 99999)
    assert dislikes is None

def test_full_crud_workflow():
    DATA["micro"] = []
    COUNTERS["micro"] = 1
    item = create_help_item(
        title="Workflow Test",
        description="Testing full workflow",
        category="Coding"
    )
    item_id = item["id"]
    retrieved = get_item("micro", item_id)
    assert retrieved is not None
    assert retrieved["title"] == "Workflow Test"
    updated = update_item("micro", item_id, title="Updated Title")
    assert updated is not None
    assert updated["title"] == "Updated Title"
    increment_likes("micro", item_id)
    add_reply("micro", item_id, "Test reply")
    final = get_item("micro", item_id)
    assert final is not None
    assert final["title"] == "Updated Title"
    assert final["likes"] == 1
    assert len(final["replies"]) == 1
    deleted = delete_item("micro", item_id)
    assert deleted == True
    assert get_item("micro", item_id) is None

