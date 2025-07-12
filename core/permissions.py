from rest_framework import permissions
from accounts.models import CustomUser


class IsManagerOrReadOnlyForSupervisor(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False

        # مدیر : دسترسی کامل
        if user.role == CustomUser.Roles.MANAGER:
            return True

        # ناظر: دسترسی مشاهده
        if user.role == CustomUser.Roles.SUPERVISOR:
            return request.method in permissions.SAFE_METHODS
        return False


    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class IsOperatorOrReadOnlyForSupervisor(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False

        # اپراتور : دسترسی کامل
        if user.role == CustomUser.Roles.OPERATOR:
            return True

        # ناظر: دسترسی مشاهده
        if user.role == CustomUser.Roles.SUPERVISOR:
            return request.method in permissions.SAFE_METHODS

        return False

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)