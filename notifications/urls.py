from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notifications_view, name='list'),
    path('<int:pk>/leer/', views.mark_read_view, name='mark_read'),
    path('leer-todas/', views.mark_all_read_view, name='mark_all_read'),
]
