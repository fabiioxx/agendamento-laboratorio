from django import forms
from django.utils import timezone

from .models import Agendamento, Bloqueio, Recurso


class AgendamentoForm(forms.ModelForm):
    class Meta:
        model = Agendamento
        fields = [
            "solicitante", "data", "aula", "recursos",
            "serie_ano", "disciplina", "tema", "objetivo",
        ]
        labels = {"solicitante": "Seu nome"}
        widgets = {
            "data": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "recursos": forms.CheckboxSelectMultiple,
            "objetivo": forms.Textarea(attrs={"rows": 3}),
        }

    CAMPOS_PEDAGOGICOS = ["serie_ano", "disciplina", "tema", "objetivo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Só mostra recursos que podem ser usados
        self.fields["recursos"].queryset = Recurso.objects.filter(
            status=Recurso.Status.DISPONIVEL
        )
        for nome, campo in self.fields.items():
            if nome == "recursos":
                continue
            css = "form-select" if nome == "aula" else "form-control"
            campo.widget.attrs.setdefault("class", css)

    def clean_solicitante(self):
        # Normaliza espaços para evitar "Ana  Silva" e "Ana Silva" diferentes
        return " ".join(self.cleaned_data["solicitante"].split())

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data < timezone.localdate():
            raise forms.ValidationError("Não é possível agendar em uma data passada.")
        return data

    def clean(self):
        cleaned = super().clean()
        data = cleaned.get("data")
        aula = cleaned.get("aula")
        recursos = cleaned.get("recursos")

        if not (data and aula and recursos):
            return cleaned

        # 1. Aula bloqueada pelo ADM
        bloqueio = Bloqueio.objects.filter(data=data, aula=aula).first()
        if bloqueio:
            raise forms.ValidationError(
                f"Esta aula está bloqueada nesse dia: {bloqueio.motivo}"
            )

        # 2. Recurso já reservado na mesma data e aula
        ocupados = Recurso.objects.filter(
            pk__in=[r.pk for r in recursos],
            agendamentos__data=data,
            agendamentos__aula=aula,
            agendamentos__status=Agendamento.Status.CONFIRMADO,
        ).distinct()
        if ocupados:
            nomes = ", ".join(str(r) for r in ocupados)
            raise forms.ValidationError(
                f"Já reservado(s) nesse dia e aula: {nomes}."
            )

        # 3. Campos pedagógicos obrigatórios quando o Laboratório é escolhido
        if any(r.tipo == Recurso.Tipo.LABORATORIO for r in recursos):
            for campo in self.CAMPOS_PEDAGOGICOS:
                if not cleaned.get(campo, "").strip():
                    self.add_error(
                        campo, "Obrigatório quando o Laboratório for agendado."
                    )

        return cleaned
