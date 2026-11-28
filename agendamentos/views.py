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


def agenda(request):
    """Mostra, para um dia, o que está agendado ou bloqueado em cada aula."""
    dia = ler_data(request.GET.get("data")) or timezone.localdate()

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
        "anterior": dia - timedelta(days=1),
        "proximo": dia + timedelta(days=1),
        "linhas": linhas,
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
            messages.success(request, "Agendamento confirmado!")
            return redirect(f"/?data={agendamento.data.isoformat()}")
    else:
        inicial = {"solicitante": request.session.get("solicitante", "")}
        if ler_data(request.GET.get("data")):
            inicial["data"] = ler_data(request.GET["data"])
        if request.GET.get("aula", "").isdigit():
            inicial["aulas"] = [int(request.GET["aula"])]
        form = AgendamentoForm(initial=inicial)

    return render(request, "agendamentos/novo.html", {"form": form})
