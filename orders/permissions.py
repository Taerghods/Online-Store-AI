# def has_change_permission(self, request, obj=None):
#     if request.user.role == 'supervisor':
#         return False
#     if request.user.role == 'operator':
#         return True  # اپراتور می‌تونه سفارشات رو ویرایش کنه
#     return super().has_change_permission(request, obj)
#
# def has_add_permission(self, request):
#     if request.user.role == 'supervisor':
#         return False
#     if request.user.role == 'operator':
#         return True  # اپراتور می‌تونه سفارش اضافه کنه
#     return super().has_add_permission(request)
#
# def has_delete_permission(self, request, obj=None):
#     if request.user.role == 'supervisor':
#         return False
#     if request.user.role == 'operator':
#         return True  # اپراتور می‌تونه سفارش حذف کنه
#     return super().has_delete_permission(request, obj)

# class Meta:
#     permissions = [
#         ("add_order", "Can add order"),
#         ("change_order", "Can change order"),
#         ("delete_order", "Can delete order"),
#     ]
