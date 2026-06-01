from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from payments.models import UserCredit
from formatter.models import Document

@login_required
def dashboard(request):
    user_credit, created = UserCredit.objects.get_or_create(user=request.user)
    doc_count = Document.objects.filter(user=request.user, status='completed').count()
    return render(request, 'dashboard/home.html', {
        'user': request.user,
        'credits': user_credit.credits,
        'doc_count': doc_count,
        'time_saved': doc_count * 8,
    })