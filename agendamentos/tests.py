from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .forms import AgendamentoForm
from .models import Agendamento, Aula, Bloqueio, Recurso


class AgendamentoFormTests(TestCase):
    def setUp(self):
        self.amanha = timezone.localdate() + timedelta(days=1)
        self.aula = Aula.objects.get(numero=1)
        self.lab = Recurso.objects.create(nome="Laboratório", tipo=Recurso.Tipo.LABORATORIO)
        self.proj = Recurso.objects.create(nome="Projetor 1", tipo=Recurso.Tipo.PROJETOR)

    def dados(self, **extra):
        d = {"solicitante": "  Ana   Silva ", "data": self.amanha.strftime("%d/%m/%Y"),
             "aulas": [self.aula.pk], "recursos": [self.proj.pk]}
        d.update(extra)
        return d

    def test_agendamento_simples_valido(self):
        form = AgendamentoForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)
        ag = form.save()
        self.assertEqual(ag.solicitante, "Ana Silva")

    def test_data_passada(self):
        ontem = timezone.localdate() - timedelta(days=1)
        form = AgendamentoForm(self.dados(data=ontem.strftime("%d/%m/%Y")))
        self.assertFalse(form.is_valid())
        self.assertIn("data", form.errors)

    def test_data_formato_americano_recusado(self):
        form = AgendamentoForm(self.dados(data="12/31/2030"))
        self.assertFalse(form.is_valid())
        self.assertIn("dd/mm/aaaa", str(form.errors["data"]))

    def test_turma_fora_da_lista_recusada(self):
        form = AgendamentoForm(self.dados(
            recursos=[self.lab.pk], serie_ano="5º A", disciplina="Ciências",
            tema="Células", objetivo="Observar"))
        self.assertFalse(form.is_valid())
        self.assertIn("serie_ano", form.errors)

    def test_varias_aulas(self):
        aulas = list(Aula.objects.filter(numero__in=[1, 2, 3, 4]))
        form = AgendamentoForm(self.dados(aulas=[a.pk for a in aulas]))
        self.assertTrue(form.is_valid(), form.errors)
        ag = form.save()
        self.assertEqual(ag.lista_aulas(), "1ª, 2ª, 3ª, 4ª aula")

    def test_conflito_em_uma_das_aulas(self):
        aula3 = Aula.objects.get(numero=3)
        AgendamentoForm(self.dados(solicitante="João", aulas=[aula3.pk])).save()
        varias = [a.pk for a in Aula.objects.filter(numero__in=[1, 2, 3, 4])]
        form = AgendamentoForm(self.dados(aulas=varias))
        self.assertFalse(form.is_valid())
        self.assertIn("3ª aula por João", str(form.non_field_errors()))
        # Mesmo recurso em outras aulas continua livre
        outras = [a.pk for a in Aula.objects.filter(numero__in=[1, 2])]
        self.assertTrue(AgendamentoForm(self.dados(aulas=outras)).is_valid())

    def test_recurso_ja_reservado(self):
        AgendamentoForm(self.dados()).save()
        form = AgendamentoForm(self.dados(solicitante="João"))
        self.assertFalse(form.is_valid())
        self.assertIn("já reservado", str(form.non_field_errors()))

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
        self.aula = Aula.objects.get(numero=1)
        self.proj = Recurso.objects.create(nome="Projetor 1", tipo=Recurso.Tipo.PROJETOR)

    def test_agenda_abre(self):
        r = self.client.get("/")
        self.assertContains(r, "1ª aula")
        self.assertContains(r, "Livre")

    def test_criar_pelo_site(self):
        amanha = timezone.localdate() + timedelta(days=1)
        r = self.client.post("/novo/", {"solicitante": "Ana", "data": amanha.strftime("%d/%m/%Y"),
                                        "aulas": [self.aula.pk], "recursos": [self.proj.pk]})
        self.assertRedirects(r, f"/?data={amanha.isoformat()}")
        r = self.client.get(f"/?data={amanha.isoformat()}")
        self.assertContains(r, "Ana")
        # Nome fica lembrado para o próximo agendamento
        self.assertContains(self.client.get("/novo/"), 'value="Ana"')

    def test_link_agendar_preenche_data_br_e_aula(self):
        amanha = timezone.localdate() + timedelta(days=1)
        r = self.client.get(f"/novo/?data={amanha.isoformat()}&aula={self.aula.pk}")
        self.assertContains(r, f'value="{amanha:%d/%m/%Y}"')
        self.assertContains(r, f'value="{self.aula.pk}" id="id_aulas_0" checked')

    def test_agenda_aceita_data_br(self):
        r = self.client.get("/?data=25/12/2030")
        self.assertContains(r, 'value="25/12/2030"')
        self.assertContains(r, "25 de Dezembro de 2030")
