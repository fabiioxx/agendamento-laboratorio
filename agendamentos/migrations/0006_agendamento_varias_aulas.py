from django.db import migrations, models


def copiar_aula(apps, schema_editor):
    Agendamento = apps.get_model("agendamentos", "Agendamento")
    for ag in Agendamento.objects.all():
        ag.aulas.add(ag.aula_id)


class Migration(migrations.Migration):

    dependencies = [
        ("agendamentos", "0005_cadastrar_recursos"),
    ]

    operations = [
        migrations.AddField(
            model_name="agendamento",
            name="aulas",
            field=models.ManyToManyField(
                related_name="agendamentos", to="agendamentos.aula", verbose_name="Aulas"
            ),
        ),
        migrations.RunPython(copiar_aula, migrations.RunPython.noop),
        migrations.AlterModelOptions(
            name="agendamento",
            options={
                "ordering": ["-data", "-criado_em"],
                "verbose_name": "Agendamento",
                "verbose_name_plural": "Agendamentos",
            },
        ),
        migrations.RemoveField(
            model_name="agendamento",
            name="aula",
        ),
    ]
