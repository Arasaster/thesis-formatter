from django.shortcuts import get_object_or_404, render
from django.contrib.auth.decorators import login_required
from formatter.models import Document

@login_required
def document_list(request):
    documents = Document.objects.filter(
        user=request.user
    ).order_by('-created_at')
    
    return render(request, 'documents/list.html', {
        'documents': documents
    })

@login_required
def download(request, doc_id):
    doc = get_object_or_404(Document, id=doc_id, user=request.user)
    return render(request, 'documents/download.html', {'doc': doc})