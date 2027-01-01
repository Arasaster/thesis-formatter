from decimal import Decimal, InvalidOperation
import uuid

import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from .models import CreditPackage, Payment, UserCredit


def pricing(request):
    packages = CreditPackage.objects.all().order_by("price")
    return render(request, "payments/pricing.html", {"packages": packages})


@login_required
def checkout(request):
    if request.method != "POST":
        return redirect("payments:pricing")

    package = get_object_or_404(CreditPackage, id=request.POST.get("package_id"))
    reference = str(uuid.uuid4())

    Payment.objects.create(
        user=request.user,
        package=package,
        amount=package.price,
        reference=reference,
        status="pending",
    )

    amount_kobo = int(package.price * 100)
    return render(
        request,
        "payments/checkout.html",
        {
            "package": package,
            "reference": reference,
            "email": request.user.email,
            "amount_kobo": amount_kobo,
            "public_key": settings.PAYSTACK_PUBLIC_KEY,
        },
    )


@login_required
def verify_payment(request):
    reference = request.GET.get("reference")
    if not reference:
        return redirect("payments:pricing")

    # Only the account that initiated a payment may complete its verification.
    payment = get_object_or_404(Payment, reference=reference, user=request.user)

    if payment.status == "success":
        return redirect("dashboard:home")

    if not settings.PAYSTACK_SECRET_KEY:
        return redirect("payments:pricing")

    try:
        response = requests.get(
            f"https://api.paystack.co/transaction/verify/{reference}",
            headers={"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return redirect("payments:pricing")

    gateway_data = payload.get("data") or {}
    if (
        payload.get("status") is not True
        or gateway_data.get("status") != "success"
        or gateway_data.get("reference") != reference
        or gateway_data.get("currency") != "NGN"
    ):
        return redirect("payments:pricing")

    try:
        paid_amount = int(gateway_data.get("amount"))
        expected_amount = int(Decimal(payment.amount) * 100)
    except (TypeError, ValueError, InvalidOperation):
        return redirect("payments:pricing")

    if paid_amount != expected_amount:
        return redirect("payments:pricing")

    # Lock the payment row so concurrent callbacks cannot credit it twice.
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(
            reference=reference,
            user=request.user,
        )

        if payment.status != "success":
            if payment.package_id is None:
                return redirect("payments:pricing")

            user_credit, _ = UserCredit.objects.get_or_create(user=payment.user)
            user_credit = UserCredit.objects.select_for_update().get(pk=user_credit.pk)
            user_credit.credits += payment.package.credits
            user_credit.save(update_fields=["credits", "updated_at"])

            payment.status = "success"
            payment.save(update_fields=["status"])

    return redirect("dashboard:home")
