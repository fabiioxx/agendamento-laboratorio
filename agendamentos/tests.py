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


class PainelTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        self.adm = User.objects.create_user("adm", password="x", is_staff=True)
        self.hoje = timezone.localdate()
        self.aula1 = Aula.objects.get(numero=1)
        self.lab = Recurso.objects.create(nome="Lab Teste", tipo=Recurso.Tipo.LABORATORIO)
        self.proj = Recurso.objects.create(nome="Projetor Teste", tipo=Recurso.Tipo.PROJETOR)
        self.ag = Agendamento.objects.create(solicitante="Ana", data=self.hoje)
        self.ag.aulas.add(self.aula1)
        self.ag.recursos.add(self.proj)

    def entrar(self):
        self.client.force_login(self.adm)

    def test_professor_nao_entra_no_painel(self):
        r = self.client.get("/painel/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/login/", r.url)
        r = self.client.post(f"/painel/{self.ag.pk}/cancelar/")
        self.assertEqual(r.status_code, 302)
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, Agendamento.Status.CONFIRMADO)

    def test_painel_mostra_agendamentos(self):
        self.entrar()
        r = self.client.get("/painel/")
        self.assertContains(r, "Ana")
        self.assertContains(r, "Aguardando retirada")

    def test_retirada_e_devolucao(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/retirada/")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.situacao, "Em uso")

        self.client.post(f"/painel/{self.ag.pk}/devolucao/", {
            f"dev{self.ag.pk}-observacoes": "Tudo certo",
        })
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.situacao, "Devolvido")
        self.assertEqual(self.ag.mov.observacoes, "Tudo certo")

    def test_devolucao_sem_retirada_recusada(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/devolucao/", {})
        self.ag.refresh_from_db()
        self.assertIsNone(self.ag.mov)

    def test_devolucao_com_problema_marca_danificado(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/retirada/")
        self.client.post(f"/painel/{self.ag.pk}/devolucao/", {
            f"dev{self.ag.pk}-com_problema": [self.proj.pk],
        })
        self.proj.refresh_from_db()
        self.assertEqual(self.proj.status, Recurso.Status.DANIFICADO)
        self.ag.refresh_from_db()
        self.assertIn("Voltou com problema: Projetor Teste", self.ag.mov.observacoes)

    def test_reprovar_exige_motivo(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/reprovar/", {"motivo": ""})
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, Agendamento.Status.CONFIRMADO)

        self.client.post(f"/painel/{self.ag.pk}/reprovar/", {"motivo": "Sem plano de aula"})
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, Agendamento.Status.REPROVADO)
        self.assertEqual(self.ag.motivo_reprovacao, "Sem plano de aula")

    def test_reprovar_libera_recurso(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/reprovar/", {"motivo": "x"})
        form = AgendamentoForm({"solicitante": "João", "data": self.hoje.strftime("%d/%m/%Y"),
                                "aulas": [self.aula1.pk], "recursos": [self.proj.pk]})
        self.assertTrue(form.is_valid(), form.errors)

    def test_nao_cancela_depois_da_retirada(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/retirada/")
        self.client.post(f"/painel/{self.ag.pk}/cancelar/")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, Agendamento.Status.CONFIRMADO)

    def test_bloquear_varias_aulas_e_remover(self):
        self.entrar()
        aulas = [a.pk for a in Aula.objects.filter(numero__in=[3, 4])]
        amanha = self.hoje + timedelta(days=1)
        self.client.post("/painel/bloquear/", {
            "data": amanha.strftime("%d/%m/%Y"), "aulas": aulas, "motivo": "Formatação"})
        self.assertEqual(Bloqueio.objects.filter(data=amanha).count(), 2)

        b = Bloqueio.objects.filter(data=amanha).first()
        self.client.post(f"/painel/bloqueio/{b.pk}/remover/")
        self.assertEqual(Bloqueio.objects.filter(data=amanha).count(), 1)

    def test_bloquear_avisa_agendamento_existente(self):
        self.entrar()
        r = self.client.post("/painel/bloquear/", {
            "data": self.hoje.strftime("%d/%m/%Y"), "aulas": [self.aula1.pk],
            "motivo": "Evento"}, follow=True)
        self.assertContains(r, "Já havia agendamento nessas aulas (Ana)")

    def test_reprovado_aparece_na_agenda_com_motivo(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/reprovar/", {"motivo": "Lab em formatação"})
        self.client.logout()
        r = self.client.get(f"/?data={self.hoje.isoformat()}")
        self.assertContains(r, "REPROVADO:</strong> Lab em formatação")
        # A aula continua livre para outros
        self.assertContains(r, "Livre")

    def test_cancelado_nao_aparece_na_agenda(self):
        self.entrar()
        self.client.post(f"/painel/{self.ag.pk}/cancelar/")
        self.client.logout()
        r = self.client.get(f"/?data={self.hoje.isoformat()}")
        self.assertNotContains(r, "Ana")
