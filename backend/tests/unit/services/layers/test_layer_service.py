"""
Tests for LayerService.
"""
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.layers import UserLayer
from app.schemas.layers import ColumnSchema, ColumnType, GeometryType
from app.services.layers.layer_service import (
    DEFAULT_TABLES,
    LayerNotFoundError,
    LayerService,
    LayerServiceError,
    get_layer_service,
)


class TestLayerServiceTableName:
    """Tests for table name generation."""

    @pytest.fixture
    def service(self):
        """Get a LayerService instance."""
        return LayerService()

    def test_generate_table_name(self, service):
        """Test table name generation."""
        user_id = uuid.UUID("12345678-1234-1234-1234-123456789012")
        layer_name = "my_stores"

        table_name = service.generate_table_name(user_id, layer_name)

        assert table_name.startswith("geo_user_")
        assert "my_stores" in table_name
        # Should have 8-char user prefix
        assert len(table_name.split("_")[2]) == 8

    def test_generate_table_name_sanitizes(self, service):
        """Test that table name is sanitized."""
        user_id = uuid.uuid4()
        layer_name = "My Stores! 2024"

        table_name = service.generate_table_name(user_id, layer_name)

        # Should be lowercase with underscores
        assert table_name == table_name.lower()
        assert " " not in table_name
        assert "!" not in table_name


class TestLayerServiceColumnSanitization:
    """Tests for column name sanitization."""

    @pytest.fixture
    def service(self):
        """Get a LayerService instance."""
        return LayerService()

    def test_sanitize_column_name(self, service):
        """Test column name sanitization."""
        assert service._sanitize_column_name("My Column") == "my_column"
        assert service._sanitize_column_name("column-with-dashes") == "column_with_dashes"
        assert service._sanitize_column_name("123start") == "_123start"
        assert service._sanitize_column_name("UPPERCASE") == "uppercase"

    def test_column_type_to_pg(self, service):
        """Test column type to PostgreSQL conversion."""
        assert service._column_type_to_pg(ColumnType.STRING) == "TEXT"
        assert service._column_type_to_pg(ColumnType.INTEGER) == "INTEGER"
        assert service._column_type_to_pg(ColumnType.FLOAT) == "DOUBLE PRECISION"
        assert service._column_type_to_pg(ColumnType.BOOLEAN) == "BOOLEAN"
        assert service._column_type_to_pg(ColumnType.DATE) == "DATE"
        assert service._column_type_to_pg(ColumnType.DATETIME) == "TIMESTAMP WITH TIME ZONE"


