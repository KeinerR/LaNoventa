from django import forms
from .models import Group, Match, Phase, ScoringRule, Team, Tournament, TournamentTeam


class MatchResultForm(forms.ModelForm):
    """Form for admins to enter the real match result."""
    class Meta:
        model = Match
        fields = [
            'result_a_goals', 'result_b_goals',
            'result_both_score', 'result_line_2_5',
            'result_first_scorer', 'result_red_card',
            'result_clean_sheet', 'result_penalty',
            'result_who_advances',
        ]
        widgets = {
            'result_a_goals': forms.NumberInput(attrs={'min': 0, 'max': 20}),
            'result_b_goals': forms.NumberInput(attrs={'min': 0, 'max': 20}),
        }

    def clean(self):
        cleaned = super().clean()
        a = cleaned.get('result_a_goals')
        b = cleaned.get('result_b_goals')
        if a is None or b is None:
            raise forms.ValidationError('Debes ingresar los goles de ambos equipos.')
        
        # Auto-derive some fields
        total = a + b
        cleaned['result_both_score'] = a > 0 and b > 0
        cleaned['result_line_2_5'] = 'over' if total > 2 else 'under'
        
        if a > 0 and b > 0:
            pass  # first_scorer should be entered manually
        elif a == 0 and b == 0:
            cleaned['result_first_scorer'] = 'none'
        
        # Clean sheet logic
        if b == 0 and a > 0:
            cleaned['result_clean_sheet'] = 'A'
        elif a == 0 and b > 0:
            cleaned['result_clean_sheet'] = 'B'
        elif a == 0 and b == 0:
            cleaned['result_clean_sheet'] = 'none'  # both kept clean sheet, but we treat as 'none' for simplicity
        else:
            cleaned['result_clean_sheet'] = 'none'
        
        return cleaned


class TournamentForm(forms.ModelForm):
    class Meta:
        model = Tournament
        fields = [
            'name', 'description', 'owner',
            'format_type', 'access_type', 'uses_group_stage',
            'uses_regular_rounds', 'uses_knockout',
            'entry_fee', 'prize_distribution',
            'prize_agreement', 'is_active',
        ]
        widgets = {
            'prize_agreement': forms.Textarea(attrs={'rows': 3}),
            'prize_distribution': forms.Textarea(attrs={'rows': 3}),
        }


class PhaseForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        tournament = kwargs.pop('tournament', None)
        super().__init__(*args, **kwargs)

        if tournament is None:
            tournament = self.instance.tournament if self.instance and self.instance.pk else None

        if tournament is None:
            tournament_id = self.data.get('tournament') or self.initial.get('tournament')
            if tournament_id:
                try:
                    tournament = Tournament.objects.get(pk=tournament_id)
                except (Tournament.DoesNotExist, ValueError, TypeError):
                    tournament = None

        if tournament:
            self.fields['group'].queryset = Group.objects.filter(
                tournament=tournament,
                is_enabled=True,
            ).order_by('order', 'name')
        else:
            self.fields['group'].queryset = Group.objects.none()

    class Meta:
        model = Phase
        fields = [
            'tournament', 'group', 'name', 'phase_type',
            'order', 'is_active', 'is_enabled',
        ]

    def clean(self):
        cleaned = super().clean()
        tournament = cleaned.get('tournament')
        group = cleaned.get('group')
        if tournament and group and group.tournament_id != tournament.id:
            self.add_error('group', 'El grupo seleccionado no pertenece a este torneo.')
        return cleaned


class GroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ['name', 'order', 'is_enabled']


class ScoringRuleForm(forms.ModelForm):
    class Meta:
        model = ScoringRule
        fields = ['label', 'points', 'is_enabled', 'knockout_only', 'order']


