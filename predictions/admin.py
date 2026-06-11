from django.contrib import admin
from .models import Prediction


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ('user', 'match', 'a_goals', 'b_goals', 'points', 'exact_score_hit', 'result_hit')
    list_filter = ('match__phase__tournament', 'match__phase', 'exact_score_hit', 'result_hit')
    search_fields = ('user__first_name', 'user__email', 'match__team_a', 'match__team_b')
    readonly_fields = ('points', 'exact_score_hit', 'result_hit', 'submitted_at', 'updated_at')
