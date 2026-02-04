"""API tests for Product endpoints."""

import pytest
from unittest.mock import MagicMock, patch
from fastapi import status


@pytest.mark.api
class TestProductListAPI:
    """Test cases for product listing endpoints."""

    def test_get_products(self, test_client, mock_product_service: MagicMock):
        """Test getting all products."""
        mock_products = [
            {"id": 1, "name": "Test Product 1", "price": 100, "stock": 50},
            {"id": 2, "name": "Test Product 2", "price": 200, "stock": 30},
        ]
        mock_product_service.get_products.return_value = mock_products

        from app.puffy import puffy
        with patch('app.api.product.ProductServiceDep', return_value=mock_product_service):
            response = test_client.get("/product/")
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert isinstance(data, list)
