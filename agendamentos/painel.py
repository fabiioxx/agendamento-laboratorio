"""Painel do ADM: acompanhar o dia, retirada/devolução, reprovar e bloquear aulas."""
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import BloqueioForm, DevolucaoForm, RecursoForm, ReprovarForm
from .models import Agendamento, Bloqueio, Movimentacao, Recurso
from .views import dia_padrao, ler_data, marcas_calendario

# Só o ADM entra; quem não estiver logado vai para a nossa tela de login
adm_required = staff_member_required(login_url="entrar")


def voltar(dia):
    return redirect(f"/painel/?data={dia.isoformat()}")


@adm_required
def painel(request):
    dia = ler_data(request.GET.get("data")) or dia_padrao()

    agendamentos = (
        Agendamento.objects.filter(data=dia)
        .select_related("movimentacao")
        .prefetch_related("aulas", "recursos")
        .order_by("status", "criado_em")
    )
    # Ordena pela primeira aula do agendamento
    agendamentos = sorted(
        agendamentos, key=lambda a: (a.status != Agendamento.Status.CONFIRMADO,
                                     min((x.numero for x in a.aulas.all()), default=0))
    )
    for ag in agendamentos:
        ag.form_devolucao = DevolucaoForm(agendamento=ag, prefix=f"dev{ag.pk}")

    return render(request, "agendamentos/painel.html", {
        "dia": dia,
        "hoje": timezone.localdate(),
        "padrao": dia_padrao(),
        "marcas": marcas_calendario(),
        "agendamentos": agendamentos,
        "bloqueios": Bloqueio.objects.filter(data=dia).select_related("aula"),
        "proximos_bloqueios": Bloqueio.objects.filter(data__gt=dia).select_related("aula")
                                              .order_by("data", "aula__numero")[:20],
        "form_reprovar": ReprovarForm(),
        "form_bloqueio": BloqueioForm(initial={"data": dia}),
        "qtd_problema": Recurso.objects.exclude(status=Recurso.Status.DISPONIVEL).count(),
    })


def _agendamento_confirmado(request, pk):
    ag = get_object_or_404(Agendamento, pk=pk)
    if ag.status != Agendamento.Status.CONFIRMADO:
        messages.error(request, f"Este agendamento já está {ag.get_status_display().lower()}.")
        return ag, False
    return ag, True


@adm_required
@require_POST
def registrar_retirada(request, pk):
    ag, ok = _agendamento_confirmado(request, pk)
    if ok:
        mov, _ = Movimentacao.objects.get_or_create(agendamento=ag)
        if mov.retirada_em:
            messages.error(request, "A retirada já tinha sido registrada.")
        else:
            mov.retirada_em = timezone.now()
            mov.save()
            messages.success(request, f"Retirada registrada: {ag.solicitante}.")
    return voltar(ag.data)


@adm_required
@require_POST
def registrar_devolucao(request, pk):
    ag, ok = _agendamento_confirmado(request, pk)
    if not ok:
        return voltar(ag.data)
    mov = ag.mov
    if not mov or not mov.retirada_em:
        messages.error(request, "Registre a retirada antes da devolução.")
        return voltar(ag.data)
    if mov.devolucao_em:
        messages.error(request, "A devolução já tinha sido registrada.")
        return voltar(ag.data)

    form = DevolucaoForm(request.POST, agendamento=ag, prefix=f"dev{ag.pk}")
    if not form.is_valid():
        messages.error(request, "Não foi possível registrar a devolução: verifique os dados.")
        return voltar(ag.data)

    mov.devolucao_em = timezone.now()
    mov.quantidade_alunos = form.cleaned_data["quantidade_alunos"]
    mov.observacoes = form.cleaned_data["observacoes"]

    com_problema = list(form.cleaned_data["com_problema"])
    if com_problema:
        nomes = ", ".join(r.nome for r in com_problema)
        mov.observacoes = (mov.observacoes + f"\nVoltou com problema: {nomes}").strip()
        Recurso.objects.filter(pk__in=[r.pk for r in com_problema]).update(
            status=Recurso.Status.DANIFICADO
        )
        futuros = Agendamento.objects.filter(
            data__gte=timezone.localdate(), status=Agendamento.Status.CONFIRMADO,
            recursos__in=com_problema,
        ).exclude(pk=ag.pk).distinct().count()
        aviso = f"{nomes} marcado(s) como danificado(s) e não aparece(m) mais para agendar."
        if futuros:
            aviso += f" Atenção: há {futuros} agendamento(s) futuro(s) usando esse recurso."
        messages.warning(request, aviso)

    mov.save()
    messages.success(request, f"Devolução registrada: {ag.solicitante}.")
    return voltar(ag.data)


@adm_required
@require_POST
def reprovar(request, pk):
    ag, ok = _agendamento_confirmado(request, pk)
    if ok:
        form = ReprovarForm(request.POST)
        if ag.mov and ag.mov.retirada_em:
            messages.error(request, "Não dá para reprovar: o material já foi retirado.")
        elif not form.is_valid():
            messages.error(request, "Informe o motivo da reprovação.")
        else:
            ag.status = Agendamento.Status.REPROVADO
            ag.motivo_reprovacao = form.cleaned_data["motivo"]
            ag.save()
            messages.success(request, f"Agendamento de {ag.solicitante} reprovado.")
    return voltar(ag.data)


