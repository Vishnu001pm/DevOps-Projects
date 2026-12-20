from decimal import Decimal
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.generics import get_object_or_404  # DRF version: bad ids give 404, not a 500
from rest_framework.response import Response
from .models import Category, FoodItem, Order, OrderItem, DeliveryAssignment, OrderStatusHistory
from .permissions import has_role, IsRestaurantStaff, IsDeliveryStaff
from .serializers import (CategorySerializer, FoodItemSerializer, CreateOrderSerializer,
                          OrderSerializer, StatusUpdateSerializer, DeliveryAssignmentSerializer)
from .tasks import send_order_confirmation, send_order_status_update, generate_invoice_data

ORDER_TRANSITIONS = {
    Order.Status.PLACED: [Order.Status.ACCEPTED, Order.Status.REJECTED],
    Order.Status.ACCEPTED: [Order.Status.PREPARING, Order.Status.CANCELLED],
    Order.Status.PREPARING: [Order.Status.READY],
    Order.Status.READY: [Order.Status.OUT_FOR_DELIVERY],
    Order.Status.OUT_FOR_DELIVERY: [Order.Status.DELIVERED],
}


def body(request):
    """request.data as a dict (a JSON list/string body would otherwise crash .get())."""
    return request.data if isinstance(request.data, dict) else {}


def notify(task, order_id):
    """Queue a Celery task once the surrounding DB transaction has committed.

    robust=True: if the broker (Redis) is down the error is logged instead of turning an
    already-saved order into an HTTP 500 (which would make the customer retry and duplicate it).
    """
    transaction.on_commit(lambda: task.delay(order_id), robust=True)


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


class FoodListView(generics.ListAPIView):
    serializer_class = FoodItemSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = FoodItem.objects.select_related("category")
        if not (self.request.user.is_authenticated and has_role(self.request.user, "Restaurant Staff")):
            qs = qs.filter(is_available=True, category__is_active=True)
        category = self.request.query_params.get("category")
        if category:
            if not (category.isascii() and category.isdigit()):
                raise ValidationError({"category": "Must be a numeric category id."})
            qs = qs.filter(category_id=int(category))
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search)
        return qs


