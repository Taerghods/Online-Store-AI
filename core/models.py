from django.conf import settings
from django.db import models


class TimeMixin(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        abstract = True


class Store(TimeMixin):
    name = models.CharField(max_length=255, verbose_name="نام فروشگاه")
    slug = models.SlugField(max_length=255, unique=True, allow_unicode=True, verbose_name="اسلاگ")
    domain = models.CharField(max_length=255, unique=True, blank=True, null=True, verbose_name="دامنه")
    logo = models.ImageField(upload_to="store_logos/", blank=True, null=True, verbose_name="لوگو")
    favicon = models.ImageField(upload_to="store_favicons/", blank=True, null=True, verbose_name="فاوآیکون")
    primary_color = models.CharField(max_length=20, default="#000000", verbose_name="رنگ اصلی")
    secondary_color = models.CharField(max_length=20, default="#ffffff", verbose_name="رنگ فرعی")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_stores", verbose_name="مالک")
    is_active = models.BooleanField(default=True, verbose_name="فعال")

    class Meta:
        verbose_name = "فروشگاه"
        verbose_name_plural = "فروشگاه‌ها"

    def __str__(self):
        return self.name


class StoreMembership(TimeMixin):
    class Roles(models.TextChoices):
        MANAGER = "manager", "مدیر"
        SUPERVISOR = "supervisor", "ناظر"
        OPERATOR = "operator", "اپراتور"
        CUSTOMER = "customer", "مشتری"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="memberships", verbose_name="فروشگاه")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="store_memberships", verbose_name="کاربر")
    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.CUSTOMER, verbose_name="نقش")

    class Meta:
        verbose_name = "عضویت فروشگاه"
        verbose_name_plural = "عضویت‌های فروشگاه"

        constraints = [
            models.UniqueConstraint(fields=["store", "user"], name="unique_store_user")]

    def __str__(self):
        return f"{self.user.username} - {self.store.name} - {self.role}"