from rest_framework import serializers
from interaction.models import *


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['product', 'user', 'rating', 'text', 'created_at']
        read_only_fields = ['created_at']