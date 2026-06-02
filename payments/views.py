from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
from django.conf import settings
from .models import CreditPackage, UserCredit, Payment
import requests
import uuid

def pricing(request):
    packages = CreditPackage.objects.all().order_by('price')
    return render(request, 'payments/pricing.html', {
        'packages': packages
    })

@login_required
def checkout(request):
    if request.method == 'POST':
        package_id = request.POST.get('package_id')
        package = CreditPackage.objects.get(id=package_id)
        reference = str(uuid.uuid4())

        # Create pending payment
        Payment.objects.create(
            user=request.user,
            package=package,
            amount=package.price,
            reference=reference,
            status='pending'
        )

        # Amount in kobo (Paystack uses smallest currency unit)
        amount_kobo = int(package.price * 100)

        return render(request, 'payments/checkout.html', {
            'package': package,
            'reference': reference,
            'email': request.user.email,
            'amount_kobo': amount_kobo,
            'public_key': settings.PAYSTACK_PUBLIC_KEY,
        })

    return redirect('payments:pricing')

@login_required
def verify_payment(request):
    reference = request.GET.get('reference')

    if not reference:
        return redirect('payments:pricing')

    # Verify with Paystack
    headers = {
        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'
    }

    try:
        response = requests.get(
            f'https://api.paystack.co/transaction/verify/{reference}',
            headers=headers
        )
        data = response.json()

        if data.get('data', {}).get('status') == 'success':
            payment = Payment.objects.get(reference=reference)

            # Prevent double crediting
            if payment.status != 'success':
                payment.status = 'success'
                payment.save()

                # Add credits
                user_credit, created = UserCredit.objects.get_or_create(
                    user=request.user
                )
                user_credit.credits += payment.package.credits
                user_credit.save()

            return redirect('dashboard:home')

        else:
            return redirect('payments:pricing')

    except Exception as e:
        return redirect('payments:pricing')