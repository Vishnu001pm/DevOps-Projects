from rest_framework import serializers
from .models import Category, FoodItem, Order, OrderItem, DeliveryAssignment


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class FoodItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    class Meta:
        model = FoodItem
        fields = ["id", "category", "category_name", "name", "description", "price", "image", "is_available"]


class OrderItemInputSerializer(serializers.Serializer):
    food_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=30)


class CreateOrderSerializer(serializers.Serializer):
    delivery_address = serializers.CharField(max_length=1000)
    phone = serializers.RegexField(r"^[0-9+() -]{7,25}$", max_length=25,
                                   error_messages={"invalid": "Enter a valid phone number (7-25 digits, + ( ) - allowed)."})
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices, default=Order.PaymentMethod.COD)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)
    items = OrderItemInputSerializer(many=True, allow_empty=False)

    def validate_items(self, items):
        ids = [item["food_item_id"] for item in items]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each food item can appear only once; adjust its quantity instead.")
        return items


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    class Meta:
        model = OrderItem
        fields = ["id", "food_item", "item_name", "unit_price", "quantity", "line_total"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_username = serializers.CharField(source="customer.username", read_only=True)
    class Meta:
        model = Order
        fields = ["id", "customer", "customer_username", "delivery_address", "phone", "status",
                  "payment_method", "subtotal", "delivery_fee", "total", "notes", "items",
                  "created_at", "updated_at"]
        read_only_fields = fields


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=240)


class DeliveryAssignmentSerializer(serializers.ModelSerializer):
    order = OrderSerializer(read_only=True)
    delivery_username = serializers.CharField(source="delivery_person.username", read_only=True)
    class Meta:
        model = DeliveryAssignment
        fields = ["id", "order", "delivery_person", "delivery_username", "assigned_at", "accepted_at", "completed_at"]
