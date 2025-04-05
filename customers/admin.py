from django.contrib import admin
from .models import *

@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'tell', 'email', 'role', 'is_active', 'is_staff', 'is_superuser', 'created_at', 'updated_at')
    list_filter = ('role', 'is_active', 'is_staff', 'is_superuser')
    search_fields = ('username', 'email', 'role')
    ordering = ('-created_at',)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('province', 'city', 'street', 'zip_code', 'user', 'created_at', 'updated_at', 'is_deleted')
    list_filter = ('city',)
    search_fields = ('user.username', 'city')
    ordering = ('city',)