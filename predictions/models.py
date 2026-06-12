from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class Prediction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='predictions')
    match = models.ForeignKey('tournament.Match', on_delete=models.CASCADE, related_name='predictions')
    
    # Score prediction
    a_goals = models.PositiveIntegerField(null=True, blank=True, verbose_name='Goles A')
    b_goals = models.PositiveIntegerField(null=True, blank=True, verbose_name='Goles B')
    
    # Event predictions
    both_score = models.BooleanField(null=True, blank=True, verbose_name='Ambos anotan')
    line_2_5 = models.CharField(max_length=5, null=True, blank=True,
                                 choices=[('over', 'Más de 2.5'), ('under', 'Menos de 2.5')],
                                 verbose_name='Línea 2.5')
    first_scorer = models.CharField(max_length=4, null=True, blank=True,
                                     choices=[('A', 'Equipo A'), ('B', 'Equipo B'), ('none', 'Ninguno')],
                                     verbose_name='Primero en anotar')
    red_card = models.BooleanField(null=True, blank=True, verbose_name='Tarjeta roja')
    clean_sheet = models.CharField(max_length=4, null=True, blank=True,
                                    choices=[('A', 'Equipo A'), ('B', 'Equipo B'), ('none', 'Ninguno')],
                                    verbose_name='Valla invicta')
    penalty = models.BooleanField(null=True, blank=True, verbose_name='¿Habrá penal?')
    who_advances = models.CharField(max_length=4, null=True, blank=True,
                                     choices=[('A', 'Equipo A'), ('B', 'Equipo B')],
                                     verbose_name='¿Quién avanza?')
    
    # Calculated fields
    points = models.IntegerField(default=0, verbose_name='Puntos')
    exact_score_hit = models.BooleanField(default=False, verbose_name='Marcador exacto')
    result_hit = models.BooleanField(default=False, verbose_name='Resultado seco')
    
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Pronóstico'
        verbose_name_plural = 'Pronósticos'
        unique_together = ('user', 'match')
        ordering = ['match__kickoff']

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username} → {self.match}'

    def clean(self):
        super().clean()
        if self.match_id and self.match.is_bet_closed and not self.match.is_settled:
            raise ValidationError('Las predicciones se bloquean 30 minutos antes del inicio del partido.')

    def save(self, *args, **kwargs):
        if not kwargs.get('update_fields'):
            self.full_clean()
        super().save(*args, **kwargs)
