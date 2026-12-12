import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from inventory.models import Category, Product, StockMovement

@pytest.fixture
def api_client(db):
    user = get_user_model().objects.create_user(username="tester", password="StrongPass123!")
    client = APIClient()
    client.force_authenticate(user=user)
    return client

@pytest.fixture
def product(db):
    category = Category.objects.create(name="Electronics")
    return Product.objects.create(
        name="Keyboard", sku="KEY-001", category=category,
        unit_price="25.00", quantity=10, reorder_level=3
    )

@pytest.mark.django_db
def test_products_require_authentication():
    response = APIClient().get("/api/products/")
    assert response.status_code == 401

@pytest.mark.django_db
def test_authenticated_user_can_list_products(api_client, product):
    response = api_client.get("/api/products/")
    assert response.status_code == 200
    assert response.data["results"][0]["sku"] == "KEY-001"

@pytest.mark.django_db
def test_stock_in_updates_quantity_and_creates_movement(api_client, product):
    response = api_client.post(
        f"/api/products/{product.id}/stock/",
        {"movement_type": "IN", "quantity": 5, "notes": "New delivery"},
        format="json",
    )
    product.refresh_from_db()
    assert response.status_code == 201
    assert product.quantity == 15
    assert StockMovement.objects.count() == 1

@pytest.mark.django_db
def test_stock_out_cannot_make_quantity_negative(api_client, product):
    response = api_client.post(
        f"/api/products/{product.id}/stock/",
        {"movement_type": "OUT", "quantity": 99},
        format="json",
    )
    product.refresh_from_db()
    assert response.status_code == 400
    assert product.quantity == 10
    assert StockMovement.objects.count() == 0

@pytest.mark.django_db
def test_dashboard_returns_inventory_metrics(api_client, product):
    response = api_client.get("/api/dashboard/")
    assert response.status_code == 200
    assert response.data["total_products"] == 1
    assert response.data["inventory_value"] == "250.00"
