from django.contrib import admin
from .models import Order

# class OrderAdmin(admin.ModelAdmin):
#     def has_add_permission(self, request):
#         return request.user.groups.filter(name='Operator').exists()
#
#     def has_view_permission(self, request, obj=None):
#         return request.user.groups.filter(name__in=['Operator', 'Supervisor']).exists()
#
# admin.site.register(Order, OrderAdmin)