class FoodInUse(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This dish appears in past orders and cannot be deleted. Mark it unavailable instead."
    default_code = "food_in_use"


class FoodDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FoodItem.objects.select_related("category")
    serializer_class = FoodItemSerializer
    permission_classes = [permissions.IsAuthenticated, IsRestaurantStaff]

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:  # OrderItem.food_item is on_delete=PROTECT
            raise FoodInUse()


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def register(request):
    data = body(request)
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    if not all(isinstance(v, str) and v.strip() for v in (username, email, password)):
        return Response({"detail": "Username, email and password are required."}, status=400)
    username, email = username.strip(), email.strip().lower()
    try:
        User._meta.get_field("username").run_validators(username)  # length and allowed characters
        validate_email(email)
    except DjangoValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=400)
    if User.objects.filter(username=username).exists():
        return Response({"detail": "Username is already taken."}, status=400)
    if User.objects.filter(email__iexact=email).exists():
        return Response({"detail": "Email is already registered."}, status=400)
    try:
        validate_password(password, user=User(username=username, email=email))
    except DjangoValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=400)
    try:
        user = User.objects.create_user(username=username, email=email, password=password)
    except IntegrityError:  # two sign-ups with the same username at the same moment
        return Response({"detail": "Username is already taken."}, status=400)
    return Response({"id": user.id, "username": user.username, "detail": "Account created. Please log in."},
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def login_view(request):
    data = body(request)
    username, password = data.get("username", ""), data.get("password", "")
    user = None
    if isinstance(username, str) and isinstance(password, str):
        user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({"detail": "Invalid username or password."}, status=400)
    login(request, user)
    return Response({"id": user.id, "username": user.username, "is_staff": has_role(user, "Restaurant Staff"),
                     "is_delivery": has_role(user, "Delivery Staff")})


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def logout_view(request):
    logout(request)
    return Response({"detail": "Logged out."})


@ensure_csrf_cookie  # the browser app reads this cookie and sends it back as X-CSRFToken
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def me(request):
    user = request.user
    if not user.is_authenticated:
        return Response({"authenticated": False, "username": None, "is_staff": False, "is_delivery": False})
    return Response({"authenticated": True, "username": user.username,
                     "is_staff": has_role(user, "Restaurant Staff"),
                     "is_delivery": has_role(user, "Delivery Staff")})


@api_view(["POST"])
def create_order(request):
    serializer = CreateOrderSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    with transaction.atomic():
        food_ids = [item["food_item_id"] for item in data["items"]]
        # Same visibility rules as the public menu; lock only the food rows, in a stable order.
        foods = {food.id: food for food in
                 FoodItem.objects.select_for_update(of=("self",))
                 .filter(id__in=food_ids, is_available=True, category__is_active=True).order_by("id")}
        if len(foods) != len(food_ids):
            return Response({"detail": "One or more food items are unavailable."}, status=400)
        subtotal = sum((foods[item["food_item_id"]].price * item["quantity"] for item in data["items"]), Decimal("0"))
        delivery_fee = Decimal("40.00") if subtotal < Decimal("500.00") else Decimal("0.00")
        order = Order.objects.create(
            customer=request.user, delivery_address=data["delivery_address"], phone=data["phone"],
            payment_method=data["payment_method"], notes=data.get("notes", ""),
            subtotal=subtotal, delivery_fee=delivery_fee, total=subtotal + delivery_fee,
        )
        for item in data["items"]:
            food = foods[item["food_item_id"]]
            OrderItem.objects.create(order=order, food_item=food, item_name=food.name,
                                     unit_price=food.price, quantity=item["quantity"])
        OrderStatusHistory.objects.create(order=order, new_status=Order.Status.PLACED, changed_by=request.user)
        notify(send_order_confirmation, order.id)
        notify(generate_invoice_data, order.id)
    return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def my_orders(request):
    orders = Order.objects.filter(customer=request.user).select_related("customer").prefetch_related("items")
    return Response(OrderSerializer(orders, many=True).data)


@api_view(["GET"])
@permission_classes([IsRestaurantStaff])
def staff_orders(request):
    orders = Order.objects.all().select_related("customer").prefetch_related("items")
    return Response(OrderSerializer(orders, many=True).data)


@api_view(["PATCH"])
@permission_classes([IsRestaurantStaff])
def update_order_status(request, order_id):
    serializer = StatusUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    new_status = serializer.validated_data["status"]
    with transaction.atomic():
        # Row lock: two staff members clicking at once cannot both apply a transition.
        order = get_object_or_404(Order.objects.select_for_update(of=("self",)), pk=order_id)
        if new_status not in ORDER_TRANSITIONS.get(order.status, []):
            return Response({"detail": f"Cannot change {order.status} to {new_status}."}, status=400)
        old_status = order.status
        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
        OrderStatusHistory.objects.create(order=order, old_status=old_status, new_status=new_status,
                                          changed_by=request.user, note=serializer.validated_data.get("note", ""))
        notify(send_order_status_update, order.id)
    return Response(OrderSerializer(order).data)


@api_view(["GET"])
@permission_classes([IsRestaurantStaff])
def delivery_users(request):
    users = User.objects.filter(groups__name="Delivery Staff", is_active=True).distinct().order_by("username")
    return Response([{"id": u.id, "username": u.username} for u in users])


@api_view(["POST"])
@permission_classes([IsRestaurantStaff])
def assign_delivery(request, order_id):
    with transaction.atomic():
        order = get_object_or_404(Order.objects.select_for_update(of=("self",)), pk=order_id,
                                  status=Order.Status.READY)
        user = get_object_or_404(User, pk=body(request).get("delivery_person_id"),
                                 groups__name="Delivery Staff", is_active=True)
        assignment, created = DeliveryAssignment.objects.get_or_create(order=order, defaults={"delivery_person": user})
        if not created:
            assignment.delivery_person = user
            assignment.save(update_fields=["delivery_person"])
    return Response(DeliveryAssignmentSerializer(assignment).data, status=201 if created else 200)


@api_view(["GET"])
@permission_classes([IsDeliveryStaff])
def my_deliveries(request):
    qs = (DeliveryAssignment.objects.filter(delivery_person=request.user)
          .select_related("order__customer", "delivery_person").prefetch_related("order__items"))
    return Response(DeliveryAssignmentSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsDeliveryStaff])
def update_delivery(request, assignment_id):
    action = body(request).get("action")
    if action not in ("accept", "delivered"):
        return Response({"detail": "Action must be accept or delivered."}, status=400)
    with transaction.atomic():
        assignment = get_object_or_404(
            DeliveryAssignment.objects.select_for_update(of=("self", "order")).select_related("order"),
            pk=assignment_id, delivery_person=request.user)
        order = assignment.order
        if action == "accept":
            # Only a not-yet-accepted delivery of a ready (or already dispatched) order can be accepted.
            if assignment.accepted_at or order.status not in (Order.Status.READY, Order.Status.OUT_FOR_DELIVERY):
                return Response({"detail": "This delivery cannot be accepted."}, status=400)
            assignment.accepted_at = timezone.now()
            new_status = Order.Status.OUT_FOR_DELIVERY
        else:
            if not assignment.accepted_at:
                return Response({"detail": "Accept the delivery first."}, status=400)
            if assignment.completed_at or order.status != Order.Status.OUT_FOR_DELIVERY:
                return Response({"detail": "This delivery cannot be completed."}, status=400)
            assignment.completed_at = timezone.now()
            new_status = Order.Status.DELIVERED
        assignment.save(update_fields=["accepted_at", "completed_at"])
        if order.status != new_status:
            old_status = order.status
            order.status = new_status
            order.save(update_fields=["status", "updated_at"])
            OrderStatusHistory.objects.create(order=order, old_status=old_status, new_status=new_status,
                                              changed_by=request.user)
            notify(send_order_status_update, order.id)
    return Response(DeliveryAssignmentSerializer(assignment).data)


@api_view(["GET"])
def order_detail(request, order_id):
    order = get_object_or_404(Order.objects.select_related("customer").prefetch_related("items", "status_history"),
                              pk=order_id)
    if order.customer_id != request.user.id and not has_role(request.user, "Restaurant Staff"):
        return Response({"detail": "Not found."}, status=404)
    payload = OrderSerializer(order).data
    payload["history"] = [{"status": h.new_status, "note": h.note, "created_at": h.created_at}
                          for h in order.status_history.all()]
    return Response(payload)
