from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from .serializer import *
from interaction.models import *


class CommentModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    model = Comment
    queryset = model.objects.all()
    serializer_class = CommentSerializer