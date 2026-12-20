from django.urls import path
from . import views

urlpatterns = [
    path("auth/register/", views.register, name="register"),
    path("auth/login/", views.login_view, name="login"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("auth/me/", views.me, name="me"),
    path("categories/", views.CategoryListView.as_view(), name="categories"),
    path("foods/", views.FoodListView.as_view(), name="foods"),
    path("foods/<int:pk>/", views.FoodDetailView.as_view(), name="food-detail"),
    path("orders/", views.create_order, name="create-order"),
    path("orders/mine/", views.my_orders, name="my-orders"),
    path("orders/<int:order_id>/", views.order_detail, name="order-detail"),
    path("staff/orders/", views.staff_orders, name="staff-orders"),
    path("staff/orders/<int:order_id>/status/", views.update_order_status, name="update-order-status"),
    path("staff/delivery-users/", views.delivery_users, name="delivery-users"),
    path("staff/orders/<int:order_id>/assign-delivery/", views.assign_delivery, name="assign-delivery"),
    path("delivery/assignments/", views.my_deliveries, name="my-deliveries"),
    path("delivery/assignments/<int:assignment_id>/", views.update_delivery, name="update-delivery"),
]