@adm_required
@require_POST
def cancelar(request, pk):
    ag, ok = _agendamento_confirmado(request, pk)
    if ok:
        if ag.mov and ag.mov.retirada_em:
            messages.error(request, "Não dá para cancelar: o material já foi retirado.")
        else:
            ag.status = Agendamento.Status.CANCELADO
            ag.save()
            messages.success(request, f"Agendamento de {ag.solicitante} cancelado.")
    return voltar(ag.data)


@adm_required
@require_POST
def apagar(request, pk):
    """Apaga o agendamento de vez (junto com a retirada/devolução, se houver)."""
    ag = get_object_or_404(Agendamento, pk=pk)
    data, nome = ag.data, ag.solicitante
    ag.delete()
    messages.success(request, f"Agendamento de {nome} apagado.")
    return voltar(data)


@adm_required
@require_POST
def bloquear(request):
    form = BloqueioForm(request.POST)
    if not form.is_valid():
        for erros in form.errors.values():
            for erro in erros:
                messages.error(request, erro)
        return voltar(ler_data(request.POST.get("data")) or timezone.localdate())

    data = form.cleaned_data["data"]
    motivo = form.cleaned_data["motivo"]
    criadas = []
    for aula in form.cleaned_data["aulas"]:
        _, criado = Bloqueio.objects.get_or_create(
            data=data, aula=aula, defaults={"motivo": motivo}
        )
        if criado:
            criadas.append(aula)

    if criadas:
        messages.success(request, "Bloqueada(s): {} de {:%d/%m/%Y}.".format(
            ", ".join(f"{a.numero}ª" for a in criadas) + " aula", data))
    else:
        messages.info(request, "Essas aulas já estavam bloqueadas.")

    afetados = Agendamento.objects.filter(
        data=data, status=Agendamento.Status.CONFIRMADO, aulas__in=criadas
    ).distinct()
    if afetados:
        nomes = ", ".join(a.solicitante for a in afetados)
        messages.warning(
            request,
            f"Já havia agendamento nessas aulas ({nomes}). "
            "Eles continuam valendo: cancele ou reprove se for o caso.",
        )
    return voltar(data)


@adm_required
@require_POST
def desbloquear(request, pk):
    bloqueio = get_object_or_404(Bloqueio, pk=pk)
    data = bloqueio.data
    bloqueio.delete()
    messages.success(request, "Bloqueio removido.")
    return voltar(data)


# ---------------------------------------------------------------------------
# Equipamentos
# ---------------------------------------------------------------------------

def _voltar_equipamentos():
    return redirect("equipamentos")


@adm_required
def equipamentos(request):
    # Com problema primeiro, depois em ordem alfabética
    recursos = sorted(Recurso.objects.all(),
                      key=lambda r: (r.status == Recurso.Status.DISPONIVEL, r.nome.lower()))
    for r in recursos:
        r.form_edicao = RecursoForm(instance=r, prefix=f"r{r.pk}")
    return render(request, "agendamentos/equipamentos.html", {
        "recursos": recursos,
        "com_problema": [r for r in recursos if r.status != Recurso.Status.DISPONIVEL],
        "qtd_problema": sum(1 for r in recursos if r.status != Recurso.Status.DISPONIVEL),
        "form_novo": RecursoForm(prefix="novo"),
        "Status": Recurso.Status,
    })


def _mostrar_erros(request, form):
    for erros in form.errors.values():
        for erro in erros:
            messages.error(request, erro)


@adm_required
@require_POST
def recurso_novo(request):
    form = RecursoForm(request.POST, prefix="novo")
    if form.is_valid():
        recurso = form.save()
        messages.success(request, f"{recurso.nome} cadastrado.")
    else:
        _mostrar_erros(request, form)
    return _voltar_equipamentos()


@adm_required
@require_POST
def recurso_editar(request, pk):
    recurso = get_object_or_404(Recurso, pk=pk)
    form = RecursoForm(request.POST, instance=recurso, prefix=f"r{pk}")
    if form.is_valid():
        form.save()
        messages.success(request, f"{recurso.nome} atualizado.")
    else:
        _mostrar_erros(request, form)
    return _voltar_equipamentos()


@adm_required
@require_POST
def recurso_status(request, pk):
    recurso = get_object_or_404(Recurso, pk=pk)
    novo = request.POST.get("status")
    if novo not in Recurso.Status.values:
        messages.error(request, "Status inválido.")
        return _voltar_equipamentos()

    recurso.status = novo
    recurso.save(update_fields=["status"])

    if novo == Recurso.Status.DISPONIVEL:
        messages.success(request, f"{recurso.nome} está disponível para agendamento de novo.")
    else:
        aviso = f"{recurso.nome} marcado como {recurso.get_status_display().lower()} e não aparece mais para agendar."
        futuros = Agendamento.objects.filter(
            data__gte=timezone.localdate(), status=Agendamento.Status.CONFIRMADO, recursos=recurso,
        ).count()
        if futuros:
            aviso += f" Atenção: há {futuros} agendamento(s) futuro(s) com ele."
        messages.warning(request, aviso)
    return _voltar_equipamentos()
