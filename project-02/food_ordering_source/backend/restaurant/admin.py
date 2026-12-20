from django.contrib import admin
from .models import Category, FoodItem, Order, OrderItem, DeliveryAssignment, OrderStatusHistory

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    search_fields = ("name",)

@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_available")
    list_filter = ("category", "is_available")
    search_fields = ("name", "description")

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    # Order lines are price snapshots; editing them in admin would desync subtotal/total.
    readonly_fields = ("food_item", "item_name", "unit_price", "quantity")

    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "total", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("customer__username", "phone")
    inlines = [OrderItemInline]
    readonly_fields = ("subtotal", "delivery_fee", "total", "created_at", "updated_at")

@admin.register(DeliveryAssignment)
class DeliveryAssignmentAdmin(admin.ModelAdmin):
    list_display = ("order", "delivery_person", "assigned_at", "accepted_at", "completed_at")

@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("order", "old_status", "new_status", "changed_by", "created_at")
    readonly_fields = ("order", "old_status", "new_status", "changed_by", "note", "created_at")
