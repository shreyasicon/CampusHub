# Programmatic CRUD operations for Campus Hub
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import logging

from app_main import (
    DATA, COUNTERS, DATA_LOCK, _now, _modify_counter, 
    _find_item, _save_item_to_table_storage, save_data, table_store
)

def create_help_item(
    title: str,
    description: str,
    category: str = "Other",
    location: str = "",
    contact_info: str = "",
    status: str = "open"
) -> Dict[str, Any]:
    # Create a new help board item
    with DATA_LOCK:
        new_id = _modify_counter("micro")
        created_at = _now()
        item = {
            "id": new_id,
            "title": title,
            "description": description,
            "category": category,
            "location": location,
            "contact_info": contact_info,
            "status": status,
            "created_at": created_at,
            "likes": 0,
            "dislikes": 0,
            "replies": []
        }
        DATA["micro"].append(item)
        if table_store:
            _save_item_to_table_storage("micro", item, is_new=True)
        save_data()
        logging.info("Created help item id=%s programmatically", new_id)
        return item


def create_exchange_item(
    name: str,
    description: str,
    category: str = "Other",
    condition: str = "",
    location: str = "",
    contact_info: str = "",
    is_available: bool = True,
    available_from: str = "",
    available_until: str = "",
    loan_terms: str = ""
) -> Dict[str, Any]:
    # Create a new exchange zone item
    with DATA_LOCK:
        new_id = _modify_counter("borrow")
        created_at = _now()
        item = {
            "id": new_id,
            "name": name,
            "description": description,
            "category": category,
            "condition": condition,
            "location": location,
            "contact_info": contact_info,
            "is_available": is_available,
            "available_from": available_from,
            "available_until": available_until,
            "loan_terms": loan_terms,
            "created_at": created_at,
            "likes": 0,
            "dislikes": 0,
            "replies": []
        }
        DATA["borrow"].append(item)
        if table_store:
            _save_item_to_table_storage("borrow", item, is_new=True)
        save_data()
        logging.info("Created exchange item id=%s programmatically", new_id)
        return item


def create_announcement_item(
    title: str,
    description: str,
    listing_type: str = "sell",
    category: str = "Other",
    price: str = "",
    condition: str = "",
    location: str = "",
    contact_info: str = "",
    active: bool = True
) -> Dict[str, Any]:
    # Create a new announcement/marketplace item
    with DATA_LOCK:
        new_id = _modify_counter("market")
        created_at = _now()
        item = {
            "id": new_id,
            "title": title,
            "description": description,
            "listing_type": listing_type,
            "category": category,
            "price": price,
            "condition": condition,
            "location": location,
            "contact_info": contact_info,
            "active": active,
            "created_at": created_at,
            "likes": 0,
            "dislikes": 0,
            "replies": []
        }
        DATA["market"].append(item)
        if table_store:
            _save_item_to_table_storage("market", item, is_new=True)
        save_data()
        logging.info("Created announcement item id=%s programmatically", new_id)
        return item


def get_item(kind: str, item_id: int) -> Optional[Dict[str, Any]]:
    # Get an item by kind and id
    if kind not in DATA:
        return None
    return _find_item(kind, item_id)


def update_item(
    kind: str,
    item_id: int,
    **updates: Any
) -> Optional[Dict[str, Any]]:
    # Update an existing item
    if kind not in DATA:
        return None
    
    with DATA_LOCK:
        item = _find_item(kind, item_id)
        if not item:
            return None
        
        for key, value in updates.items():
            if key in item:
                item[key] = value
        
        if table_store:
            _save_item_to_table_storage(kind, item, is_new=False)
        save_data()
        logging.info("Updated item id=%s in %s programmatically", item_id, kind)
        return item


def delete_item(kind: str, item_id: int) -> bool:
    # Delete an item
    if kind not in DATA:
        return False
    
    with DATA_LOCK:
        before = len(DATA[kind])
        DATA[kind] = [x for x in DATA[kind] if x.get("id") != item_id]
        after = len(DATA[kind])
        
        if before == after:
            return False
        
        save_data()
        logging.info("Deleted item id=%s from %s programmatically", item_id, kind)
        return True


def list_items(kind: str, category: Optional[str] = None) -> List[Dict[str, Any]]:
    # List items, optionally filtered by category
    if kind not in DATA:
        return []
    
    items = DATA[kind]
    if category:
        items = [item for item in items if item.get("category") == category]
    
    return items


def add_reply(kind: str, item_id: int, reply_text: str) -> bool:
    # Add a reply to an item
    if kind not in DATA:
        return False
    
    with DATA_LOCK:
        item = _find_item(kind, item_id)
        if not item:
            return False
        
        item.setdefault("replies", []).append({
            "text": reply_text,
            "timestamp": _now()
        })
        save_data()
        logging.info("Added reply to item id=%s in %s programmatically", item_id, kind)
        return True


def increment_likes(kind: str, item_id: int) -> Optional[int]:
    # Increment likes for an item
    if kind not in DATA:
        return None
    
    with DATA_LOCK:
        item = _find_item(kind, item_id)
        if not item:
            return None
        
        item.setdefault("likes", 0)
        item["likes"] += 1
        save_data()
        logging.info("Incremented likes for item id=%s in %s programmatically", item_id, kind)
        return item["likes"]


def increment_dislikes(kind: str, item_id: int) -> Optional[int]:
    # Increment dislikes for an item
    if kind not in DATA:
        return None
    
    with DATA_LOCK:
        item = _find_item(kind, item_id)
        if not item:
            return None
        
        item.setdefault("dislikes", 0)
        item["dislikes"] += 1
        save_data()
        logging.info("Incremented dislikes for item id=%s in %s programmatically", item_id, kind)
        return item["dislikes"]

