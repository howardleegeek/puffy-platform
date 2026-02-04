"""API tests for Order endpoints."""

import pytest
from unittest.mock import MagicMock, patch
from fastapi import status


@pytest.mark.api
class TestOrderCreateAPI:
    """Test cases for order creation endpoint."""

    def test_create_order_without_auth(self, test_client):
        """Test that creating order requires authentication."""
        response = test_client.post("/order/", json={"product_id": 1, "quantity": 2})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
