from django.contrib import admin
from .models import Product

# class ProductAdmin(admin.ModelAdmin):
#     def has_add_permission(self, request):
#         return request.user.groups.filter(name='ProductManager').exists()
#
#     def has_change_permission(self, request, obj=None):
#         return request.user.groups.filter(name='ProductManager').exists()
#
#     def has_delete_permission(self, request, obj=None):
#         return request.user.groups.filter(name='ProductManager').exists()
#
#     def has_view_permission(self, request, obj=None):
#         return request.user.groups.filter(name__in=['ProductManager', 'Supervisor']).exists()
#
# admin.site.register(Product, ProductAdmin)