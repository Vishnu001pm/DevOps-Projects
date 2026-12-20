from rest_framework.permissions import BasePermission, SAFE_METHODS

def has_role(user, *roles):
    return user.is_authenticated and (user.is_superuser or user.groups.filter(name__in=roles).exists())

class IsRestaurantStaff(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "Restaurant Staff")

class IsDeliveryStaff(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "Delivery Staff")

class IsRestaurantStaffOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or has_role(request.user, "Restaurant Staff")
