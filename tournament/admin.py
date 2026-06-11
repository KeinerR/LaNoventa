from django.contrib import admin
from .models import Tournament, Phase, Match


class PhaseInline(admin.TabularInline):
    model = Phase
    extra = 1
    fields = ('name', 'phase_type', 'order', 'is_active')


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    inlines = [PhaseInline]


class MatchInline(admin.TabularInline):
    model = Match
    extra = 1
    fields = ('team_a', 'team_b', 'kickoff', 'is_knockout')


@admin.register(Phase)
class PhaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'tournament', 'phase_type', 'order', 'is_active')
    list_filter = ('tournament', 'phase_type', 'is_active')
    inlines = [MatchInline]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'kickoff', 'is_settled', 'result_a_goals', 'result_b_goals')
    list_filter = ('phase__tournament', 'phase', 'is_settled', 'is_knockout')
    readonly_fields = ('bet_closed_at',)
    fieldsets = (
        ('Partido', {
            'fields': ('phase', 'team_a', 'team_b', 'kickoff', 'bet_closed_at', 'is_knockout'),
        }),
        ('Resultado Real', {
            'fields': (
                'result_a_goals', 'result_b_goals',
                'result_both_score', 'result_line_2_5',
                'result_first_scorer', 'result_red_card',
                'result_clean_sheet', 'result_penalty',
                'result_who_advances',
                'is_settled', 'settled_at',
            ),
        }),
    )
