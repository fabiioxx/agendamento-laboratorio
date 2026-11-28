from datetime import time, timedelta

from django.test import TestCase
from django.utils import timezone

from .forms import AgendamentoForm
from .models import Agendamento, Aula, Bloqueio, Recurso


class AgendamentoFormTests(TestCase):
    def setUp(self):
        self.amanha = timezone.localdate() + timedelta(days=1)
        self.aula = Aula.objects.create(numero=1, hora_inicio=time(7), hora_fim=time(7, 50))
        self.lab = Recurso.objects.create(nome="Laboratório", tipo=Recurso.Tipo.LABORATORIO)
        self.proj = Recurso.objects.create(nome="Projetor 1", tipo=Recurso.Tipo.PROJETOR)

    def dados(self, **extra):
        d = {"solicitante": "  Ana   Silva ", "data": self.amanha,
             "aula": self.aula.pk, "recursos": [self.proj.pk]}
        d.update(extra)
        return d

    def test_agendamento_simples_valido(self):
        form = AgendamentoForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)
        ag = form.save()
        self.assertEqual(ag.solicitante, "Ana Silva")

    def test_data_passada(self):
        form = AgendamentoForm(self.dados(data=timezone.localdate() - timedelta(days=1)))
        self.assertFalse(form.is_valid())
        self.assertIn("data", form.errors)

    def test_recurso_ja_reservado(self):
        AgendamentoForm(self.dados()).save()
        form = AgendamentoForm(self.dados(solicitante="João"))
        self.assertFalse(form.is_valid())
        self.assertIn("Já reservado", str(form.non_field_errors()))

    def test_reserva_cancelada_libera_recurso(self):
        ag = AgendamentoForm(self.dados()).save()
        ag.status = Agendamento.Status.CANCELADO
        ag.save()
        self.assertTrue(AgendamentoForm(self.dados(solicitante="João")).is_valid())

    def test_aula_bloqueada(self):
        Bloqueio.objects.create(data=self.amanha, aula=self.aula, motivo="Formatação")
        form = AgendamentoForm(self.dados())
        self.assertFalse(form.is_valid())
        self.assertIn("bloqueada", str(form.non_field_errors()))

    def test_recurso_em_manutencao_nao_aparece(self):
        self.proj.status = Recurso.Status.MANUTENCAO
        self.proj.save()
        self.assertFalse(AgendamentoForm(self.dados()).is_valid())

    def test_laboratorio_exige_campos_pedagogicos(self):
        form = AgendamentoForm(self.dados(recursos=[self.lab.pk]))
        self.assertFalse(form.is_valid())
        for campo in ["serie_ano", "disciplina", "tema", "objetivo"]:
            self.assertIn(campo, form.errors)

        form = AgendamentoForm(self.dados(
            recursos=[self.lab.pk], serie_ano="8º A", disciplina="Ciências",
            tema="Células", objetivo="Observar no microscópio"))
        self.assertTrue(form.is_valid(), form.errors)


class TelasTests(TestCase):
    def setUp(self):
        self.aula = Aula.objects.create(numero=1, hora_inicio=time(7), hora_fim=time(7, 50))
        self.proj = Recurso.objects.create(nome="Projetor 1", tipo=Recurso.Tipo.PROJETOR)

    def test_agenda_abre(self):
        r = self.client.get("/")
        self.assertContains(r, "1ª aula")
        self.assertContains(r, "Livre")

    def test_criar_pelo_site(self):
        amanha = timezone.localdate() + timedelta(days=1)
        r = self.client.post("/novo/", {"solicitante": "Ana", "data": amanha.isoformat(),
                                        "aula": self.aula.pk, "recursos": [self.proj.pk]})
        self.assertRedirects(r, f"/?data={amanha.isoformat()}")
        r = self.client.get(f"/?data={amanha.isoformat()}")
        self.assertContains(r, "Ana")
        # Nome fica lembrado para o próximo agendamento
        self.assertContains(self.client.get("/novo/"), 'value="Ana"')
