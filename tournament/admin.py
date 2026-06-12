from django.contrib import admin
from .models import (
    Group,
    Match,
    Phase,
    PrizeRule,
    PunishmentAssignment,
    PunishmentRule,
    ScoringRule,
    Team,
    Tournament,
    TournamentChampion,
    TournamentMembership,
    TournamentTeam,
)


class PhaseInline(admin.TabularInline):
    model = Phase
    extra = 1
    fields = ('name', 'group', 'phase_type', 'order', 'is_active', 'is_enabled')


class PrizeRuleInline(admin.TabularInline):
    model = PrizeRule
    extra = 1
    fields = ('place', 'percentage', 'description', 'is_enabled')


class TournamentMembershipInline(admin.TabularInline):
    model = TournamentMembership
    extra = 0
    fields = ('user', 'role', 'status', 'entry_paid', 'contribution_amount')


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ('name', 'format_type', 'access_type', 'invite_code', 'entry_fee', 'total_prize_pool', 'is_active', 'created_at')
    list_filter = ('format_type', 'access_type', 'is_active', 'uses_group_stage', 'uses_knockout')
    search_fields = ('name', 'invite_code')
    inlines = [PhaseInline, PrizeRuleInline, TournamentMembershipInline]


class MatchInline(admin.TabularInline):
    model = Match
    extra = 1
    fields = ('group', 'team_a_ref', 'team_b_ref', 'team_a', 'team_b', 'kickoff', 'round_number', 'is_knockout', 'is_enabled')


@admin.register(Phase)
class PhaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'tournament', 'group', 'phase_type', 'order', 'is_active', 'is_enabled')
    list_filter = ('tournament', 'phase_type', 'is_active', 'is_enabled')
    inlines = [MatchInline]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'kickoff', 'bet_closed_at', 'is_settled', 'is_enabled', 'result_a_goals', 'result_b_goals')
    list_filter = ('phase__tournament', 'phase', 'group', 'is_settled', 'is_knockout', 'is_enabled')
    readonly_fields = ('bet_closed_at',)
    search_fields = ('team_a', 'team_b', 'team_a_ref__name', 'team_b_ref__name')
    fieldsets = (
        ('Partido', {
            'fields': (
                'phase', 'group',
                'team_a_ref', 'team_b_ref', 'team_a', 'team_b',
                'kickoff', 'bet_closed_at', 'round_number',
                'is_knockout', 'is_enabled',
                'canvas_x', 'canvas_y', 'canvas_meta',
            ),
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


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ('name', 'short_name', 'code', 'country', 'is_enabled', 'deleted_at')
    list_filter = ('is_enabled', 'country')
    search_fields = ('name', 'short_name', 'code', 'country')


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'tournament', 'order', 'is_enabled')
    list_filter = ('tournament', 'is_enabled')
    search_fields = ('name', 'tournament__name')


@admin.register(TournamentTeam)
class TournamentTeamAdmin(admin.ModelAdmin):
    list_display = ('team', 'tournament', 'group', 'seed', 'canvas_lane', 'is_enabled')
    list_filter = ('tournament', 'group', 'is_enabled')
    search_fields = ('team__name', 'tournament__name')


@admin.register(TournamentMembership)
class TournamentMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'tournament', 'role', 'status', 'entry_paid', 'contribution_amount', 'joined_at')
    list_filter = ('tournament', 'role', 'status', 'entry_paid')
    search_fields = ('user__username', 'user__email', 'tournament__name')


@admin.register(PrizeRule)
class PrizeRuleAdmin(admin.ModelAdmin):
    list_display = ('tournament', 'place', 'percentage', 'is_enabled')
    list_filter = ('tournament', 'is_enabled')


@admin.register(ScoringRule)
class ScoringRuleAdmin(admin.ModelAdmin):
    list_display = ('label', 'tournament', 'code', 'points', 'is_enabled', 'knockout_only', 'order')
    list_filter = ('tournament', 'is_enabled', 'knockout_only')
    search_fields = ('label', 'code', 'tournament__name')


class PunishmentAssignmentInline(admin.TabularInline):
    model = PunishmentAssignment
    extra = 0
    readonly_fields = ('assigned_at',)


@admin.register(PunishmentRule)
class PunishmentRuleAdmin(admin.ModelAdmin):
    list_display = ('title', 'tournament', 'scope', 'phase', 'match', 'lowest_count', 'is_enabled')
    list_filter = ('tournament', 'scope', 'is_enabled')
    search_fields = ('title', 'description')
    inlines = [PunishmentAssignmentInline]


@admin.register(PunishmentAssignment)
class PunishmentAssignmentAdmin(admin.ModelAdmin):
    list_display = ('user', 'rule', 'points', 'status', 'assigned_at', 'resolved_at')
    list_filter = ('status', 'rule__tournament')
    search_fields = ('user__username', 'user__email', 'rule__title')


@admin.register(TournamentChampion)
class TournamentChampionAdmin(admin.ModelAdmin):
    list_display = ('tournament', 'position', 'user', 'points', 'prize_amount', 'awarded_at')
    list_filter = ('tournament', 'position')
    search_fields = ('user__username', 'user__email', 'tournament__name')
