from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('tournament', '0003_scoringrule'),
    ]

    operations = [
        migrations.AddField(
            model_name='match',
            name='result_entered_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='Resultado ingresado el'),
        ),
        migrations.AddField(
            model_name='match',
            name='result_entered_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='entered_match_results', to=settings.AUTH_USER_MODEL, verbose_name='Resultado ingresado por'),
        ),
        migrations.AddField(
            model_name='match',
            name='settled_prediction_count',
            field=models.PositiveIntegerField(default=0, verbose_name='Pronósticos liquidados'),
        ),
    ]
