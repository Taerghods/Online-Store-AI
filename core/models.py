from django.db import models


class TimeMixin(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        abstract = True


# حذف منطقی: توی همه مدل‌ها با is_deleted پیاده‌سازی شده و توی کوئری‌ها باید فیلتر بشه (مثلاً Model.objects.filter(is_deleted=False)).