import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta


class Tournament(models.Model):
    FORMAT_CHOICES = [
        ('world_cup', 'Formato mundial'),
        ('league', 'Liga / todos contra todos'),
        ('knockout', 'Eliminatoria directa'),
        ('hybrid', 'Formato híbrido'),
    ]
    ACCESS_CHOICES = [
        ('private', 'Grupo privado'),
        ('public', 'Torneo público'),
    ]

    name = models.CharField(max_length=120, verbose_name='Nombre')
    description = models.TextField(blank=True, verbose_name='Descripción')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='owned_tournaments',
        verbose_name='Administrador',
    )
    format_type = models.CharField(max_length=20, choices=FORMAT_CHOICES, default='hybrid')
    access_type = models.CharField(max_length=20, choices=ACCESS_CHOICES, default='private')
    invite_code = models.CharField(max_length=12, unique=True, blank=True, verbose_name='Código de invitación')
    uses_group_stage = models.BooleanField(default=True, verbose_name='Usa fase de grupos')
    uses_regular_rounds = models.BooleanField(default=True, verbose_name='Usa jornadas regulares')
    uses_knockout = models.BooleanField(default=True, verbose_name='Usa eliminatorias')
    entry_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name='Cuota de entrada')
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name='Presupuesto')
    prize_agreement = models.TextField(blank=True, verbose_name='Acuerdos informales de premios')
    prize_distribution = models.JSONField(
        default=dict,
        blank=True,
        help_text='Ejemplo: {"1": 70, "2": 30}',
        verbose_name='Distribución de premios',
    )
    is_active = models.BooleanField(default=True, verbose_name='Activo')
    disabled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Torneo'
        verbose_name_plural = 'Torneos'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.invite_code:
            self.invite_code = uuid.uuid4().hex[:8].upper()
        if not self.is_active and not self.disabled_at:
            self.disabled_at = timezone.now()
        elif self.is_active:
            self.disabled_at = None
        super().save(*args, **kwargs)

    @property
    def total_prize_pool(self):
        paid = self.memberships.filter(entry_paid=True).aggregate(total=models.Sum('contribution_amount'))['total']
        return paid or Decimal('0.00')

    def prize_amount_for_place(self, place):
        percentage = Decimal(str(self.prize_distribution.get(str(place), 0)))
        return (self.total_prize_pool * percentage / Decimal('100')).quantize(Decimal('0.01'))


class Team(models.Model):
    name = models.CharField(max_length=100, verbose_name='Nombre')
    short_name = models.CharField(max_length=24, blank=True, verbose_name='Nombre corto')
    code = models.CharField(max_length=8, blank=True, verbose_name='Código')
    country = models.CharField(max_length=80, blank=True, verbose_name='País')
    is_enabled = models.BooleanField(default=True, verbose_name='Habilitado')
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Selección / Equipo'
        verbose_name_plural = 'Selecciones / Equipos'
        ordering = ['name']

    def __str__(self):
        return self.short_name or self.name

    def soft_delete(self):
        self.is_enabled = False
        self.deleted_at = timezone.now()
        self.save(update_fields=['is_enabled', 'deleted_at'])


class Group(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='groups')
    name = models.CharField(max_length=80, verbose_name='Grupo')
    order = models.PositiveIntegerField(default=0)
    is_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Grupo'
        verbose_name_plural = 'Grupos'
        ordering = ['tournament', 'order', 'name']
        unique_together = ('tournament', 'name')

    def __str__(self):
        return f'{self.tournament.name} - {self.name}'


class TournamentTeam(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='team_slots')
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name='tournament_slots')
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='team_slots')
    seed = models.PositiveIntegerField(null=True, blank=True, verbose_name='Cabeza de serie')
    canvas_x = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_y = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_lane = models.CharField(max_length=80, blank=True, verbose_name='Carril / columna canvas')
    canvas_meta = models.JSONField(default=dict, blank=True)
    is_enabled = models.BooleanField(default=True, verbose_name='Habilitado')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Equipo del torneo'
        verbose_name_plural = 'Equipos del torneo'
        unique_together = ('tournament', 'team')
        ordering = ['tournament', 'group__order', 'seed', 'team__name']

    def __str__(self):
        group = f' ({self.group.name})' if self.group else ''
        return f'{self.team} en {self.tournament}{group}'


