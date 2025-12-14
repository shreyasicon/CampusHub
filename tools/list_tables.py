import os
from azure.data.tables import TableClient

conn = os.environ.get("AZURE_TABLE_CONN")
if not conn:
    raise SystemExit("Set AZURE_TABLE_CONN in environment")

def show_first(table_name, n=10):
    tc = TableClient.from_connection_string(conn, table_name=table_name)
    print(f"--- {table_name} (first {n}) ---")
    i = 0
    for e in tc.list_entities():
        print({k: e[k] for k in e.keys() if k in ('PartitionKey','RowKey','title','itemName','description','createdAt','status','likes')})
        i += 1
        if i >= n:
            break
    print()

for t in ("HelpBoard","ExchangeZone","Announcements"):
    show_first(t, n=10)