from rest_framework import serializers
from interaction.models import *


class LikeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Like
        fields = ['user', 'content_type', 'created_at']


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['product', 'user', 'text', 'like', 'created_at', 'updated_at']