class GroupAwareSelect(forms.Select):
    def __init__(self, *args, option_group_ids=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.option_group_ids = {
            str(key): '' if value is None else str(value)
            for key, value in dict(option_group_ids or {}).items()
        }

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        if value not in (None, ''):
            key = str(getattr(value, 'value', value))
            option['attrs']['data-group-id'] = self.option_group_ids.get(key, '')
        return option


class MatchForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        tournament = kwargs.pop('tournament', None)
        super().__init__(*args, **kwargs)

        if tournament is None and self.instance and self.instance.pk:
            tournament = self.instance.phase.tournament

        if tournament is None:
            phase_id = self.data.get('phase') or self.initial.get('phase')
            if phase_id:
                try:
                    tournament = Phase.objects.select_related('tournament').get(pk=phase_id).tournament
                except (Phase.DoesNotExist, ValueError, TypeError):
                    tournament = None

        if tournament:
            phases = tournament.phases.filter(is_enabled=True).order_by('order', 'name')
            self.fields['phase'].queryset = phases
            self.fields['phase'].widget = GroupAwareSelect(
                option_group_ids=phases.values_list('id', 'group_id'),
            )
            self.fields['phase'].widget.choices = self.fields['phase'].choices
            self.fields['group'].queryset = tournament.groups.filter(is_enabled=True).order_by('order', 'name')
            tournament_teams = Team.objects.filter(
                tournament_slots__tournament=tournament,
                tournament_slots__is_enabled=True,
                is_enabled=True,
            ).distinct().order_by('name')
            team_group_ids = TournamentTeam.objects.filter(
                tournament=tournament,
                team__in=tournament_teams,
                is_enabled=True,
            ).values_list('team_id', 'group_id')
            self.fields['team_a_ref'].queryset = tournament_teams
            self.fields['team_b_ref'].queryset = tournament_teams
            self.fields['team_a_ref'].widget = GroupAwareSelect(option_group_ids=team_group_ids)
            self.fields['team_b_ref'].widget = GroupAwareSelect(option_group_ids=team_group_ids)
            self.fields['team_a_ref'].widget.choices = self.fields['team_a_ref'].choices
            self.fields['team_b_ref'].widget.choices = self.fields['team_b_ref'].choices

    class Meta:
        model = Match
        fields = [
            'phase', 'group',
            'team_a_ref', 'team_b_ref',
            'kickoff', 'round_number', 'is_knockout', 'is_enabled',
        ]
        labels = {
            'team_a_ref': 'Equipo A',
            'team_b_ref': 'Equipo B',
        }
        widgets = {
            'kickoff': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

    def clean(self):
        cleaned = super().clean()
        team_a_ref = cleaned.get('team_a_ref')
        team_b_ref = cleaned.get('team_b_ref')
        phase = cleaned.get('phase')
        group = cleaned.get('group')
        tournament = phase.tournament if phase else None
        effective_group = group or (phase.group if phase and phase.group_id else None)

        if tournament and group and group.tournament_id != tournament.id:
            self.add_error('group', 'El grupo seleccionado no pertenece al torneo de esta jornada.')
        if phase and group and phase.group_id and group.id != phase.group_id:
            self.add_error('group', 'El grupo seleccionado no coincide con el grupo de la jornada.')
        if tournament and team_a_ref and not TournamentTeam.objects.filter(
            tournament=tournament,
            team=team_a_ref,
            is_enabled=True,
        ).exists():
            self.add_error('team_a_ref', 'El Equipo A seleccionado no pertenece a este torneo.')
        if tournament and team_b_ref and not TournamentTeam.objects.filter(
            tournament=tournament,
            team=team_b_ref,
            is_enabled=True,
        ).exists():
            self.add_error('team_b_ref', 'El Equipo B seleccionado no pertenece a este torneo.')
        if tournament and effective_group and team_a_ref and not TournamentTeam.objects.filter(
            tournament=tournament,
            group=effective_group,
            team=team_a_ref,
            is_enabled=True,
        ).exists():
            self.add_error('team_a_ref', 'El Equipo A seleccionado no pertenece a este grupo.')
        if tournament and effective_group and team_b_ref and not TournamentTeam.objects.filter(
            tournament=tournament,
            group=effective_group,
            team=team_b_ref,
            is_enabled=True,
        ).exists():
            self.add_error('team_b_ref', 'El Equipo B seleccionado no pertenece a este grupo.')
        if not team_a_ref:
            self.add_error('team_a_ref', 'Selecciona el Equipo A.')
        if not team_b_ref:
            self.add_error('team_b_ref', 'Selecciona el Equipo B.')
        if team_a_ref and team_b_ref and team_a_ref == team_b_ref:
            raise forms.ValidationError('Un partido no puede tener el mismo equipo en ambos lados.')
        return cleaned

    def save(self, commit=True):
        match = super().save(commit=False)
        if match.team_a_ref:
            match.team_a = str(match.team_a_ref)
        if match.team_b_ref:
            match.team_b = str(match.team_b_ref)
        if commit:
            match.save()
            self.save_m2m()
        return match


class TeamForm(forms.ModelForm):
    tournament = forms.ModelChoiceField(
        queryset=Tournament.objects.filter(is_active=True),
        required=False,
        label='Torneo',
        help_text='Opcional. Si lo seleccionas, el equipo queda asociado a ese torneo.',
    )
    group = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        required=False,
        label='Grupo',
    )

    def __init__(self, *args, **kwargs):
        tournament = kwargs.pop('tournament', None)
        super().__init__(*args, **kwargs)

        if tournament is None:
            tournament_id = self.data.get('tournament') or self.initial.get('tournament')
            if tournament_id:
                try:
                    tournament = Tournament.objects.get(pk=tournament_id)
                except (Tournament.DoesNotExist, ValueError, TypeError):
                    tournament = None

        if tournament:
            self.fields['tournament'].initial = tournament
            self.fields['tournament'].queryset = Tournament.objects.filter(pk=tournament.pk)
            self.fields['group'].queryset = tournament.groups.filter(is_enabled=True).order_by('order', 'name')
        else:
            self.fields['group'].queryset = Group.objects.none()

    class Meta:
        model = Team
        fields = ['tournament', 'group', 'name', 'short_name', 'code', 'country', 'is_enabled']

    def clean(self):
        cleaned = super().clean()
        tournament = cleaned.get('tournament')
        group = cleaned.get('group')
        name = cleaned.get('name')
        if tournament and group and group.tournament_id != tournament.id:
            self.add_error('group', 'El grupo seleccionado no pertenece a este torneo.')
        if tournament and name:
            existing = TournamentTeam.objects.filter(
                tournament=tournament,
                team__name__iexact=name,
                is_enabled=True,
            )
            if self.instance and self.instance.pk:
                existing = existing.exclude(team=self.instance)
            if existing.exists():
                self.add_error('name', 'Este torneo ya tiene un equipo con ese nombre.')
        return cleaned


class TeamCSVUploadForm(forms.Form):
    tournament = forms.ModelChoiceField(
        queryset=Tournament.objects.filter(is_active=True),
        label='Torneo',
    )
    csv_file = forms.FileField(
        label='Archivo CSV',
        help_text='Columnas: name, short_name, code, country, group, seed. Solo name es obligatorio.',
    )
    replace_existing = forms.BooleanField(
        required=False,
        initial=False,
        label='Reemplazar asociaciones existentes del torneo',
        help_text='Inhabilita las asociaciones actuales antes de importar el archivo.',
    )
