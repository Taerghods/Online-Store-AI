from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from django.utils import timezone

from orders.models import Order, OrderItem, Payment, Refund, ReturnRequest
from products.models import Category, Product

from .services import get_sales_dashboard_data



class SalesDashboardPermissionTests(TestCase):
    def setUp(self):
        self.url = reverse("sales-dashboard")

        self.manager = CustomUser.objects.create_user(
            username="dashboard_manager",
            email="manager@example.com",
            password="test-password",
            role=CustomUser.Roles.MANAGER,
        )

        self.supervisor = CustomUser.objects.create_user(
            username="dashboard_supervisor",
            email="supervisor@example.com",
            password="test-password",
            role=CustomUser.Roles.SUPERVISOR,
        )

        self.operator = CustomUser.objects.create_user(
            username="dashboard_operator",
            email="operator@example.com",
            password="test-password",
            role=CustomUser.Roles.OPERATOR,
        )

        self.customer = CustomUser.objects.create_user(
            username="dashboard_customer",
            email="customer@example.com",
            password="test-password",
            role=CustomUser.Roles.CUSTOMER,
        )

        self.dashboard_data = {
            "gross_sales": 100000,
            "refund_total": 10000,
            "net_sales": 90000,
            "paid_order_count": 2,
            "average_order": 50000,
            "status_rows": [],
            "top_products": [],
            "sales_chart": [],
        }

    @patch("dashboard.views.get_sales_dashboard_data")
    def test_manager_can_view_dashboard(self, mock_data):
        mock_data.return_value = self.dashboard_data
        self.client.force_login(self.manager)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        mock_data.assert_called_once()

    @patch("dashboard.views.get_sales_dashboard_data")
    def test_supervisor_can_view_dashboard(self, mock_data):
        mock_data.return_value = self.dashboard_data
        self.client.force_login(self.supervisor)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        mock_data.assert_called_once()

    @patch("dashboard.views.get_sales_dashboard_data")
    def test_superuser_can_view_dashboard(self, mock_data):
        mock_data.return_value = self.dashboard_data

        superuser = CustomUser.objects.create_superuser(
            username="dashboard_admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(superuser)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        mock_data.assert_called_once()

    def test_operator_cannot_view_dashboard(self):
        self.client.force_login(self.operator)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_view_dashboard(self):
        self.client.force_login(self.customer)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    @patch("dashboard.views.get_sales_dashboard_data")
    def test_date_filters_are_passed_to_service(self, mock_data):
        mock_data.return_value = self.dashboard_data
        self.client.force_login(self.manager)

        self.client.get(
            self.url,
            {
                "start_date": "2026-01-01",
                "end_date": "2026-01-31",
            },
        )

        mock_data.assert_called_once_with(
            date(2026, 1, 1),
            date(2026, 1, 31),
        )



class SalesDashboardCalculationTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()

        self.customer = CustomUser.objects.create_user(
            username="sales_customer",
            email="sales@example.com",
            password="test-password",
            role=CustomUser.Roles.CUSTOMER,
        )

        self.category = Category.objects.create(
            name="Test Category",
            slug="test-category",
        )

        self.product = Product.objects.create(
            name="Test Product",
            brand="Test Brand",
            stock=20,
            stock_remaining=20,
            price=5000,
            category=self.category,
        )

        self.first_order = self.create_order("pending")
        self.first_item = OrderItem.objects.create(
            order=self.first_order,
            product=self.product,
            quantity=2,
        )
        self.first_order.status_buy = "delivered"
        self.first_order.status_payment = "Paid"
        self.first_order.save(update_fields=["status_buy", "status_payment"])
        self.first_payment = self.create_payment(
            self.first_order,
            10000,
            Payment.STATUS_PAID,
        )

        self.second_order = self.create_order("pending")
        OrderItem.objects.create(
            order=self.second_order,
            product=self.product,
            quantity=1,
        )
        self.second_order.status_buy = "delivered"
        self.second_order.status_payment = "Paid"
        self.second_order.save(update_fields=["status_buy", "status_payment"])
        self.second_payment = self.create_payment(
            self.second_order,
            5000,
            Payment.STATUS_PAID,
        )

        failed_order = self.create_order("processing")
        self.create_payment(
            failed_order,
            9000,
            Payment.STATUS_FAILED,
        )

        cancelled_order = self.create_order("cancelled")
        self.create_payment(
            cancelled_order,
            7000,
            Payment.STATUS_PAID,
        )

        return_request = ReturnRequest.objects.create(
            order=self.first_order,
            reason="Test refund",
        )

        Refund.objects.create(
            return_request=return_request,
            payment=self.first_payment,
            amount_toman=2500,
            amount_rial=25000,
            status=Refund.STATUS_PAID,
            processed_at=timezone.now(),
        )

    def create_order(self, status):
        return Order.objects.create(
            user=self.customer,
            status_buy=status,
            status_payment="Not_Paid" if status == "pending" else "Paid",
        )

    def create_payment(self, order, amount, status):
        return Payment.objects.create(
            order=order,
            amount_toman=amount,
            amount_rial=amount * 10,
            status=status,
        )

    def test_sales_totals_refunds_and_top_products(self):
        data = get_sales_dashboard_data(self.today, self.today)

        self.assertEqual(data["gross_sales"], 15000)
        self.assertEqual(data["refund_total"], 2500)
        self.assertEqual(data["net_sales"], 12500)

        self.assertEqual(data["paid_order_count"], 2)
        self.assertEqual(data["average_order"], 7500)

        self.assertEqual(len(data["top_products"]), 1)
        self.assertEqual(
            data["top_products"][0]["product__name"],
            "Test Product",
        )
        self.assertEqual(data["top_products"][0]["units_sold"], 3)
        self.assertEqual(data["top_products"][0]["revenue"], 15000)

        self.assertEqual(
            data["sales_chart"][0]["amount"],
            15000,
        )

    def test_failed_and_cancelled_payments_are_excluded(self):
        data = get_sales_dashboard_data(self.today, self.today)

        self.assertNotEqual(data["gross_sales"], 29000)
        self.assertEqual(data["gross_sales"], 15000)
        self.assertEqual(data["paid_order_count"], 2)
