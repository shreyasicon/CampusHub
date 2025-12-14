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

# Create a help board item
help_item = create_help_item(
    title="Need help with Python",
    description="I'm learning Python and need help with decorators",
    category="Coding",
    location="Library",
    contact_info="student@university.edu",
    status="open"
)
print(f"Created help item with ID: {help_item['id']}")

# Create an exchange zone item
exchange_item = create_exchange_item(
    name="Calculus Textbook",
    description="Calculus 101 textbook, good condition",
    category="Books",
    condition="Good",
    location="Dorm A",
    contact_info="student@university.edu",
    is_available=True,
    available_from="2024-01-01",
    available_until="2024-12-31",
    loan_terms="Return within 2 weeks"
)
print(f"Created exchange item with ID: {exchange_item['id']}")

# Create an announcement
announcement = create_announcement_item(
    title="Spring Festival Registration",
    description="Register now for the annual spring festival",
    listing_type="sell",
    category="Registration",
    price="Free",
    location="Main Hall",
    contact_info="events@university.edu",
    active=True
)
print(f"Created announcement with ID: {announcement['id']}")

# Get an item by ID
retrieved = get_item("micro", help_item["id"])
print(f"Retrieved item: {retrieved['title']}")

# Update an item
updated = update_item(
    "micro",
    help_item["id"],
    title="Need help with Python (Updated)",
    description="I'm learning Python and need help with decorators and generators"
)
print(f"Updated item: {updated['title']}")

# List all items
all_help_items = list_items("micro")
print(f"Total help items: {len(all_help_items)}")

#List items by category
coding_items = list_items("micro", category="Coding")
print(f"Coding help items: {len(coding_items)}")

# Add a reply to an item
add_reply("micro", help_item["id"], "I can help! Contact me at tutor@university.edu")
item_with_reply = get_item("micro", help_item["id"])
print(f"Item has {len(item_with_reply['replies'])} reply(ies)")

# Increment likes
likes_count = increment_likes("micro", help_item["id"])
print(f"Item now has {likes_count} likes")

# Increment dislikes
dislikes_count = increment_dislikes("micro", help_item["id"])
print(f"Item now has {dislikes_count} dislikes")

# Full CRUD workflow
# Create
new_item = create_help_item(
    title="Workflow Test",
    description="Testing complete workflow",
    category="Tutoring"
)
item_id = new_item["id"]

# Read
item = get_item("micro", item_id)
print(f"Created: {item['title']}")

# Update
updated_item = update_item("micro", item_id, title="Updated Workflow Test")
print(f"Updated: {updated_item['title']}")

# Add interactions
increment_likes("micro", item_id)
add_reply("micro", item_id, "This is a test reply")

# Read again to verify
final_item = get_item("micro", item_id)
print(f"Final state - Title: {final_item['title']}, Likes: {final_item['likes']}, Replies: {len(final_item['replies'])}")

# Delete
deleted = delete_item("micro", item_id)
print(f"Deleted: {deleted}")
print(f"Item still exists: {get_item('micro', item_id) is not None}")