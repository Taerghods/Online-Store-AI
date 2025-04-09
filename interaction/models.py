from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from accounts.models import CustomUser
from core.models import TimeMixin


class Like(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)  # نوع محتوای لایک شده
    object_id = models.PositiveIntegerField()  # شناسه محتوای لایک شده
    content_object = GenericForeignKey('content_type', 'object_id')  # محتوای لایک شده
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"like: {self.content_object, self.object_id}"


class Comment(TimeMixin):
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    likes = GenericRelation(Like)
    text = models.TextField()

    def __str__(self):
        return f"Comment by {self.text} on {self.user.username}'s post {self.product.name}"