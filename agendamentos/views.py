from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import AgendamentoForm
from .models import Agendamento, Aula, Bloqueio


def agenda(request):
    """Mostra, para um dia, o que está agendado ou bloqueado em cada aula."""
    try:
        dia = date.fromisoformat(request.GET.get("data", ""))
    except ValueError:
        dia = timezone.localdate()

    agendamentos = (
        Agendamento.objects.filter(data=dia, status=Agendamento.Status.CONFIRMADO)
        .select_related("aula")
        .prefetch_related("recursos")
    )
    bloqueios = {b.aula_id: b for b in Bloqueio.objects.filter(data=dia)}

    linhas = []
    for aula in Aula.objects.all():
        linhas.append({
            "aula": aula,
            "bloqueio": bloqueios.get(aula.pk),
            "agendamentos": [a for a in agendamentos if a.aula_id == aula.pk],
        })

    return render(request, "agendamentos/agenda.html", {
        "dia": dia,
        "anterior": dia - timedelta(days=1),
        "proximo": dia + timedelta(days=1),
        "linhas": linhas,
    })


def novo_agendamento(request):
    if request.method == "POST":
        form = AgendamentoForm(request.POST)
        if form.is_valid():
            agendamento = form.save()
            # Lembra o nome para preencher da próxima vez
            request.session["solicitante"] = agendamento.solicitante
            messages.success(request, "Agendamento confirmado!")
            return redirect(f"/?data={agendamento.data.isoformat()}")
    else:
        inicial = {"solicitante": request.session.get("solicitante", "")}
        for campo in ("data", "aula"):
            if request.GET.get(campo):
                inicial[campo] = request.GET[campo]
        form = AgendamentoForm(initial=inicial)

    return render(request, "agendamentos/novo.html", {"form": form})
