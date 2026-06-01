from django.urls import path
from . import views

app_name = 'documents'

urlpatterns = [
    path('', views.document_list, name='list'),
    path('download/<int:doc_id>/', views.download, name='download'),
]