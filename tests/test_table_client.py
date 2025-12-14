import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError

os.environ.pop("AZURE_TABLE_CONN", None)
os.environ.pop("AZURE_STORAGE_ACCOUNT", None)

def test_table_service_from_env_connection_string():
    with patch.dict(os.environ, {"AZURE_TABLE_CONN": "DefaultEndpointsProtocol=https;AccountName=test;AccountKey=test==;EndpointSuffix=core.windows.net"}):
        with patch("app.table_client.TableServiceClient") as mock_client:
            from app.table_client import _table_service_from_env
            _table_service_from_env()
            mock_client.from_connection_string.assert_called_once()

def test_table_service_from_env_account_name():
    with patch.dict(os.environ, {"AZURE_STORAGE_ACCOUNT": "testaccount"}):
        with patch("azure.identity.DefaultAzureCredential") as mock_cred:
            with patch("app.table_client.TableServiceClient") as mock_client:
                from app.table_client import _table_service_from_env
                _table_service_from_env()
                mock_client.assert_called_once()

def test_table_service_from_env_no_config():
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError):
            from app.table_client import _table_service_from_env
            _table_service_from_env()

@patch("app.table_client._table_service_from_env")
def test_table_store_init(mock_service):
    mock_service.return_value = MagicMock()
    from app.table_client import TableStore
    store = TableStore()
    assert store.service is not None

@patch("app.table_client._table_service_from_env")
def test_ensure_table_new(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_service_client.create_table = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.ensure_table("TestTable")
    assert result == mock_table_client
    mock_service_client.create_table.assert_called_once_with("TestTable")

@patch("app.table_client._table_service_from_env")
def test_ensure_table_exists(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_service_client.create_table = MagicMock(side_effect=ResourceExistsError("Exists"))
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.ensure_table("TestTable")
    assert result == mock_table_client

@patch("app.table_client._table_service_from_env")
def test_create_entity_with_row_key(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.create_entity = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    row_key = store.create_entity("TestTable", "Partition1", "RowKey1", {"field": "value"})
    assert row_key == "RowKey1"
    mock_table_client.create_entity.assert_called_once()

@patch("app.table_client._table_service_from_env")
def test_create_entity_without_row_key(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.create_entity = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    with patch("uuid.uuid4", return_value=MagicMock(__str__=lambda x: "generated-uuid")):
        from app.table_client import TableStore
        store = TableStore()
        row_key = store.create_entity("TestTable", "Partition1", None, {"field": "value"})
        assert row_key == "generated-uuid"
        mock_table_client.create_entity.assert_called_once()

@patch("app.table_client._table_service_from_env")
def test_upsert_entity(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.upsert_entity = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.upsert_entity("TestTable", "Partition1", "RowKey1", {"field": "value"})
    assert result == True
    mock_table_client.upsert_entity.assert_called_once()

@patch("app.table_client._table_service_from_env")
def test_get_entity_found(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity = MagicMock()
    mock_entity.__iter__ = lambda x: iter([("PartitionKey", "Partition1"), ("RowKey", "RowKey1"), ("field", "value")])
    mock_table_client.get_entity = MagicMock(return_value=mock_entity)
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.get_entity("TestTable", "Partition1", "RowKey1")
    assert result is not None

@patch("app.table_client._table_service_from_env")
def test_get_entity_not_found(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.get_entity = MagicMock(side_effect=ResourceNotFoundError("Not found"))
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.get_entity("TestTable", "Partition1", "RowKey1")
    assert result is None

@patch("app.table_client._table_service_from_env")
def test_get_entity_error(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.get_entity = MagicMock(side_effect=ValueError("Error"))
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.get_entity("TestTable", "Partition1", "RowKey1")
    assert result is None

@patch("app.table_client._table_service_from_env")
def test_query_by_partition(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity1 = MagicMock()
    mock_entity1.__iter__ = lambda x: iter([("PartitionKey", "Partition1"), ("RowKey", "RowKey1")])
    mock_entity2 = MagicMock()
    mock_entity2.__iter__ = lambda x: iter([("PartitionKey", "Partition1"), ("RowKey", "RowKey2")])
    mock_table_client.query_entities = MagicMock(return_value=[mock_entity1, mock_entity2])
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.query_by_partition("TestTable", "Partition1", top=10)
    assert len(result) == 2

@patch("app.table_client._table_service_from_env")
def test_query_all(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity1 = MagicMock()
    mock_entity1.__iter__ = lambda x: iter([("PartitionKey", "Partition1"), ("RowKey", "RowKey1")])
    mock_entity2 = MagicMock()
    mock_entity2.__iter__ = lambda x: iter([("PartitionKey", "Partition2"), ("RowKey", "RowKey2")])
    mock_table_client.list_entities = MagicMock(return_value=[mock_entity1, mock_entity2])
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.query_all("TestTable", top=10)
    assert len(result) == 2

@patch("app.table_client._table_service_from_env")
def test_increment_likes(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity = MagicMock()
    mock_entity.get = MagicMock(return_value=5)
    mock_entity.__setitem__ = MagicMock()
    mock_table_client.get_entity = MagicMock(return_value=mock_entity)
    mock_table_client.upsert_entity = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.increment_likes("TestTable", "Partition1", "RowKey1")
    assert result == 6
    mock_table_client.upsert_entity.assert_called_once()

@patch("app.table_client._table_service_from_env")
def test_increment_likes_no_likes_field(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity = MagicMock()
    mock_entity.get = MagicMock(return_value=None)  # No likes field
    mock_entity.__setitem__ = MagicMock()
    mock_table_client.get_entity = MagicMock(return_value=mock_entity)
    mock_table_client.upsert_entity = MagicMock()
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.increment_likes("TestTable", "Partition1", "RowKey1")
    assert result == 1  # Should default to 0, then increment to 1

@patch("app.table_client._table_service_from_env")
def test_query_all_exception(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_table_client.list_entities = MagicMock(side_effect=Exception("Error"))
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.query_all("TestTable", top=10)
    assert result == []

@patch("app.table_client._table_service_from_env")
def test_query_all_with_limit(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_entity1 = MagicMock()
    mock_entity1.__iter__ = lambda x: iter([("PartitionKey", "Partition1"), ("RowKey", "RowKey1")])
    mock_entity2 = MagicMock()
    mock_entity2.__iter__ = lambda x: iter([("PartitionKey", "Partition2"), ("RowKey", "RowKey2")])
    mock_entity3 = MagicMock()
    mock_entity3.__iter__ = lambda x: iter([("PartitionKey", "Partition3"), ("RowKey", "RowKey3")])
    mock_table_client.list_entities = MagicMock(return_value=[mock_entity1, mock_entity2, mock_entity3])
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.query_all("TestTable", top=2)
    assert len(result) == 2  # Should respect top limit

@patch("app.table_client._table_service_from_env")
def test_ensure_table_exception(mock_service):
    mock_service_client = MagicMock()
    mock_table_client = MagicMock()
    mock_service_client.create_table = MagicMock(side_effect=Exception("Error"))
    mock_service_client.get_table_client = MagicMock(return_value=mock_table_client)
    mock_service.return_value = mock_service_client
    
    from app.table_client import TableStore
    store = TableStore()
    result = store.ensure_table("TestTable")
    assert result == mock_table_client

