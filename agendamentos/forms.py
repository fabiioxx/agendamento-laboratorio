from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from .models import TURMAS, Agendamento, Aula, Bloqueio, Recurso

FORMATO_DATA = "%d/%m/%Y"


class DataBRInput(forms.DateInput):
    """Campo de data no formato brasileiro (dd/mm/aaaa)."""

    def __init__(self, attrs=None):
        base = {"placeholder": "dd/mm/aaaa", "inputmode": "numeric",
                "maxlength": "10", "data-mascara": "data", "autocomplete": "off"}
        base.update(attrs or {})
        super().__init__(attrs=base, format=FORMATO_DATA)


class AgendamentoForm(forms.ModelForm):
    data = forms.DateField(
        label="Data", widget=DataBRInput(), input_formats=[FORMATO_DATA, "%Y-%m-%d"],
        error_messages={"invalid": "Informe a data no formato dd/mm/aaaa."},
    )

    class Meta:
        model = Agendamento
        fields = [
            "solicitante", "data", "aulas", "recursos",
            "serie_ano", "disciplina", "tema", "objetivo",
        ]
        labels = {"solicitante": "Seu nome"}
        widgets = {
            "aulas": forms.CheckboxSelectMultiple,
            "recursos": forms.CheckboxSelectMultiple,
            "objetivo": forms.Textarea(attrs={"rows": 3}),
        }

    CAMPOS_PEDAGOGICOS = ["serie_ano", "disciplina", "tema", "objetivo"]
    CAMPOS_CHECKBOX = ["aulas", "recursos"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aulas"].queryset = Aula.objects.all()
        # Só mostra recursos que podem ser usados
        self.fields["recursos"].queryset = Recurso.objects.filter(
            status=Recurso.Status.DISPONIVEL
        )
        self.fields["serie_ano"].choices = [("", "Selecione a turma")] + TURMAS
        for nome, campo in self.fields.items():
            if nome in self.CAMPOS_CHECKBOX:
                continue
            css = "form-select" if isinstance(campo.widget, forms.Select) else "form-control"
            campo.widget.attrs.setdefault("class", css)

    def clean_solicitante(self):
        # Normaliza espaços para evitar "Ana  Silva" e "Ana Silva" diferentes
        return " ".join(self.cleaned_data["solicitante"].split())

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data < timezone.localdate():
            raise forms.ValidationError("Não é possível agendar em uma data passada.")
        if data.weekday() >= 5:
            raise forms.ValidationError("Não há aula aos sábados e domingos.")
        return data

    def clean(self):
        cleaned = super().clean()
        data = cleaned.get("data")
        aulas = cleaned.get("aulas")
        recursos = cleaned.get("recursos")

        if not (data and aulas and recursos):
            return cleaned

        # 1. Alguma das aulas está bloqueada pelo ADM
        bloqueios = Bloqueio.objects.filter(data=data, aula__in=aulas).select_related("aula")
        for b in bloqueios:
            self.add_error(None, f"A {b.aula.numero}ª aula está bloqueada nesse dia: {b.motivo}")

        # 2. Recurso já reservado em alguma das aulas escolhidas
        conflitos = Agendamento.objects.filter(
            data=data,
            status=Agendamento.Status.CONFIRMADO,
            aulas__in=aulas,
            recursos__in=recursos,
        ).distinct().prefetch_related("aulas", "recursos")
        for ag in conflitos:
            aulas_em_comum = sorted(set(ag.aulas.all()) & set(aulas), key=lambda a: a.numero)
            recursos_em_comum = set(ag.recursos.all()) & set(recursos)
            self.add_error(None, "{} já reservado(s) na {} por {}.".format(
                ", ".join(r.nome for r in recursos_em_comum),
                ", ".join(f"{a.numero}ª" for a in aulas_em_comum) + " aula",
                ag.solicitante,
            ))

        # 3. Campos pedagógicos obrigatórios quando o Laboratório é escolhido
        if any(r.tipo == Recurso.Tipo.LABORATORIO for r in recursos):
            for campo in self.CAMPOS_PEDAGOGICOS:
                if not cleaned.get(campo, "").strip():
                    self.add_error(
                        campo, "Obrigatório quando o Laboratório for agendado."
                    )

        return cleaned


# ---------------------------------------------------------------------------
# Painel do ADM
# ---------------------------------------------------------------------------

class ReprovarForm(forms.Form):
    motivo = forms.CharField(
        label="Motivo da reprovação",
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )


class DevolucaoForm(forms.Form):
    quantidade_alunos = forms.IntegerField(
        label="Quantidade de alunos", required=False, min_value=0, max_value=200,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
    observacoes = forms.CharField(
        label="Observações", required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )
    com_problema = forms.ModelMultipleChoiceField(
        label="Algum recurso voltou com problema?", required=False,
        queryset=Recurso.objects.none(), widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, agendamento, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["com_problema"].queryset = agendamento.recursos.all()


class BloqueioForm(forms.Form):
    data = forms.DateField(
        label="Data", widget=DataBRInput(attrs={"class": "form-control"}),
        input_formats=[FORMATO_DATA, "%Y-%m-%d"],
        error_messages={"invalid": "Informe a data no formato dd/mm/aaaa."},
    )
    aulas = forms.ModelMultipleChoiceField(
        label="Aulas", queryset=Aula.objects.all(), widget=forms.CheckboxSelectMultiple,
    )
    motivo = forms.CharField(
        label="Motivo", max_length=200,
        widget=forms.TextInput(attrs={"class": "form-control",
                                      "placeholder": "Ex.: manutenção, formatação, evento..."}),
    )


class LoginADMForm(AuthenticationForm):
    """Login do painel: só aceita usuários marcados como ADM (staff)."""

    error_messages = {
        "invalid_login": "Usuário ou senha incorretos.",
        "inactive": "Esta conta está desativada.",
        "nao_adm": "Esta conta não tem acesso ao painel do ADM.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuário"
        self.fields["password"].label = "Senha"
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Seu usuário", "autofocus": True})
        self.fields["password"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Sua senha"})

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise forms.ValidationError(self.error_messages["nao_adm"], code="nao_adm")


class RecursoForm(forms.ModelForm):
    """Cadastro e edição de equipamentos pelo painel do ADM."""

    class Meta:
        model = Recurso
        fields = ["nome", "tipo", "patrimonio"]
        widgets = {
            "nome": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex.: Mini Projetor 3"}),
            "tipo": forms.Select(attrs={"class": "form-select"}),
            "patrimonio": forms.TextInput(attrs={"class": "form-control", "placeholder": "Opcional"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tipo"].choices = [("", "Selecione o tipo")] + list(Recurso.Tipo.choices)

    def clean_nome(self):
        nome = " ".join(self.cleaned_data["nome"].split())
        repetido = Recurso.objects.filter(nome__iexact=nome).exclude(pk=self.instance.pk)
        if repetido.exists():
            raise forms.ValidationError("Já existe um equipamento com esse nome.")
        return nome
