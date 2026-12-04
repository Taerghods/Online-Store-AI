from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import CustomUser
from .services import get_sales_dashboard_data


@login_required
def sales_dashboard(request):
    allowed_roles = (
        CustomUser.Roles.MANAGER,
        CustomUser.Roles.SUPERVISOR,
    )

    if not request.user.is_superuser and request.user.role not in allowed_roles:
        raise PermissionDenied

    today = timezone.localdate()
    default_start = today - timedelta(days=29)

    start_date = parse_date(request.GET.get("start_date", "")) or default_start
    end_date = parse_date(request.GET.get("end_date", "")) or today

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    context = {
        "start_date": start_date,
        "end_date": end_date,
        **get_sales_dashboard_data(start_date, end_date),
    }

    return render(request, "dashboard/sales_dashboard.html", context)
