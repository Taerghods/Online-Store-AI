from django import forms
from django.utils.timezone import now
from datetime import timedelta
from .models import Discount


class DiscountCodeAdminForm(forms.ModelForm):
    class Meta:
        model = Discount
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # فقط وقتی فرم برای اضافه کردن آیتم جدیده (نه ویرایش)
        if not self.instance.pk:
            self.fields['expires_at'].initial = now() + timedelta(days=3)