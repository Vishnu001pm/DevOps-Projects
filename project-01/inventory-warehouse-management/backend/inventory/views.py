from django.db import transaction
from django.db.models import Count, F, Sum, DecimalField, ExpressionWrapper
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Category, Product, StockMovement
from .serializers import CategorySerializer, ProductSerializer, StockMovementSerializer

class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    queryset = Category.objects.annotate(product_count=Count("products")).all()

class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    queryset = Product.objects.select_related("category").all()

    def get_queryset(self):
        queryset = super().get_queryset()
        search = self.request.query_params.get("search")
        category = self.request.query_params.get("category")
        stock = self.request.query_params.get("stock")
        if search:
            queryset = queryset.filter(name__icontains=search) | queryset.filter(sku__icontains=search)
        if category:
            queryset = queryset.filter(category_id=category)
        if stock == "low":
            queryset = queryset.filter(quantity__lte=F("reorder_level"), quantity__gt=0)
        elif stock == "out":
            queryset = queryset.filter(quantity=0)
        return queryset

    @action(detail=True, methods=["post"])
    def stock(self, request, pk=None):
        movement_type = request.data.get("movement_type")
        quantity = request.data.get("quantity")
        notes = request.data.get("notes", "")
        if movement_type not in (StockMovement.IN, StockMovement.OUT):
            return Response({"detail": "movement_type must be IN or OUT."}, status=400)
        try:
            quantity = int(quantity)
            if quantity < 1:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "quantity must be a positive integer."}, status=400)

        with transaction.atomic():
            product = get_object_or_404(Product.objects.select_for_update(), pk=pk)
            if movement_type == StockMovement.OUT and product.quantity < quantity:
                return Response({"detail": "Insufficient stock for this operation."}, status=400)
            if movement_type == StockMovement.IN:
                product.quantity = F("quantity") + quantity
            else:
                product.quantity = F("quantity") - quantity
            product.save(update_fields=["quantity", "updated_at"])
            product.refresh_from_db()
            movement = StockMovement.objects.create(
                product=product, movement_type=movement_type,
                quantity=quantity, notes=notes, performed_by=request.user,
            )
        return Response({
            "movement": StockMovementSerializer(movement).data,
            "product": ProductSerializer(product).data,
        }, status=status.HTTP_201_CREATED)

class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StockMovementSerializer
    queryset = StockMovement.objects.select_related("product", "performed_by").all()

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    products = Product.objects.all()
    inventory_value = products.aggregate(
        total=Sum(ExpressionWrapper(
            F("quantity") * F("unit_price"),
            output_field=DecimalField(max_digits=16, decimal_places=2)
        ))
    )["total"] or 0
    data = {
        "total_products": products.count(),
        "low_stock": products.filter(quantity__lte=F("reorder_level"), quantity__gt=0).count(),
        "out_of_stock": products.filter(quantity=0).count(),
        "inventory_value": str(inventory_value),
        "recent_movements": StockMovementSerializer(
            StockMovement.objects.select_related("product", "performed_by")[:8],
            many=True
        ).data,
    }
    return Response(data)
