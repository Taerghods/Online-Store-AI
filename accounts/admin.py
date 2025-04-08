from django.contrib import admin
from .models import *

@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'tell', 'email', 'role', 'is_active', 'is_staff', 'is_superuser', 'created_at', 'updated_at')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('username', 'email', 'role')
    ordering = ('-created_at',)

    def save_model(self, request, obj, form, change):
        if not change:
            raw_password = obj.password
            obj.set_password(raw_password)
        elif change and 'password' in form.changed_data:
            raw_password = obj.password
            obj.set_password(raw_password)

        if not obj.pk:
            super().save_model(request, obj, form, change)

        if not obj.is_active:
            self.message_user(request, "User account is disabled.", level='ERROR')
            return

        obj.save()
        super().save_model(request, obj, form, change)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('province', 'city', 'street', 'zip_code', 'user', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('city',)
    search_fields = ('user.username', 'city')
    ordering = ('city',)