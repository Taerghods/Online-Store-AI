from django.contrib import admin
from interaction.models import *


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'text', 'created_at')