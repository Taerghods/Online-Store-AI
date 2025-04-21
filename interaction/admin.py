from django.contrib import admin
from core.admin import OperatorOnlyAdmin
from interaction.models import *


@admin.register(Comment)
class CommentAdmin(OperatorOnlyAdmin):
    list_display = ('product', 'user', 'rating'   , 'text', 'created_at')