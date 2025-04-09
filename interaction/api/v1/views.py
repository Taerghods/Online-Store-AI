from rest_framework import viewsets
from .serializer import *
from interaction.models import *


class LikeModelViewSet(viewsets.ModelViewSet):
    model = Like
    queryset = model.objects.all()
    serializer_class = LikeSerializer


class CommentModelViewSet(viewsets.ModelViewSet):
    model = Comment
    queryset = model.objects.all()
    serializer_class = CommentSerializer