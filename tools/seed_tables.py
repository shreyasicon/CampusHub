#!/usr/bin/env python3
from datetime import datetime, timezone
from app.table_client import TableStore
import json

TEST_EMAIL = "test@gmail.com"
ts = TableStore()

hb_data = {
    "title": "Need help debugging Python code",
    "description": "Describe the request, context",
    "location": "Reception",
    "contact": TEST_EMAIL,
    "status": "open",
    "createdAt": datetime.now(timezone.utc).isoformat(),
    "tags": "Coding",
    "replies1": json.dumps({"author":"Student A","text":"I can help","createdAt": datetime.now(timezone.utc).isoformat()}),
    "replies2": "",
    "replies3": ""
}
hb_row = ts.create_entity("HelpBoard", partition=hb_data["tags"], row_key=None, data=hb_data)
print("HelpBoard row created:", hb_row)

ez_data = {
    "itemName": "Oscilloscope kit",
    "category": "Books",
    "description": "Includes probe, leads. Usage: electronics lab.",
    "location": "Reception",
    "contact": TEST_EMAIL,
    "availableFrom": "2025-11-25",
    "availableUntil": "2025-11-29",
    "status": "available",
    "createdAt": datetime.now(timezone.utc).isoformat(),
    "replies1": "",
    "replies2": "",
    "replies3": ""
}
ez_row = ts.create_entity("ExchangeZone", partition=ez_data["category"], row_key=None, data=ez_data)
print("ExchangeZone row created:", ez_row)

ann_data = {
    "title": "Announcement Title",
    "type": "General",
    "description": "Details about the announcement",
    "location": "Reception",
    "contact": TEST_EMAIL,
    "createdAt": datetime.now(timezone.utc).isoformat(),
    "replies1": json.dumps({"author":"Admin","text":"Welcome","createdAt": datetime.now(timezone.utc).isoformat()}),
    "replies2": json.dumps({"author":"Student B","text":"Thanks!","createdAt": datetime.now(timezone.utc).isoformat()}),
    "replies3": ""
}
ann_row = ts.create_entity("Announcements", partition="Announcements", row_key=None, data=ann_data)
print("Announcements row created:", ann_row)

print("Seeding done.")