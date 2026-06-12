from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from predictions.engine import settle_match
from predictions.models import Prediction
from tournament.forms import MatchForm, PhaseForm, TeamForm
from tournament.models import Group, Match, Phase, PunishmentAssignment, PunishmentRule, Team, Tournament, TournamentMembership, TournamentTeam
from tournament.views import _import_teams_csv


class TournamentRulesTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(name='Liga de Amigos', uses_group_stage=False)
        self.phase = Phase.objects.create(tournament=self.tournament, name='Jornada 1', phase_type='group')
        self.user = User.objects.create_user(username='ana', email='ana@example.com', password='test123')

    def test_match_closes_30_minutes_before_kickoff(self):
        kickoff = timezone.now() + timezone.timedelta(hours=3)
        match = Match.objects.create(
            phase=self.phase,
            team_a='Local',
            team_b='Visitante',
            kickoff=kickoff,
        )

        self.assertEqual(match.bet_closed_at, kickoff - timezone.timedelta(minutes=30))

    def test_prediction_is_rejected_after_close(self):
        match = Match.objects.create(
            phase=self.phase,
            team_a='Local',
            team_b='Visitante',
            kickoff=timezone.now() + timezone.timedelta(minutes=20),
        )

        prediction = Prediction(user=self.user, match=match, a_goals=1, b_goals=0)

        with self.assertRaises(ValidationError):
            prediction.save()

    def test_phase_punishment_is_assigned_to_lowest_score(self):
        loser = User.objects.create_user(username='beto', email='beto@example.com', password='test123')
        match = Match.objects.create(
            phase=self.phase,
            team_a='Local',
            team_b='Visitante',
            kickoff=timezone.now() - timezone.timedelta(hours=2),
            result_a_goals=2,
            result_b_goals=0,
            result_both_score=False,
            result_line_2_5='under',
            is_settled=True,
        )
        rule = PunishmentRule.objects.create(
            tournament=self.tournament,
            phase=self.phase,
            title='Cantar el himno del rival',
        )
        Prediction.objects.create(user=self.user, match=match, a_goals=2, b_goals=0)
        Prediction.objects.create(user=loser, match=match, a_goals=0, b_goals=1)

        settle_match(match)

        assignment = PunishmentAssignment.objects.get(rule=rule)
        self.assertEqual(assignment.user, loser)

    def test_csv_import_creates_teams_groups_and_tournament_slots(self):
        csv_file = SimpleUploadedFile(
            'teams.csv',
            b'name,short_name,code,country,group,seed\nArgentina,ARG,ARG,Argentina,A,1\nBrasil,BRA,BRA,Brasil,A,2\n',
            content_type='text/csv',
        )

        result = _import_teams_csv(self.tournament, csv_file)

        self.assertEqual(result['errors'], [])
        self.assertEqual(result['created'], 2)
        self.assertEqual(result['linked'], 2)
        self.assertEqual(Team.objects.count(), 2)
        self.assertEqual(Group.objects.filter(tournament=self.tournament, name='A').count(), 1)
        self.assertEqual(TournamentTeam.objects.filter(tournament=self.tournament, is_enabled=True).count(), 2)

    def test_admin_can_move_team_slot_between_groups(self):
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        team = Team.objects.create(name='Colombia')
        group = Group.objects.create(tournament=self.tournament, name='B')
        slot = TournamentTeam.objects.create(tournament=self.tournament, team=team)
        self.client.force_login(self.user)

        response = self.client.post(
            f'/panel-control/equipos/{slot.id}/mover/',
            {'group_id': group.id, 'canvas_x': '12', 'canvas_y': '34'},
        )

        self.assertEqual(response.status_code, 200)
        slot.refresh_from_db()
        self.assertEqual(slot.group, group)
        self.assertEqual(str(slot.canvas_x), '12.00')

    def test_home_sends_admin_to_control_panel(self):
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.client.force_login(self.user)

        response = self.client.get('/')

        self.assertRedirects(response, '/panel-control/', fetch_redirect_response=False)

    def test_home_sends_player_with_open_match_to_predictions(self):
        self.phase.is_active = True
        self.phase.save(update_fields=['is_active'])
        TournamentMembership.objects.create(tournament=self.tournament, user=self.user, role='player', status='active')
        Match.objects.create(
            phase=self.phase,
            team_a='Local',
            team_b='Visitante',
            kickoff=timezone.now() + timezone.timedelta(hours=3),
        )
        self.client.force_login(self.user)

        response = self.client.get('/')

        self.assertRedirects(response, '/quiniela/', fetch_redirect_response=False)

    def test_home_sends_player_without_open_matches_to_table(self):
        TournamentMembership.objects.create(tournament=self.tournament, user=self.user, role='player', status='active')
        Match.objects.create(
            phase=self.phase,
            team_a='Local',
            team_b='Visitante',
            kickoff=timezone.now() - timezone.timedelta(hours=1),
        )
        self.client.force_login(self.user)

        response = self.client.get('/')

        self.assertRedirects(response, '/tabla/', fetch_redirect_response=False)

    def test_my_predictions_paginates_large_phase(self):
        self.phase.is_active = True
        self.phase.save(update_fields=['is_active'])
        TournamentMembership.objects.create(tournament=self.tournament, user=self.user, role='player', status='active')
        for index in range(8):
            Match.objects.create(
                phase=self.phase,
                team_a=f'Local {index + 1}',
                team_b=f'Visitante {index + 1}',
                kickoff=timezone.now() + timezone.timedelta(days=1, minutes=index),
            )
        self.client.force_login(self.user)

        response = self.client.get('/quiniela/', {'per_page': 6})

        self.assertContains(response, 'Mostrando 1-6 de 8 partidos')
        self.assertContains(response, 'Página 1 de 2')
        self.assertContains(response, 'Local 6')
        self.assertNotContains(response, 'Local 7')

        response = self.client.get('/quiniela/', {'per_page': 6, 'page': 2})

        self.assertContains(response, 'Mostrando 7-8 de 8 partidos')
        self.assertContains(response, 'Local 7')

    def test_phase_form_filters_groups_by_tournament(self):
        other_tournament = Tournament.objects.create(name='Otro torneo')
        own_group = Group.objects.create(tournament=self.tournament, name='A')
        other_group = Group.objects.create(tournament=other_tournament, name='B')

        form = PhaseForm(initial={'tournament': self.tournament}, tournament=self.tournament)

        self.assertIn(own_group, form.fields['group'].queryset)
        self.assertNotIn(other_group, form.fields['group'].queryset)

    def test_operational_forms_hide_canvas_fields(self):
        self.assertNotIn('canvas_x', PhaseForm().fields)
        self.assertNotIn('canvas_y', PhaseForm().fields)
        self.assertNotIn('canvas_meta', PhaseForm().fields)
        self.assertNotIn('canvas_x', MatchForm().fields)
        self.assertNotIn('canvas_y', MatchForm().fields)
        self.assertNotIn('canvas_meta', MatchForm().fields)
        self.assertNotIn('team_a', MatchForm().fields)
        self.assertNotIn('team_b', MatchForm().fields)

    def test_phase_form_rejects_group_from_another_tournament(self):
        other_tournament = Tournament.objects.create(name='Otro torneo')
        other_group = Group.objects.create(tournament=other_tournament, name='B')

        form = PhaseForm(data={
            'tournament': self.tournament.id,
            'group': other_group.id,
            'name': 'Jornada cruzada',
            'phase_type': 'group',
            'order': 2,
            'is_active': 'on',
            'is_enabled': 'on',
            'canvas_x': '0',
            'canvas_y': '0',
            'canvas_meta': '{}',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('group', form.errors)

    def test_match_form_filters_phase_group_and_team_refs_by_tournament(self):
        other_tournament = Tournament.objects.create(name='Otro torneo')
        own_group = Group.objects.create(tournament=self.tournament, name='A')
        other_group = Group.objects.create(tournament=other_tournament, name='B')
        other_phase = Phase.objects.create(tournament=other_tournament, name='Jornada externa')
        own_team = Team.objects.create(name='Colombia', short_name='COL')
        other_team = Team.objects.create(name='Brasil', short_name='BRA')
        TournamentTeam.objects.create(tournament=self.tournament, team=own_team, group=own_group)
        TournamentTeam.objects.create(tournament=other_tournament, team=other_team, group=other_group)

        form = MatchForm(tournament=self.tournament)

        self.assertIn(self.phase, form.fields['phase'].queryset)
        self.assertNotIn(other_phase, form.fields['phase'].queryset)
        self.assertIn(own_group, form.fields['group'].queryset)
        self.assertNotIn(other_group, form.fields['group'].queryset)
        self.assertIn(own_team, form.fields['team_a_ref'].queryset)
        self.assertNotIn(other_team, form.fields['team_a_ref'].queryset)
        self.assertIn(own_team, form.fields['team_b_ref'].queryset)
        self.assertNotIn(other_team, form.fields['team_b_ref'].queryset)

    def test_match_form_rejects_group_and_team_refs_from_another_tournament(self):
        other_tournament = Tournament.objects.create(name='Otro torneo')
        other_group = Group.objects.create(tournament=other_tournament, name='B')
        other_team = Team.objects.create(name='Brasil', short_name='BRA')
        own_team = Team.objects.create(name='Colombia', short_name='COL')
        TournamentTeam.objects.create(tournament=other_tournament, team=other_team, group=other_group)
        TournamentTeam.objects.create(tournament=self.tournament, team=own_team)

        form = MatchForm(data={
            'phase': self.phase.id,
            'group': other_group.id,
            'team_a_ref': other_team.id,
            'team_b_ref': own_team.id,
            'kickoff': (timezone.now() + timezone.timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%S'),
            'round_number': 1,
            'is_enabled': 'on',
        }, tournament=self.tournament)

        self.assertFalse(form.is_valid())
        self.assertIn('group', form.errors)
        self.assertIn('team_a_ref', form.errors)

    def test_match_form_rejects_team_refs_from_another_group(self):
        group_a = Group.objects.create(tournament=self.tournament, name='A')
        group_b = Group.objects.create(tournament=self.tournament, name='B')
        phase = Phase.objects.create(tournament=self.tournament, group=group_a, name='Grupo A - Jornada 1')
        team_a = Team.objects.create(name='Colombia', short_name='COL')
        team_b = Team.objects.create(name='Argentina', short_name='ARG')
        team_from_group_b = Team.objects.create(name='Brasil', short_name='BRA')
        TournamentTeam.objects.create(tournament=self.tournament, team=team_a, group=group_a)
        TournamentTeam.objects.create(tournament=self.tournament, team=team_b, group=group_a)
        TournamentTeam.objects.create(tournament=self.tournament, team=team_from_group_b, group=group_b)

        form = MatchForm(data={
            'phase': phase.id,
            'group': group_a.id,
            'team_a_ref': team_from_group_b.id,
            'team_b_ref': team_b.id,
            'kickoff': (timezone.now() + timezone.timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%S'),
            'round_number': 1,
            'is_enabled': 'on',
        }, tournament=self.tournament)

        self.assertFalse(form.is_valid())
        self.assertIn('team_a_ref', form.errors)

    def test_match_form_marks_phase_and_team_options_with_group_id(self):
        group = Group.objects.create(tournament=self.tournament, name='A')
        phase = Phase.objects.create(tournament=self.tournament, group=group, name='Grupo A - Jornada 1')
        team = Team.objects.create(name='Colombia', short_name='COL')
        TournamentTeam.objects.create(tournament=self.tournament, team=team, group=group)

        form = MatchForm(tournament=self.tournament)

        self.assertIn(f'value="{phase.id}" data-group-id="{group.id}"', str(form['phase']))
        self.assertIn(f'value="{team.id}" data-group-id="{group.id}"', str(form['team_a_ref']))

    def test_match_form_allows_team_refs_without_manual_names(self):
        team_a = Team.objects.create(name='Colombia', short_name='COL')
        team_b = Team.objects.create(name='Argentina', short_name='ARG')
        TournamentTeam.objects.create(tournament=self.tournament, team=team_a)
        TournamentTeam.objects.create(tournament=self.tournament, team=team_b)

        form = MatchForm(data={
            'phase': self.phase.id,
            'team_a_ref': team_a.id,
            'team_b_ref': team_b.id,
            'kickoff': (timezone.now() + timezone.timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%S'),
            'round_number': 1,
            'is_enabled': 'on',
        }, tournament=self.tournament)

        self.assertTrue(form.is_valid(), form.errors)
        match = form.save()
        self.assertEqual(match.team_a, 'COL')
        self.assertEqual(match.team_b, 'ARG')

    def test_team_form_allows_same_name_in_different_tournament(self):
        other_tournament = Tournament.objects.create(name='Otro torneo')
        existing_team = Team.objects.create(name='Colombia', short_name='COL')
        TournamentTeam.objects.create(tournament=other_tournament, team=existing_team)

        form = TeamForm(data={
            'tournament': self.tournament.id,
            'name': 'Colombia',
            'short_name': 'COL',
            'code': 'COL',
            'country': 'Colombia',
            'is_enabled': 'on',
        }, tournament=self.tournament)

        self.assertTrue(form.is_valid(), form.errors)

    def test_team_form_rejects_same_name_in_same_tournament(self):
        existing_team = Team.objects.create(name='Colombia', short_name='COL')
        TournamentTeam.objects.create(tournament=self.tournament, team=existing_team)

        form = TeamForm(data={
            'tournament': self.tournament.id,
            'name': 'Colombia',
            'short_name': 'COL',
            'code': 'COL',
            'country': 'Colombia',
            'is_enabled': 'on',
        }, tournament=self.tournament)

        self.assertFalse(form.is_valid())
        self.assertIn('name', form.errors)

    def test_admin_can_create_same_team_name_for_another_tournament(self):
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        other_tournament = Tournament.objects.create(name='Otro torneo')
        existing_team = Team.objects.create(name='Colombia', short_name='COL')
        TournamentTeam.objects.create(tournament=other_tournament, team=existing_team)
        self.client.force_login(self.user)

        response = self.client.post(
            f'/panel-control/equipo/nuevo/?tournament={self.tournament.id}',
            {
                'tournament': self.tournament.id,
                'name': 'Colombia',
                'short_name': 'COL',
                'code': 'COL',
                'country': 'Colombia',
                'is_enabled': 'on',
            },
        )

        self.assertRedirects(
            response,
            f'/panel-control/torneos/{self.tournament.id}/equipos/',
            fetch_redirect_response=False,
        )
        self.assertEqual(Team.objects.filter(name='Colombia').count(), 2)
        self.assertTrue(TournamentTeam.objects.filter(tournament=self.tournament, team__name='Colombia').exists())

# Create your tests here.
