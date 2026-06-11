from django.urls import path
from . import views

app_name = 'leaderboard'

urlpatterns = [
    path('tabla/', views.general_view, name='general'),
    path('tabla/fase/<int:phase_id>/', views.phase_view, name='phase'),
    path('tabla/jugador/<int:user_id>/', views.player_detail_view, name='player_detail'),
]
