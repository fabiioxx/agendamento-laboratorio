from django.db import migrations

RECURSOS = [
    ("Laboratório", "LAB"),
    ("Projetor Epson", "PROJ"),
    ("Mini Projetor 1", "PROJ"),
    ("Mini Projetor 2", "PROJ"),
    ("Caixa de Som", "SOM"),
    ("Microfone", "MIC"),
    ("Quadra", "QUADRA"),
]


def cadastrar(apps, schema_editor):
    Recurso = apps.get_model("agendamentos", "Recurso")
    for nome, tipo in RECURSOS:
        Recurso.objects.get_or_create(nome=nome, defaults={"tipo": tipo})


class Migration(migrations.Migration):

    dependencies = [
        ("agendamentos", "0004_tipo_microfone"),
    ]

    operations = [
        migrations.RunPython(cadastrar, migrations.RunPython.noop),
    ]
