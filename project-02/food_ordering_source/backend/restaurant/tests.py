from decimal import Decimal
from unittest import mock
from django.contrib.auth.models import User, Group
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Category, FoodItem, Order, OrderItem


class OrderingAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user("customer1", "customer@example.com", "StrongPass123")
        self.category = Category.objects.create(name="Burgers")
        self.food = FoodItem.objects.create(category=self.category, name="Classic Burger",
                                            price=Decimal("180.00"), is_available=True)

    def test_menu_is_public(self):
        response = self.client.get("/api/foods/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["name"], "Classic Burger")

    def test_customer_can_place_order(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/orders/", {
            "delivery_address": "12 Example Road", "phone": "9876543210",
            "items": [{"food_item_id": self.food.id, "quantity": 2}]
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Order.Status.PLACED)
        self.assertEqual(Decimal(response.data["total"]), Decimal("400.00"))  # 360 + 40 delivery
        self.assertEqual(Order.objects.count(), 1)

    def test_customer_cannot_manage_food(self):
        self.client.force_authenticate(self.user)
        response = self.client.patch(f"/api/foods/{self.food.id}/", {"price": "1.00"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_duplicate_items_are_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/orders/", {
            "delivery_address": "12 Example Road", "phone": "9876543210",
            "items": [{"food_item_id": self.food.id, "quantity": 1},
                      {"food_item_id": self.food.id, "quantity": 2}]
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_staff_can_update_order_status(self):
        staff = User.objects.create_user("staff1", password="StrongPass123")
        group, _ = Group.objects.get_or_create(name="Restaurant Staff")
        staff.groups.add(group)
        order = Order.objects.create(customer=self.user, delivery_address="Road", phone="9876543210")
        self.client.force_authenticate(staff)
        response = self.client.patch(f"/api/staff/orders/{order.id}/status/",
                                     {"status": "ACCEPTED"}, format="json")
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.ACCEPTED)


ORDER_PAYLOAD = {"delivery_address": "12 Example Road", "phone": "9876543210"}


def make_user(username, group=None):
    user = User.objects.create_user(username, f"{username}@example.com", "StrongPass123")
    if group:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    return user


class BrowserSessionTests(TestCase):
    """The browser app uses cookies, so CSRF is enforced (force_authenticate would skip it)."""

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.user = make_user("customer1")
        self.food = FoodItem.objects.create(category=Category.objects.create(name="Burgers"),
                                            name="Classic Burger", price=Decimal("180.00"))

    def test_login_then_checkout_with_csrf_header(self):
        self.client.get("/api/auth/me/")
        self.assertIn("csrftoken", self.client.cookies)
        self.client.post("/api/auth/login/", {"username": "customer1", "password": "StrongPass123"}, format="json")
        payload = {**ORDER_PAYLOAD, "items": [{"food_item_id": self.food.id, "quantity": 1}]}
        # Without the header the request is refused ...
        self.assertEqual(self.client.post("/api/orders/", payload, format="json").status_code, 403)
        # ... with the token from the cookie (what app.js sends) it works.
        token = self.client.cookies["csrftoken"].value
        response = self.client.post("/api/orders/", payload, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201)

    def test_logout_without_session_is_harmless(self):
        self.assertEqual(self.client.post("/api/auth/logout/", {}, format="json").status_code, 200)


class AccessAndValidationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("customer1")
        self.category = Category.objects.create(name="Burgers")
        self.food = FoodItem.objects.create(category=self.category, name="Classic Burger", price=Decimal("180.00"))

    def order(self, **extra):
        return self.client.post("/api/orders/", {**ORDER_PAYLOAD, **extra,
                                "items": [{"food_item_id": self.food.id, "quantity": 1}]}, format="json")

    def test_anonymous_users_cannot_read_orders(self):
        self.assertEqual(self.client.get("/api/orders/mine/").status_code, 403)
        self.assertEqual(self.client.get("/api/orders/1/").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me/").data["authenticated"], False)

    def test_customer_cannot_see_someone_elses_order(self):
        other = make_user("customer2")
        order = Order.objects.create(customer=other, delivery_address="x", phone="1234567")
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(f"/api/orders/{order.id}/").status_code, 404)

    def test_bad_category_filter_is_a_400_not_a_crash(self):
        self.assertEqual(self.client.get("/api/foods/?category=abc").status_code, 400)
        self.assertEqual(self.client.get(f"/api/foods/?category={self.category.id}").status_code, 200)

    def test_cannot_order_from_inactive_category(self):
        self.category.is_active = False
        self.category.save()
        self.client.force_authenticate(self.user)
        self.assertEqual(self.order().status_code, 400)

    def test_phone_number_is_validated(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.order(phone="<script>alert(1)</script>").status_code, 400)

    def test_checkout_survives_broker_outage(self):
        self.client.force_authenticate(self.user)
        with mock.patch("restaurant.views.send_order_confirmation.delay", side_effect=ConnectionError("redis down")):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.order()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)

    def test_ordered_food_cannot_be_deleted(self):
        order = Order.objects.create(customer=self.user, delivery_address="x", phone="1234567")
        OrderItem.objects.create(order=order, food_item=self.food, item_name="Classic Burger",
                                 unit_price=Decimal("180.00"), quantity=1)
        self.client.force_authenticate(make_user("staff1", "Restaurant Staff"))
        self.assertEqual(self.client.delete(f"/api/foods/{self.food.id}/").status_code, 409)
        self.assertTrue(FoodItem.objects.filter(pk=self.food.id).exists())
        unused = FoodItem.objects.create(category=self.category, name="Fries", price=Decimal("90.00"))
        self.assertEqual(self.client.delete(f"/api/foods/{unused.id}/").status_code, 204)


class RegistrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def register(self, **fields):
        data = {"username": "alice", "email": "alice@example.com", "password": "Sup3r-Secret-Pass", **fields}
        return self.client.post("/api/auth/register/", data, format="json")

    def test_valid_registration_creates_a_plain_customer(self):
        self.assertEqual(self.register().status_code, 201)
        user = User.objects.get(username="alice")
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertFalse(user.groups.exists())

    def test_rejects_bad_input_without_crashing(self):
        self.assertEqual(self.register(password=12345678).status_code, 400)          # not text
        self.assertEqual(self.register(password="12345678").status_code, 400)        # too common / numeric
        self.assertEqual(self.register(password="short").status_code, 400)
        self.assertEqual(self.register(email="not-an-email").status_code, 400)
        self.assertEqual(self.register(username="x" * 200).status_code, 400)
        self.assertEqual(self.register(username="bad name!").status_code, 400)
        self.assertEqual(self.client.post("/api/auth/register/", ["a"], format="json").status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_duplicate_username_and_email_case_insensitive(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.register(email="other@example.com").status_code, 400)
        self.assertEqual(self.register(username="alice2", email="ALICE@example.com").status_code, 400)


class DeliveryFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user("customer1")
        self.staff = make_user("staff1", "Restaurant Staff")
        self.rider = make_user("rider1", "Delivery Staff")
        self.order = Order.objects.create(customer=self.customer, delivery_address="x", phone="1234567",
                                          status=Order.Status.READY)

    def assign(self, user_id):
        self.client.force_authenticate(self.staff)
        return self.client.post(f"/api/staff/orders/{self.order.id}/assign-delivery/",
                                {"delivery_person_id": user_id}, format="json")

    def act(self, assignment_id, action, user=None):
        self.client.force_authenticate(user or self.rider)
        return self.client.post(f"/api/delivery/assignments/{assignment_id}/", {"action": action}, format="json")

    def test_assign_rejects_garbage_ids(self):
        self.assertEqual(self.assign("abc").status_code, 404)
        self.assertEqual(self.assign(self.customer.id).status_code, 404)  # not a Delivery Staff member

    def test_full_delivery_and_no_way_back(self):
        assignment_id = self.assign(self.rider.id).data["id"]
        self.assertEqual(self.act(assignment_id, "delivered").status_code, 400)  # must accept first
        self.assertEqual(self.act(assignment_id, "accept").status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.OUT_FOR_DELIVERY)
        self.assertEqual(self.act(assignment_id, "accept").status_code, 400)     # cannot accept twice
        self.assertEqual(self.act(assignment_id, "delivered").status_code, 200)
        self.assertEqual(self.act(assignment_id, "accept").status_code, 400)     # cannot reopen a delivered order
        self.assertEqual(self.act(assignment_id, "delivered").status_code, 400)  # cannot complete twice
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DELIVERED)
        self.assertEqual([(h.old_status, h.new_status) for h in self.order.status_history.all()],
                         [("READY", "OUT_FOR_DELIVERY"), ("OUT_FOR_DELIVERY", "DELIVERED")])

    def test_rider_cannot_touch_someone_elses_delivery(self):
        assignment_id = self.assign(self.rider.id).data["id"]
        other = make_user("rider2", "Delivery Staff")
        self.assertEqual(self.act(assignment_id, "accept", user=other).status_code, 404)

    def test_staff_status_flow_rejects_skipping_steps(self):
        self.client.force_authenticate(self.staff)
        response = self.client.patch(f"/api/staff/orders/{self.order.id}/status/", {"status": "DELIVERED"}, format="json")
        self.assertEqual(response.status_code, 400)
