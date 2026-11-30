from datetime import datetime, timedelta

from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import AgendamentoForm
from .models import Agendamento, Aula, Bloqueio, Recurso


def ler_data(texto):
    """Aceita dd/mm/aaaa ou aaaa-mm-dd. Devolve None se for inválida."""
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime((texto or "").strip(), formato).date()
        except ValueError:
            pass
    return None


def dia_padrao():
    """Hoje, ou a próxima segunda-feira se hoje for fim de semana."""
    dia = timezone.localdate()
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return dia


def marcas_calendario(dias_antes=90, dias_depois=180):
    """Para o calendário: quantos agendamentos e se há bloqueio em cada dia.

    Formato: {"2026-12-05": {"n": 3, "b": true}, ...}
    """
    hoje = timezone.localdate()
    inicio, fim = hoje - timedelta(days=dias_antes), hoje + timedelta(days=dias_depois)
    marcas = {}
    for d in (Agendamento.objects.filter(data__range=(inicio, fim),
                                         status=Agendamento.Status.CONFIRMADO)
              .values_list("data", flat=True)):
        marcas.setdefault(d.isoformat(), {"n": 0, "b": False})["n"] += 1
    for d in Bloqueio.objects.filter(data__range=(inicio, fim)).values_list("data", flat=True):
        marcas.setdefault(d.isoformat(), {"n": 0, "b": False})["b"] = True
    return marcas


def ocupacao(dias_depois=180):
    """Para o formulário: o que já está ocupado/bloqueado em cada dia e aula.

    Formato: {"2026-12-05": {"b": {"3": "Formatação"}, "r": {"1": [2, 5]}}}
      b = aulas bloqueadas (id da aula -> motivo)
      r = recursos reservados (id da aula -> ids dos recursos)
    """
    hoje = timezone.localdate()
    dados = {}
    for b in Bloqueio.objects.filter(data__range=(hoje, hoje + timedelta(days=dias_depois))):
        dia = dados.setdefault(b.data.isoformat(), {"b": {}, "r": {}})
        dia["b"][str(b.aula_id)] = b.motivo
    reservas = (Agendamento.recursos.through.objects
                .filter(agendamento__data__range=(hoje, hoje + timedelta(days=dias_depois)),
                        agendamento__status=Agendamento.Status.CONFIRMADO)
                .values_list("agendamento__data", "agendamento__aulas", "recurso_id"))
    for data, aula_id, recurso_id in reservas:
        dia = dados.setdefault(data.isoformat(), {"b": {}, "r": {}})
        lista = dia["r"].setdefault(str(aula_id), [])
        if recurso_id not in lista:
            lista.append(recurso_id)
    return dados


def agenda(request):
    """Mostra, para um dia, o que está agendado ou bloqueado em cada aula."""
    dia = ler_data(request.GET.get("data")) or dia_padrao()

    agendamentos = (
        Agendamento.objects.filter(
            data=dia,
            status__in=[Agendamento.Status.CONFIRMADO, Agendamento.Status.REPROVADO],
        )
        .prefetch_related("aulas", "recursos")
    )
    confirmados = [a for a in agendamentos if a.status == Agendamento.Status.CONFIRMADO]
    # Reprovados aparecem (com o motivo) para o professor ficar sabendo
    reprovados = [a for a in agendamentos if a.status == Agendamento.Status.REPROVADO]
    bloqueios = {b.aula_id: b for b in Bloqueio.objects.filter(data=dia)}

    linhas = []
    for aula in Aula.objects.all():
        linhas.append({
            "aula": aula,
            "bloqueio": bloqueios.get(aula.pk),
            "agendamentos": [a for a in confirmados if aula in a.aulas.all()],
            "reprovados": [a for a in reprovados if aula in a.aulas.all()],
        })

    return render(request, "agendamentos/agenda.html", {
        "dia": dia,
        "hoje": timezone.localdate(),
        "padrao": dia_padrao(),
        "destaque": request.session.pop("acabou_de_agendar", None),
        "linhas": linhas,
        "total_dia": len(confirmados),
        "livres": sum(1 for l in linhas if not l["bloqueio"] and not l["agendamentos"]),
        "marcas": marcas_calendario(),
    })


def novo_agendamento(request):
    if request.method == "POST":
        # Conferir conflitos e salvar acontecem juntos, numa transação só.
        # Assim, se dois professores confirmarem o mesmo recurso ao mesmo tempo,
        # o segundo espera o primeiro terminar e então recebe o aviso de conflito.
        with transaction.atomic():
            ids = [i for i in request.POST.getlist("recursos") if i.isdigit()]
            # Trava as linhas dos recursos escolhidos (efetivo em PostgreSQL/MySQL;
            # no SQLite o modo IMMEDIATE já trava o banco inteiro)
            list(Recurso.objects.select_for_update().filter(pk__in=ids))
            form = AgendamentoForm(request.POST)
            agendamento = form.save() if form.is_valid() else None
        if agendamento:
            # Lembra o nome para preencher da próxima vez
            request.session["solicitante"] = agendamento.solicitante
            # Para destacar na agenda o agendamento que acabou de ser feito
            request.session["acabou_de_agendar"] = agendamento.pk
            messages.success(request, "Agendamento confirmado!")
            return redirect(f"/?data={agendamento.data.isoformat()}")
    else:
        inicial = {"solicitante": request.session.get("solicitante", "")}
        if ler_data(request.GET.get("data")):
            inicial["data"] = ler_data(request.GET["data"])
        if request.GET.get("aula", "").isdigit():
            inicial["aulas"] = [int(request.GET["aula"])]
        form = AgendamentoForm(initial=inicial)

    return render(request, "agendamentos/novo.html", {
        "form": form,
        "aulas": form.fields["aulas"].queryset,
        "recursos": form.fields["recursos"].queryset,
        "aulas_marcadas": [str(v) for v in (form["aulas"].value() or [])],
        "recursos_marcados": [str(v) for v in (form["recursos"].value() or [])],
        "ocupacao": ocupacao(),
        "hoje": timezone.localdate(),
        "recursos_lab": list(Recurso.objects.filter(tipo=Recurso.Tipo.LABORATORIO)
                             .values_list("pk", flat=True)),
    })