class ScoringRule(models.Model):
    CODE_CHOICES = [
        ('exact_score', 'Marcador exacto'),
        ('correct_result', 'Resultado seco'),
        ('goal_difference', 'Diferencia de gol'),
        ('both_score', 'Ambos anotan'),
        ('line_2_5', 'Línea 2.5'),
        ('first_scorer', 'Primer equipo en anotar'),
        ('red_card', 'Tarjeta roja'),
        ('clean_sheet', 'Valla invicta'),
        ('penalty', 'Penal'),
        ('who_advances', 'Quién avanza'),
    ]

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='scoring_rules')
    code = models.CharField(max_length=32, choices=CODE_CHOICES)
    label = models.CharField(max_length=120)
    points = models.IntegerField(default=0)
    is_enabled = models.BooleanField(default=True)
    knockout_only = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Regla de puntuación'
        verbose_name_plural = 'Reglas de puntuación'
        unique_together = ('tournament', 'code')
        ordering = ['tournament', 'order', 'label']

    def __str__(self):
        state = 'activa' if self.is_enabled else 'inactiva'
        return f'{self.tournament} - {self.label}: {self.points} pts ({state})'


class Phase(models.Model):
    PHASE_TYPE_CHOICES = [
        ('group', 'Fase de grupos'),
        ('round_of_16', 'Dieciseisavos'),
        ('round_of_8', 'Octavos de final'),
        ('quarter', 'Cuartos de final'),
        ('semi', 'Semifinal'),
        ('third_place', 'Tercer puesto'),
        ('final', 'Final'),
    ]
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='phases')
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='phases')
    name = models.CharField(max_length=80, verbose_name='Nombre')
    phase_type = models.CharField(max_length=20, choices=PHASE_TYPE_CHOICES, default='group')
    order = models.PositiveIntegerField(default=0, verbose_name='Orden')
    is_active = models.BooleanField(default=False, verbose_name='Jornada activa')
    is_enabled = models.BooleanField(default=True, verbose_name='Habilitada')
    disabled_at = models.DateTimeField(null=True, blank=True)
    canvas_x = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_y = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Fase / Jornada'
        verbose_name_plural = 'Fases / Jornadas'
        ordering = ['order']

    def __str__(self):
        return f'{self.tournament.name} — {self.name}'

    def save(self, *args, **kwargs):
        if not self.is_enabled and not self.disabled_at:
            self.disabled_at = timezone.now()
        elif self.is_enabled:
            self.disabled_at = None
        super().save(*args, **kwargs)

    @property
    def is_knockout(self):
        return self.phase_type not in ('group',)


class Match(models.Model):
    BET_CLOSE_MINUTES = 30

    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, related_name='matches')
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='matches')
    team_a_ref = models.ForeignKey(Team, on_delete=models.PROTECT, null=True, blank=True, related_name='home_matches')
    team_b_ref = models.ForeignKey(Team, on_delete=models.PROTECT, null=True, blank=True, related_name='away_matches')
    team_a = models.CharField(max_length=60, verbose_name='Equipo A')
    team_b = models.CharField(max_length=60, verbose_name='Equipo B')
    kickoff = models.DateTimeField(verbose_name='Hora del partido')
    bet_closed_at = models.DateTimeField(verbose_name='Cierre de apuestas', blank=True, null=True,
                                          help_text='Auto: 30 min antes del kickoff')
    round_number = models.PositiveIntegerField(null=True, blank=True, verbose_name='Jornada')
    is_knockout = models.BooleanField(default=False, verbose_name='Fase eliminatoria')
    is_enabled = models.BooleanField(default=True, verbose_name='Habilitado')
    disabled_at = models.DateTimeField(null=True, blank=True)
    canvas_x = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_y = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    canvas_meta = models.JSONField(default=dict, blank=True)

    # ── Result fields (filled by admin after match) ──
    result_a_goals = models.PositiveIntegerField(null=True, blank=True, verbose_name='Goles A (real)')
    result_b_goals = models.PositiveIntegerField(null=True, blank=True, verbose_name='Goles B (real)')
    result_both_score = models.BooleanField(null=True, blank=True, verbose_name='Ambos anotaron')
    result_line_2_5 = models.CharField(max_length=5, null=True, blank=True,
                                        choices=[('over', 'Más de 2.5'), ('under', 'Menos de 2.5')],
                                        verbose_name='Línea 2.5')
    result_first_scorer = models.CharField(max_length=4, null=True, blank=True,
                                            choices=[('A', 'Equipo A'), ('B', 'Equipo B'), ('none', 'Ninguno')],
                                            verbose_name='Primer equipo en anotar')
    result_red_card = models.BooleanField(null=True, blank=True, verbose_name='Tarjeta roja')
    result_clean_sheet = models.CharField(max_length=4, null=True, blank=True,
                                           choices=[('A', 'Equipo A'), ('B', 'Equipo B'), ('none', 'Ninguno')],
                                           verbose_name='Valla invicta')
    result_penalty = models.BooleanField(null=True, blank=True, verbose_name='¿Hubo penal?')
    result_who_advances = models.CharField(max_length=4, null=True, blank=True,
                                            choices=[('A', 'Equipo A'), ('B', 'Equipo B')],
                                            verbose_name='¿Quién avanza?')
    result_entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='entered_match_results',
        verbose_name='Resultado ingresado por',
    )
    result_entered_at = models.DateTimeField(null=True, blank=True, verbose_name='Resultado ingresado el')
    is_settled = models.BooleanField(default=False, verbose_name='Liquidado')
    settled_at = models.DateTimeField(null=True, blank=True)
    settled_prediction_count = models.PositiveIntegerField(default=0, verbose_name='Pronósticos liquidados')

    class Meta:
        verbose_name = 'Partido'
        verbose_name_plural = 'Partidos'
        ordering = ['kickoff']

    def __str__(self):
        return f'{self.display_team_a()} vs {self.display_team_b()} ({self.phase.name})'

    def save(self, *args, **kwargs):
        if self.team_a_ref and not self.team_a:
            self.team_a = str(self.team_a_ref)
        if self.team_b_ref and not self.team_b:
            self.team_b = str(self.team_b_ref)
        if self.kickoff:
            self.bet_closed_at = self.kickoff - timedelta(minutes=self.BET_CLOSE_MINUTES)
        if not self.is_enabled and not self.disabled_at:
            self.disabled_at = timezone.now()
        elif self.is_enabled:
            self.disabled_at = None
        super().save(*args, **kwargs)

    @property
    def kickoff_time(self):
        return self.kickoff

    def display_team_a(self):
        return str(self.team_a_ref) if self.team_a_ref else self.team_a

    def display_team_b(self):
        return str(self.team_b_ref) if self.team_b_ref else self.team_b

    @property
    def is_bet_closed(self):
        if not self.bet_closed_at:
            return False
        return timezone.now() >= self.bet_closed_at

    @property
    def has_result(self):
        return self.result_a_goals is not None and self.result_b_goals is not None

    @property
    def time_until_close(self):
        """Returns timedelta until bets close, or None if already closed."""
        if self.is_bet_closed:
            return None
        return self.bet_closed_at - timezone.now()


