from django import forms
from .models import Match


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
        from .models import Tournament
        model = Tournament
        fields = ['name', 'description', 'is_active']


class PhaseForm(forms.ModelForm):
    class Meta:
        from .models import Phase
        model = Phase
        fields = ['tournament', 'name', 'phase_type', 'order', 'is_active']


class MatchForm(forms.ModelForm):
    class Meta:
        from .models import Match
        model = Match
        fields = ['phase', 'team_a', 'team_b', 'kickoff', 'is_knockout']
        widgets = {
            'kickoff': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }

