from django.contrib import admin
from accounts.models import CustomUser


admin.site.site_header = "پنل مدیریت فروشگاه ساناس"
admin.site.site_title = "ساناس"
admin.site.index_title = "خوش آمدید"


class RoleBasedAdmin(admin.ModelAdmin):
    view_roles = []
    add_roles = []
    change_roles = []
    delete_roles = []

    def has_module_permission(self, request):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser or getattr(request.user, 'role', None) == CustomUser.Roles.SUPERVISOR:
            return True
        return getattr(request.user, 'role', None) in self.view_roles

    def has_view_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser or getattr(request.user, 'role', None) == CustomUser.Roles.SUPERVISOR:
            return True
        return getattr(request.user, 'role', None) in self.view_roles

    def has_add_permission(self, request):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) in self.add_roles

    def has_change_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) in self.change_roles

    def has_delete_permission(self, request, obj=None):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return getattr(request.user, 'role', None) in self.delete_roles


class ManagerOnlyAdmin(RoleBasedAdmin):
    view_roles = [CustomUser.Roles.MANAGER, CustomUser.Roles.SUPERVISOR]
    add_roles = [CustomUser.Roles.MANAGER]
    change_roles = [CustomUser.Roles.MANAGER]
    delete_roles = [CustomUser.Roles.MANAGER]


class OperatorOnlyAdmin(RoleBasedAdmin):
    view_roles = [CustomUser.Roles.OPERATOR, CustomUser.Roles.SUPERVISOR]
    add_roles = [CustomUser.Roles.OPERATOR]
    change_roles = [CustomUser.Roles.OPERATOR]
    delete_roles = [CustomUser.Roles.OPERATOR]