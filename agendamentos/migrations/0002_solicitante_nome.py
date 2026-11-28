from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agendamentos", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="agendamento",
            name="usuario",
        ),
        migrations.AddField(
            model_name="agendamento",
            name="solicitante",
            field=models.CharField(default="", max_length=150, verbose_name="Solicitante"),
            preserve_default=False,
        ),
    ]
