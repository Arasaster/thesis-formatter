from django.urls import path
from . import views

app_name = 'formatter'

urlpatterns = [
    path('upload/', views.upload, name='upload'),
    path('processing/<int:doc_id>/', views.processing, name='processing'),
    path('result/<int:doc_id>/', views.result, name='result'),
]
