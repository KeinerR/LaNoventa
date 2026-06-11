from django.urls import path
from . import views

app_name = 'tournament'

urlpatterns = [
    path('quiniela/', views.my_predictions_view, name='my_predictions'),
    path('quiniela/<int:phase_id>/', views.my_predictions_view, name='my_predictions_phase'),
    path('partido/<int:match_id>/rivales/', views.match_rivals_view, name='match_rivals'),
    path('partido/<int:match_id>/resultado/', views.enter_result_view, name='enter_result'),
    path('fases/', views.phase_list_view, name='phase_list'),
    path('panel-control/', views.admin_dashboard_view, name='admin_dashboard'),
    path('panel-control/torneo/nuevo/', views.admin_create_tournament_view, name='admin_create_tournament'),
    path('panel-control/fase/nueva/', views.admin_create_phase_view, name='admin_create_phase'),
    path('panel-control/partido/nuevo/', views.admin_create_match_view, name='admin_create_match'),
]

