from django.db import models
from django.utils import timezone
from datetime import timedelta


class Tournament(models.Model):
    name = models.CharField(max_length=120, verbose_name='Nombre')
    description = models.TextField(blank=True, verbose_name='Descripción')
    is_active = models.BooleanField(default=True, verbose_name='Activo')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Torneo'
        verbose_name_plural = 'Torneos'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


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
    name = models.CharField(max_length=80, verbose_name='Nombre')
    phase_type = models.CharField(max_length=20, choices=PHASE_TYPE_CHOICES, default='group')
    order = models.PositiveIntegerField(default=0, verbose_name='Orden')
    is_active = models.BooleanField(default=False, verbose_name='Jornada activa')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Fase / Jornada'
        verbose_name_plural = 'Fases / Jornadas'
        ordering = ['order']

    def __str__(self):
        return f'{self.tournament.name} — {self.name}'

    @property
    def is_knockout(self):
        return self.phase_type not in ('group',)


class Match(models.Model):
    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, related_name='matches')
    team_a = models.CharField(max_length=60, verbose_name='Equipo A')
    team_b = models.CharField(max_length=60, verbose_name='Equipo B')
    kickoff = models.DateTimeField(verbose_name='Hora del partido')
    bet_closed_at = models.DateTimeField(verbose_name='Cierre de apuestas', blank=True, null=True,
                                          help_text='Auto: 15 min antes del kickoff')
    is_knockout = models.BooleanField(default=False, verbose_name='Fase eliminatoria')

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
    is_settled = models.BooleanField(default=False, verbose_name='Liquidado')
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Partido'
        verbose_name_plural = 'Partidos'
        ordering = ['kickoff']

    def __str__(self):
        return f'{self.team_a} vs {self.team_b} ({self.phase.name})'

    def save(self, *args, **kwargs):
        # Auto-calculate bet close time: 15 min before kickoff
        if self.kickoff and not self.bet_closed_at:
            self.bet_closed_at = self.kickoff - timedelta(minutes=15)
        super().save(*args, **kwargs)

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
