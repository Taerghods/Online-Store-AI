from rest_framework import permissions

class IsProductManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == request.user.Roles.MANAGER

class IsSupervisor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == request.user.Roles.SUPERVISOR

class IsOperator(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == request.user.Roles.OPERATOR

class ReadOnlyForSupervisor(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.user.is_authenticated and request.user.role == request.user.Roles.SUPERVISOR:
            return request.method in permissions.SAFE_METHODS
        return False
