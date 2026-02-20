"""API tests for Order endpoints."""

import time
import jwt
import pytest
from unittest.mock import MagicMock, patch
from fastapi import status


@pytest.fixture
def user_token(test_settings) -> str:
    """Generate a valid JWT token for testing."""
    payload = {
        "id": "test_user_123",
        "address": "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",
        "exp": int(time.time() + 3600),
    }
    return jwt.encode(payload, test_settings.secret, algorithm="HS256")


@pytest.fixture
def auth_headers(user_token: str) -> dict:
    """Return authentication headers with valid token."""
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture
def sample_order_create_request() -> dict:
    """Return a sample order create request."""
    return {
        "shipping_address": {
            "name": "John Doe",
            "email": "john@example.com",
            "phone_number": "+1234567890",
            "address_line_1": "123 Main St",
            "city": "New York",
            "state": "NY",
            "country": "US",
            "postal_code": "10001"
        },
        "order_items": [
            {
                "product_id": "test_product_123",
                "qty": 1
            }
        ]
    }


@pytest.mark.api
class TestOrderCreateAPI:
    """Test cases for order creation endpoint."""

    def test_create_order_without_auth(self, test_client):
        """Test that creating order requires authentication."""
        response = test_client.post("/order/", json={
            "shipping_address": {
                "name": "John Doe",
                "country": "US"
            },
            "order_items": [{"product_id": "test", "qty": 1}]
        })
        # HTTPBearer returns 403 when no Authorization header is provided
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_order_with_token_no_referral_or_passcode(
        self, test_client, auth_headers, sample_order_create_request
    ):
        """Test creating order with user token, no referral_code and no passcode."""
        response = test_client.post(
            "/order/",
            json=sample_order_create_request,
            headers=auth_headers
        )
        # Should accept the request (may fail on actual order creation due to missing product)
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND
        ]

    def test_create_order_with_token_and_passcode(
        self, test_client, auth_headers, sample_order_create_request
    ):
        """Test creating order with user token and passcode."""
        sample_order_create_request["pass_code"] = "TESTPASS123"
        response = test_client.post(
            "/order/",
            json=sample_order_create_request,
            headers=auth_headers
        )
        # Should accept the request (may fail on actual order creation due to missing product)
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND
        ]

    def test_create_order_with_token_and_referral_code(
        self, test_client, auth_headers, sample_order_create_request
    ):
        """Test creating order with user token and referral code."""
        sample_order_create_request["referral_code"] = "REFERRAL123"
        response = test_client.post(
            "/order/",
            json=sample_order_create_request,
            headers=auth_headers
        )
        # Should accept the request (may fail on actual order creation due to missing product)
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND
        ]

    def test_create_order_with_multiple_items(
        self, test_client, auth_headers, sample_order_create_request
    ):
        """Test creating order with multiple items."""
        sample_order_create_request["order_items"] = [
            {"product_id": "test_product_123", "qty": 2},
            {"product_id": "test_product_456", "qty": 1}
        ]
        response = test_client.post(
            "/order/",
            json=sample_order_create_request,
            headers=auth_headers
        )
        # Should accept the request
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND
        ]

    def test_create_order_dry_run(
        self, test_client, auth_headers, sample_order_create_request
    ):
        """Test dry run order creation."""
        response = test_client.post(
            "/order/?dry_run=true",
            json=sample_order_create_request,
            headers=auth_headers
        )
        # Should accept the request
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND
        ]
