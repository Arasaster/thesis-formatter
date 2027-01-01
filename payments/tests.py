from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import CreditPackage, Payment, UserCredit


@override_settings(PAYSTACK_SECRET_KEY="test-secret")
class PaymentVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student",
            email="student@example.com",
            password="test-password",
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="test-password",
        )
        self.package = CreditPackage.objects.create(
            name="10 credits",
            credits=10,
            price=Decimal("500.00"),
            description="Test package",
        )
        self.payment = Payment.objects.create(
            user=self.user,
            package=self.package,
            amount=Decimal("500.00"),
            reference="test-reference",
            status="pending",
        )
        UserCredit.objects.create(user=self.user, credits=0)

    def gateway_response(self, amount=50000, reference="test-reference"):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "status": True,
            "data": {
                "status": "success",
                "reference": reference,
                "amount": amount,
                "currency": "NGN",
            },
        }
        return response

    @patch("payments.views.requests.get")
    def test_successful_payment_adds_package_credits(self, mock_get):
        mock_get.return_value = self.gateway_response()
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("payments:verify"),
            {"reference": self.payment.reference},
        )

        self.assertRedirects(
            response,
            reverse("dashboard:home"),
            fetch_redirect_response=False,
        )
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "success")
        self.assertEqual(UserCredit.objects.get(user=self.user).credits, 10)
        mock_get.assert_called_once()

    @patch("payments.views.requests.get")
    def test_payment_reference_cannot_credit_another_user(self, mock_get):
        mock_get.return_value = self.gateway_response()
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("payments:verify"),
            {"reference": self.payment.reference},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(UserCredit.objects.get(user=self.user).credits, 0)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "pending")
        mock_get.assert_not_called()

    @patch("payments.views.requests.get")
    def test_wrong_amount_does_not_add_credits(self, mock_get):
        mock_get.return_value = self.gateway_response(amount=100)
        self.client.force_login(self.user)

        self.client.get(
            reverse("payments:verify"),
            {"reference": self.payment.reference},
        )

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "pending")
        self.assertEqual(UserCredit.objects.get(user=self.user).credits, 0)

    @patch("payments.views.requests.get")
    def test_repeated_verification_does_not_add_credits_twice(self, mock_get):
        mock_get.return_value = self.gateway_response()
        self.client.force_login(self.user)
        verify_url = reverse("payments:verify")

        self.client.get(verify_url, {"reference": self.payment.reference})
        self.client.get(verify_url, {"reference": self.payment.reference})

        self.assertEqual(UserCredit.objects.get(user=self.user).credits, 10)
        self.assertEqual(mock_get.call_count, 1)
