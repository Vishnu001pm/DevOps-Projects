from rest_framework import serializers
from .models import Category, Product, StockMovement

class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ["id", "name", "description", "product_count", "created_at"]
        read_only_fields = ["id", "created_at", "product_count"]

class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    stock_status = serializers.CharField(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "name", "sku", "category", "category_name", "description",
            "unit_price", "quantity", "reorder_level", "stock_status",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "stock_status", "category_name"]

class StockMovementSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    performed_by_name = serializers.CharField(source="performed_by.username", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id", "product", "product_name", "sku", "movement_type",
            "quantity", "notes", "performed_by_name", "created_at",
        ]
        read_only_fields = ["id", "product_name", "sku", "performed_by_name", "created_at"]
