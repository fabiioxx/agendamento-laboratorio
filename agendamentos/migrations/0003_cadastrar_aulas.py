from datetime import time

from django.db import migrations

# Turno integral: 7 aulas de 50 min.
# Intervalos (não agendáveis): 08:40-09:00, 10:40-12:00 (intermediário), 13:40-14:00
AULAS = [
    (1, time(7, 0), time(7, 50)),
    (2, time(7, 50), time(8, 40)),
    (3, time(9, 0), time(9, 50)),
    (4, time(9, 50), time(10, 40)),
    (5, time(12, 0), time(12, 50)),
    (6, time(12, 50), time(13, 40)),
    (7, time(14, 0), time(14, 50)),
]


def cadastrar(apps, schema_editor):
    Aula = apps.get_model("agendamentos", "Aula")
    for numero, inicio, fim in AULAS:
        Aula.objects.update_or_create(
            numero=numero, defaults={"hora_inicio": inicio, "hora_fim": fim}
        )


class Migration(migrations.Migration):

    dependencies = [
        ("agendamentos", "0002_solicitante_nome"),
    ]

    operations = [
        migrations.RunPython(cadastrar, migrations.RunPython.noop),
    ]