class TestLayerServiceCRUD:
    """Tests for CRUD operations."""

    @pytest.fixture
    def service(self):
        """Get a LayerService instance."""
        return LayerService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.refresh = AsyncMock()
        db.delete = AsyncMock()
        return db

    @pytest.fixture
    def user_id(self):
        """Get a sample user ID."""
        return uuid.uuid4()

    @pytest.fixture
    def sample_columns(self):
        """Get sample columns for testing."""
        return [
            ColumnSchema(name="name", type=ColumnType.STRING, nullable=False, sample_values=["A", "B"]),
            ColumnSchema(name="value", type=ColumnType.FLOAT, nullable=True, sample_values=[100.0, 200.0]),
        ]

    async def test_create_table(self, service, mock_db, sample_columns):
        """Test table creation."""
        await service.create_table(
            mock_db,
            "geo_user_test_layer",
            sample_columns,
            GeometryType.POINT,
        )

        # Should have executed CREATE TABLE
        mock_db.execute.assert_called_once()
        # Check the TextClause text attribute
        call_args = mock_db.execute.call_args[0][0]
        assert "CREATE TABLE" in str(call_args.text)

    async def test_create_spatial_index(self, service, mock_db):
        """Test spatial index creation."""
        await service.create_spatial_index(mock_db, "geo_user_test_layer")

        mock_db.execute.assert_called_once()
        call_args = mock_db.execute.call_args[0][0]
        sql_text = str(call_args.text)
        assert "CREATE INDEX" in sql_text
        assert "GIST" in sql_text

    async def test_drop_table_only_user_tables(self, service, mock_db):
        """Test that only user tables can be dropped."""
        with pytest.raises(LayerServiceError):
            await service.drop_table(mock_db, "geo_parks")  # Not a user table

    async def test_drop_table_user_table(self, service, mock_db):
        """Test dropping a user table."""
        await service.drop_table(mock_db, "geo_user_abc123_stores")

        mock_db.execute.assert_called_once()
        call_args = mock_db.execute.call_args[0][0]
        assert "DROP TABLE" in str(call_args.text)

    async def test_get_user_layers(self, service, mock_db, user_id):
        """Test getting user layers."""
        mock_layers = [
            MagicMock(spec=UserLayer, id=uuid.uuid4(), layer_name="layer1"),
            MagicMock(spec=UserLayer, id=uuid.uuid4(), layer_name="layer2"),
        ]
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_layers
        mock_db.execute.return_value = mock_result

        layers = await service.get_user_layers(mock_db, user_id)

        assert len(layers) == 2
        mock_db.execute.assert_called_once()

    async def test_get_user_layer(self, service, mock_db, user_id):
        """Test getting a specific user layer."""
        layer_id = uuid.uuid4()
        mock_layer = MagicMock(spec=UserLayer, id=layer_id, user_id=user_id)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_layer
        mock_db.execute.return_value = mock_result

        layer = await service.get_user_layer(mock_db, layer_id, user_id)

        assert layer is not None
        assert layer.id == layer_id

    async def test_get_user_layer_not_found(self, service, mock_db, user_id):
        """Test getting a non-existent layer."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        layer = await service.get_user_layer(mock_db, uuid.uuid4(), user_id)

        assert layer is None

    async def test_delete_layer(self, service, mock_db, user_id):
        """Test deleting a layer."""
        layer_id = uuid.uuid4()
        mock_layer = MagicMock(spec=UserLayer)
        mock_layer.id = layer_id
        mock_layer.user_id = user_id
        mock_layer.get_table_name.return_value = "geo_user_abc123_test"

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_layer
        mock_db.execute.return_value = mock_result

        deleted = await service.delete_layer(mock_db, layer_id, user_id)

        assert deleted is not None
        mock_db.delete.assert_called_once()

    async def test_delete_layer_not_found(self, service, mock_db, user_id):
        """Test deleting a non-existent layer."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        with pytest.raises(LayerNotFoundError):
            await service.delete_layer(mock_db, uuid.uuid4(), user_id)


class TestLayerServiceAllowedTables:
    """Tests for allowed tables functionality."""

    @pytest.fixture
    def service(self):
        """Get a LayerService instance."""
        return LayerService()

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        return db

    @pytest.fixture
    def user_id(self):
        """Get a sample user ID."""
        return uuid.uuid4()

    async def test_get_allowed_tables_includes_defaults(self, service, mock_db, user_id):
        """Test that default tables are always included."""
        # Mock empty user layers and datasets
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        allowed = await service.get_allowed_tables(mock_db, user_id)

        for table in DEFAULT_TABLES:
            assert table in allowed

    async def test_get_allowed_tables_includes_user_layers(self, service, mock_db, user_id):
        """Test that user layers are included."""
        mock_layer = MagicMock()
        mock_layer.get_table_name.return_value = "geo_user_abc123_stores"

        # First call returns user layers
        mock_result1 = MagicMock()
        mock_result1.scalars.return_value.all.return_value = [mock_layer]

        # Second call returns enabled public datasets
        mock_result2 = MagicMock()
        mock_result2.scalars.return_value.all.return_value = []

        # Third call returns enabled observatory tables (from catalog_service)
        mock_result3 = MagicMock()
        mock_result3.scalars.return_value.all.return_value = []

        mock_db.execute.side_effect = [mock_result1, mock_result2, mock_result3]

        allowed = await service.get_allowed_tables(mock_db, user_id)

        assert "geo_user_abc123_stores" in allowed

    async def test_layer_name_exists(self, service, mock_db, user_id):
        """Test checking if layer name exists."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = uuid.uuid4()
        mock_db.execute.return_value = mock_result

        exists = await service.layer_name_exists(mock_db, user_id, "existing_layer")

        assert exists is True

    async def test_layer_name_not_exists(self, service, mock_db, user_id):
        """Test checking if layer name doesn't exist."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        exists = await service.layer_name_exists(mock_db, user_id, "new_layer")

        assert exists is False


class TestLayerServiceSingleton:
    """Tests for singleton pattern."""

    def test_get_layer_service_returns_same_instance(self):
        """Test that get_layer_service returns singleton."""
        s1 = get_layer_service()
        s2 = get_layer_service()
        assert s1 is s2
