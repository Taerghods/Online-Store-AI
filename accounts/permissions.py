# @receiver(post_save, sender=CustomUser)
# def set_permissions(sender, instance, created, **kwargs):
#     if created:  # فقط وقتی کاربر جدید ساخته می‌شه
#         if instance.role == 'operator':
#             # گروه اپراتورها رو بساز یا بگیر
#             group, _ = Group.objects.get_or_create(name='Operators')
#
#             # پرمیشن‌های مورد نیاز (باید این‌ها رو توی مدل‌های مربوطه تعریف کنید)
#             permissions = Permission.objects.filter(
#                 codename__in=[
#                     'add_customuser', 'change_customuser', 'delete_customuser',  # برای مشتریان
#                     'add_order', 'change_order', 'delete_order',  # برای سفارشات
#                     'add_address', 'change_address', 'delete_address'  # برای آدرس‌ها
#                 ]
#             )
#             group.permissions.set(permissions)
#             instance.groups.add(group)
#         elif instance.role == 'supervisor':
#             # ناظر هیچ پرمیشنی برای تغییر نداشته باشه
#             instance.user_permissions.clear()



# @admin.register(CustomUser)
    # def has_change_permission(self, request, obj=None):
    #     # ناظر نمی‌تونه ویرایش کنه
    #     if request.user.role == 'supervisor':
    #         return False
    #     # اپراتور فقط مشتری‌ها رو می‌تونه ویرایش کنه
    #     if request.user.role == 'operator' and obj and obj.role != 'customer':
    #         return False
    #     return super().has_change_permission(request, obj)
    #
    # def has_add_permission(self, request):
    #     # ناظر نمی‌تونه اضافه کنه
    #     if request.user.role == 'supervisor':
    #         return False
    #     # اپراتور فقط مشتری اضافه کنه
    #     if request.user.role == 'operator':
    #         return True
    #     return super().has_add_permission(request)
    #
    # def has_delete_permission(self, request, obj=None):
    #     # ناظر نمی‌تونه حذف کنه
    #     if request.user.role == 'supervisor':
    #         return False
    #     # اپراتور فقط مشتری‌ها رو می‌تونه حذف کنه
    #     if request.user.role == 'operator' and obj and obj.role != 'customer':
    #         return False
    #     return super().has_delete_permission(request, obj)
    #
    # def get_queryset(self, request):
    #     qs = super().get_queryset(request)
    #     # اپراتور فقط مشتری‌ها رو ببینه
    #     if request.user.role == 'operator':
    #         return qs.filter(role='customer')
    #     return qs



# @admin.register(Address)
    # def has_change_permission(self, request, obj=None):
    #     if request.user.role == 'supervisor':
    #         return False
    #     if request.user.role == 'operator':
    #         return True  # اپراتور می‌تونه آدرس ویرایش کنه
    #     return super().has_change_permission(request, obj)
    #
    # def has_add_permission(self, request):
    #     if request.user.role == 'supervisor':
    #         return False
    #     if request.user.role == 'operator':
    #         return True  # اپراتور می‌تونه آدرس اضافه کنه
    #     return super().has_add_permission(request)
    #
    # def has_delete_permission(self, request, obj=None):
    #     if request.user.role == 'supervisor':
    #         return False
    #     if request.user.role == 'operator':
    #         return True  # اپراتور می‌تونه آدرس حذف کنه
    #     return super().has_delete_permission(request, obj)


# class Meta:
#     permissions = [
#         ("add_address", "Can add address"),
#         ("change_address", "Can change address"),
#         ("delete_address", "Can delete address"),
#     ]
