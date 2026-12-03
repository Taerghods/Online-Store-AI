from accounts.models import CustomUser
from django import forms
from django.utils.timezone import now
from datetime import timedelta
from .models import DiscountCode


class DiscountCodeAdminForm(forms.ModelForm):
    class Meta:
        model = DiscountCode
        fields = '__all__'
        widgets = {
            'assigned_users': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_users'].queryset = CustomUser.objects.filter(
            role=CustomUser.Roles.CUSTOMER,
            is_active=True,
        ).order_by('username')

        # فقط وقتی فرم برای اضافه کردن آیتم جدیده (نه ویرایش)
        if not self.instance.pk:
            self.fields['expires_at'].initial = now() + timedelta(days=3)