class TournamentMembership(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Administrador'),
        ('moderator', 'Moderador'),
        ('player', 'Jugador'),
    ]
    STATUS_CHOICES = [
        ('invited', 'Invitado'),
        ('active', 'Activo'),
        ('blocked', 'Bloqueado'),
        ('left', 'Salió'),
    ]
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='tournament_memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='player')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    entry_paid = models.BooleanField(default=False, verbose_name='Cuota pagada')
    contribution_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Participante de torneo'
        verbose_name_plural = 'Participantes de torneo'
        unique_together = ('tournament', 'user')

    def __str__(self):
        return f'{self.user} en {self.tournament}'


class PrizeRule(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='prize_rules')
    place = models.PositiveIntegerField(verbose_name='Posición')
    percentage = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='Porcentaje')
    description = models.CharField(max_length=180, blank=True)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Regla de premio'
        verbose_name_plural = 'Reglas de premios'
        unique_together = ('tournament', 'place')
        ordering = ['tournament', 'place']

    def __str__(self):
        return f'{self.tournament} - #{self.place}: {self.percentage}%'


class PunishmentRule(models.Model):
    SCOPE_CHOICES = [
        ('phase', 'Jornada / fase'),
        ('match', 'Partido'),
        ('tournament', 'Torneo completo'),
    ]
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='punishment_rules')
    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, null=True, blank=True, related_name='punishment_rules')
    match = models.ForeignKey(Match, on_delete=models.CASCADE, null=True, blank=True, related_name='punishment_rules')
    scope = models.CharField(max_length=20, choices=SCOPE_CHOICES, default='phase')
    title = models.CharField(max_length=120, verbose_name='Castigo')
    description = models.TextField(blank=True)
    lowest_count = models.PositiveIntegerField(default=1, verbose_name='Cantidad de castigados')
    is_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Regla de castigo'
        verbose_name_plural = 'Reglas de castigos'

    def __str__(self):
        return f'{self.title} ({self.tournament})'


class PunishmentAssignment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pendiente'),
        ('completed', 'Cumplido'),
        ('forgiven', 'Perdonado'),
    ]
    rule = models.ForeignKey(PunishmentRule, on_delete=models.CASCADE, related_name='assignments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='punishments')
    points = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    assigned_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Castigo asignado'
        verbose_name_plural = 'Castigos asignados'
        unique_together = ('rule', 'user')
        ordering = ['-assigned_at']

    def __str__(self):
        return f'{self.user} - {self.rule.title}'


class TournamentChampion(models.Model):
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name='champions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='championships')
    position = models.PositiveIntegerField(default=1)
    points = models.IntegerField(default=0)
    prize_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    awarded_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Palmarés'
        verbose_name_plural = 'Palmarés'
        ordering = ['-awarded_at', 'position']

    def __str__(self):
        return f'{self.tournament} #{self.position} - {self.user}'
