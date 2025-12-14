from typing import Optional, List, Dict
import uuid
import os

from azure.data.tables import TableServiceClient, TableClient
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError

def _table_service_from_env():
    conn = os.getenv("AZURE_TABLE_CONN")
    if conn:
        try:
            return TableServiceClient.from_connection_string(conn)
        except Exception as e:
            import logging
            logging.error("Failed to create TableServiceClient from connection string: %s", e)
            raise
    account = os.getenv("AZURE_STORAGE_ACCOUNT")
    if not account:
        raise ValueError("Set AZURE_TABLE_CONN or AZURE_STORAGE_ACCOUNT")
    try:
        from azure.identity import DefaultAzureCredential
        account_url = f"https://{account}.table.core.windows.net"
        return TableServiceClient(account_url=account_url, credential=DefaultAzureCredential())
    except Exception as e:
        import logging
        logging.error("Failed to create TableServiceClient with Managed Identity: %s", e)
        raise


class TableStore:
    def __init__(self):
        self.service = _table_service_from_env()

    def ensure_table(self, table_name: str):
        try:
            self.service.create_table(table_name)
        except ResourceExistsError:
            pass
        except Exception as e:
            import logging
            logging.warning("Table creation check failed (may not exist yet): %s", e)
        return self.service.get_table_client(table_name)

    def create_entity(self, table_name: str, partition: str, row_key: Optional[str], data: Dict):
        tc = self.ensure_table(table_name)
        if not row_key:
            row_key = str(uuid.uuid4())
        entity = {"PartitionKey": partition, "RowKey": row_key}
        entity.update(data)
        entity.setdefault("likes", 0)
        tc.create_entity(entity)
        return row_key

    def upsert_entity(self, table_name: str, partition: str, row_key: str, data: Dict):
        tc = self.ensure_table(table_name)
        entity = {"PartitionKey": partition, "RowKey": row_key}
        entity.update(data)
        entity.setdefault("likes", 0)
        tc.upsert_entity(entity)
        return True

    def get_entity(self, table_name: str, partition: str, row_key: str) -> Optional[Dict]:
        tc = self.ensure_table(table_name)
        try:
            e = tc.get_entity(partition_key=partition, row_key=row_key)
            return dict(e)
        except ResourceNotFoundError:
            return None
        except (ValueError, KeyError, AttributeError) as e:
            return None
        except Exception as e:
            import logging
            logging.error("Unexpected error getting entity: %s", e)
            return None

    def query_by_partition(self, table_name: str, partition: str, top: int = 100) -> List[Dict]:
        tc = self.ensure_table(table_name)
        items = tc.query_entities(query_filter=f"PartitionKey eq '{partition}'", results_per_page=top)
        return [dict(i) for i in items]
    
    def query_all(self, table_name: str, top: int = 1000) -> List[Dict]:
        tc = self.ensure_table(table_name)
        items = []
        try:
            entities = tc.list_entities()
            count = 0
            for entity in entities:
                if count >= top:
                    break
                items.append(dict(entity))
                count += 1
        except Exception as e:
            import logging
            logging.error("Error querying all entities: %s", e)
        return items

    def increment_likes(self, table_name: str, partition: str, row_key: str) -> int:
        tc = self.ensure_table(table_name)
        entity = tc.get_entity(partition_key=partition, row_key=row_key)
        likes_value = entity.get("likes", 0)
        if likes_value is None:
            likes_value = 0
        likes = int(likes_value)
        likes += 1
        entity["likes"] = likes
        tc.upsert_entity(entity)
        return likes