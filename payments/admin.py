from django.contrib import admin
from .models import CreditPackage, UserCredit, Payment

# Register your models here.
admin.site.register(CreditPackage)
admin.site.register(UserCredit)
admin.site.register(Payment)